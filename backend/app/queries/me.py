"""GET /auth/me: the caller and the permission codes they currently hold (sorted)."""

from sqlalchemy.orm import Session

from app.access.permissions import permissions_of
from app.models import User
from app.schemas.auth import MeOut, UserOut


def handle(db: Session, user: User) -> MeOut:
    base = UserOut.model_validate(user)
    return MeOut(**base.model_dump(), permissions=permissions_of(db, user))
