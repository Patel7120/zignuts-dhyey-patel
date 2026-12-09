"""Request id, access log line and last-resort 500 handler.

Pure ASGI (not BaseHTTPMiddleware), so the request-id contextvar stays intact.
"""

import logging
import re
import time
import uuid

from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.logging import request_id_var

_SANE_REQUEST_ID = re.compile(r"^[A-Za-z0-9-]{1,64}$")
_SKIP_ACCESS_LOG = {"/health"}

access_logger = logging.getLogger("app.access")
error_logger = logging.getLogger("app.errors")


def _request_id_from(scope: Scope) -> str:
    for key, value in scope.get("headers", []):
        if key == b"x-request-id":
            candidate: str = value.decode("latin-1")
            if _SANE_REQUEST_ID.match(candidate):
                return candidate
            break
    return uuid.uuid4().hex


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = _request_id_from(scope)
        token = request_id_var.set(request_id)
        start = time.perf_counter()
        status = 500
        response_started = False

        async def send_wrapper(message: Message) -> None:
            nonlocal status, response_started
            if message["type"] == "http.response.start":
                status = message["status"]
                response_started = True
                MutableHeaders(scope=message)["X-Request-ID"] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception:
            # Anything unhandled: log it with the request id, answer a generic 500.
            # No stack trace, exception text or SQL ever reaches the client.
            error_logger.exception(
                "unhandled_exception", extra={"method": scope["method"], "path": scope["path"]}
            )
            status = 500
            if not response_started:
                response = JSONResponse(
                    {"detail": "Internal server error", "request_id": request_id},
                    status_code=500,
                    headers={"X-Request-ID": request_id},
                )
                await response(scope, receive, send)
        finally:
            if scope["path"] not in _SKIP_ACCESS_LOG:
                state = scope.get("state") or {}
                access_logger.info(
                    "request",
                    extra={
                        "method": scope["method"],
                        "path": scope["path"],
                        "status": status,
                        "duration_ms": round((time.perf_counter() - start) * 1000, 2),
                        "user_id": state.get("user_id"),
                    },
                )
            request_id_var.reset(token)
