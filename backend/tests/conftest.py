"""Test harness: real Postgres (TEST_DATABASE_URL), each test inside a rolled-back transaction.

Does NOT use the demo seed: it builds its own minimal fixtures.
"""

import datetime as dt
import os
import sys
from collections.abc import Callable, Iterator
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, create_engine
from sqlalchemy.orm import Session

from app.access.permissions import install_reference_data
from app.core import clock
from app.core.deps import get_db
from app.core.security import ACCESS_TOKEN_COOKIE, create_access_token, hash_password
from app.main import app
from app.models import Base, Project, ProjectMember, Role, TimeEntry, User

TEST_PASSWORD = "Passw0rd!"

# "Today" for every test that uses fixed_today: mid-month, so the month has room on both sides.
FIXED_TODAY = dt.date(2026, 6, 15)


@pytest.fixture(scope="session")
def connection() -> Iterator[Connection]:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.exit("TEST_DATABASE_URL is not set: tests need the Postgres test database.")
    engine = create_engine(url, hide_parameters=True)
    with engine.connect() as conn:
        Base.metadata.drop_all(conn)
        Base.metadata.create_all(conn)
        # Roles, permissions and grants are reference data: needed before any user row.
        with Session(bind=conn) as setup:
            install_reference_data(setup)
        conn.commit()
        yield conn
    engine.dispose()


@pytest.fixture
def db(connection: Connection) -> Iterator[Session]:
    """A session whose commits become savepoints; everything is rolled back after the test."""
    outer = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        outer.rollback()


@pytest.fixture(scope="session")
def password_hash() -> str:
    return hash_password(TEST_PASSWORD)  # cost 12: hash once per run


@pytest.fixture
def make_user(db: Session, password_hash: str) -> Callable[..., User]:
    def _make(email: str, role: Role, *, name: str | None = None, is_active: bool = True) -> User:
        user = User(
            email=email,
            name=name or email.split("@")[0],
            role=role,
            password_hash=password_hash,
            is_active=is_active,
        )
        db.add(user)
        db.flush()
        return user

    return _make


@pytest.fixture
def admin(make_user: Callable[..., User]) -> User:
    return make_user("admin@test.io", Role.ADMIN)


@pytest.fixture
def pm_a(make_user: Callable[..., User]) -> User:
    return make_user("pm.a@test.io", Role.PM)


@pytest.fixture
def pm_b(make_user: Callable[..., User]) -> User:
    return make_user("pm.b@test.io", Role.PM)


@pytest.fixture
def member(make_user: Callable[..., User]) -> User:
    return make_user("member@test.io", Role.MEMBER)


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    """Anonymous client whose requests use the test transaction."""
    app.dependency_overrides[get_db] = lambda: db
    try:
        with TestClient(app) as c:
            yield c
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def client_as(db: Session) -> Iterator[Callable[[User], TestClient]]:
    """client_as(user) -> a TestClient logged in as `user` (auth cookie set)."""
    app.dependency_overrides[get_db] = lambda: db
    clients: list[TestClient] = []

    def _client_as(user: User) -> TestClient:
        c = TestClient(app)
        c.cookies.set(ACCESS_TOKEN_COOKIE, create_access_token(user.id, user.role))
        clients.append(c)
        return c

    try:
        yield _client_as
    finally:
        for c in clients:
            c.close()
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def anon_client(client: TestClient) -> TestClient:
    return client


@pytest.fixture
def member_b(make_user: Callable[..., User]) -> User:
    return make_user("member.b@test.io", Role.MEMBER)


# --- Projects ----------------------------------------------------------------------------------


@pytest.fixture
def make_project(db: Session) -> Callable[..., Project]:
    def _make(
        name: str,
        creator: User | None,
        *,
        manager: User | None = None,
        members: tuple[User, ...] = (),
        cap: Decimal | str | int = Decimal("100"),
        client_name: str = "Client",
        is_active: bool = True,
    ) -> Project:
        project = Project(
            name=name,
            client_name=client_name,
            monthly_hour_cap=Decimal(str(cap)),
            manager_id=manager.id if manager else None,
            created_by_id=creator.id if creator else None,
            updated_by_id=creator.id if creator else None,
            is_active=is_active,
        )
        db.add(project)
        db.flush()
        for user in members:
            db.add(ProjectMember(project_id=project.id, user_id=user.id))
        db.flush()
        db.expire(project)
        return project

    return _make


@pytest.fixture
def add_membership(db: Session) -> Callable[..., ProjectMember]:
    def _add(project: Project, user: User, *, is_active: bool = True) -> ProjectMember:
        row = ProjectMember(project_id=project.id, user_id=user.id, is_active=is_active)
        db.add(row)
        db.flush()
        db.expire(project)
        return row

    return _add


@pytest.fixture
def add_entry(db: Session) -> Callable[..., TimeEntry]:
    def _add(
        project: Project,
        user: User,
        date: dt.date,
        hours: Decimal | str | int,
        *,
        note: str | None = None,
        is_active: bool = True,
    ) -> TimeEntry:
        entry = TimeEntry(
            project_id=project.id,
            user_id=user.id,
            date=date,
            hours=Decimal(str(hours)),
            note=note,
            is_active=is_active,
            created_by_id=user.id,
            updated_by_id=user.id,
        )
        db.add(entry)
        db.flush()
        return entry

    return _add


@pytest.fixture
def project_a(make_project: Callable[..., Project], pm_a: User, member: User) -> Project:
    """Created and managed by pm_a; member assigned."""
    return make_project(
        "Project A", pm_a, manager=pm_a, members=(member,), cap=160, client_name="Acme"
    )


@pytest.fixture
def project_b(make_project: Callable[..., Project], pm_b: User) -> Project:
    """Created and managed by pm_b; no members."""
    return make_project("Project B", pm_b, manager=pm_b, cap=120, client_name="Globex")


# --- Clock -------------------------------------------------------------------------------------


@pytest.fixture
def fixed_today(monkeypatch: pytest.MonkeyPatch) -> dt.date:
    """Pin "today" to FIXED_TODAY in app.core.clock AND in every app module that did
    `from app.core.clock import today` (patching only the definition would miss those)."""
    real = clock.today

    def _today() -> dt.date:
        return FIXED_TODAY

    patched = []
    for name, module in list(sys.modules.items()):
        if (name == "app" or name.startswith("app.")) and getattr(module, "today", None) is real:
            monkeypatch.setattr(module, "today", _today)
            patched.append(name)
    # Guard: the known importers must have been found and patched.
    for expected in (
        "app.core.clock",
        "app.queries.project_views",
        "app.queries.list_time_entries",
        "app.commands.log_time",
    ):
        assert expected in patched, f"fixed_today did not patch {expected}"
    return FIXED_TODAY
