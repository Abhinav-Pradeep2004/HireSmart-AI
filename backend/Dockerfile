# ── Stage 1: Builder ──────────────────────────────────────────────────────────
# We use a multi-stage build:
# Stage 1 installs all dependencies (including build tools)
# Stage 2 copies only what's needed — keeps the final image small and secure

FROM python:3.11-slim AS builder

WORKDIR /app

# Install system dependencies needed to compile some Python packages
# (cryptography needs libffi, asyncpg needs gcc)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY pyproject.toml .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -e .

# Download spaCy English model
RUN python -m spacy download en_core_web_sm


# ── Stage 2: Runtime ──────────────────────────────────────────────────────────
FROM python:3.11-slim AS runtime

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy application code
COPY . .

# Create non-root user for security
# Running as root inside a container is a security risk
RUN useradd --create-home appuser && chown -R appuser /app
USER appuser

# Expose the port FastAPI listens on
EXPOSE 8000

# Start command — Railway uses this
# --host 0.0.0.0 makes it accessible from outside the container
# --workers 2 runs 2 worker processes (adjust based on Railway plan)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
