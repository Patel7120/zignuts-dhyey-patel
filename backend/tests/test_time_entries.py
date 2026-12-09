"""POST / GET /projects/{id}/time-entries: behaviour, validation, month filtering, audit fields.

Access rows of the matrix live in test_rbac.py; this file covers what an allowed caller gets.
"""

import datetime as dt
import uuid
from collections.abc import Callable
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Project, ProjectMember, TimeEntry, User

ClientAs = Callable[[User], TestClient]
AddEntry = Callable[..., TimeEntry]

pytestmark = pytest.mark.usefixtures("fixed_today")  # today == 2026-06-15


def _log(client: TestClient, project: Project, **body: object):  # type: ignore[no-untyped-def]
    payload = {"date": "2026-06-10", "hours": 2, **body}
    return client.post(f"/projects/{project.id}/time-entries", json=payload)


# --- POST -----------------------------------------------------------------------------------------


def test_member_logs_time(
    db: Session, client_as: ClientAs, member: User, project_a: Project
) -> None:
    res = _log(client_as(member), project_a, hours=1.5, note="Code review")
    assert res.status_code == 201, res.text
    body = res.json()
    assert set(body) == {"id", "project_id", "user", "date", "hours", "note"}
    assert body["project_id"] == str(project_a.id)
    assert body["user"] == {
        "id": str(member.id),
        "email": member.email,
        "name": member.name,
        "role": "MEMBER",
    }
    assert body["date"] == "2026-06-10"
    assert body["hours"] == 1.5 and isinstance(body["hours"], float)
    assert body["note"] == "Code review"
    row = db.get(TimeEntry, uuid.UUID(body["id"]))
    assert row is not None
    assert row.user_id == member.id
    assert row.created_by_id == member.id
    assert row.updated_by_id == member.id
    assert row.hours == Decimal("1.50")


def test_user_id_in_body_is_rejected_not_trusted(
    client_as: ClientAs, member: User, pm_a: User, project_a: Project
) -> None:
    """Nobody logs time for someone else: extra fields are 422."""
    assert _log(client_as(member), project_a, user_id=str(pm_a.id)).status_code == 422


@pytest.mark.parametrize("hours", [0.01, 0.25, 8, 23.99, 24, "7.50"])
def test_valid_hours_accepted(
    client_as: ClientAs, member: User, project_a: Project, hours: object
) -> None:
    res = _log(client_as(member), project_a, hours=hours)
    assert res.status_code == 201, res.text
    assert res.json()["hours"] == float(str(hours))


def test_today_is_allowed_tomorrow_is_422(
    client_as: ClientAs, member: User, project_a: Project, fixed_today: dt.date
) -> None:
    c = client_as(member)
    assert _log(c, project_a, date=fixed_today.isoformat()).status_code == 201
    tomorrow = fixed_today + dt.timedelta(days=1)
    assert _log(c, project_a, date=tomorrow.isoformat()).status_code == 422


def test_past_month_is_allowed(client_as: ClientAs, member: User, project_a: Project) -> None:
    assert _log(client_as(member), project_a, date="2026-01-02").status_code == 201


@pytest.mark.parametrize(
    "override",
    [
        {"date": "2026-02-30"},
        {"date": "15/06/2026"},
        {"date": None},
        {"note": "x" * 2001},
        {"note": 5},
    ],
)
def test_invalid_entry_is_422(
    client_as: ClientAs, member: User, project_a: Project, override: dict
) -> None:
    assert _log(client_as(member), project_a, **override).status_code == 422


@pytest.mark.parametrize("missing", ["date", "hours"])
def test_missing_field_is_422(
    client_as: ClientAs, member: User, project_a: Project, missing: str
) -> None:
    body = {"date": "2026-06-10", "hours": 1}
    del body[missing]
    res = client_as(member).post(f"/projects/{project_a.id}/time-entries", json=body)
    assert res.status_code == 422


@pytest.mark.parametrize(("note", "stored"), [("", None), ("   ", None), ("  hi  ", "hi")])
def test_note_is_trimmed_and_empty_is_null(
    db: Session,
    client_as: ClientAs,
    member: User,
    project_a: Project,
    note: str,
    stored: str | None,
) -> None:
    res = _log(client_as(member), project_a, note=note)
    assert res.status_code == 201
    assert res.json()["note"] == stored
    row = db.get(TimeEntry, uuid.UUID(res.json()["id"]))
    assert row is not None and row.note == stored


def test_note_is_optional(client_as: ClientAs, member: User, project_a: Project) -> None:
    res = client_as(member).post(
        f"/projects/{project_a.id}/time-entries", json={"date": "2026-06-10", "hours": 1}
    )
    assert res.status_code == 201
    assert res.json()["note"] is None


def test_unknown_project_is_404(client_as: ClientAs, member: User) -> None:
    res = client_as(member).post(
        f"/projects/{uuid.uuid4()}/time-entries", json={"date": "2026-06-10", "hours": 1}
    )
    assert res.status_code == 404


def test_removed_member_loses_access(
    db: Session, client_as: ClientAs, member: User, project_a: Project
) -> None:
    row = db.query(ProjectMember).filter_by(project_id=project_a.id, user_id=member.id).one()
    row.is_active = False
    db.flush()
    c = client_as(member)
    assert _log(c, project_a).status_code == 404  # no longer in scope at all
    assert c.get(f"/projects/{project_a.id}/time-entries").status_code == 404


def test_creator_who_is_not_member_cannot_log(
    db: Session, client_as: ClientAs, pm_a: User, pm_b: User, project_a: Project
) -> None:
    project_a.manager_id = pm_b.id
    db.flush()
    assert _log(client_as(pm_a), project_a).status_code == 403  # sees it (creator), not a member


def test_logged_entry_counts_in_budget(
    client_as: ClientAs, member: User, project_a: Project
) -> None:
    c = client_as(member)
    assert _log(c, project_a, hours=16).status_code == 201
    summary = c.get(f"/projects/{project_a.id}").json()
    assert summary["month_used_hours"] == 16.0
    assert summary["month_pct"] == 0.1  # 16 / 160


# --- GET ------------------------------------------------------------------------------------------


def test_list_defaults_to_current_month_newest_first(
    add_entry: AddEntry, client_as: ClientAs, member: User, project_a: Project
) -> None:
    add_entry(project_a, member, dt.date(2026, 6, 1), 1, note="first of month")
    add_entry(project_a, member, dt.date(2026, 6, 15), 2, note="today")
    add_entry(project_a, member, dt.date(2026, 6, 8), 3)
    add_entry(project_a, member, dt.date(2026, 5, 31), 4)  # previous month
    add_entry(project_a, member, dt.date(2026, 7, 1), 5)  # next month (inserted directly)
    res = client_as(member).get(f"/projects/{project_a.id}/time-entries")
    assert res.status_code == 200
    assert [e["date"] for e in res.json()] == ["2026-06-15", "2026-06-08", "2026-06-01"]
    assert [e["hours"] for e in res.json()] == [2.0, 3.0, 1.0]


@pytest.mark.parametrize(
    ("month", "dates"),
    [
        ("2026-05", ["2026-05-31", "2026-05-01"]),
        ("2026-06", ["2026-06-30"]),
        ("2025-12", ["2025-12-31"]),
        ("2026-01", ["2026-01-01"]),
        ("2026-02", []),
    ],
)
def test_list_by_month_uses_half_open_bounds(
    add_entry: AddEntry,
    client_as: ClientAs,
    member: User,
    project_a: Project,
    month: str,
    dates: list[str],
) -> None:
    for d in ("2025-12-31", "2026-01-01", "2026-05-01", "2026-05-31", "2026-06-30"):
        add_entry(project_a, member, dt.date.fromisoformat(d), 1)
    res = client_as(member).get(f"/projects/{project_a.id}/time-entries", params={"month": month})
    assert res.status_code == 200
    assert [e["date"] for e in res.json()] == dates


@pytest.mark.parametrize("month", ["2026-6", "2026-13", "2026-00", "June", "2026-06-01", ""])
def test_bad_month_is_422(
    client_as: ClientAs, member: User, project_a: Project, month: str
) -> None:
    res = client_as(member).get(f"/projects/{project_a.id}/time-entries", params={"month": month})
    assert res.status_code == 422


def test_member_sees_all_entries_of_assigned_project(
    add_entry: AddEntry,
    add_membership: Callable[..., ProjectMember],
    client_as: ClientAs,
    member: User,
    member_b: User,
    project_a: Project,
) -> None:
    add_membership(project_a, member_b)
    add_entry(project_a, member_b, dt.date(2026, 6, 3), 1)
    add_entry(project_a, member, dt.date(2026, 6, 4), 1)
    res = client_as(member).get(f"/projects/{project_a.id}/time-entries")
    assert {e["user"]["id"] for e in res.json()} == {str(member.id), str(member_b.id)}


def test_inactive_entries_are_hidden(
    add_entry: AddEntry, client_as: ClientAs, admin: User, member: User, project_a: Project
) -> None:
    add_entry(project_a, member, dt.date(2026, 6, 3), 1, is_active=False)
    kept = add_entry(project_a, member, dt.date(2026, 6, 4), 1)
    res = client_as(admin).get(f"/projects/{project_a.id}/time-entries")
    assert [e["id"] for e in res.json()] == [str(kept.id)]


def test_entries_of_other_projects_are_not_listed(
    add_entry: AddEntry,
    add_membership: Callable[..., ProjectMember],
    client_as: ClientAs,
    admin: User,
    member: User,
    project_a: Project,
    project_b: Project,
) -> None:
    add_membership(project_b, member)
    add_entry(project_b, member, dt.date(2026, 6, 3), 1)
    assert client_as(admin).get(f"/projects/{project_a.id}/time-entries").json() == []


def test_entry_serialisation(
    add_entry: AddEntry, client_as: ClientAs, member: User, project_a: Project
) -> None:
    entry = add_entry(project_a, member, dt.date(2026, 6, 3), "7.25", note="API pagination")
    [body] = client_as(member).get(f"/projects/{project_a.id}/time-entries").json()
    assert body == {
        "id": str(entry.id),
        "project_id": str(project_a.id),
        "user": {
            "id": str(member.id),
            "email": member.email,
            "name": member.name,
            "role": "MEMBER",
        },
        "date": "2026-06-03",
        "hours": 7.25,
        "note": "API pagination",
    }
