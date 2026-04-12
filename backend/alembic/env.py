"""
alembic/env.py

FIXED VERSION — works correctly on Windows with asyncpg.

Root cause of the original "no tables created" bug:
  1. The original used asyncpg (async driver) for Alembic.
     Alembic is a synchronous CLI tool and does NOT support async engines natively.
     It ran, wrote the alembic_version row, but silently skipped all CREATE TABLE
     statements because the async connection handling was mismatched.
  2. The alembic/versions/ folder was empty — no migration script existed yet.
     Alembic upgrade head with no scripts = nothing to apply.

Fix applied here:
  - Use a SYNCHRONOUS psycopg2 connection for Alembic only.
  - The FastAPI app still uses asyncpg at runtime (no change there).
  - This is the official recommended Alembic pattern.

After replacing this file, run these two commands:
  alembic revision --autogenerate -m "initial_schema"
  alembic upgrade head
"""

import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context

from app.config import settings
from app.database import Base
import app.models.models  # noqa: F401 — registers all models onto Base.metadata

alembic_config = context.config

if alembic_config.config_file_name is not None:
    fileConfig(alembic_config.config_file_name)

target_metadata = Base.metadata


def get_sync_url() -> str:
    """
    Alembic needs a synchronous database URL (psycopg2).
    Our app uses postgresql+asyncpg:// — we swap the driver prefix here.
    This conversion only happens inside Alembic; the app is unchanged.
    """
    url = settings.DATABASE_URL
    return url.replace("postgresql+asyncpg://", "postgresql+psycopg2://")


def run_migrations_offline() -> None:
    """Generate SQL without connecting. Run with: alembic upgrade head --sql"""
    context.configure(
        url=get_sync_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Connect to DB and apply migrations. Used by: alembic upgrade head"""
    configuration = alembic_config.get_section(alembic_config.config_ini_section, {})
    configuration["sqlalchemy.url"] = get_sync_url()

    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()