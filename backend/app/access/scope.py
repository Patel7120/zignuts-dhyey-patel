"""Visibility is relational. SECURITY-CRITICAL: reviewed line by line.

The ONLY place that may select Project, ProjectMember or TimeEntry rows directly. Everything
else starts from scoped_projects(user), get_scoped_project_or_404(...) or one of the child
reads below, all of which are built on scoped_projects.

A user sees an active project if their role holds project.view_all, OR they created it,
OR they manage it, OR they are an active member. One rule for every role: no role branches.
"""

import datetime as dt
import logging
import uuid
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.orm import Session

from app.access.permissions import Perm, grants
from app.models import Project, ProjectMember, TimeEntry, User

logger = logging.getLogger("app.authz")

NOT_FOUND_DETAIL = "Project not found"


def scoped_projects(user: User) -> Select[Project]:
    """Active projects visible to `user`. Add filters / ordering; never remove this WHERE."""
    is_member = (
        select(ProjectMember.id)
        .where(
            ProjectMember.project_id == Project.id,
            ProjectMember.user_id == user.id,
            ProjectMember.is_active,
        )
        .correlate(Project)
        .exists()
    )
    return select(Project).where(
        Project.is_active,
        or_(
            grants(user, Perm.PROJECT_VIEW_ALL),
            Project.created_by_id == user.id,
            Project.manager_id == user.id,
            is_member,
        ),
    )


def _scoped_ids(user: User) -> Select[uuid.UUID]:
    return scoped_projects(user).with_only_columns(Project.id)


def get_scoped_project_or_404(db: Session, user: User, project_id: uuid.UUID) -> Project:
    """The project, if it exists, is active and is visible to `user`; otherwise 404.
    Scope and id are one query, so "missing" and "not yours" are indistinguishable."""
    project = db.scalar(scoped_projects(user).where(Project.id == project_id))
    if project is None:
        logger.warning(
            "project_out_of_scope",
            extra={"user_id": str(user.id), "role": user.role, "project_id": str(project_id)},
        )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=NOT_FOUND_DETAIL)
    return project


# --- Relationship helpers (call with a project obtained through scope) --------------------------


def is_project_manager(user: User, project: Project) -> bool:
    return project.manager_id is not None and project.manager_id == user.id


def is_project_member(db: Session, user: User, project: Project) -> bool:
    """An active project_members row for (project, user), on a project in the user's scope."""
    stmt = select(
        select(ProjectMember.id)
        .where(
            ProjectMember.project_id == project.id,
            ProjectMember.user_id == user.id,
            ProjectMember.is_active,
            ProjectMember.project_id.in_(_scoped_ids(user)),
        )
        .exists()
    )
    return bool(db.scalar(stmt))


# --- Child-table reads, built only on scoped projects --------------------------------------------


def scoped_members(user: User) -> Select[uuid.UUID, User]:
    """(project_id, member) for active members (active users) of projects visible to `user`.
    Add `.where(ProjectMember.project_id == ...)` to narrow to one project."""
    return (
        select(ProjectMember.project_id, User)
        .join(User, User.id == ProjectMember.user_id)
        .where(
            ProjectMember.is_active,
            User.is_active,
            ProjectMember.project_id.in_(_scoped_ids(user)),
        )
    )


def scoped_time_entries(user: User) -> Select[TimeEntry]:
    """Active time entries on projects visible to `user`. Entries by people who have since been
    deactivated still count: the hours were worked and stay in the budget."""
    return select(TimeEntry).where(
        TimeEntry.is_active,
        TimeEntry.project_id.in_(_scoped_ids(user)),
    )


def used_hours_by_project(
    user: User, start: dt.date, end: dt.date
) -> Select[uuid.UUID, Decimal]:
    """(project_id, hours) for EVERY project visible to `user`, with active entries dated
    start <= date < end summed (0 when there are none). Half-open, as month_bounds returns."""
    visible = _scoped_ids(user).subquery()
    hours = func.coalesce(func.sum(TimeEntry.hours), Decimal("0"))
    return (
        select(visible.c.id, hours)
        .outerjoin(
            TimeEntry,
            and_(
                TimeEntry.project_id == visible.c.id,
                TimeEntry.is_active,
                TimeEntry.date >= start,
                TimeEntry.date < end,
            ),
        )
        .group_by(visible.c.id)
    )
