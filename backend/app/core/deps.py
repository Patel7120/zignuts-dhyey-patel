"""Request dependencies: DB session and the current user. SECURITY-CRITICAL: reviewed line by line.

get_current_user only answers "who is this?". It never checks a role or a permission:
actions are gated by permissions (app.access.permissions), visibility by app.access.scope.
"""

from collections.abc import Iterator

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.core.security import ACCESS_TOKEN_COOKIE, decode_token
from app.models import User


def get_db() -> Iterator[Session]:
    """One session per request. Commands commit; anything left uncommitted is rolled back."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _token_from(request: Request) -> str | None:
    """`Authorization: Bearer <token>` (API, curl) wins over the `access_token` cookie (browser)."""
    scheme, _, credentials = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() == "bearer" and credentials.strip():
        return credentials.strip()
    return request.cookies.get(ACCESS_TOKEN_COOKIE) or None


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    """The active user the token identifies, reloaded from the DB on every request.
    Missing, invalid or expired token, unknown user or inactive user -> 401."""
    token = _token_from(request)
    user_id = decode_token(token) if token else None
    if user_id is None:
        raise _unauthorized()

    user = db.scalar(select(User).where(User.id == user_id, User.is_active.is_(True)))
    if user is None:
        raise _unauthorized()

    request.state.user_id = str(user.id)  # for the access log line (app.core.middleware)
    return user
