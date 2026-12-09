"""GET /projects: every project visible to the caller, with this month's budget status."""

from sqlalchemy.orm import Session, selectinload

from app.access.scope import scoped_projects
from app.models import Project, User
from app.queries.project_views import ZERO, current_month_used, summary
from app.schemas.project import ProjectSummary


def handle(db: Session, user: User) -> list[ProjectSummary]:
    projects = db.scalars(
        scoped_projects(user).options(selectinload(Project.manager)).order_by(Project.name)
    ).all()
    used = current_month_used(db, user)
    return [summary(project, used.get(project.id, ZERO)) for project in projects]
