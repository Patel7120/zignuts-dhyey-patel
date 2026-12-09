from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db
from app.models import Role, User
from app.queries import list_users
from app.schemas.auth import UserOut

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=list[UserOut])
def list_users_route(
    role: Annotated[Literal["PM", "MEMBER"] | None, Query()] = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[UserOut]:
    return list_users.handle(db, user, Role(role) if role else None)
