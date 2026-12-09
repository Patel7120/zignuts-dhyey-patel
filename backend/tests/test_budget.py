"""Budget status (docs/SPEC.md "Budget status").

used = sum(hours) over [first_of_month, first_of_next_month) in APP_TIMEZONE;
pct = used / cap -> OK < 0.9 <= WARNING <= 1.0 < OVER.
"""

import datetime as dt
from collections.abc import Callable
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.core import clock
from app.core.config import get_settings
from app.domain.budget import BudgetStatus, budget_status, month_bounds, pct
from app.models import Project, ProjectMember, TimeEntry, User

ClientAs = Callable[[User], TestClient]
AddEntry = Callable[..., TimeEntry]

D = Decimal


# --- Pure domain ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("used", "cap", "expected"),
    [
        ("0", "100", "OK"),
        ("89.9", "100", "OK"),
        ("89.99", "100", "OK"),
        ("90", "100", "WARNING"),
        ("95", "100", "WARNING"),
        ("100", "100", "WARNING"),
        ("100.01", "100", "OVER"),
        ("100.1", "100", "OVER"),
        ("143.99", "160", "OK"),
        ("144", "160", "WARNING"),  # exactly 0.9
        ("160", "160", "WARNING"),
        ("160.01", "160", "OVER"),
        ("2.69", "3", "OK"),
        ("2.7", "3", "WARNING"),
        ("3.01", "3", "OVER"),
    ],
)
def test_budget_status_thresholds(used: str, cap: str, expected: str) -> None:
    assert budget_status(D(used), D(cap)) == BudgetStatus(expected)


def test_status_uses_exact_ratio_not_rounded_pct() -> None:
    # 89.996 / 100 rounds to 0.9000 but is still below 0.9 -> OK
    assert pct(D("89.996"), D("100")) == D("0.9000")
    assert budget_status(D("89.996"), D("100")) == BudgetStatus.OK
    # 100.004 / 100 rounds to 1.0000 but is above 1.0 -> OVER
    assert budget_status(D("100.004"), D("100")) == BudgetStatus.OVER


@pytest.mark.parametrize(
    ("used", "cap", "ratio"),
    [("0", "160", "0"), ("147.25", "160", "0.9203"), ("184", "160", "1.15"), ("1", "3", "0.3333")],
)
def test_pct_is_ratio_with_four_places(used: str, cap: str, ratio: str) -> None:
    assert pct(D(used), D(cap)) == D(ratio)


@pytest.mark.parametrize(
    ("today", "bounds"),
    [
        (dt.date(2026, 6, 15), (dt.date(2026, 6, 1), dt.date(2026, 7, 1))),
        (dt.date(2026, 6, 1), (dt.date(2026, 6, 1), dt.date(2026, 7, 1))),
        (dt.date(2026, 6, 30), (dt.date(2026, 6, 1), dt.date(2026, 7, 1))),
        (dt.date(2026, 12, 31), (dt.date(2026, 12, 1), dt.date(2027, 1, 1))),
        (dt.date(2028, 2, 29), (dt.date(2028, 2, 1), dt.date(2028, 3, 1))),
    ],
)
def test_month_bounds_are_half_open(today: dt.date, bounds: tuple[dt.date, dt.date]) -> None:
    assert month_bounds(today) == bounds


def test_floats_are_rejected() -> None:
    with pytest.raises(TypeError):
        budget_status(89.9, D("100"))  # type: ignore[arg-type]


# --- Clock: today in APP_TIMEZONE -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("tz", "expected"),
    [
        ("UTC", dt.date(2026, 6, 30)),
        ("Pacific/Kiritimati", dt.date(2026, 7, 1)),  # UTC+14
        ("America/Los_Angeles", dt.date(2026, 6, 30)),
        ("Etc/GMT+12", dt.date(2026, 6, 30)),
    ],
)
def test_today_is_computed_in_app_timezone(
    monkeypatch: pytest.MonkeyPatch, tz: str, expected: dt.date
) -> None:
    instant = dt.datetime(2026, 6, 30, 20, 0, tzinfo=dt.UTC)

    class FrozenDateTime(dt.datetime):
        @classmethod
        def now(cls, tz=None):  # type: ignore[no-untyped-def,override]
            return instant.astimezone(tz) if tz else instant.replace(tzinfo=None)

    monkeypatch.setattr(clock, "dt", SimpleNamespace(datetime=FrozenDateTime, date=dt.date))
    monkeypatch.setattr(get_settings(), "APP_TIMEZONE", tz)
    assert clock.today() == expected


# --- Through the API (today pinned to 2026-06-15) -------------------------------------------------


@pytest.fixture
def capped(make_project: Callable[..., Project], pm_a: User, member: User) -> Project:
    return make_project("Capped", pm_a, manager=pm_a, members=(member,), cap=100)


def _fill(add_entry: AddEntry, project: Project, user: User, total: str) -> None:
    """Spread `total` hours over June working days, at most 8 h each."""
    left = D(total)
    day = 1
    while left > 0:
        chunk = min(left, D("8"))
        add_entry(project, user, dt.date(2026, 6, day), chunk)
        left -= chunk
        day += 1
    assert day <= 16  # never after fixed today


@pytest.mark.usefixtures("fixed_today")
@pytest.mark.parametrize(
    ("used", "ratio", "status"),
    [
        ("0", 0.0, "OK"),
        ("89.9", 0.899, "OK"),
        ("90", 0.9, "WARNING"),
        ("100", 1.0, "WARNING"),
        ("100.1", 1.001, "OVER"),
    ],
)
def test_status_via_api(
    add_entry: AddEntry,
    client_as: ClientAs,
    member: User,
    capped: Project,
    used: str,
    ratio: float,
    status: str,
) -> None:
    if D(used) > 0:
        _fill(add_entry, capped, member, used)
    c = client_as(member)
    detail = c.get(f"/projects/{capped.id}").json()
    assert detail["month_used_hours"] == float(used)
    assert detail["month_pct"] == ratio
    assert detail["status"] == status
    [summary] = [p for p in c.get("/projects").json() if p["id"] == str(capped.id)]
    assert (summary["month_used_hours"], summary["month_pct"], summary["status"]) == (
        float(used),
        ratio,
        status,
    )


@pytest.mark.usefixtures("fixed_today")
def test_only_current_month_counts(
    add_entry: AddEntry, client_as: ClientAs, member: User, capped: Project
) -> None:
    add_entry(capped, member, dt.date(2026, 5, 31), 24)  # last day of previous month
    add_entry(capped, member, dt.date(2025, 6, 10), 24)  # same month, previous year
    add_entry(capped, member, dt.date(2026, 7, 1), 24)  # first day of next month
    add_entry(capped, member, dt.date(2026, 6, 1), 5)  # first day of this month
    add_entry(capped, member, dt.date(2026, 6, 30), 4)  # last day of this month
    body = client_as(member).get(f"/projects/{capped.id}").json()
    assert body["month_used_hours"] == 9.0
    assert body["month_pct"] == 0.09
    assert body["status"] == "OK"


@pytest.mark.usefixtures("fixed_today")
def test_inactive_entries_do_not_count(
    add_entry: AddEntry, client_as: ClientAs, member: User, capped: Project
) -> None:
    add_entry(capped, member, dt.date(2026, 6, 2), 24, is_active=False)
    add_entry(capped, member, dt.date(2026, 6, 3), 1)
    assert client_as(member).get(f"/projects/{capped.id}").json()["month_used_hours"] == 1.0


@pytest.mark.usefixtures("fixed_today")
def test_hours_from_all_members_and_only_this_project_count(
    add_entry: AddEntry,
    add_membership: Callable[..., ProjectMember],
    client_as: ClientAs,
    member: User,
    member_b: User,
    capped: Project,
    project_a: Project,
) -> None:
    add_membership(capped, member_b)
    _fill(add_entry, capped, member, "50")
    _fill(add_entry, capped, member_b, "45")
    add_entry(project_a, member, dt.date(2026, 6, 2), 20)  # other project
    body = client_as(member).get(f"/projects/{capped.id}").json()
    assert (body["month_used_hours"], body["month_pct"], body["status"]) == (95.0, 0.95, "WARNING")


@pytest.mark.usefixtures("fixed_today")
def test_serialisation_numbers_and_rounding(
    add_entry: AddEntry, client_as: ClientAs, admin: User, member: User, project_a: Project
) -> None:
    # 147.25 / 160 = 0.9203125 -> 0.9203
    for day, h in ((1, "24"), (2, "24"), (3, "24"), (4, "24"), (5, "24"), (8, "24"), (9, "3.25")):
        add_entry(project_a, member, dt.date(2026, 6, day), h)
    body = client_as(admin).get(f"/projects/{project_a.id}").json()
    assert body["monthly_hour_cap"] == 160.0 and isinstance(body["monthly_hour_cap"], float)
    assert body["month_used_hours"] == 147.25 and isinstance(body["month_used_hours"], float)
    assert body["month_pct"] == 0.9203 and isinstance(body["month_pct"], float)
    assert body["status"] == "WARNING"
    assert body["manager"]["id"] == str(project_a.manager_id)
    assert set(body) == {
        "id",
        "name",
        "client_name",
        "monthly_hour_cap",
        "manager",
        "month_used_hours",
        "month_pct",
        "status",
        "members",
    }


@pytest.mark.usefixtures("fixed_today")
def test_status_follows_pinned_today(
    monkeypatch: pytest.MonkeyPatch,
    add_entry: AddEntry,
    client_as: ClientAs,
    member: User,
    capped: Project,
) -> None:
    """Moving "today" to July makes June's hours drop out of the current month."""
    _fill(add_entry, capped, member, "95")
    c = client_as(member)
    assert c.get(f"/projects/{capped.id}").json()["status"] == "WARNING"
    import app.queries.project_views as views

    monkeypatch.setattr(views, "today", lambda: dt.date(2026, 7, 2))
    body = c.get(f"/projects/{capped.id}").json()
    assert (body["month_used_hours"], body["status"]) == (0.0, "OK")
