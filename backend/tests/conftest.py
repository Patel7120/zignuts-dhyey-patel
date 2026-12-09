"""Test harness: real Postgres (TEST_DATABASE_URL), each test inside a rolled-back transaction.

Does NOT use the demo seed: it builds its own minimal fixtures.
"""

import os
from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.orm import Session

from app.core.deps import get_db
from app.core.security import ACCESS_TOKEN_COOKIE, create_access_token, hash_password
from app.main import app
from app.models import Base, Role, User

TEST_PASSWORD = "Passw0rd!"


def _install_roles(conn: Connection) -> None:
    """Minimal reference data for users.role -> roles.code.
    Phase 4 replaces this with app.access.permissions.install_reference_data(db)."""
    for code in Role:
        conn.execute(
            text("INSERT INTO roles (id, code, name) VALUES (gen_random_uuid(), :code, :code)"),
            {"code": code.value},
        )


@pytest.fixture(scope="session")
def connection() -> Iterator[Connection]:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.exit("TEST_DATABASE_URL is not set: tests need the Postgres test database.")
    engine = create_engine(url, hide_parameters=True)
    with engine.connect() as conn:
        Base.metadata.drop_all(conn)
        Base.metadata.create_all(conn)
        _install_roles(conn)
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
