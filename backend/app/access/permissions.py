"""Actions are permissions. SECURITY-CRITICAL: reviewed line by line.

Every gated action calls require(db, user, Perm.X) -> 403. Nothing compares role strings.
A grant counts only while the user, its role, the grant row and the permission are all active,
and it is evaluated in SQL on every call, so a revoked grant takes effect on the next request.

The reference data below must match the RBAC migration (alembic/versions/..._initial_schema_and
_rbac_reference_data.py), which inserts it into real databases; a test compares the two.
install_reference_data() is only for test databases built with create_all.
"""

import logging
import uuid
from enum import StrEnum

from fastapi import HTTPException, status
from sqlalchemy import ColumnElement, select
from sqlalchemy.orm import Session

from app.models import Permission, RoleModel, RolePermission, User
from app.models.rbac import Role

logger = logging.getLogger("app.authz")

FORBIDDEN_DETAIL = "Not allowed for your role"


class Perm(StrEnum):
    PROJECT_VIEW_ALL = "project.view_all"
    PROJECT_CREATE = "project.create"
    PROJECT_ASSIGN_MANAGER = "project.assign_manager"
    PROJECT_ADD_MEMBER_ANY = "project.add_member.any"
    PROJECT_ADD_MEMBER_MANAGED = "project.add_member.managed"
    PROJECT_BE_MANAGER = "project.be_manager"
    USER_LIST = "user.list"
    TIME_LOG = "time.log"
    ASSISTANT_ASK = "assistant.ask"


# --- Reference data (same values as the RBAC migration) ----------------------------------------

ROLES: dict[Role, tuple[str, str]] = {
    Role.ADMIN: (
        "Administrator",
        "Sees every project; assigns managers and adds members anywhere.",
    ),
    Role.PM: (
        "Project manager",
        "Creates and manages projects; adds members to projects they manage.",
    ),
    Role.MEMBER: (
        "Member",
        "Logs time on the projects they are assigned to.",
    ),
}

PERMISSIONS: dict[Perm, str] = {
    Perm.PROJECT_VIEW_ALL: "See every project, not only created, managed or assigned ones.",
    Perm.PROJECT_CREATE: "Create a project.",
    Perm.PROJECT_ASSIGN_MANAGER: "Assign a project's manager.",
    Perm.PROJECT_ADD_MEMBER_ANY: "Add members to any visible project.",
    Perm.PROJECT_ADD_MEMBER_MANAGED: "Add members to projects you manage.",
    Perm.PROJECT_BE_MANAGER: "May be assigned as a project manager; a creator becomes its manager.",
    Perm.USER_LIST: "List users.",
    Perm.TIME_LOG: "Log time (still only on projects you are a member of).",
    Perm.ASSISTANT_ASK: "Ask the AI assistant.",
}

GRANTS: dict[Role, frozenset[Perm]] = {
    Role.ADMIN: frozenset(
        {
            Perm.PROJECT_VIEW_ALL,
            Perm.PROJECT_CREATE,
            Perm.PROJECT_ASSIGN_MANAGER,
            Perm.PROJECT_ADD_MEMBER_ANY,
            Perm.USER_LIST,
            Perm.TIME_LOG,
            Perm.ASSISTANT_ASK,
        }
    ),
    Role.PM: frozenset(
        {
            Perm.PROJECT_CREATE,
            Perm.PROJECT_ADD_MEMBER_MANAGED,
            Perm.PROJECT_BE_MANAGER,
            Perm.USER_LIST,
            Perm.TIME_LOG,
            Perm.ASSISTANT_ASK,
        }
    ),
    Role.MEMBER: frozenset({Perm.TIME_LOG, Perm.ASSISTANT_ASK}),
}


def install_reference_data(db: Session) -> None:
    """Insert roles, permissions and grants. For test databases only (real ones get them from
    the RBAC migration). Flushes; the caller commits."""
    roles = {
        code: RoleModel(code=code.value, name=name, description=description)
        for code, (name, description) in ROLES.items()
    }
    perms = {
        code: Permission(code=code.value, description=description)
        for code, description in PERMISSIONS.items()
    }
    db.add_all([*roles.values(), *perms.values()])
    db.flush()
    db.add_all(
        RolePermission(role_id=roles[role].id, permission_id=perms[perm].id)
        for role, granted in GRANTS.items()
        for perm in sorted(granted)
    )
    db.flush()


# --- Checks ------------------------------------------------------------------------------------


def _active_grant_chain(user: User) -> ColumnElement[bool]:
    """WHERE clause: the user row is active, and its role, the grant and the permission are
    all active. The role is read from the users table in the same query, not from the object."""
    return (
        (User.id == user.id)
        & User.is_active
        & (RoleModel.code == User.role)
        & RoleModel.is_active
        & (RolePermission.role_id == RoleModel.id)
        & RolePermission.is_active
        & (Permission.id == RolePermission.permission_id)
        & Permission.is_active
    )


def grants(user: User, perm: Perm) -> ColumnElement[bool]:
    """SQL EXISTS: does `user` currently hold `perm`? Usable inside other queries (scope.py).
    correlate(None): never bind to tables of an enclosing query (e.g. an outer users join)."""
    return (
        select(RolePermission.id)
        .where(_active_grant_chain(user), Permission.code == perm.value)
        .correlate(None)
        .exists()
    )


def has_permission(db: Session, user: User, perm: Perm) -> bool:
    return bool(db.scalar(select(grants(user, perm))))


def permissions_of(db: Session, user: User) -> list[str]:
    """Codes of every permission the user currently holds, sorted (for /auth/me)."""
    rows = db.scalars(
        select(Permission.code)
        .where(_active_grant_chain(user))
        .distinct()
        .order_by(Permission.code)
    )
    return list(rows)


def require(db: Session, user: User, perm: Perm, project_id: uuid.UUID | None = None) -> None:
    """403 unless the user holds `perm`. Call after any scope check: a 404 always wins."""
    if has_permission(db, user, perm):
        return
    logger.warning(
        "forbidden",
        extra={
            "user_id": str(user.id),
            "role": user.role,
            "action": perm.value,
            "project_id": str(project_id) if project_id else None,
        },
    )
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=FORBIDDEN_DETAIL)
