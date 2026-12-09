"""Builds ProjectSummary / ProjectDetail. Read-only, never commits.

Every caller passes a project it got from scope (scoped_projects / get_scoped_project_or_404),
and every child read here goes through app.access.scope. Budget figures are for the current
month in APP_TIMEZONE, classified by app.domain.budget.
"""

import uuid
from decimal import Decimal

from sqlalchemy.orm import Session

from app.access.scope import scoped_members, used_hours_by_project
from app.core.clock import today
from app.domain.budget import budget_status, month_bounds, pct
from app.models import Project, ProjectMember, User
from app.schemas.auth import UserOut
from app.schemas.project import ProjectDetail, ProjectSummary

ZERO = Decimal("0")


def current_month_used(db: Session, user: User) -> dict[uuid.UUID, Decimal]:
    """project_id -> hours used this month, for every project visible to `user`."""
    start, end = month_bounds(today())
    rows = db.execute(used_hours_by_project(user, start, end)).all()
    return {project_id: hours for project_id, hours in rows}  # noqa: C416


def project_month_used(db: Session, user: User, project: Project) -> Decimal:
    start, end = month_bounds(today())
    stmt = used_hours_by_project(user, start, end)
    row = db.execute(stmt.where(stmt.selected_columns[0] == project.id)).one_or_none()
    return row[1] if row is not None else ZERO


def _manager(project: Project) -> UserOut | None:
    manager = project.manager
    if manager is None or not manager.is_active:  # inactive rows are invisible
        return None
    return UserOut.model_validate(manager)


def summary(project: Project, used: Decimal) -> ProjectSummary:
    cap = project.monthly_hour_cap
    return ProjectSummary(
        id=project.id,
        name=project.name,
        client_name=project.client_name,
        monthly_hour_cap=cap,
        manager=_manager(project),
        month_used_hours=used,
        month_pct=pct(used, cap),
        status=budget_status(used, cap),
    )


def detail(db: Session, user: User, project: Project) -> ProjectDetail:
    rows = db.execute(
        scoped_members(user).where(ProjectMember.project_id == project.id).order_by(User.name)
    )
    members = [UserOut.model_validate(member) for _, member in rows]
    base = summary(project, project_month_used(db, user, project))
    return ProjectDetail(**base.model_dump(), members=members)
