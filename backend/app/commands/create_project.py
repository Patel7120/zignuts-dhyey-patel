"""POST /projects: project.create. The creator becomes manager if they hold project.be_manager."""

import logging

from sqlalchemy.orm import Session

from app.access.permissions import Perm, has_permission, require
from app.models import Project, User
from app.queries.project_views import ZERO, summary
from app.schemas.project import ProjectIn, ProjectSummary

logger = logging.getLogger("app.commands")


def handle(db: Session, user: User, payload: ProjectIn) -> ProjectSummary:
    require(db, user, Perm.PROJECT_CREATE)
    becomes_manager = has_permission(db, user, Perm.PROJECT_BE_MANAGER)

    project = Project(
        name=payload.name,
        client_name=payload.client_name,
        monthly_hour_cap=payload.monthly_hour_cap,
        manager_id=user.id if becomes_manager else None,
        created_by_id=user.id,
        updated_by_id=user.id,
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    logger.info(
        "project_created",
        extra={
            "user_id": str(user.id),
            "project_id": str(project.id),
            "is_manager": becomes_manager,
        },
    )
    return summary(project, ZERO)  # a new project has no hours yet
