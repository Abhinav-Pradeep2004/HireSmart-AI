"""
app/main.py — FastAPI application entry point

This file:
  1. Creates the FastAPI app instance
  2. Configures CORS (Cross-Origin Resource Sharing)
  3. Mounts all API routers
  4. Adds middleware (logging, timing)
  5. Defines health check endpoint

When Railway (or any server) starts the backend, it runs:
  uvicorn app.main:app --host 0.0.0.0 --port 8000
This imports `app` from this file and starts serving requests.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers.admin import jobs as admin_jobs
from app.routers.admin import applications as admin_applications
from app.routers.admin import analytics as admin_analytics
from app.routers.candidate import jobs as candidate_jobs
from app.routers.candidate import resumes as candidate_resumes
from app.routers.candidate import ats as candidate_ats
from app.routers.candidate import applications as candidate_applications
from app.routers import auth


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager — runs startup and shutdown logic.

    On startup: load spaCy NLP model into memory (expensive — do it once).
    On shutdown: clean up any open connections.

    WHY lifespan instead of @app.on_event("startup")?
    on_event is deprecated in newer FastAPI. lifespan is the modern approach.
    """
    # Startup
    print("Starting HireSmart AI backend...")
    # Load spaCy model once at startup — subsequent requests reuse it.
    # "en_core_web_sm" is a small English model (~12MB), good for keyword extraction.
    import spacy
    app.state.nlp = spacy.load("en_core_web_sm")
    print("spaCy model loaded.")

    yield  # App runs here

    # Shutdown
    print("Shutting down HireSmart AI backend...")


app = FastAPI(
    title="HireSmart AI — Backend",
    description="API for XYZ Tech's AI-powered hiring platform",
    version="0.1.0",
    lifespan=lifespan,
    # In production, disable the automatic /docs (Swagger UI) endpoint
    # so it's not publicly accessible.
    docs_url="/docs" if settings.ENV == "development" else None,
    redoc_url="/redoc" if settings.ENV == "development" else None,
)


# ── CORS Middleware ────────────────────────────────────────────────────────────
"""
CORS (Cross-Origin Resource Sharing) controls which domains can call our API.

Without CORS configuration, browsers will BLOCK requests from our Next.js frontend
(localhost:3000) to our FastAPI backend (localhost:8000) because they're on
different origins (different ports count as different origins).

allow_origins: Only our frontend can call this API.
allow_credentials: Needed to send cookies and Authorization headers.
allow_methods: Which HTTP methods are allowed.
allow_headers: Allows the Authorization header (needed for our JWT).
"""
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


# ── Routers ───────────────────────────────────────────────────────────────────
"""
Routers are FastAPI's way of splitting route handlers across multiple files.
Each router handles a specific domain (jobs, resumes, ATS scoring, etc.).
We mount them here with a prefix so URLs are organised:

  /api/auth/*              — authentication endpoints
  /api/admin/jobs/*        — HR admin job management
  /api/admin/applications  — HR application pipeline
  /api/admin/analytics     — HR analytics
  /api/candidate/jobs      — candidate job browsing
  /api/candidate/resumes   — resume upload and management
  /api/candidate/ats       — ATS scoring and tailoring
  /api/candidate/apply     — job applications
"""
app.include_router(auth.router,                      prefix="/api/auth",                tags=["auth"])
app.include_router(admin_jobs.router,                prefix="/api/admin/jobs",          tags=["admin-jobs"])
app.include_router(admin_applications.router,        prefix="/api/admin/applications",  tags=["admin-applications"])
app.include_router(admin_analytics.router,           prefix="/api/admin/analytics",     tags=["admin-analytics"])
app.include_router(candidate_jobs.router,            prefix="/api/candidate/jobs",      tags=["candidate-jobs"])
app.include_router(candidate_resumes.router,         prefix="/api/candidate/resumes",   tags=["candidate-resumes"])
app.include_router(candidate_ats.router,             prefix="/api/candidate/ats",       tags=["candidate-ats"])
app.include_router(candidate_applications.router,    prefix="/api/candidate/apply",     tags=["candidate-apply"])


# ── Health check ──────────────────────────────────────────────────────────────
@app.get("/health", tags=["system"])
async def health_check():
    """
    Simple endpoint that returns 200 OK.
    Used by Railway and Vercel to verify the backend is alive.
    If this returns non-200, Railway restarts the container.
    """
    return {"status": "ok", "version": "0.1.0"}
