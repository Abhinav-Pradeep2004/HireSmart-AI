/*
 * types/index.ts
 *
 * Centralised TypeScript types shared across frontend components, hooks,
 * and API calls. Keeping types here means:
 *  - One change propagates everywhere
 *  - Components are self-documenting (no guessing what a "job" looks like)
 *  - TypeScript catches mismatches at compile time, not runtime
 */

/* ─── Users & Auth ─── */

export type UserRole = "candidate" | "admin" | "super_admin";

export interface User {
  id: string;
  email: string;
  name: string;
  role: UserRole;
  created_at: string;
}

/* ─── Jobs ─── */

export type JobStatus = "open" | "closed" | "draft";

export interface Job {
  id: string;
  title: string;
  department: string;
  location: string;
  experience_min: number;           // years
  experience_max: number;
  description: string;
  required_skills: string[];
  status: JobStatus;
  posted_by: string;                // admin user id
  created_at: string;
  updated_at: string;
  application_count?: number;       // populated by backend on list endpoints
}

export interface CreateJobPayload {
  title: string;
  department: string;
  location: string;
  experience_min: number;
  experience_max: number;
  description: string;
  required_skills: string[];
}

/* ─── Resumes ─── */

export interface Resume {
  id: string;
  user_id: string;
  file_url: string;                 // Supabase Storage signed URL
  original_filename: string;
  parsed_text?: string;             // extracted by PyMuPDF
  version: number;
  is_active: boolean;               // which resume is shown to employers
  created_at: string;
}

export interface TailoredResume {
  id: string;
  original_resume_id: string;
  job_id: string;
  tailored_text: string;            // Claude's rewritten content
  changes_summary: string;          // brief explanation of what Claude changed
  created_at: string;
}

/* ─── ATS Scoring ─── */

export interface AtsBreakdown {
  keyword_match: number;            // 0-100
  formatting: number;
  sections: number;
  impact_words: number;
}

export interface AtsResult {
  id: string;
  resume_id: string;
  job_id: string;
  score: number;                    // 0-100 composite
  breakdown: AtsBreakdown;
  missing_keywords: string[];
  suggestions: string;              // Claude's plain-language explanation
  created_at: string;
}

/* Helper to turn a score into a semantic class name */
export function getAtsClass(score: number): string {
  if (score >= 75) return "ats-good";
  if (score >= 50) return "ats-mid";
  return "ats-poor";
}

export function getAtsLabel(score: number): string {
  if (score >= 75) return "Strong match";
  if (score >= 50) return "Partial match";
  return "Low match";
}

/* ─── Applications ─── */

export type ApplicationStatus =
  | "applied"
  | "shortlisted"
  | "interview"
  | "offer"
  | "rejected";

export interface Application {
  id: string;
  candidate_id: string;
  job_id: string;
  resume_id: string;
  status: ApplicationStatus;
  cover_note?: string;
  ats_score?: number;               // cached from ats_results for HR display
  applied_at: string;

  /* Joined fields — populated by backend on detailed endpoints */
  candidate?: User;
  job?: Job;
  resume?: Resume;
}

export interface CreateApplicationPayload {
  job_id: string;
  resume_id: string;
  cover_note?: string;
}

/* ─── Pipeline stage history ─── */

export interface PipelineStage {
  id: string;
  application_id: string;
  stage: ApplicationStatus;
  changed_by: string;               // admin user id
  changed_at: string;
  note?: string;
}

/* ─── Pagination ─── */

export interface PaginatedResponse<T> {
  data: T[];
  total: number;
  page: number;
  per_page: number;
  total_pages: number;
}

/* ─── API error ─── */

export interface ApiError {
  detail: string;                   // FastAPI uses "detail" for error messages
  status_code?: number;
}