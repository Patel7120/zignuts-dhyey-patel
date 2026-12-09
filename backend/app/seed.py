"""Demo seed: docs/SPEC.md "Seed data". Runs on every api start, right after `alembic upgrade head`.

- Idempotent: does nothing if admin@demo.io exists.
- Deterministic: every random choice comes from random.Random(42); dates are relative to today.
- Never touches roles, permissions or grants (reference data owned by the RBAC migration).
- Never reads projects or time entries; the totals it logs are computed from what it inserts.

Time entries are built month by month, in quarter-hour units:
1. Each active project gets a monthly target (past months: 60-105% of the cap, with one over-cap
   month per project; the current month: the SPEC target share of the cap).
2. Each project's target is split across its members, one quarter hour at a time to the
   least-loaded member who still has room (so shared people never get overbooked).
3. Each person's hours are spread over the month's weekdays (up to today) as entries of
   1-8 h, never more than 9 h a day across all their projects. Only if a current-month target
   can't be reached that way (early in the month) does the daily limit rise to 12 h.
"""

import datetime as dt
import logging
import random
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

import bcrypt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import today
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.logging import setup_logging
from app.models import Project, ProjectMember, Role, TimeEntry, User

logger = logging.getLogger("app.seed")

DEMO_PASSWORD = "Passw0rd!"  # noqa: S105 - documented demo password (docs/SPEC.md)
BCRYPT_COST = 12
RNG_SEED = 42
HISTORY_START = dt.date(2026, 1, 1)

# Quarter-hour units.
QUARTER = Decimal("0.25")
MIN_ENTRY = 4  # 1 h
MAX_ENTRY = 32  # 8 h
DAY_LIMIT = 36  # 9 h per person per day, across all projects
DAY_LIMIT_FALLBACK = 48  # 12 h, only for a current-month target that can't be met otherwise
CHUNK = (4, 12)  # entries grow in 1-3 h steps

PAST_PCT = (0.60, 1.05)
OVER_CAP_PCT = (1.01, 1.05)
NOTE_LESS_SHARE = 0.20


@dataclass(frozen=True)
class SeedUser:
    email: str
    name: str
    role: Role
    is_active: bool = True


@dataclass(frozen=True)
class SeedProject:
    name: str
    client: str
    cap: int
    created_by: str
    manager: str
    members: tuple[str, ...]
    current_pct: float | None  # None for the inactive project: it gets no time entries
    is_active: bool = True


USERS: tuple[SeedUser, ...] = (
    SeedUser("admin@demo.io", "Ava Admin", Role.ADMIN),
    SeedUser("pm.a@demo.io", "Priya Shah", Role.PM),
    SeedUser("pm.b@demo.io", "Marco Rossi", Role.PM),
    SeedUser("pm.c@demo.io", "Elena Park", Role.PM),
    SeedUser("member@demo.io", "Sam Lee", Role.MEMBER),
    SeedUser("nina@demo.io", "Nina Gomez", Role.MEMBER),
    SeedUser("omar@demo.io", "Omar Khan", Role.MEMBER),
    SeedUser("lena@demo.io", "Lena Fischer", Role.MEMBER),
    SeedUser("raj@demo.io", "Raj Mehta", Role.MEMBER),
    SeedUser("kai@demo.io", "Kai Tanaka", Role.MEMBER),
    SeedUser("maya@demo.io", "Maya Singh", Role.MEMBER),
    SeedUser("leo@demo.io", "Leo Martins", Role.MEMBER),
    SeedUser("zoe@demo.io", "Zoe Clarke", Role.MEMBER),
    SeedUser("ben@demo.io", "Ben Okafor", Role.MEMBER),
    SeedUser("ivy@demo.io", "Ivy Chen", Role.MEMBER),
    SeedUser("tom@demo.io", "Tom Becker", Role.MEMBER),
    SeedUser("former@demo.io", "Former Employee", Role.MEMBER, is_active=False),
)

PROJECTS: tuple[SeedProject, ...] = (
    SeedProject(
        "Project A", "Acme", 160, "pm.a@demo.io", "pm.a@demo.io",
        ("member@demo.io", "nina@demo.io", "maya@demo.io"), 0.92,
    ),
    SeedProject(
        "Project B", "Globex", 120, "pm.b@demo.io", "pm.b@demo.io",
        ("nina@demo.io", "zoe@demo.io"), 0.55,
    ),
    SeedProject(
        "Project C", "Initech", 80, "admin@demo.io", "pm.a@demo.io",
        ("member@demo.io", "raj@demo.io", "leo@demo.io"), 1.15,
    ),
    SeedProject(
        "Project D", "Umbrella", 200, "pm.b@demo.io", "pm.b@demo.io",
        ("lena@demo.io", "ben@demo.io"), 0.35,
    ),
    SeedProject(
        "Project E", "Stark Industries", 100, "pm.c@demo.io", "pm.c@demo.io",
        ("omar@demo.io", "kai@demo.io", "ivy@demo.io", "tom@demo.io"), 0.97,
    ),
    SeedProject(
        "Legacy Portal", "Hooli", 60, "pm.a@demo.io", "pm.a@demo.io",
        ("member@demo.io",), None, is_active=False,
    ),
)  # fmt: skip

NOTES: tuple[str, ...] = (
    "Sprint planning",
    "API pagination",
    "Bug triage",
    "Code review",
    "Client call",
    "Daily stand-up",
    "Database migration",
    "Unit tests",
    "Release prep",
    "Performance tuning",
    "UI polish",
    "Requirements workshop",
    "Documentation",
    "Deployment pipeline",
    "Refactoring",
    "Security review",
    "Onboarding session",
    "Data import",
    "Retrospective",
    "Estimation",
)

# Types for the allocation: (project name, email) -> units, (project name, day) -> units.
Pair = tuple[str, str]


# --- Calendar helpers --------------------------------------------------------------------------


def _months(start: dt.date, end: dt.date) -> list[tuple[int, int]]:
    months, year, month = [], start.year, start.month
    while (year, month) <= (end.year, end.month):
        months.append((year, month))
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return months


def _weekdays(year: int, month: int, start: dt.date, until: dt.date) -> list[dt.date]:
    day = max(dt.date(year, month, 1), start)
    days = []
    while day.month == month and day <= until:
        if day.weekday() < 5:
            days.append(day)
        day += dt.timedelta(days=1)
    return days


# --- Allocation --------------------------------------------------------------------------------


def _split_by_member(
    rng: random.Random,
    targets: dict[str, int],
    members: dict[str, tuple[str, ...]],
    n_days: int,
    day_limit: int,
    exclusive_first: bool,
) -> dict[Pair, int]:
    """Give each project's units to its members, one at a time, to the least-loaded member
    (scaled by a per-person pace) that still has room. Projects take turns.

    With `exclusive_first`, people on fewer projects are used up first, so people shared
    between projects stay free for the project that has no one else (tight months)."""
    people = sorted({u for p in targets for u in members[p]})
    n_projects = {u: sum(u in members[p] for p in targets) for u in people}
    pace = {u: rng.uniform(0.75, 1.25) for u in people}
    load: dict[str, int] = defaultdict(int)
    pairs: dict[Pair, int] = defaultdict(int)
    remaining = dict(targets)

    progress = True
    while progress and any(remaining.values()):
        progress = False
        for p in targets:
            if not remaining[p]:
                continue
            options = [
                u
                for u in members[p]
                if pairs[(p, u)] < MAX_ENTRY * n_days and load[u] < day_limit * n_days
            ]
            if not options:
                continue
            u = min(
                options,
                key=lambda m: (n_projects[m] if exclusive_first else 0, load[m] / pace[m]),
            )
            pairs[(p, u)] += 1
            load[u] += 1
            remaining[p] -= 1
            progress = True

    # A member can't log less than 1 h in a month on a project: hand tiny slivers to a teammate.
    for (p, u), units in list(pairs.items()):
        if 0 < units < MIN_ENTRY:
            mates = [m for m in members[p] if m != u and pairs[(p, m)] >= MIN_ENTRY]
            if mates:
                pairs[(p, mates[0])] += units
                pairs[(p, u)] = 0
    return {k: v for k, v in pairs.items() if v}


def _spread_over_days(
    rng: random.Random, totals: dict[str, int], days: list[dt.date], day_limit: int
) -> dict[tuple[str, dt.date], int]:
    """Spread one person's per-project totals over the days as entries of 1-8 h, at most
    `day_limit` a day across projects. Biggest project first, so it gets the room it needs."""
    day_total: dict[dt.date, int] = defaultdict(int)
    entries: dict[tuple[str, dt.date], int] = defaultdict(int)

    def room(p: str, d: dt.date) -> int:
        return min(day_limit - day_total[d], MAX_ENTRY - entries[(p, d)])

    for p, total in sorted(totals.items(), key=lambda kv: -kv[1]):
        left = total
        while left > 0:
            want = min(left, rng.randint(*CHUNK))
            fits = [
                d for d in days if room(p, d) >= want and (entries[(p, d)] or want >= MIN_ENTRY)
            ]
            if fits:
                day = rng.choices(fits, weights=[room(p, d) for d in fits])[0]
            else:
                # Squeeze: top up an existing entry, or open a new one if at least 1 h is left.
                topup = [d for d in days if entries[(p, d)] and room(p, d) > 0]
                fresh = [d for d in days if not entries[(p, d)] and room(p, d) >= MIN_ENTRY]
                if topup:
                    day = rng.choice(topup)
                elif fresh and left >= MIN_ENTRY:
                    day = rng.choice(fresh)
                else:
                    break  # shortfall: reported by the caller
                want = min(left, room(p, day))
            entries[(p, day)] += want
            day_total[day] += want
            left -= want
    # room() reads the defaultdict, which creates zero keys: never turn those into rows.
    return {key: units for key, units in entries.items() if units}


def _allocate_month(
    seed: float,
    targets: dict[str, int],
    members: dict[str, tuple[str, ...]],
    days: list[dt.date],
    day_limit: int,
    exclusive_first: bool,
) -> dict[tuple[str, str, dt.date], int]:
    """(project, email, day) -> units for one month."""
    if not days:
        return {}
    rng = random.Random(seed)
    pairs = _split_by_member(rng, targets, members, len(days), day_limit, exclusive_first)
    per_person: dict[str, dict[str, int]] = defaultdict(dict)
    for (p, u), units in pairs.items():
        per_person[u][p] = units
    result: dict[tuple[str, str, dt.date], int] = {}
    for u in sorted(per_person):
        for (p, d), units in _spread_over_days(rng, per_person[u], days, day_limit).items():
            result[(p, u, d)] = units
    return result


def _placed(alloc: dict[tuple[str, str, dt.date], int], project: str) -> int:
    return sum(units for (p, _, _), units in alloc.items() if p == project)


# --- Seed --------------------------------------------------------------------------------------


def seed(db: Session, today_: dt.date) -> bool:
    """Insert the demo data. Returns False (and does nothing) if it is already there."""
    if db.scalar(select(User.id).where(User.email == "admin@demo.io")) is not None:
        logger.info("seed_skipped", extra={"reason": "admin@demo.io exists"})
        return False

    rng = random.Random(RNG_SEED)
    password_hash = bcrypt.hashpw(
        DEMO_PASSWORD.encode(), bcrypt.gensalt(rounds=BCRYPT_COST)
    ).decode()  # hashed once, reused for every user

    # Users: the admin creates itself; everyone else is created by the admin.
    users: dict[str, User] = {}
    admin = User(
        email="admin@demo.io", name="Ava Admin", role=Role.ADMIN, password_hash=password_hash
    )
    db.add(admin)
    db.flush()
    admin.created_by_id = admin.updated_by_id = admin.id
    users[admin.email] = admin
    for su in USERS:
        if su.email in users:
            continue
        user = User(
            email=su.email,
            name=su.name,
            role=su.role,
            password_hash=password_hash,
            is_active=su.is_active,
            created_by_id=admin.id,
            updated_by_id=admin.id,
        )
        db.add(user)
        users[su.email] = user
    db.flush()

    # Projects and memberships, created by the project's creator.
    projects: dict[str, Project] = {}
    for sp in PROJECTS:
        creator = users[sp.created_by].id
        project = Project(
            name=sp.name,
            client_name=sp.client,
            monthly_hour_cap=Decimal(sp.cap),
            manager_id=users[sp.manager].id,
            is_active=sp.is_active,
            created_by_id=creator,
            updated_by_id=creator,
        )
        db.add(project)
        projects[sp.name] = project
    db.flush()
    for sp in PROJECTS:
        creator = users[sp.created_by].id
        for email in sp.members:
            db.add(
                ProjectMember(
                    project_id=projects[sp.name].id,
                    user_id=users[email].id,
                    created_by_id=creator,
                    updated_by_id=creator,
                )
            )

    # Time entries, month by month.
    active = [sp for sp in PROJECTS if sp.current_pct is not None]
    members = {sp.name: sp.members for sp in active}
    months = _months(HISTORY_START, today_)
    past = months[:-1]
    over_cap_month = {sp.name: rng.choice(past) if past else None for sp in active}

    entries = 0
    current_used: dict[str, int] = {}
    for year, month in months:
        is_current = (year, month) == months[-1]
        targets = {}
        for sp in active:
            if is_current:
                pct = sp.current_pct or 0.0
            elif over_cap_month[sp.name] == (year, month):
                pct = rng.uniform(*OVER_CAP_PCT)
            else:
                pct = rng.uniform(*PAST_PCT)
            targets[sp.name] = round(sp.cap * pct * 4)

        days = _weekdays(year, month, HISTORY_START, today_)
        # Try a balanced split, then exclusive-members-first; only the current month may then
        # raise the daily limit to 12 h. Same month seed for every attempt: still deterministic.
        month_seed = rng.random()
        attempts = [(DAY_LIMIT, False), (DAY_LIMIT, True)]
        if is_current:
            attempts.append((DAY_LIMIT_FALLBACK, True))
        for day_limit, exclusive_first in attempts:
            alloc = _allocate_month(month_seed, targets, members, days, day_limit, exclusive_first)
            if all(_placed(alloc, p) >= t for p, t in targets.items()):
                break
        if day_limit == DAY_LIMIT_FALLBACK:
            logger.warning("seed_day_limit_raised", extra={"day_limit_h": DAY_LIMIT_FALLBACK / 4})
        for p, t in targets.items():
            if _placed(alloc, p) < t:
                logger.warning(
                    "seed_target_shortfall",
                    extra={
                        "project": p,
                        "month": f"{year}-{month:02d}",
                        "short_h": (t - _placed(alloc, p)) / 4,
                    },
                )

        for (p, email, day), units in alloc.items():
            note = None if rng.random() < NOTE_LESS_SHARE else rng.choice(NOTES)
            user_id = users[email].id
            db.add(
                TimeEntry(
                    project_id=projects[p].id,
                    user_id=user_id,
                    date=day,
                    hours=units * QUARTER,
                    note=note,
                    created_by_id=user_id,  # people log their own time
                    updated_by_id=user_id,
                )
            )
            entries += 1
        if is_current:
            current_used = {p: _placed(alloc, p) for p in targets}

    db.commit()

    for sp in active:
        used = Decimal(current_used.get(sp.name, 0)) * QUARTER
        logger.info(
            "seed_project_month",
            extra={
                "project": sp.name,
                "month_used_hours": float(used),
                "cap": sp.cap,
                "pct": round(float(used / sp.cap), 4),
                "target_pct": sp.current_pct,
            },
        )
    logger.info(
        "seed_done",
        extra={"users": len(users), "projects": len(projects), "time_entries": entries},
    )
    return True


def main() -> None:
    settings = get_settings()
    setup_logging(settings.LOG_LEVEL, settings.LOG_FORMAT)
    with SessionLocal() as db:
        seed(db, today())


if __name__ == "__main__":
    main()
