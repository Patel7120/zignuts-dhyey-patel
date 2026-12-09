"""GET /users?role=PM|MEMBER: gated by user.list (ADMIN, PM); active users only."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from app.models import Role, User

ClientAs = Callable[[User], TestClient]


@pytest.fixture
def everyone(
    make_user: Callable[..., User], admin: User, pm_a: User, pm_b: User, member: User
) -> dict[str, User]:
    gone = make_user("gone@test.io", Role.MEMBER, is_active=False)
    gone_pm = make_user("gone.pm@test.io", Role.PM, is_active=False)
    return {
        "admin": admin,
        "pm_a": pm_a,
        "pm_b": pm_b,
        "member": member,
        "gone": gone,
        "gone_pm": gone_pm,
    }


def _ids(res) -> set[str]:  # type: ignore[no-untyped-def]
    assert res.status_code == 200, res.text
    return {u["id"] for u in res.json()}


@pytest.mark.parametrize("who", ["admin", "pm_a"])
def test_admin_and_pm_list_active_users(
    client_as: ClientAs, everyone: dict[str, User], who: str
) -> None:
    res = client_as(everyone[who]).get("/users")
    active = {str(everyone[k].id) for k in ("admin", "pm_a", "pm_b", "member")}
    assert _ids(res) == active


def test_user_shape(client_as: ClientAs, admin: User, member: User) -> None:
    res = client_as(admin).get("/users", params={"role": "MEMBER"})
    assert res.json() == [
        {"id": str(member.id), "email": member.email, "name": member.name, "role": "MEMBER"}
    ]


def test_filter_by_pm(client_as: ClientAs, everyone: dict[str, User]) -> None:
    res = client_as(everyone["admin"]).get("/users", params={"role": "PM"})
    assert _ids(res) == {str(everyone["pm_a"].id), str(everyone["pm_b"].id)}
    assert {u["role"] for u in res.json()} == {"PM"}


def test_filter_by_member(client_as: ClientAs, everyone: dict[str, User]) -> None:
    res = client_as(everyone["pm_a"]).get("/users", params={"role": "MEMBER"})
    assert _ids(res) == {str(everyone["member"].id)}


def test_member_is_403(client_as: ClientAs, member: User) -> None:
    assert client_as(member).get("/users").status_code == 403


def test_anonymous_is_401(anon_client: TestClient) -> None:
    assert anon_client.get("/users").status_code == 401


@pytest.mark.parametrize("role", ["ADMIN", "pm", "OWNER", ""])
def test_bad_role_filter_is_422(client_as: ClientAs, admin: User, role: str) -> None:
    assert client_as(admin).get("/users", params={"role": role}).status_code == 422


def test_no_password_hash(
    client_as: ClientAs, everyone: dict[str, User], password_hash: str
) -> None:
    body = client_as(everyone["admin"]).get("/users").text
    assert "password_hash" not in body and password_hash not in body
