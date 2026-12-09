"""The ONLY data the AI assistant ever receives. SECURITY-CRITICAL: reviewed line by line.

Built exclusively from app.access.scope (scoped_projects and the child reads built on it), so
the model can only see projects the caller can see. Deliberately minimal: names and numbers.
No ids, no emails, and NO time-entry notes (free text written by other users is a
prompt-injection surface). Read-only, never commits.
"""

import json
import uuid
from collections import defaultdict
from decimal import Decimal
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload

from app.access.scope import scoped_members, scoped_projects, scoped_time_entries
from app.core.clock import today
from app.domain.budget import budget_status, month_bounds, pct
from app.models import Project, TimeEntry, User

ZERO = Decimal("0")


def _hours(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.01")))


def _percent(used: Decimal, cap: Decimal) -> int:
    """Whole-number percent of the cap, e.g. 92."""
    return int((pct(used, cap) * 100).to_integral_value())


def _budget(used: Decimal, cap: Decimal) -> dict[str, Any]:
    return {
        "used_hours": _hours(used),
        "pct_of_cap": _percent(used, cap),
        "status": budget_status(used, cap).value,
    }


def assistant_context(db: Session, user: User) -> dict[str, Any]:
    now = today()
    start, end = month_bounds(now)

    projects = db.scalars(
        scoped_projects(user).options(selectinload(Project.manager)).order_by(Project.name)
    ).all()

    # Active members (active users) of visible projects.
    members: dict[uuid.UUID, list[User]] = defaultdict(list)
    for project_id, member in db.execute(scoped_members(user).order_by(User.name)):
        members[project_id].append(member)

    # Hours per project per month, all months (active entries on visible projects).
    month = func.to_char(TimeEntry.date, "YYYY-MM")
    monthly: dict[uuid.UUID, list[tuple[str, Decimal]]] = defaultdict(list)
    for project_id, label, hours in db.execute(
        scoped_time_entries(user)
        .with_only_columns(TimeEntry.project_id, month, func.sum(TimeEntry.hours))
        .group_by(TimeEntry.project_id, month)
        .order_by(month)
    ):
        monthly[project_id].append((label, hours))

    # This month's hours per person per project. Entries by since-deactivated people still
    # count toward the budget, so they are listed too, marked as former.
    per_person: dict[uuid.UUID, list[tuple[User, Decimal]]] = defaultdict(list)
    for project_id, person, hours in db.execute(
        scoped_time_entries(user)
        .with_only_columns(TimeEntry.project_id, User, func.sum(TimeEntry.hours))
        .join(User, User.id == TimeEntry.user_id)
        .where(TimeEntry.date >= start, TimeEntry.date < end)
        .group_by(TimeEntry.project_id, User.id)
    ):
        per_person[project_id].append((person, hours))

    current_label = now.strftime("%Y-%m")
    out_projects = []
    for project in projects:
        cap = project.monthly_hour_cap
        manager = project.manager
        month_rows = monthly.get(project.id, [])
        used_now = next((h for label, h in month_rows if label == current_label), ZERO)

        # Every active member appears (0 h if they haven't logged), then anyone else who logged.
        logged = {person.id: hours for person, hours in per_person.get(project.id, [])}
        by_person: list[dict[str, Any]] = [
            {"name": m.name, "hours": _hours(logged.pop(m.id, ZERO))}
            for m in members.get(project.id, [])
        ]
        for person, hours in per_person.get(project.id, []):
            if person.id in logged:
                row: dict[str, Any] = {"name": person.name, "hours": _hours(hours)}
                if not person.is_active:
                    row["former_employee"] = True
                else:
                    row["no_longer_member"] = True
                by_person.append(row)
        by_person.sort(key=lambda r: (-r["hours"], r["name"]))

        out_projects.append(
            {
                "name": project.name,
                "client": project.client_name,
                "monthly_hour_cap": _hours(cap),
                "manager": manager.name if manager is not None and manager.is_active else None,
                "members": [m.name for m in members.get(project.id, [])],
                "this_month": {
                    **_budget(used_now, cap),
                    "hours_left": _hours(max(cap - used_now, ZERO)),
                    "hours_by_person": by_person,
                },
                "monthly_totals": [
                    {"month": label, **_budget(hours, cap)} for label, hours in month_rows
                ],
            }
        )

    return {
        "user": {"name": user.name, "role": user.role},
        "today": now.isoformat(),
        "current_month": current_label,
        "budget_status_rules": "OK below 90% of cap; WARNING 90-100%; OVER above 100%",
        "projects": out_projects,
    }


def to_prompt_json(context: dict[str, Any]) -> str:
    """Compact JSON for the prompt."""
    return json.dumps(context, ensure_ascii=False, separators=(",", ":"))
