"""
app/database.py — Database engine and session factory

SQLAlchemy needs two things to talk to PostgreSQL:
  1. An engine — the connection pool to the database
  2. A session — a "unit of work" object used per request

WHY async?
FastAPI is fully async. If we use a synchronous DB driver, every DB call
blocks the entire event loop — killing concurrency. asyncpg gives us true
async DB calls so FastAPI can handle other requests while waiting for Postgres.

WHY a session per request?
Each HTTP request gets its own session. This means:
  - Transactions are scoped to one request (clean rollback on errors)
  - No shared mutable state between requests (safe for concurrent use)

Usage in a route:
    async def my_route(db: AsyncSession = Depends(get_db)):
        result = await db.execute(select(User).where(User.id == user_id))
"""

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings


# ── Engine ────────────────────────────────────────────────────────────────────
"""
The engine manages the connection pool.
pool_size=10: keep 10 connections open permanently (reused across requests)
max_overflow=20: allow up to 20 extra connections under load
pool_pre_ping=True: test connections before using them (handles dropped connections)
echo=True in dev: logs all SQL queries to console — useful for debugging
"""
engine = create_async_engine(
    settings.DATABASE_URL,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
    echo=settings.ENV == "development",
)


# ── Session factory ───────────────────────────────────────────────────────────
"""
async_sessionmaker creates new AsyncSession instances.
expire_on_commit=False: after commit(), objects retain their values.
Without this, accessing obj.id after commit() would trigger another DB query.
"""
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


# ── Base model class ──────────────────────────────────────────────────────────
"""
All SQLAlchemy models inherit from Base.
DeclarativeBase provides the metadata registry that Alembic reads
to generate migration scripts automatically.
"""
class Base(DeclarativeBase):
    pass


# ── Dependency ────────────────────────────────────────────────────────────────
"""
get_db is a FastAPI dependency injected into route handlers.
The `async with` ensures the session is always closed after the request,
even if an exception occurs. This prevents connection leaks.
"""
async def get_db() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
