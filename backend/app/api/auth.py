from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.commands import login
from app.core.config import get_settings
from app.core.deps import get_current_user, get_db
from app.core.security import ACCESS_TOKEN_COOKIE, ACCESS_TOKEN_TTL
from app.models import User
from app.queries import me
from app.schemas.auth import LoginIn, MeOut, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=UserOut)
def login_route(payload: LoginIn, response: Response, db: Session = Depends(get_db)) -> UserOut:
    result = login.handle(db, payload)
    response.set_cookie(
        ACCESS_TOKEN_COOKIE,
        result.token,
        max_age=int(ACCESS_TOKEN_TTL.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=get_settings().COOKIE_SECURE,
        path="/",
    )
    return result.user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def logout_route(_: User = Depends(get_current_user)) -> Response:
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(
        ACCESS_TOKEN_COOKIE,
        httponly=True,
        samesite="lax",
        secure=get_settings().COOKIE_SECURE,
        path="/",
    )
    return response


@router.get("/me", response_model=MeOut)
def me_route(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> MeOut:
    return me.handle(db, user)
