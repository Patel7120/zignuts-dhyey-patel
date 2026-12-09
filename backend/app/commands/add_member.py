"""POST /projects/{id}/members: project.add_member.any, or project.add_member.managed and
managing this project. The new member must be an active user, else 422.

Adding someone who is already an active member changes nothing (idempotent). A soft-deleted
membership is reactivated: UNIQUE(project_id, user_id) allows one row per pair.
"""

import logging
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.access.permissions import FORBIDDEN_DETAIL, Perm, has_permission, require
from app.access.scope import get_scoped_project_or_404, is_project_manager
from app.models import ProjectMember, User
from app.queries.project_views import detail
from app.schemas.project import AddMemberIn, ProjectDetail

logger = logging.getLogger("app.commands")
authz_logger = logging.getLogger("app.authz")

USER_NOT_FOUND = "User not found or inactive"


def _require_can_add_member(db: Session, user: User, project_id: uuid.UUID, manages: bool) -> None:
    if has_permission(db, user, Perm.PROJECT_ADD_MEMBER_ANY):
        return
    require(db, user, Perm.PROJECT_ADD_MEMBER_MANAGED, project_id)  # 403 if not held at all
    if not manages:
        authz_logger.warning(
            "forbidden",
            extra={
                "user_id": str(user.id),
                "role": user.role,
                "action": Perm.PROJECT_ADD_MEMBER_MANAGED.value,
                "project_id": str(project_id),
                "reason": "not_manager",
            },
        )
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=FORBIDDEN_DETAIL)


def handle(db: Session, user: User, project_id: uuid.UUID, payload: AddMemberIn) -> ProjectDetail:
    project = get_scoped_project_or_404(db, user, project_id)  # 404 wins over 403
    _require_can_add_member(db, user, project.id, is_project_manager(user, project))

    new_member = db.scalar(select(User).where(User.id == payload.user_id, User.is_active))
    if new_member is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=USER_NOT_FOUND
        )

    # `project` came from get_scoped_project_or_404, so this read is on a scoped project.
    membership = db.scalar(
        select(ProjectMember).where(
            ProjectMember.project_id == project.id, ProjectMember.user_id == new_member.id
        )
    )
    if membership is None:
        db.add(
            ProjectMember(
                project_id=project.id,
                user_id=new_member.id,
                created_by_id=user.id,
                updated_by_id=user.id,
            )
        )
    elif not membership.is_active:
        membership.is_active = True
        membership.updated_by_id = user.id

    if membership is None or db.is_modified(membership):
        db.commit()
        logger.info(
            "member_added",
            extra={
                "user_id": str(user.id),
                "project_id": str(project.id),
                "member_id": str(new_member.id),
            },
        )
    return detail(db, user, project)
