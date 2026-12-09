from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db
from app.models import User
from app.queries import ask_assistant
from app.schemas.assistant import AskIn, AskOut

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/ask", response_model=AskOut)
def ask_route(
    payload: AskIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> AskOut:
    return ask_assistant.handle(db, user, payload)
