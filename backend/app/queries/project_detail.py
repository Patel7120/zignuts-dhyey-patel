"""GET /projects/{id}: one visible project with its members and this month's budget status."""

import uuid

from sqlalchemy.orm import Session

from app.access.scope import get_scoped_project_or_404
from app.models import User
from app.queries.project_views import detail
from app.schemas.project import ProjectDetail


def handle(db: Session, user: User, project_id: uuid.UUID) -> ProjectDetail:
    project = get_scoped_project_or_404(db, user, project_id)
    return detail(db, user, project)
