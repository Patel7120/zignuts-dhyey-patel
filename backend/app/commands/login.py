"""POST /auth/login: check credentials, issue a token.

Unknown email, wrong password and inactive user all get the same 401 message and cost the
same one bcrypt check (the dummy hash stands in for a missing user), so neither the response
nor its timing reveals whether an account exists.
"""

import logging
from dataclasses import dataclass

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, dummy_password_hash, verify_password
from app.models import User
from app.schemas.auth import LoginIn, UserOut

logger = logging.getLogger("app.commands")

INVALID_CREDENTIALS = "Invalid email or password"


@dataclass(frozen=True)
class LoginResult:
    user: UserOut
    token: str


def handle(db: Session, payload: LoginIn) -> LoginResult:
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))

    password_hash = user.password_hash if user is not None else dummy_password_hash()
    password_ok = verify_password(payload.password, password_hash)

    if user is None or not user.is_active or not password_ok:
        logger.warning("login_failed")  # no email, no password
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=INVALID_CREDENTIALS)

    token = create_access_token(user.id, user.role)
    logger.info("user_logged_in", extra={"user_id": str(user.id)})
    return LoginResult(user=UserOut.model_validate(user), token=token)
