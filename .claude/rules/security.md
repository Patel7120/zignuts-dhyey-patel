# Security rules

- Passwords: `bcrypt` with cost 12. Never log or return passwords or hashes.
- Every route declares a `response_model`; no schema may include `password_hash`.
- JWT: PyJWT, HS256, `sub` = user id, `role`, `exp` (8h). Decode with `algorithms=["HS256"]` pinned.
- The JWT only identifies the user: reload the user, role and permissions from the DB on every
  request; an inactive user is 401. Never trust the `role` claim for decisions.
- `JWT_SECRET` comes from settings; the app must fail to start if it's missing.
- Auth cookie `access_token`: `httponly=True`, `samesite="lax"`, `secure=settings.COOKIE_SECURE`.
  Also accept `Authorization: Bearer` for API/curl use.
- Login returns the same 401 message for unknown email and wrong password (no user enumeration).
- Validate all input with Pydantic: hours `condecimal(gt=0, le=24, decimal_places=2)`, dates as `date`.
  Free-text fields (names, notes) reject NUL bytes (`pattern=r"^[^\x00]*$"`) → 422, not a 500.
- `create_engine(..., hide_parameters=True)` so SQL errors never put user input in logs.
- Redirect targets from the query string (`?next=`) must be same-origin.
- Hours are `Decimal` / `NUMERIC`, never float.
- Secrets only via environment; never hardcode in code or docker-compose.
