"""Auth: login / logout / me, token handling, no user enumeration, no secrets in responses."""

import datetime as dt
import logging
import time
import uuid
from collections.abc import Callable

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.commands import login as login_command
from app.core.config import get_settings
from app.core.security import create_access_token
from app.models import Role, User
from tests.conftest import TEST_PASSWORD

INVALID = {"detail": "Invalid email or password"}


def _login(client: TestClient, email: str, password: str = TEST_PASSWORD):  # type: ignore[no-untyped-def]
    return client.post("/auth/login", json={"email": email, "password": password})


# --- POST /auth/login --------------------------------------------------------------------------


def test_login_ok_sets_httponly_lax_cookie(client: TestClient, member: User) -> None:
    res = _login(client, member.email)
    assert res.status_code == 200
    assert res.json() == {
        "id": str(member.id),
        "email": member.email,
        "name": member.name,
        "role": "MEMBER",
    }
    cookie = res.headers["set-cookie"]
    assert cookie.startswith("access_token=")
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    assert "Path=/" in cookie
    assert "Max-Age=28800" in cookie  # 8 h
    assert ("Secure" in cookie) is get_settings().COOKIE_SECURE


def test_login_email_is_trimmed_and_case_insensitive(client: TestClient, member: User) -> None:
    assert _login(client, "  MEMBER@Test.IO ").status_code == 200


@pytest.mark.parametrize("case", ["unknown_email", "wrong_password", "inactive_user"])
def test_login_failures_are_indistinguishable(
    case: str, client: TestClient, make_user: Callable[..., User], member: User
) -> None:
    inactive = make_user("gone@test.io", Role.MEMBER, is_active=False)
    email, password = {
        "unknown_email": ("nobody@test.io", TEST_PASSWORD),
        "wrong_password": (member.email, "not-the-password"),
        "inactive_user": (inactive.email, TEST_PASSWORD),  # correct password, still 401
    }[case]
    res = _login(client, email, password)
    assert res.status_code == 401
    assert res.json() == INVALID
    assert "set-cookie" not in res.headers


@pytest.mark.parametrize("email", ["nobody@test.io", "member@test.io", "gone@test.io"])
def test_every_login_attempt_costs_exactly_one_bcrypt_check(
    email: str,
    client: TestClient,
    make_user: Callable[..., User],
    member: User,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Similar timing: unknown email, wrong password and inactive user each do one bcrypt check."""
    make_user("gone@test.io", Role.MEMBER, is_active=False)
    calls: list[str] = []
    real = login_command.verify_password

    def spy(password: str, password_hash: str) -> bool:
        calls.append(password_hash[:7])
        return real(password, password_hash)

    monkeypatch.setattr(login_command, "verify_password", spy)
    _login(client, email, "wrong")
    assert calls == ["$2b$12$"]


def test_unknown_email_takes_about_as_long_as_wrong_password(
    client: TestClient, member: User
) -> None:
    def timed(email: str) -> float:
        start = time.perf_counter()
        _login(client, email, "wrong")
        return time.perf_counter() - start

    unknown = min(timed("nobody@test.io") for _ in range(3))
    wrong = min(timed(member.email) for _ in range(3))
    assert 0.5 < unknown / wrong < 2.0


def test_failed_login_is_logged_without_email_or_password(
    client: TestClient, member: User, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="app.commands"):
        _login(client, member.email, "s3cret-guess")
    assert any(r.getMessage() == "login_failed" for r in caplog.records)
    assert member.email not in caplog.text
    assert "s3cret-guess" not in caplog.text


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"email": "member@test.io"},
        {"password": TEST_PASSWORD},
        {"email": "member\x00@test.io", "password": TEST_PASSWORD},
        {"email": "member@test.io", "password": "Pass\x00word"},
        {"email": "member@test.io", "password": ""},
    ],
)
def test_login_invalid_input_is_422(client: TestClient, member: User, body: dict[str, str]) -> None:
    assert client.post("/auth/login", json=body).status_code == 422


def test_cookie_from_login_authenticates_me(client: TestClient, member: User) -> None:
    _login(client, member.email)  # TestClient keeps the cookie
    res = client.get("/auth/me")
    assert res.status_code == 200
    assert res.json()["email"] == member.email


# --- GET /auth/me --------------------------------------------------------------------------------


def test_me_without_token_is_401(client: TestClient) -> None:
    res = client.get("/auth/me")
    assert res.status_code == 401
    assert res.json() == {"detail": "Not authenticated"}


def test_me_with_cookie(client_as: Callable[[User], TestClient], pm_a: User) -> None:
    res = client_as(pm_a).get("/auth/me")
    assert res.status_code == 200
    assert res.json() == {
        "id": str(pm_a.id),
        "email": pm_a.email,
        "name": pm_a.name,
        "role": "PM",
        "permissions": [  # MeOut: the caller's own permissions, sorted
            "assistant.ask",
            "project.add_member.managed",
            "project.be_manager",
            "project.create",
            "time.log",
            "user.list",
        ],
    }


def test_me_with_bearer_header(client: TestClient, admin: User) -> None:
    token = create_access_token(admin.id, admin.role)
    res = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert res.json()["role"] == "ADMIN"


def test_role_claim_is_ignored_role_comes_from_db(client: TestClient, member: User) -> None:
    forged_role = create_access_token(member.id, "ADMIN")  # validly signed, wrong role claim
    res = client.get("/auth/me", headers={"Authorization": f"Bearer {forged_role}"})
    assert res.status_code == 200
    assert res.json()["role"] == "MEMBER"


def _bearer(client: TestClient, token: str) -> int:
    return client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code


def test_expired_token_is_401(client: TestClient, member: User) -> None:
    old = dt.datetime.now(dt.UTC) - dt.timedelta(hours=8, minutes=1)
    assert _bearer(client, create_access_token(member.id, member.role, now=old)) == 401


def test_alg_none_token_is_401(client: TestClient, member: User) -> None:
    now = int(time.time())
    claims = {"sub": str(member.id), "role": "ADMIN", "iat": now, "exp": now + 600}
    token = jwt.encode(claims, key=None, algorithm="none")
    assert _bearer(client, token) == 401


def test_token_signed_with_another_secret_is_401(client: TestClient, member: User) -> None:
    now = int(time.time())
    claims = {"sub": str(member.id), "iat": now, "exp": now + 600}
    assert _bearer(client, jwt.encode(claims, "x" * 40, algorithm="HS256")) == 401


def test_garbage_token_is_401(client: TestClient) -> None:
    assert _bearer(client, "not-a-token") == 401


def test_token_for_unknown_user_is_401(client: TestClient) -> None:
    assert _bearer(client, create_access_token(uuid.uuid4(), "ADMIN")) == 401


def test_deactivated_user_is_401_on_next_request(
    client_as: Callable[[User], TestClient], member: User, db: Session
) -> None:
    c = client_as(member)
    assert c.get("/auth/me").status_code == 200
    member.is_active = False
    db.flush()
    assert c.get("/auth/me").status_code == 401


def test_access_log_carries_user_id(
    client_as: Callable[[User], TestClient], member: User, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="app.access"):
        client_as(member).get("/auth/me")
    lines = [r for r in caplog.records if r.name == "app.access" and r.getMessage() == "request"]
    assert lines and getattr(lines[-1], "user_id", None) == str(member.id)


# --- POST /auth/logout ------------------------------------------------------------------------


def test_logout_without_token_is_401(client: TestClient) -> None:
    assert client.post("/auth/logout").status_code == 401


def test_logout_clears_cookie(client: TestClient, member: User) -> None:
    _login(client, member.email)
    res = client.post("/auth/logout")
    assert res.status_code == 204
    cookie = res.headers["set-cookie"]
    assert cookie.startswith('access_token=""') or cookie.startswith("access_token=;")
    assert "Max-Age=0" in cookie
    assert "HttpOnly" in cookie
    assert client.get("/auth/me").status_code == 401


# --- No secrets in any response ---------------------------------------------------------------


def test_no_password_hash_in_any_auth_response(
    client: TestClient, member: User, password_hash: str
) -> None:
    bodies = [
        _login(client, member.email).text,
        client.get("/auth/me").text,
        _login(client, member.email, "wrong").text,
    ]
    for body in bodies:
        assert "password_hash" not in body
        assert password_hash not in body
        assert "$2b$" not in body


# --- Password hashing ---------------------------------------------------------------------------


def test_password_hash_is_bcrypt_cost_12_and_not_plaintext(password_hash: str) -> None:
    assert password_hash.startswith("$2b$12$")
    assert password_hash != TEST_PASSWORD
    assert TEST_PASSWORD not in password_hash


def test_stored_hash_is_bcrypt(db: Session, member: User) -> None:
    db.refresh(member)
    assert member.password_hash.startswith("$2b$")
    assert member.password_hash != TEST_PASSWORD
