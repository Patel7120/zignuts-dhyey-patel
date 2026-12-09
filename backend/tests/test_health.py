"""Smoke tests for the scaffold: /health, request ids and the generic 500 handler. No DB needed."""

import re

from fastapi.testclient import TestClient

from app.main import app, create_app


def test_health_ok() -> None:
    res = TestClient(app).get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_request_id_generated_when_missing() -> None:
    res = TestClient(app).get("/health")
    assert re.fullmatch(r"[0-9a-f]{32}", res.headers["X-Request-ID"])


def test_sane_request_id_is_echoed() -> None:
    res = TestClient(app).get("/health", headers={"X-Request-ID": "abc-123"})
    assert res.headers["X-Request-ID"] == "abc-123"


def test_insane_request_id_is_replaced() -> None:
    res = TestClient(app).get("/health", headers={"X-Request-ID": "bad id;drop" + "x" * 80})
    assert re.fullmatch(r"[0-9a-f]{32}", res.headers["X-Request-ID"])


def test_unhandled_error_returns_generic_500() -> None:
    failing = create_app()

    @failing.get("/boom")
    def boom() -> None:
        raise RuntimeError("secret internal detail")

    res = TestClient(failing).get("/boom", headers={"X-Request-ID": "req-500"})
    assert res.status_code == 500
    assert res.json() == {"detail": "Internal server error", "request_id": "req-500"}
    assert "secret internal detail" not in res.text
    assert res.headers["X-Request-ID"] == "req-500"
