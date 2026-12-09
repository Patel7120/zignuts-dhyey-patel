"""GET /auth/me. Phase 4 extends this to MeOut (adds the user's permissions)."""

from sqlalchemy.orm import Session

from app.models import User
from app.schemas.auth import UserOut


def handle(db: Session, user: User) -> UserOut:
    return UserOut.model_validate(user)
