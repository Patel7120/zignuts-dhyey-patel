from fastapi import FastAPI

from app.api import assistant, auth, health, projects, users
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.core.middleware import RequestContextMiddleware
from app.core.security import dummy_password_hash


def create_app() -> FastAPI:
    settings = get_settings()  # fails fast if required settings (e.g. JWT_SECRET) are missing
    setup_logging(settings.LOG_LEVEL, settings.LOG_FORMAT)

    app = FastAPI(title="Time Tracker API")
    app.add_middleware(RequestContextMiddleware)
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(projects.router)
    app.include_router(users.router)
    app.include_router(assistant.router)

    # Build the dummy hash now, so the first unknown-email login isn't slower than the rest.
    dummy_password_hash()
    return app


app = create_app()
