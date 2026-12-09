# Logging rules

Standard library `logging` only. Configured once in `app/core/logging.py`, called at startup.

## Format
- One JSON object per line on **stdout** (suits Docker and any log collector).
- Fields on every line: `ts` (ISO-8601 UTC), `level`, `logger`, `msg`, `request_id` (or null).
  Extra context goes in as keyword fields via `extra={...}` (e.g. `user_id`, `project_id`).
- `LOG_LEVEL` (default `INFO`) and `LOG_FORMAT` (`json` | `console`, default `json`) come from settings.
  `console` is a readable one-line format for local debugging only.
- uvicorn's loggers (`uvicorn`, `uvicorn.error`) use the same handler and format.
  Disable `uvicorn.access`: our middleware writes the access line instead.

## Request id — `app/core/middleware.py`
- Reuse an incoming `X-Request-ID` header if it is a sane value (≤ 64 chars, `[A-Za-z0-9-]`),
  otherwise generate a uuid4 hex.
- Store it in a `contextvars.ContextVar` so a logging filter adds it to every line.
- Echo it back in the `X-Request-ID` response header.

## Access log
- Exactly one line per request, logger `app.access`, level INFO:
  `msg="request"`, `method`, `path`, `status`, `duration_ms`, `user_id` (if authenticated).
- Skip `/health` to keep the logs readable.

## Errors
- A global exception handler catches anything unhandled: `logger.exception(...)` with the request id,
  then returns **500** `{"detail": "Internal server error", "request_id": "<id>"}`. No stack trace,
  exception text or SQL in the response.
- `HTTPException` and validation errors are not "unhandled": FastAPI's handlers return them as usual.

## What to log
- Command executed: INFO, logger `app.commands`, e.g. `msg="time_logged"` with `user_id`,
  `project_id`, `entry_id`.
- Out-of-scope (404 from scope) and forbidden (403) attempts: WARNING with `user_id`, `role`,
  `project_id` / action.
- Failed login: WARNING `msg="login_failed"` — no email, no password.
- Assistant: `user_id`, `question_chars`, `projects_in_context`, `latency_ms`.

## Never log
Passwords, password hashes, JWTs or cookies, `Authorization` headers, `.env` values,
assistant question text or context, time-entry notes, full request bodies.
