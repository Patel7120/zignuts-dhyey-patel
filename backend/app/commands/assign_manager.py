"""PUT /projects/{id}/manager: project.assign_manager.
The new manager must be an active user holding project.be_manager, else 422."""

import logging
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.access.permissions import Perm, has_permission, require
from app.access.scope import get_scoped_project_or_404
from app.models import User
from app.queries.project_views import detail
from app.schemas.project import AssignManagerIn, ProjectDetail

logger = logging.getLogger("app.commands")

NOT_ELIGIBLE = "User cannot be a project manager"


def handle(
    db: Session, user: User, project_id: uuid.UUID, payload: AssignManagerIn
) -> ProjectDetail:
    project = get_scoped_project_or_404(db, user, project_id)  # 404 wins over 403
    require(db, user, Perm.PROJECT_ASSIGN_MANAGER, project.id)

    new_manager = db.scalar(select(User).where(User.id == payload.user_id, User.is_active))
    if new_manager is None or not has_permission(db, new_manager, Perm.PROJECT_BE_MANAGER):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=NOT_ELIGIBLE)

    project.manager_id = new_manager.id
    project.updated_by_id = user.id
    db.commit()
    db.refresh(project)

    logger.info(
        "manager_assigned",
        extra={
            "user_id": str(user.id),
            "project_id": str(project.id),
            "manager_id": str(new_manager.id),
        },
    )
    return detail(db, user, project)
