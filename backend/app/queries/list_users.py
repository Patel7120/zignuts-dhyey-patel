"""GET /users?role=PM|MEMBER: active users, gated by user.list. Not project data, so no scope."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.access.permissions import Perm, require
from app.models import Role, User
from app.schemas.auth import UserOut


def handle(db: Session, user: User, role: Role | None) -> list[UserOut]:
    require(db, user, Perm.USER_LIST)
    stmt = select(User).where(User.is_active).order_by(User.name)
    if role is not None:
        stmt = stmt.where(User.role == role.value)
    return [UserOut.model_validate(u) for u in db.scalars(stmt)]
