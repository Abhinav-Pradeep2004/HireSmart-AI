"""
app/services/ats_service.py — ATS scoring and resume tailoring

This is the heart of HireSmart AI. Two main functions:

1. score_resume(resume_text, job) → AtsResult
   Two-stage pipeline:
     Stage 1 (fast, cheap): spaCy keyword extraction + TF-IDF similarity
     Stage 2 (slow, smart): Claude deep analysis and suggestions
   We run Stage 1 first. If the score is very low (<20), we skip Claude
   to save API costs and just return the TF-IDF score.

2. tailor_resume(resume_text, job) → TailoredResume
   Sends resume + JD to Claude. Claude rewrites bullet points to incorporate
   missing keywords without fabricating experience.
"""

import json
import re

import anthropic
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.config import settings
from app.models.models import AtsResult, Job


# Initialise the Anthropic client once (reused across requests)
claude = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)


# ── Stage 1: Fast TF-IDF pre-scoring ─────────────────────────────────────────

def compute_tfidf_similarity(resume_text: str, job_description: str) -> float:
    """
    TF-IDF (Term Frequency-Inverse Document Frequency) similarity.

    WHY TF-IDF?
    It measures how important a word is in one document relative to a corpus.
    Common words like "the", "and" get low scores.
    Rare, specific words like "Kubernetes", "GTM strategy" get high scores.
    Cosine similarity then measures how aligned the two documents are.

    This runs in milliseconds with no external API calls.
    Used as a cheap pre-filter before the expensive Claude call.
    """
    vectorizer = TfidfVectorizer(
        stop_words="english",     # ignore common English words
        ngram_range=(1, 2),       # include single words AND 2-word phrases
        max_features=500,         # cap vocabulary size for speed
    )

    try:
        tfidf_matrix = vectorizer.fit_transform([resume_text, job_description])
        similarity = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
        return float(similarity) * 100  # convert to 0-100 scale
    except Exception:
        return 0.0


def extract_keywords(text: str, nlp) -> list[str]:
    """
    Use spaCy to extract meaningful keywords from text.
    We focus on NOUN chunks (noun phrases) and named entities —
    these are the most likely to be skill names and requirements.

    Examples from a JD:
      "5+ years of React experience" → ["React", "experience"]
      "experience with Kubernetes" → ["Kubernetes"]
      "strong communication skills" → ["communication skills"]
    """
    doc = nlp(text.lower())

    keywords = set()

    # Noun chunks: multi-word concepts like "machine learning", "system design"
    for chunk in doc.noun_chunks:
        clean = chunk.text.strip()
        if len(clean) > 2 and len(clean.split()) <= 3:
            keywords.add(clean)

    # Named entities: organisations, products, technologies
    for ent in doc.ents:
        if ent.label_ in ("ORG", "PRODUCT", "GPE", "WORK_OF_ART"):
            keywords.add(ent.text.strip())

    # Also extract tokens that look like tech skills (all-caps or CamelCase)
    for token in doc:
        if not token.is_stop and not token.is_punct and len(token.text) > 2:
            if token.text[0].isupper() or token.text.isupper():
                keywords.add(token.text)

    return list(keywords)


def find_missing_keywords(
    resume_text: str, job_skills: list[str], nlp
) -> list[str]:
    """
    Compare required_skills from the job with the resume text.
    Returns skills that appear in the JD but not in the resume.
    Simple but effective — candidates see exactly what to add.
    """
    resume_lower = resume_text.lower()
    missing = []

    for skill in job_skills:
        # Check if skill or any word from it appears in resume
        skill_words = skill.lower().split()
        if not any(word in resume_lower for word in skill_words):
            missing.append(skill)

    return missing


def compute_formatting_score(resume_text: str) -> float:
    """
    Heuristic checks for ATS-unfriendly formatting.
    ATS systems struggle with tables, graphics, headers/footers.
    Since we've extracted plain text via PyMuPDF, we check for
    telltale signs of bad formatting surviving extraction.
    """
    score = 100.0

    # Very short text suggests most content was in images/graphics
    if len(resume_text) < 300:
        score -= 40

    # Excessive special characters suggest table borders surviving extraction
    special_char_ratio = len(re.findall(r'[|─═╔╗╚╝■●]', resume_text)) / max(len(resume_text), 1)
    if special_char_ratio > 0.01:
        score -= 20

    # No clear section breaks suggests poor structure
    section_markers = ["experience", "education", "skills", "projects", "summary"]
    found_sections = sum(1 for m in section_markers if m in resume_text.lower())
    if found_sections < 3:
        score -= 20

    return max(score, 0.0)


def compute_sections_score(resume_text: str) -> float:
    """Check which standard resume sections are present."""
    text_lower = resume_text.lower()

    required_sections = {
        "contact": ["email", "phone", "@"],
        "experience": ["experience", "work history", "employment"],
        "education": ["education", "university", "degree", "bachelor", "master"],
        "skills": ["skills", "technologies", "tools"],
    }

    optional_sections = {
        "summary": ["summary", "objective", "profile"],
        "projects": ["projects", "portfolio"],
        "certifications": ["certif", "license"],
    }

    required_score = sum(
        1 for keywords in required_sections.values()
        if any(k in text_lower for k in keywords)
    ) / len(required_sections)

    optional_score = sum(
        1 for keywords in optional_sections.values()
        if any(k in text_lower for k in keywords)
    ) / len(optional_sections)

    return (required_score * 70 + optional_score * 30)


def compute_impact_words_score(resume_text: str) -> float:
    """
    ATS-optimised resumes use strong action verbs and quantified achievements.
    We check for the presence of these impact patterns.
    """
    text_lower = resume_text.lower()

    action_verbs = [
        "led", "built", "designed", "developed", "implemented", "improved",
        "increased", "reduced", "managed", "launched", "created", "delivered",
        "optimised", "automated", "scaled", "collaborated", "architected",
    ]

    quantifiers = re.findall(r'\d+%|\$\d+|\d+x|\d+ team|\d+ users|\d+ million', text_lower)

    verb_score = min(sum(1 for v in action_verbs if v in text_lower) / 8 * 100, 100)
    quant_score = min(len(quantifiers) / 3 * 100, 100)

    return (verb_score * 0.6 + quant_score * 0.4)


# ── Stage 2: Claude deep analysis ────────────────────────────────────────────

async def claude_ats_analysis(
    resume_text: str,
    job: Job,
    tfidf_score: float,
    missing_keywords: list[str],
) -> dict:
    """
    Sends resume + JD to Claude for deep analysis.
    Claude returns a refined score, breakdown, and specific suggestions.

    We pass the TF-IDF score as context so Claude can calibrate.
    The prompt is carefully structured to return JSON — we parse it directly.
    """

    prompt = f"""You are an expert ATS (Applicant Tracking System) analyser.

Analyse this resume against the job description and return ONLY valid JSON.

JOB TITLE: {job.title}
DEPARTMENT: {job.department}
REQUIRED SKILLS: {", ".join(job.required_skills)}

JOB DESCRIPTION:
{job.description}

RESUME TEXT:
{resume_text}

INITIAL TF-IDF SIMILARITY SCORE: {tfidf_score:.1f}/100
MISSING REQUIRED SKILLS: {", ".join(missing_keywords) if missing_keywords else "None"}

Return this exact JSON structure (no markdown, no explanation, just JSON):
{{
  "score": <number 0-100, the final composite ATS score>,
  "breakdown": {{
    "keyword_match": <number 0-100>,
    "formatting": <number 0-100>,
    "sections": <number 0-100>,
    "impact_words": <number 0-100>
  }},
  "missing_keywords": [<list of important missing keywords/phrases>],
  "suggestions": "<2-3 sentences explaining the score and the most impactful improvements>"
}}

Rules:
- Be calibrated: a score above 75 means genuinely strong match
- missing_keywords should only include things actually absent from the resume
- suggestions should be specific and actionable, not generic
- Do not fabricate keywords that aren't in the JD"""

    message = claude.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
    )

    response_text = message.content[0].text.strip()

    # Parse the JSON response
    result = json.loads(response_text)
    return result


# ── Main scoring function ─────────────────────────────────────────────────────

async def score_resume(
    resume_text: str,
    job: Job,
    nlp,  # spaCy model loaded at startup via app.state.nlp
) -> dict:
    """
    Full two-stage ATS scoring pipeline.
    Returns a dict ready to be inserted into the ats_results table.
    """
    # Stage 1: Fast local scoring
    tfidf_score = compute_tfidf_similarity(resume_text, job.description)
    missing_keywords = find_missing_keywords(resume_text, job.required_skills, nlp)
    formatting_score = compute_formatting_score(resume_text)
    sections_score = compute_sections_score(resume_text)
    impact_score = compute_impact_words_score(resume_text)

    # Stage 2: Claude deep analysis (skip for very low scores to save costs)
    if tfidf_score >= 15:
        try:
            claude_result = await claude_ats_analysis(
                resume_text, job, tfidf_score, missing_keywords
            )
            return {
                "score": claude_result["score"],
                "breakdown_json": claude_result["breakdown"],
                "missing_keywords": claude_result["missing_keywords"],
                "suggestions": claude_result["suggestions"],
            }
        except Exception:
            pass  # Fall back to local scoring if Claude fails

    # Fallback: use local scores only
    composite_score = (
        tfidf_score * 0.40 +
        formatting_score * 0.20 +
        sections_score * 0.20 +
        impact_score * 0.20
    )

    return {
        "score": round(composite_score, 1),
        "breakdown_json": {
            "keyword_match": round(tfidf_score, 1),
            "formatting": round(formatting_score, 1),
            "sections": round(sections_score, 1),
            "impact_words": round(impact_score, 1),
        },
        "missing_keywords": missing_keywords[:10],
        "suggestions": (
            f"Your resume matches approximately {tfidf_score:.0f}% of the keywords "
            f"in the job description. Focus on adding: {', '.join(missing_keywords[:5]) or 'more role-specific keywords'}."
        ),
    }


# ── Resume tailoring ──────────────────────────────────────────────────────────

async def tailor_resume(resume_text: str, job: Job) -> dict:
    """
    Asks Claude to rewrite the resume to better match the job.

    IMPORTANT: Claude is instructed NOT to fabricate experience.
    It can only rephrase what already exists and add relevant terminology
    that accurately describes what the candidate has done.
    """

    prompt = f"""You are a professional resume writer helping a candidate tailor their resume for a specific job.

JOB TITLE: {job.title}
DEPARTMENT: {job.department}
REQUIRED SKILLS: {", ".join(job.required_skills)}

JOB DESCRIPTION:
{job.description}

CANDIDATE'S CURRENT RESUME:
{resume_text}

Your task:
1. Rewrite the resume to better match the job description
2. Naturally incorporate missing keywords where they accurately apply
3. Strengthen bullet points with action verbs and quantification where possible
4. DO NOT fabricate experience, skills, or achievements the candidate doesn't have
5. DO NOT change dates, job titles, company names, or educational institutions
6. Keep the same overall structure

Return ONLY valid JSON (no markdown):
{{
  "tailored_text": "<the complete rewritten resume text>",
  "changes_summary": "<2-3 sentences summarising what was changed and why>"
}}"""

    message = claude.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    )

    response_text = message.content[0].text.strip()
    result = json.loads(response_text)
    return result
