"""
app/workers/tasks.py — Background task definitions

Each function decorated with @celery_app.task is a background job.
FastAPI routes enqueue these tasks; Celery workers execute them.

Usage from a FastAPI route:
    from app.workers.tasks import score_all_resumes_for_job
    score_all_resumes_for_job.delay(job_id="abc-123")
    # .delay() enqueues the task — returns immediately

The actual work runs in a separate Celery worker process.
"""

import asyncio
from app.workers.celery_app import celery_app


@celery_app.task(bind=True, max_retries=3)
def score_all_resumes_for_job(self, job_id: str):
    """
    When a new job is published, score every candidate's active resume against it.
    This runs in the background so HR sees match scores immediately.

    bind=True: gives us access to `self` for retry logic.
    """
    try:
        # We run async code inside a sync Celery task using asyncio.run()
        asyncio.run(_score_all_resumes_for_job_async(job_id))
    except Exception as exc:
        # Retry with exponential backoff: 60s, 120s, 240s
        raise self.retry(exc=exc, countdown=60 * (2 ** self.request.retries))


async def _score_all_resumes_for_job_async(job_id: str):
    """Async implementation of the scoring task."""
    from sqlalchemy import select
    from app.database import AsyncSessionLocal
    from app.models.models import Job, Resume, AtsResult, User, UserRole
    from app.services.ats_service import score_resume
    import spacy

    nlp = spacy.load("en_core_web_sm")

    async with AsyncSessionLocal() as db:
        # Fetch the job
        job_result = await db.execute(select(Job).where(Job.id == job_id))
        job = job_result.scalar_one_or_none()
        if not job:
            return

        # Fetch all active resumes from candidates
        resumes_result = await db.execute(
            select(Resume)
            .join(User, Resume.user_id == User.id)
            .where(
                Resume.is_active == True,
                Resume.parsed_text != None,
                User.role == UserRole.candidate,
            )
        )
        resumes = resumes_result.scalars().all()

        for resume in resumes:
            # Skip if already scored for this job
            existing = await db.execute(
                select(AtsResult).where(
                    AtsResult.resume_id == resume.id,
                    AtsResult.job_id == job_id,
                )
            )
            if existing.scalar_one_or_none():
                continue

            # Score this resume against the job
            result_data = await score_resume(resume.parsed_text, job, nlp)

            ats_result = AtsResult(
                resume_id=resume.id,
                job_id=job_id,
                score=result_data["score"],
                breakdown_json=result_data["breakdown_json"],
                missing_keywords=result_data["missing_keywords"],
                suggestions=result_data["suggestions"],
            )
            db.add(ats_result)

        await db.commit()


@celery_app.task(bind=True, max_retries=3)
def send_status_update_email(self, application_id: str, new_status: str):
    """
    Send an email to the candidate when their application status changes.
    Triggered by HR moving a card in the Kanban pipeline.
    """
    try:
        asyncio.run(_send_status_update_email_async(application_id, new_status))
    except Exception as exc:
        raise self.retry(exc=exc, countdown=30)


async def _send_status_update_email_async(application_id: str, new_status: str):
    """Fetch application details and send the appropriate email via Resend."""
    import resend
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload
    from app.database import AsyncSessionLocal
    from app.models.models import Application, EmailNotification
    from app.config import settings

    resend.api_key = settings.RESEND_API_KEY

    status_messages = {
        "shortlisted": ("Great news! You've been shortlisted", "🎉 Your application has been shortlisted by the XYZ Tech team. We'll be in touch soon to schedule next steps."),
        "interview":   ("Interview invitation from XYZ Tech", "You've been selected for an interview at XYZ Tech! Our HR team will reach out with scheduling details."),
        "offer":       ("Offer from XYZ Tech!", "Congratulations! XYZ Tech would like to make you an offer. Please check your email for further details."),
        "rejected":    ("Update on your XYZ Tech application", "Thank you for your interest in XYZ Tech. After careful consideration, we've decided to move forward with other candidates for this role."),
    }

    subject, body = status_messages.get(new_status, ("Application update", "Your application status has been updated."))

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Application)
            .options(selectinload(Application.candidate), selectinload(Application.job))
            .where(Application.id == application_id)
        )
        application = result.scalar_one_or_none()
        if not application:
            return

        email = application.candidate.email
        name = application.candidate.name
        job_title = application.job.title

        # Send via Resend
        resend.Emails.send({
            "from": settings.EMAIL_FROM,
            "to": email,
            "subject": f"{subject} — {job_title}",
            "html": f"<p>Hi {name},</p><p>{body}</p><p>Role: <strong>{job_title}</strong></p><br><p>The XYZ Tech Hiring Team</p>",
        })

        # Log the email
        log = EmailNotification(
            recipient=email,
            type=f"status_{new_status}",
            subject=f"{subject} — {job_title}",
            status="sent",
        )
        db.add(log)
        await db.commit()
