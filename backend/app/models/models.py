"""
app/models/models.py — SQLAlchemy ORM models

Each class here maps to one table in PostgreSQL.
SQLAlchemy reads these to:
  1. Generate migration scripts via Alembic
  2. Provide typed query objects in route handlers

Convention:
  - Table names are plural snake_case: users, jobs, applications
  - Column names match the TypeScript types in frontend/src/types/index.ts
    so frontend and backend stay in sync
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean, DateTime, Enum, ForeignKey,
    Integer, String, Text, Float, JSON,
    func,
)
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


# ── Enums ─────────────────────────────────────────────────────────────────────
"""
Python enums map to PostgreSQL ENUM types.
Using enums instead of plain strings means:
  - Invalid values are rejected at the DB level (not just application level)
  - IDE autocomplete on valid values
"""

class UserRole(str, enum.Enum):
    candidate   = "candidate"
    admin       = "admin"
    super_admin = "super_admin"

class JobStatus(str, enum.Enum):
    draft  = "draft"
    open   = "open"
    closed = "closed"

class ApplicationStatus(str, enum.Enum):
    applied     = "applied"
    shortlisted = "shortlisted"
    interview   = "interview"
    offer       = "offer"
    rejected    = "rejected"


# ── Helper ────────────────────────────────────────────────────────────────────
def uuid_pk() -> Mapped[str]:
    """Reusable UUID primary key column. gen_random_uuid() is PostgreSQL native."""
    return mapped_column(
        UUID(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
        server_default=func.gen_random_uuid().cast(String),
    )

def now_utc() -> Mapped[datetime]:
    return mapped_column(DateTime, default=datetime.utcnow, server_default=func.now())


# ── Users ─────────────────────────────────────────────────────────────────────
class User(Base):
    """
    Single users table for all roles.
    Role column determines access level — handled by RBAC middleware.

    WHY not separate tables for admins and candidates?
    A single table is simpler to query, join, and manage.
    Role-based differences are handled in code, not schema.
    """
    __tablename__ = "users"

    id: Mapped[str]               = uuid_pk()
    email: Mapped[str]            = mapped_column(String(255), unique=True, nullable=False, index=True)
    name: Mapped[str]             = mapped_column(String(255), nullable=False)
    hashed_password: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # nullable because Google OAuth users don't have a password

    google_id: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    role: Mapped[UserRole]        = mapped_column(Enum(UserRole), default=UserRole.candidate, nullable=False)
    is_active: Mapped[bool]       = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime]  = now_utc()

    # Relationships — SQLAlchemy uses these for JOIN queries
    resumes: Mapped[list["Resume"]]           = relationship("Resume", back_populates="user")
    applications: Mapped[list["Application"]] = relationship("Application", back_populates="candidate")


# ── Admin invites ─────────────────────────────────────────────────────────────
class AdminInvite(Base):
    """
    Tracks pending admin invitations.
    HR admins are invited by email — they can't self-register.
    The invite token is emailed to them; clicking it creates their account.
    """
    __tablename__ = "admin_invites"

    id: Mapped[str]              = uuid_pk()
    email: Mapped[str]           = mapped_column(String(255), nullable=False, index=True)
    token: Mapped[str]           = mapped_column(String(255), unique=True, nullable=False)
    invited_by: Mapped[str]      = mapped_column(ForeignKey("users.id"), nullable=False)
    used: Mapped[bool]           = mapped_column(Boolean, default=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = now_utc()


# ── Jobs ──────────────────────────────────────────────────────────────────────
class Job(Base):
    """
    Job postings created by XYZ Tech HR admins.
    required_skills is stored as a PostgreSQL ARRAY for efficient querying.
    """
    __tablename__ = "jobs"

    id: Mapped[str]                   = uuid_pk()
    title: Mapped[str]                = mapped_column(String(255), nullable=False)
    department: Mapped[str]           = mapped_column(String(100), nullable=False)
    location: Mapped[str]             = mapped_column(String(100), nullable=False)
    experience_min: Mapped[int]       = mapped_column(Integer, nullable=False)
    experience_max: Mapped[int]       = mapped_column(Integer, nullable=False)
    description: Mapped[str]          = mapped_column(Text, nullable=False)
    required_skills: Mapped[list]     = mapped_column(ARRAY(String), nullable=False, default=[])
    status: Mapped[JobStatus]         = mapped_column(Enum(JobStatus), default=JobStatus.draft)
    posted_by: Mapped[str]            = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime]      = now_utc()
    updated_at: Mapped[datetime]      = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    applications: Mapped[list["Application"]] = relationship("Application", back_populates="job")
    ats_results: Mapped[list["AtsResult"]]    = relationship("AtsResult", back_populates="job")


# ── Resumes ───────────────────────────────────────────────────────────────────
class Resume(Base):
    """
    Resume file metadata. The actual file lives in Supabase Storage.
    file_url is a Supabase Storage path (not a public URL — we generate signed URLs on demand).

    Candidates can have multiple resume versions.
    is_active=True marks the one shown to employers by default.
    """
    __tablename__ = "resumes"

    id: Mapped[str]                   = uuid_pk()
    user_id: Mapped[str]              = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    file_url: Mapped[str]             = mapped_column(String(500), nullable=False)
    original_filename: Mapped[str]    = mapped_column(String(255), nullable=False)
    parsed_text: Mapped[str | None]   = mapped_column(Text, nullable=True)
    # parsed_text is extracted by PyMuPDF after upload — stored for fast ATS scoring

    version: Mapped[int]              = mapped_column(Integer, default=1)
    is_active: Mapped[bool]           = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime]      = now_utc()

    user: Mapped["User"]                    = relationship("User", back_populates="resumes")
    ats_results: Mapped[list["AtsResult"]]  = relationship("AtsResult", back_populates="resume")
    applications: Mapped[list["Application"]] = relationship("Application", back_populates="resume")


# ── Tailored resumes ──────────────────────────────────────────────────────────
class TailoredResume(Base):
    """
    When a candidate asks Claude to tailor their resume for a specific job,
    the result is stored here — separate from the original resume.
    Candidates can then choose to apply with original or tailored version.
    """
    __tablename__ = "tailored_resumes"

    id: Mapped[str]                   = uuid_pk()
    original_resume_id: Mapped[str]   = mapped_column(ForeignKey("resumes.id"), nullable=False)
    job_id: Mapped[str]               = mapped_column(ForeignKey("jobs.id"), nullable=False)
    tailored_text: Mapped[str]        = mapped_column(Text, nullable=False)
    changes_summary: Mapped[str]      = mapped_column(Text, nullable=False)
    # changes_summary: Claude's brief explanation of what it changed and why
    created_at: Mapped[datetime]      = now_utc()


# ── ATS results ───────────────────────────────────────────────────────────────
class AtsResult(Base):
    """
    Stores the result of scoring a resume against a specific job.
    Cached here so we don't re-run Claude every time a candidate views their score.

    breakdown_json stores the sub-scores as JSON:
    { "keyword_match": 80, "formatting": 92, "sections": 70, "impact_words": 52 }
    """
    __tablename__ = "ats_results"

    id: Mapped[str]                   = uuid_pk()
    resume_id: Mapped[str]            = mapped_column(ForeignKey("resumes.id"), nullable=False, index=True)
    job_id: Mapped[str]               = mapped_column(ForeignKey("jobs.id"), nullable=False, index=True)
    score: Mapped[float]              = mapped_column(Float, nullable=False)
    breakdown_json: Mapped[dict]      = mapped_column(JSON, nullable=False)
    missing_keywords: Mapped[list]    = mapped_column(ARRAY(String), nullable=False, default=[])
    suggestions: Mapped[str]          = mapped_column(Text, nullable=False)
    # suggestions: Claude's plain-English explanation of improvements
    created_at: Mapped[datetime]      = now_utc()

    resume: Mapped["Resume"] = relationship("Resume", back_populates="ats_results")
    job: Mapped["Job"]       = relationship("Job", back_populates="ats_results")


# ── Applications ──────────────────────────────────────────────────────────────
class Application(Base):
    """
    A candidate's application to a specific XYZ Tech job.
    One candidate can only apply once per job (unique constraint).

    ats_score_cache: copied from ats_results at application time so HR can
    sort/filter by score without a JOIN to ats_results every time.
    """
    __tablename__ = "applications"

    id: Mapped[str]                   = uuid_pk()
    candidate_id: Mapped[str]         = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    job_id: Mapped[str]               = mapped_column(ForeignKey("jobs.id"), nullable=False, index=True)
    resume_id: Mapped[str]            = mapped_column(ForeignKey("resumes.id"), nullable=False)
    status: Mapped[ApplicationStatus] = mapped_column(Enum(ApplicationStatus), default=ApplicationStatus.applied)
    cover_note: Mapped[str | None]    = mapped_column(Text, nullable=True)
    ats_score_cache: Mapped[float | None] = mapped_column(Float, nullable=True)
    applied_at: Mapped[datetime]      = now_utc()

    candidate: Mapped["User"]   = relationship("User", back_populates="applications")
    job: Mapped["Job"]          = relationship("Job", back_populates="applications")
    resume: Mapped["Resume"]    = relationship("Resume", back_populates="applications")
    pipeline_stages: Mapped[list["PipelineStage"]] = relationship("PipelineStage", back_populates="application")


# ── Pipeline stage history ────────────────────────────────────────────────────
class PipelineStage(Base):
    """
    Audit trail of every status change for an application.
    Used by HR analytics (time-in-stage, conversion rates) and
    displayed in the application timeline view.
    """
    __tablename__ = "pipeline_stages"

    id: Mapped[str]                   = uuid_pk()
    application_id: Mapped[str]       = mapped_column(ForeignKey("applications.id"), nullable=False, index=True)
    stage: Mapped[ApplicationStatus]  = mapped_column(Enum(ApplicationStatus), nullable=False)
    changed_by: Mapped[str]           = mapped_column(ForeignKey("users.id"), nullable=False)
    note: Mapped[str | None]          = mapped_column(Text, nullable=True)
    changed_at: Mapped[datetime]      = now_utc()

    application: Mapped["Application"] = relationship("Application", back_populates="pipeline_stages")


# ── Email notifications log ───────────────────────────────────────────────────
class EmailNotification(Base):
    """
    Log of every email sent by the system.
    Used for debugging (why didn't the candidate get their email?)
    and to prevent duplicate sends.
    """
    __tablename__ = "email_notifications"

    id: Mapped[str]               = uuid_pk()
    recipient: Mapped[str]        = mapped_column(String(255), nullable=False)
    type: Mapped[str]             = mapped_column(String(100), nullable=False)
    # type: "status_update", "invite", "application_confirmed", etc.
    subject: Mapped[str]          = mapped_column(String(500), nullable=False)
    status: Mapped[str]           = mapped_column(String(50), default="sent")
    sent_at: Mapped[datetime]     = now_utc()
