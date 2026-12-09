# syntax=docker/dockerfile:1

# ---- base: interpreter + runtime dependencies (own layer, cached until requirements.txt changes)
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
RUN useradd --create-home --uid 10001 app
COPY requirements.txt .
RUN pip install -r requirements.txt

# ---- runtime: production image, runtime deps only
FROM base AS runtime
COPY --chown=app:app . .
USER app
EXPOSE 8000
ENTRYPOINT ["sh", "/app/entrypoint.sh"]

# ---- dev: adds pytest / ruff / mypy (what docker compose builds)
FROM base AS dev
COPY requirements-dev.txt .
RUN pip install -r requirements-dev.txt
COPY --chown=app:app . .
USER app
EXPOSE 8000
ENTRYPOINT ["sh", "/app/entrypoint.sh"]
