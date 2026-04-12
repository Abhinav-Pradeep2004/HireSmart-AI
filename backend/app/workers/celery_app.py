"""
app/workers/celery_app.py — Celery task queue

WHY Celery?
Some operations are too slow to run synchronously in an HTTP request:
  - Scoring ALL candidate resumes when a new job is posted (could be 500+ resumes)
  - Sending batches of email notifications
  - Generating ATS scores for newly uploaded resumes against all open jobs

Without Celery: the HTTP request would hang for minutes → timeout → bad UX.
With Celery: the HTTP request returns immediately ("job queued"),
             Celery processes the task in the background.

Celery needs two things:
  1. A broker — receives task messages (we use Redis)
  2. A result backend — stores task results (we also use Redis)

To start the worker locally:
  cd backend
  celery -A app.workers.celery_app worker --loglevel=info
"""

from celery import Celery
from app.config import settings

celery_app = Celery(
    "hiresmart",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.workers.tasks",  # register our task functions
    ],
)

celery_app.conf.update(
    # Serialise task arguments and results as JSON (safe, human-readable)
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],

    # Timezone
    timezone="Asia/Kolkata",
    enable_utc=True,

    # Retry settings: if a task fails, retry up to 3 times with exponential backoff
    task_max_retries=3,
    task_default_retry_delay=60,  # seconds

    # Task result expiry: keep results in Redis for 24 hours
    result_expires=86400,
)
