"""
app/config.py — Application configuration

pydantic-settings reads environment variables and .env files automatically.
Every setting is typed and validated — if JWT_SECRET is missing at startup,
the app crashes immediately with a clear error rather than failing mysteriously
on the first request that needs it.

Usage:
    from app.config import settings
    print(settings.ANTHROPIC_API_KEY)
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # ── App ──────────────────────────────────────────────
    ENV: str = "development"
    BACKEND_URL: str = "http://localhost:8000"
    FRONTEND_URL: str = "http://localhost:3000"

    # ── Database ─────────────────────────────────────────
    DATABASE_URL: str

    # ── Supabase ─────────────────────────────────────────
    SUPABASE_URL: str
    SUPABASE_SERVICE_ROLE_KEY: str
    SUPABASE_RESUME_BUCKET: str = "resumes"

    # ── JWT ──────────────────────────────────────────────
    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # ── Anthropic ────────────────────────────────────────
    #ANTHROPIC_API_KEY: str

    # ── Redis ────────────────────────────────────────────
    REDIS_URL: str

    # ── Email ────────────────────────────────────────────
    RESEND_API_KEY: str
    EMAIL_FROM: str = "careers@xyztech.com"

    # ── Celery ───────────────────────────────────────────
    CELERY_BROKER_URL: str
    CELERY_RESULT_BACKEND: str

    model_config = SettingsConfigDict(
        # Reads from .env file in the backend/ directory
        env_file=".env",
        # Ignores extra variables in .env (won't crash if .env has unknown keys)
        extra="ignore",
    )


# Singleton instance — imported everywhere in the app
settings = Settings()
