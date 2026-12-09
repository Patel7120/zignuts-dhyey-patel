"""Grants are data: the seeded matrix per role, /auth/me, and revocation on the next request.

(The migration-vs-permissions.py comparison lives in test_reference_data.py.)
"""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.access.permissions import Perm, has_permission, permissions_of
from app.models import Permission, Project, ProjectMember, Role, RoleModel, RolePermission, User

ClientAs = Callable[[User], TestClient]
NEW_PROJECT = {"name": "X", "client_name": "Y", "monthly_hour_cap": 10}

# docs/SPEC.md "RBAC" table, written out by hand (not imported from the app).
EXPECTED = {
    "ADMIN": {
        "project.view_all",
        "project.create",
        "project.assign_manager",
        "project.add_member.any",
        "user.list",
        "time.log",
        "assistant.ask",
    },
    "PM": {
        "project.create",
        "project.add_member.managed",
        "project.be_manager",
        "user.list",
        "time.log",
        "assistant.ask",
    },
    "MEMBER": {"time.log", "assistant.ask"},
}
ALL = set().union(*EXPECTED.values())


def _grant(db: Session, role: str, perm: str) -> RolePermission:
    return db.scalars(
        select(RolePermission)
        .join(RoleModel, RoleModel.id == RolePermission.role_id)
        .join(Permission, Permission.id == RolePermission.permission_id)
        .where(RoleModel.code == role, Permission.code == perm)
    ).one()


def _revoke(db: Session, role: str, perm: str) -> None:
    _grant(db, role, perm).is_active = False
    db.flush()


@pytest.fixture
def users(admin: User, pm_a: User, member: User) -> dict[str, User]:
    return {"ADMIN": admin, "PM": pm_a, "MEMBER": member}


def test_every_spec_permission_exists(db: Session) -> None:
    assert set(db.scalars(select(Permission.code))) == ALL


@pytest.mark.parametrize("role", ["ADMIN", "PM", "MEMBER"])
def test_seeded_matrix_per_role(db: Session, users: dict[str, User], role: str) -> None:
    user = users[role]
    assert set(permissions_of(db, user)) == EXPECTED[role]
    for perm in Perm:
        assert has_permission(db, user, perm) is (perm.value in EXPECTED[role])


@pytest.mark.parametrize("role", ["ADMIN", "PM", "MEMBER"])
def test_me_returns_sorted_permissions(
    client_as: ClientAs, users: dict[str, User], role: str
) -> None:
    res = client_as(users[role]).get("/auth/me")
    assert res.status_code == 200
    assert res.json()["permissions"] == sorted(EXPECTED[role])
    assert res.json()["role"] == role


def test_revoked_grant_disappears_from_me(db: Session, client_as: ClientAs, pm_a: User) -> None:
    c = client_as(pm_a)
    assert "user.list" in c.get("/auth/me").json()["permissions"]
    _revoke(db, "PM", "user.list")
    assert "user.list" not in c.get("/auth/me").json()["permissions"]


def test_revoked_create_is_403_on_next_request(
    db: Session, client_as: ClientAs, pm_a: User
) -> None:
    c = client_as(pm_a)
    assert c.post("/projects", json=NEW_PROJECT).status_code == 201
    _revoke(db, "PM", "project.create")
    assert c.post("/projects", json=NEW_PROJECT).status_code == 403


def test_revoked_user_list_is_403(db: Session, client_as: ClientAs, pm_a: User) -> None:
    c = client_as(pm_a)
    assert c.get("/users").status_code == 200
    _revoke(db, "PM", "user.list")
    assert c.get("/users").status_code == 403


@pytest.mark.usefixtures("fixed_today")
def test_revoked_time_log_is_403_even_for_a_member(
    db: Session, client_as: ClientAs, member: User, project_a: Project
) -> None:
    _revoke(db, "MEMBER", "time.log")
    res = client_as(member).post(
        f"/projects/{project_a.id}/time-entries", json={"date": "2026-06-10", "hours": 1}
    )
    assert res.status_code == 403


def test_revoked_add_member_managed_is_403(
    db: Session, client_as: ClientAs, pm_a: User, member_b: User, project_a: Project
) -> None:
    _revoke(db, "PM", "project.add_member.managed")
    res = client_as(pm_a).post(
        f"/projects/{project_a.id}/members", json={"user_id": str(member_b.id)}
    )
    assert res.status_code == 403


def test_revoked_add_member_any_is_403_for_admin(
    db: Session, client_as: ClientAs, admin: User, member_b: User, project_b: Project
) -> None:
    _revoke(db, "ADMIN", "project.add_member.any")
    res = client_as(admin).post(
        f"/projects/{project_b.id}/members", json={"user_id": str(member_b.id)}
    )
    assert res.status_code == 403


def test_revoked_assign_manager_is_403_for_admin(
    db: Session, client_as: ClientAs, admin: User, pm_b: User, project_a: Project
) -> None:
    _revoke(db, "ADMIN", "project.assign_manager")
    res = client_as(admin).put(f"/projects/{project_a.id}/manager", json={"user_id": str(pm_b.id)})
    assert res.status_code == 403


def test_revoked_view_all_narrows_admin_to_relational_scope(
    db: Session,
    make_project: Callable[..., Project],
    client_as: ClientAs,
    admin: User,
    project_a: Project,
    project_b: Project,
) -> None:
    own = make_project("Admin's own", admin)
    _revoke(db, "ADMIN", "project.view_all")
    c = client_as(admin)
    assert {p["name"] for p in c.get("/projects").json()} == {"Admin's own"}
    assert c.get(f"/projects/{project_b.id}").status_code == 404
    assert c.get(f"/projects/{own.id}").status_code == 200


def test_out_of_scope_beats_missing_permission_after_revoke(
    db: Session, client_as: ClientAs, admin: User, pm_b: User, project_a: Project
) -> None:
    """Admin without view_all AND without assign_manager on a project they can't see -> 404."""
    _revoke(db, "ADMIN", "project.view_all")
    _revoke(db, "ADMIN", "project.assign_manager")
    res = client_as(admin).put(f"/projects/{project_a.id}/manager", json={"user_id": str(pm_b.id)})
    assert res.status_code == 404


def test_granting_view_all_to_pm_widens_scope(
    db: Session, client_as: ClientAs, pm_a: User, project_a: Project, project_b: Project
) -> None:
    pm_role = db.scalars(select(RoleModel).where(RoleModel.code == "PM")).one()
    view_all = db.scalars(select(Permission).where(Permission.code == "project.view_all")).one()
    db.add(RolePermission(role_id=pm_role.id, permission_id=view_all.id))
    db.flush()
    names = {p["name"] for p in client_as(pm_a).get("/projects").json()}
    assert names == {"Project A", "Project B"}


def test_revoked_be_manager_pm_creates_without_becoming_manager(
    db: Session, client_as: ClientAs, pm_a: User
) -> None:
    _revoke(db, "PM", "project.be_manager")
    res = client_as(pm_a).post("/projects", json=NEW_PROJECT)
    assert res.status_code == 201
    assert res.json()["manager"] is None


def test_revoked_be_manager_pm_cannot_be_assigned(
    db: Session, client_as: ClientAs, admin: User, pm_b: User, project_a: Project
) -> None:
    _revoke(db, "PM", "project.be_manager")
    res = client_as(admin).put(f"/projects/{project_a.id}/manager", json={"user_id": str(pm_b.id)})
    assert res.status_code == 422


def test_deactivated_permission_row_revokes_for_everyone(
    db: Session, client_as: ClientAs, admin: User, pm_a: User
) -> None:
    perm = db.scalars(select(Permission).where(Permission.code == "project.create")).one()
    perm.is_active = False
    db.flush()
    for user in (admin, pm_a):
        assert client_as(user).post("/projects", json=NEW_PROJECT).status_code == 403


def test_deactivated_role_has_no_permissions(db: Session, client_as: ClientAs, pm_a: User) -> None:
    role = db.scalars(select(RoleModel).where(RoleModel.code == "PM")).one()
    role.is_active = False
    db.flush()
    assert permissions_of(db, pm_a) == []
    assert client_as(pm_a).get("/users").status_code == 403


def test_role_change_in_db_takes_effect_on_next_request(
    db: Session, client_as: ClientAs, member: User
) -> None:
    c = client_as(member)  # token carries role MEMBER
    assert c.get("/users").status_code == 403
    member.role = Role.PM
    db.flush()
    assert c.get("/users").status_code == 200


def test_membership_row_is_not_a_permission(
    db: Session, client_as: ClientAs, member: User, member_b: User, project_a: Project
) -> None:
    """Being a member of A gives visibility, never add-member rights."""
    assert (
        db.query(ProjectMember).filter_by(project_id=project_a.id, user_id=member.id).count() == 1
    )
    res = client_as(member).post(
        f"/projects/{project_a.id}/members", json={"user_id": str(member_b.id)}
    )
    assert res.status_code == 403
