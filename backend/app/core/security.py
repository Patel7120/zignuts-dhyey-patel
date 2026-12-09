"""Password hashing and access tokens. SECURITY-CRITICAL: reviewed line by line.

- Passwords: bcrypt, cost 12. Hashes and plaintext are never logged or returned.
- Tokens: PyJWT, HS256 pinned on decode, 8 h expiry. The token only identifies the user:
  decode_token returns the user id and nothing else, so no caller can act on the `role` claim.
"""

import datetime as dt
import uuid
from functools import lru_cache

import bcrypt
import jwt

from app.core.config import get_settings

BCRYPT_COST = 12
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_TTL = dt.timedelta(hours=8)
ACCESS_TOKEN_COOKIE = "access_token"  # noqa: S105 - the cookie's name, not a secret


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=BCRYPT_COST)).decode()


def verify_password(password: str, password_hash: str) -> bool:
    """Constant-time check. Any malformed input (e.g. a password over bcrypt's 72-byte limit
    or a corrupt hash) is a failed check, never an exception."""
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:
        return False


@lru_cache
def dummy_password_hash() -> str:
    """A real cost-12 hash of a random value. Login verifies against it when the email is
    unknown, so unknown emails take as long as wrong passwords (no user enumeration by timing)."""
    return hash_password(uuid.uuid4().hex)


def create_access_token(user_id: uuid.UUID, role: str, now: dt.datetime | None = None) -> str:
    issued = now or dt.datetime.now(dt.UTC)
    payload = {
        "sub": str(user_id),
        "role": role,  # informational only: authorisation always reloads the user from the DB
        "iat": issued,
        "exp": issued + ACCESS_TOKEN_TTL,
    }
    secret = get_settings().JWT_SECRET.get_secret_value()
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> uuid.UUID | None:
    """The user id from a valid, unexpired token, or None. Never raises on bad input."""
    secret = get_settings().JWT_SECRET.get_secret_value()
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=[JWT_ALGORITHM],  # pinned: rejects "none" and any other algorithm
            options={"require": ["sub", "exp", "iat"]},
        )
        return uuid.UUID(str(claims["sub"]))
    except (jwt.InvalidTokenError, ValueError):
        return None
