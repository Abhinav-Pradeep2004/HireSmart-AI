"""
app/schemas/schemas.py — Pydantic v2 request/response schemas

WHY schemas separate from models?
  - SQLAlchemy models describe the database shape
  - Pydantic schemas describe the API shape (what goes in/out of endpoints)
  - They're often similar but not identical:
      * Passwords are received in requests but never returned in responses
      * Some DB columns (like hashed_password) are never exposed via API
      * Response schemas might include computed fields (ats_score, match_percent)

FastAPI uses these schemas to:
  1. Validate and parse incoming request bodies
  2. Serialise outgoing response data
  3. Auto-generate the OpenAPI documentation
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


# ── Auth schemas ──────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)

class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    role: str
    name: str

class GoogleSignInRequest(BaseModel):
    email: EmailStr
    name: str
    google_id: str

class CandidateRegisterRequest(BaseModel):
    email: EmailStr
    name: str = Field(min_length=2, max_length=100)
    password: str = Field(min_length=8, max_length=100)

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        """
        Basic password validation.
        In production, use a proper library like zxcvbn for strength checking.
        """
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one digit")
        return v

class AdminInviteRequest(BaseModel):
    email: EmailStr

class AcceptInviteRequest(BaseModel):
    token: str
    name: str = Field(min_length=2)
    password: str = Field(min_length=8)


# ── User schemas ──────────────────────────────────────────────────────────────

class UserResponse(BaseModel):
    """Safe user object — never includes hashed_password."""
    id: str
    email: str
    name: str
    role: str
    created_at: datetime

    model_config = {"from_attributes": True}
    # from_attributes=True: allows building from SQLAlchemy model instances
    # i.e. UserResponse.model_validate(user_orm_object) works


# ── Job schemas ───────────────────────────────────────────────────────────────

class CreateJobRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    department: str = Field(min_length=2, max_length=100)
    location: str = Field(min_length=2, max_length=100)
    experience_min: int = Field(ge=0, le=30)
    experience_max: int = Field(ge=0, le=30)
    description: str = Field(min_length=50)
    required_skills: list[str] = Field(min_length=1, max_length=30)

    @field_validator("experience_max")
    @classmethod
    def max_gte_min(cls, v: int, info) -> int:
        if "experience_min" in info.data and v < info.data["experience_min"]:
            raise ValueError("experience_max must be >= experience_min")
        return v

class UpdateJobRequest(BaseModel):
    title: Optional[str] = None
    department: Optional[str] = None
    location: Optional[str] = None
    experience_min: Optional[int] = None
    experience_max: Optional[int] = None
    description: Optional[str] = None
    required_skills: Optional[list[str]] = None
    status: Optional[str] = None

class JobResponse(BaseModel):
    id: str
    title: str
    department: str
    location: str
    experience_min: int
    experience_max: int
    description: str
    required_skills: list[str]
    status: str
    posted_by: str
    created_at: datetime
    updated_at: datetime
    application_count: Optional[int] = None
    # application_count is a computed field added by the query, not a DB column

    model_config = {"from_attributes": True}

class JobListResponse(BaseModel):
    """Job list item — lighter than full JobResponse, includes candidate's match score."""
    id: str
    title: str
    department: str
    location: str
    experience_min: int
    experience_max: int
    required_skills: list[str]
    status: str
    created_at: datetime
    application_count: Optional[int] = None
    ats_score: Optional[float] = None
    # ats_score: this candidate's match score, injected at query time

    model_config = {"from_attributes": True}


# ── Resume schemas ────────────────────────────────────────────────────────────

class ResumeResponse(BaseModel):
    id: str
    user_id: str
    file_url: str
    original_filename: str
    version: int
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}

class TailoredResumeResponse(BaseModel):
    id: str
    original_resume_id: str
    job_id: str
    tailored_text: str
    changes_summary: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ── ATS schemas ───────────────────────────────────────────────────────────────

class AtsScoreRequest(BaseModel):
    resume_id: str
    job_id: str

class AtsBreakdownSchema(BaseModel):
    keyword_match: float
    formatting: float
    sections: float
    impact_words: float

class AtsResultResponse(BaseModel):
    id: str
    resume_id: str
    job_id: str
    score: float
    breakdown: AtsBreakdownSchema
    missing_keywords: list[str]
    suggestions: str
    created_at: datetime

    model_config = {"from_attributes": True}

class TailorResumeRequest(BaseModel):
    resume_id: str
    job_id: str


# ── Application schemas ───────────────────────────────────────────────────────

class CreateApplicationRequest(BaseModel):
    job_id: str
    resume_id: str
    cover_note: Optional[str] = Field(None, max_length=1000)

class ApplicationResponse(BaseModel):
    id: str
    candidate_id: str
    job_id: str
    resume_id: str
    status: str
    cover_note: Optional[str]
    ats_score_cache: Optional[float]
    applied_at: datetime
    candidate: Optional[UserResponse] = None
    job: Optional[JobResponse] = None

    model_config = {"from_attributes": True}

class UpdateApplicationStatusRequest(BaseModel):
    status: str
    note: Optional[str] = Field(None, max_length=500)

    @field_validator("status")
    @classmethod
    def valid_status(cls, v: str) -> str:
        allowed = {"applied", "shortlisted", "interview", "offer", "rejected"}
        if v not in allowed:
            raise ValueError(f"Status must be one of: {allowed}")
        return v


# ── Analytics schemas ─────────────────────────────────────────────────────────

class AdminAnalyticsResponse(BaseModel):
    total_open_jobs: int
    total_applications: int
    total_shortlisted: int
    avg_ats_score: float
    applications_by_job: list[dict]
    pipeline_funnel: dict[str, int]
    # pipeline_funnel: {"applied": 120, "shortlisted": 45, "interview": 12, ...}


# ── Pagination wrapper ────────────────────────────────────────────────────────

class PaginatedResponse(BaseModel):
    data: list
    total: int
    page: int
    per_page: int
    total_pages: int
