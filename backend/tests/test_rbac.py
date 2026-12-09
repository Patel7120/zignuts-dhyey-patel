"""Access matrix (docs/SPEC.md "Access matrix", .claude/rules/access-control.md).

Visibility is relational (created / managed / active member, or project.view_all); actions are
permissions. Out of scope -> 404 and it always wins over a missing permission (403).
"""

import uuid
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Project, ProjectMember, Role, User

ClientAs = Callable[[User], TestClient]
NEW_PROJECT = {"name": "X", "client_name": "Y", "monthly_hour_cap": 10}


def _names(res) -> set[str]:  # type: ignore[no-untyped-def]
    assert res.status_code == 200, res.text
    return {p["name"] for p in res.json()}


def _member_ids(res) -> set[str]:  # type: ignore[no-untyped-def]
    assert res.status_code == 200, res.text
    return {m["id"] for m in res.json()["members"]}


# --- 401 on every project / user endpoint ---------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("get", "/projects", None),
        ("post", "/projects", NEW_PROJECT),
        ("get", "/projects/{id}", None),
        ("put", "/projects/{id}/manager", {"user_id": str(uuid.uuid4())}),
        ("post", "/projects/{id}/members", {"user_id": str(uuid.uuid4())}),
        ("get", "/projects/{id}/time-entries", None),
        ("post", "/projects/{id}/time-entries", {"date": "2026-06-01", "hours": 1}),
        ("get", "/users", None),
    ],
)
def test_not_logged_in_is_401(
    anon_client: TestClient, project_a: Project, method: str, path: str, body: dict | None
) -> None:
    url = path.format(id=project_a.id)
    kwargs = {"json": body} if body is not None else {}
    res = anon_client.request(method.upper(), url, **kwargs)
    assert res.status_code == 401


# --- List / view projects -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("who", "expected"),
    [
        ("admin", {"Project A", "Project B"}),
        ("pm_a", {"Project A"}),
        ("pm_b", {"Project B"}),
        ("member", {"Project A"}),
        ("member_b", set()),
    ],
)
def test_list_projects_is_scoped(
    request: pytest.FixtureRequest,
    client_as: ClientAs,
    project_a: Project,
    project_b: Project,
    who: str,
    expected: set[str],
) -> None:
    user = request.getfixturevalue(who)
    assert _names(client_as(user).get("/projects")) == expected


@pytest.mark.parametrize(
    ("who", "project", "status"),
    [
        ("admin", "project_a", 200),
        ("admin", "project_b", 200),
        ("pm_a", "project_a", 200),
        ("pm_a", "project_b", 404),
        ("pm_b", "project_a", 404),
        ("pm_b", "project_b", 200),
        ("member", "project_a", 200),
        ("member", "project_b", 404),
    ],
)
def test_view_project_matrix(
    request: pytest.FixtureRequest, client_as: ClientAs, who: str, project: str, status: int
) -> None:
    user = request.getfixturevalue(who)
    p = request.getfixturevalue(project)
    res = client_as(user).get(f"/projects/{p.id}")
    assert res.status_code == status
    if status == 404:
        assert p.name not in res.text  # never reveal what is behind the id


def test_out_of_scope_and_missing_project_look_identical(
    client_as: ClientAs, pm_a: User, project_b: Project
) -> None:
    c = client_as(pm_a)
    other = c.get(f"/projects/{project_b.id}")
    missing = c.get(f"/projects/{uuid.uuid4()}")
    assert other.status_code == missing.status_code == 404
    assert other.json() == missing.json()


def test_non_uuid_path_is_422(client_as: ClientAs, admin: User) -> None:
    assert client_as(admin).get("/projects/123").status_code == 422


def test_pm_sees_project_they_created_but_no_longer_manage(
    db: Session, client_as: ClientAs, pm_a: User, pm_b: User, project_a: Project
) -> None:
    project_a.manager_id = pm_b.id
    db.flush()
    c = client_as(pm_a)
    assert c.get(f"/projects/{project_a.id}").status_code == 200
    assert "Project A" in _names(c.get("/projects"))


def test_pm_sees_project_they_manage_but_did_not_create(
    make_project: Callable[..., Project], client_as: ClientAs, admin: User, pm_a: User
) -> None:
    p = make_project("Admin-made", admin, manager=pm_a)
    assert client_as(pm_a).get(f"/projects/{p.id}").status_code == 200


def test_pm_added_as_member_sees_project(
    add_membership: Callable[..., ProjectMember],
    client_as: ClientAs,
    pm_a: User,
    project_b: Project,
) -> None:
    add_membership(project_b, pm_a)
    c = client_as(pm_a)
    assert c.get(f"/projects/{project_b.id}").status_code == 200
    assert _names(c.get("/projects")) == {"Project B"}


def test_inactive_membership_grants_nothing(
    add_membership: Callable[..., ProjectMember],
    client_as: ClientAs,
    member_b: User,
    project_a: Project,
) -> None:
    add_membership(project_a, member_b, is_active=False)
    c = client_as(member_b)
    assert c.get(f"/projects/{project_a.id}").status_code == 404
    assert _names(c.get("/projects")) == set()


@pytest.mark.parametrize("who", ["admin", "pm_a", "member"])
def test_inactive_project_is_invisible_to_everyone(
    request: pytest.FixtureRequest,
    make_project: Callable[..., Project],
    client_as: ClientAs,
    pm_a: User,
    member: User,
    who: str,
) -> None:
    legacy = make_project("Legacy", pm_a, manager=pm_a, members=(member,), is_active=False)
    c = client_as(request.getfixturevalue(who))
    assert "Legacy" not in _names(c.get("/projects"))
    assert c.get(f"/projects/{legacy.id}").status_code == 404
    assert c.get(f"/projects/{legacy.id}/time-entries").status_code == 404
    entry = {"date": "2026-01-05", "hours": 1}
    assert c.post(f"/projects/{legacy.id}/time-entries", json=entry).status_code == 404


def test_detail_lists_only_active_members(
    add_membership: Callable[..., ProjectMember],
    client_as: ClientAs,
    admin: User,
    member: User,
    member_b: User,
    project_a: Project,
) -> None:
    add_membership(project_a, member_b, is_active=False)
    assert _member_ids(client_as(admin).get(f"/projects/{project_a.id}")) == {str(member.id)}


# --- Create project -------------------------------------------------------------------------------


def test_member_cannot_create_project(client_as: ClientAs, member: User) -> None:
    res = client_as(member).post("/projects", json=NEW_PROJECT)
    assert res.status_code == 403


def test_pm_creates_project_and_becomes_manager(
    db: Session, client_as: ClientAs, pm_a: User
) -> None:
    c = client_as(pm_a)
    res = c.post("/projects", json=NEW_PROJECT)
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["manager"]["id"] == str(pm_a.id)
    assert body["name"] == "X"
    assert body["client_name"] == "Y"
    assert body["monthly_hour_cap"] == 10.0
    assert body["month_used_hours"] == 0.0
    assert body["month_pct"] == 0.0
    assert body["status"] == "OK"
    assert "members" not in body  # ProjectSummary
    row = db.get(Project, uuid.UUID(body["id"]))
    assert row is not None
    assert row.created_by_id == pm_a.id
    assert row.updated_by_id == pm_a.id
    assert row.manager_id == pm_a.id
    assert "X" in _names(c.get("/projects"))
    assert c.get(f"/projects/{body['id']}").status_code == 200


def test_admin_creates_project_without_becoming_manager(
    db: Session, client_as: ClientAs, admin: User
) -> None:
    res = client_as(admin).post("/projects", json=NEW_PROJECT)
    assert res.status_code == 201
    assert res.json()["manager"] is None
    row = db.get(Project, uuid.UUID(res.json()["id"]))
    assert row is not None and row.created_by_id == admin.id and row.manager_id is None


def test_other_pm_cannot_see_new_project(client_as: ClientAs, pm_a: User, pm_b: User) -> None:
    pid = client_as(pm_a).post("/projects", json=NEW_PROJECT).json()["id"]
    assert client_as(pm_b).get(f"/projects/{pid}").status_code == 404


def test_create_project_trims_names(client_as: ClientAs, pm_a: User) -> None:
    res = client_as(pm_a).post(
        "/projects", json={"name": "  Apollo  ", "client_name": "\tNASA ", "monthly_hour_cap": 5}
    )
    assert res.status_code == 201
    assert (res.json()["name"], res.json()["client_name"]) == ("Apollo", "NASA")


@pytest.mark.parametrize(
    "override",
    [
        {"name": ""},
        {"name": "   "},
        {"name": "a" * 201},
        {"name": "bad\x00name"},
        {"client_name": ""},
        {"client_name": "bad\x00client"},
        {"monthly_hour_cap": 0},
        {"monthly_hour_cap": -1},
        {"monthly_hour_cap": 10000},
        {"monthly_hour_cap": 1.234},
        {"monthly_hour_cap": "lots"},
        {"monthly_hour_cap": None},
        {"surprise": "field"},
    ],
)
def test_create_project_invalid_input_is_422(
    client_as: ClientAs, pm_a: User, override: dict
) -> None:
    res = client_as(pm_a).post("/projects", json={**NEW_PROJECT, **override})
    assert res.status_code == 422


@pytest.mark.parametrize("missing", ["name", "client_name", "monthly_hour_cap"])
def test_create_project_missing_field_is_422(client_as: ClientAs, pm_a: User, missing: str) -> None:
    body = {k: v for k, v in NEW_PROJECT.items() if k != missing}
    assert client_as(pm_a).post("/projects", json=body).status_code == 422


def test_create_project_cap_boundaries_accepted(client_as: ClientAs, pm_a: User) -> None:
    c = client_as(pm_a)
    for cap in (0.01, 9999.99, "12.50"):
        res = c.post("/projects", json={**NEW_PROJECT, "monthly_hour_cap": cap})
        assert res.status_code == 201, (cap, res.text)
        assert res.json()["monthly_hour_cap"] == float(cap)


# --- Assign manager -------------------------------------------------------------------------------


def test_admin_assigns_manager_and_new_manager_sees_project(
    db: Session, client_as: ClientAs, admin: User, pm_b: User, project_a: Project
) -> None:
    res = client_as(admin).put(f"/projects/{project_a.id}/manager", json={"user_id": str(pm_b.id)})
    assert res.status_code == 200, res.text
    assert res.json()["manager"]["id"] == str(pm_b.id)
    assert "members" in res.json()  # ProjectDetail
    db.refresh(project_a)
    assert project_a.updated_by_id == admin.id
    c = client_as(pm_b)
    assert c.get(f"/projects/{project_a.id}").status_code == 200
    assert _names(c.get("/projects")) == {"Project A"}


@pytest.mark.parametrize(
    ("who", "project", "status"),
    [
        ("pm_a", "project_a", 403),  # manages it, still not allowed
        ("pm_a", "project_b", 404),  # out of scope wins
        ("pm_b", "project_a", 404),
        ("member", "project_a", 403),
        ("member", "project_b", 404),  # out of scope + missing permission -> 404
    ],
)
def test_assign_manager_denied(
    request: pytest.FixtureRequest,
    client_as: ClientAs,
    pm_a: User,
    who: str,
    project: str,
    status: int,
) -> None:
    p = request.getfixturevalue(project)
    user = request.getfixturevalue(who)
    res = client_as(user).put(f"/projects/{p.id}/manager", json={"user_id": str(pm_a.id)})
    assert res.status_code == status


@pytest.mark.parametrize("target", ["member", "admin", "inactive_pm", "unknown"])
def test_assign_manager_target_must_be_active_and_hold_be_manager(
    make_user: Callable[..., User],
    client_as: ClientAs,
    admin: User,
    member: User,
    project_a: Project,
    target: str,
) -> None:
    inactive = make_user("old.pm@test.io", Role.PM, is_active=False)
    user_id = {
        "member": member.id,
        "admin": admin.id,
        "inactive_pm": inactive.id,
        "unknown": uuid.uuid4(),
    }[target]
    res = client_as(admin).put(f"/projects/{project_a.id}/manager", json={"user_id": str(user_id)})
    assert res.status_code == 422


@pytest.mark.parametrize("body", [{}, {"user_id": "nope"}, {"user_id": None}])
def test_assign_manager_bad_body_is_422(
    client_as: ClientAs, admin: User, project_a: Project, body: dict
) -> None:
    assert client_as(admin).put(f"/projects/{project_a.id}/manager", json=body).status_code == 422


# --- Add member -----------------------------------------------------------------------------------


def test_admin_adds_member_to_any_project(
    db: Session,
    client_as: ClientAs,
    admin: User,
    member_b: User,
    project_b: Project,
) -> None:
    res = client_as(admin).post(
        f"/projects/{project_b.id}/members", json={"user_id": str(member_b.id)}
    )
    assert res.status_code == 200, res.text
    assert str(member_b.id) in _member_ids(res)
    row = db.query(ProjectMember).filter_by(project_id=project_b.id, user_id=member_b.id).one()
    assert row.is_active and row.created_by_id == admin.id
    assert client_as(member_b).get(f"/projects/{project_b.id}").status_code == 200


def test_managing_pm_adds_member(
    client_as: ClientAs, pm_a: User, member: User, member_b: User, project_a: Project
) -> None:
    res = client_as(pm_a).post(
        f"/projects/{project_a.id}/members", json={"user_id": str(member_b.id)}
    )
    assert res.status_code == 200
    assert _member_ids(res) == {str(member.id), str(member_b.id)}
    assert _names(client_as(member_b).get("/projects")) == {"Project A"}


@pytest.mark.parametrize(
    ("who", "project", "status"),
    [
        ("pm_a", "project_b", 404),
        ("pm_b", "project_a", 404),
        ("member", "project_a", 403),
        ("member", "project_b", 404),  # scope wins over the missing permission
    ],
)
def test_add_member_denied(
    request: pytest.FixtureRequest,
    client_as: ClientAs,
    member_b: User,
    who: str,
    project: str,
    status: int,
) -> None:
    p = request.getfixturevalue(project)
    user = request.getfixturevalue(who)
    res = client_as(user).post(f"/projects/{p.id}/members", json={"user_id": str(member_b.id)})
    assert res.status_code == status


def test_pm_who_created_but_no_longer_manages_cannot_add_member(
    db: Session, client_as: ClientAs, pm_a: User, pm_b: User, member_b: User, project_a: Project
) -> None:
    project_a.manager_id = pm_b.id
    db.flush()
    res = client_as(pm_a).post(
        f"/projects/{project_a.id}/members", json={"user_id": str(member_b.id)}
    )
    assert res.status_code == 403


def test_pm_who_is_only_a_member_cannot_add_member(
    add_membership: Callable[..., ProjectMember],
    client_as: ClientAs,
    pm_a: User,
    member_b: User,
    project_b: Project,
) -> None:
    add_membership(project_b, pm_a)
    res = client_as(pm_a).post(
        f"/projects/{project_b.id}/members", json={"user_id": str(member_b.id)}
    )
    assert res.status_code == 403


@pytest.mark.parametrize("target", ["unknown", "inactive"])
def test_add_member_target_must_exist_and_be_active(
    make_user: Callable[..., User],
    client_as: ClientAs,
    admin: User,
    project_a: Project,
    target: str,
) -> None:
    inactive = make_user("gone@test.io", Role.MEMBER, is_active=False)
    user_id = inactive.id if target == "inactive" else uuid.uuid4()
    res = client_as(admin).post(f"/projects/{project_a.id}/members", json={"user_id": str(user_id)})
    assert res.status_code == 422


def test_add_member_is_idempotent(
    db: Session, client_as: ClientAs, pm_a: User, member: User, project_a: Project
) -> None:
    c = client_as(pm_a)
    for _ in range(2):
        res = c.post(f"/projects/{project_a.id}/members", json={"user_id": str(member.id)})
        assert res.status_code == 200
        assert [m["id"] for m in res.json()["members"]] == [str(member.id)]
    assert (
        db.query(ProjectMember).filter_by(project_id=project_a.id, user_id=member.id).count() == 1
    )


def test_add_member_reactivates_soft_deleted_membership(
    db: Session,
    add_membership: Callable[..., ProjectMember],
    client_as: ClientAs,
    pm_a: User,
    member_b: User,
    project_a: Project,
) -> None:
    row = add_membership(project_a, member_b, is_active=False)
    res = client_as(pm_a).post(
        f"/projects/{project_a.id}/members", json={"user_id": str(member_b.id)}
    )
    assert res.status_code == 200
    assert str(member_b.id) in _member_ids(res)
    db.refresh(row)
    assert row.is_active and row.updated_by_id == pm_a.id
    assert client_as(member_b).get(f"/projects/{project_a.id}").status_code == 200


@pytest.mark.parametrize("body", [{}, {"user_id": "nope"}, {"user_id": str(uuid.uuid4()), "x": 1}])
def test_add_member_bad_body_is_422(
    client_as: ClientAs, admin: User, project_a: Project, body: dict
) -> None:
    assert client_as(admin).post(f"/projects/{project_a.id}/members", json=body).status_code == 422


# --- Log time: access -----------------------------------------------------------------------------


@pytest.mark.usefixtures("fixed_today")
@pytest.mark.parametrize(
    ("who", "project", "status"),
    [
        ("member", "project_a", 201),
        ("member", "project_b", 404),
        ("pm_a", "project_a", 403),  # manages A but is not a member
        ("pm_b", "project_a", 404),
        ("admin", "project_a", 403),  # sees everything, still not a member
        ("admin", "project_b", 403),
    ],
)
def test_log_time_matrix(
    request: pytest.FixtureRequest,
    client_as: ClientAs,
    who: str,
    project: str,
    status: int,
) -> None:
    p = request.getfixturevalue(project)
    user = request.getfixturevalue(who)
    res = client_as(user).post(
        f"/projects/{p.id}/time-entries", json={"date": "2026-06-10", "hours": 2}
    )
    assert res.status_code == status, res.text


@pytest.mark.usefixtures("fixed_today")
@pytest.mark.parametrize("who", ["admin", "pm_a"])
def test_admin_or_manager_can_log_once_member(
    request: pytest.FixtureRequest,
    add_membership: Callable[..., ProjectMember],
    client_as: ClientAs,
    project_a: Project,
    who: str,
) -> None:
    user = request.getfixturevalue(who)
    add_membership(project_a, user)
    res = client_as(user).post(
        f"/projects/{project_a.id}/time-entries", json={"date": "2026-06-10", "hours": 2}
    )
    assert res.status_code == 201


# --- View time entries: access --------------------------------------------------------------------


@pytest.mark.usefixtures("fixed_today")
@pytest.mark.parametrize(
    ("who", "project", "status"),
    [
        ("admin", "project_a", 200),
        ("admin", "project_b", 200),
        ("pm_a", "project_a", 200),
        ("pm_a", "project_b", 404),
        ("pm_b", "project_a", 404),
        ("member", "project_a", 200),
        ("member", "project_b", 404),
    ],
)
def test_view_time_entries_matrix(
    request: pytest.FixtureRequest, client_as: ClientAs, who: str, project: str, status: int
) -> None:
    p = request.getfixturevalue(project)
    user = request.getfixturevalue(who)
    assert client_as(user).get(f"/projects/{p.id}/time-entries").status_code == status


# --- Validation: hours and NUL bytes --------------------------------------------------------------


@pytest.mark.usefixtures("fixed_today")
@pytest.mark.parametrize("hours", [0, -1, 25, 1.234, 24.01, "abc", None])
def test_invalid_hours_is_422(
    client_as: ClientAs, member: User, project_a: Project, hours: object
) -> None:
    res = client_as(member).post(
        f"/projects/{project_a.id}/time-entries", json={"date": "2026-06-10", "hours": hours}
    )
    assert res.status_code == 422


@pytest.mark.usefixtures("fixed_today")
def test_nul_in_note_is_422_not_500(client_as: ClientAs, member: User, project_a: Project) -> None:
    res = client_as(member).post(
        f"/projects/{project_a.id}/time-entries",
        json={"date": "2026-06-10", "hours": 1, "note": "a\x00b"},
    )
    assert res.status_code == 422


@pytest.mark.parametrize("field", ["name", "client_name"])
def test_nul_in_project_names_is_422_not_500(client_as: ClientAs, admin: User, field: str) -> None:
    res = client_as(admin).post("/projects", json={**NEW_PROJECT, field: "\x00"})
    assert res.status_code == 422


# --- No secrets -----------------------------------------------------------------------------------


@pytest.mark.usefixtures("fixed_today")
def test_no_password_hash_in_project_responses(
    client_as: ClientAs,
    admin: User,
    member: User,
    pm_b: User,
    project_a: Project,
    password_hash: str,
) -> None:
    c = client_as(admin)
    entry_body = {"date": "2026-06-10", "hours": 1}
    bodies = [
        c.get("/projects").text,
        c.get(f"/projects/{project_a.id}").text,
        c.post("/projects", json=NEW_PROJECT).text,
        c.put(f"/projects/{project_a.id}/manager", json={"user_id": str(pm_b.id)}).text,
        c.post(f"/projects/{project_a.id}/members", json={"user_id": str(admin.id)}).text,
        c.post(f"/projects/{project_a.id}/time-entries", json=entry_body).text,
        c.get(f"/projects/{project_a.id}/time-entries").text,
        c.get("/users").text,
    ]
    for body in bodies:
        assert "password_hash" not in body
        assert password_hash not in body
        assert "$2b$" not in body
