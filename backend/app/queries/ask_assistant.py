"""POST /assistant/ask: assistant.ask. The model only ever sees assistant_context(user).

Logs user_id, question_chars, projects_in_context and latency_ms. Never the question, the
context or the answer.
"""

import logging
import time

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.access.permissions import Perm, require
from app.models import User
from app.queries.assistant_context import assistant_context, to_prompt_json
from app.schemas.assistant import AskIn, AskOut
from app.services import llm

logger = logging.getLogger("app.assistant")

NOT_CONFIGURED = (
    "The assistant isn't available yet: it hasn't been set up with an AI provider key. "
    "Please ask an administrator to configure it."
)
PROVIDER_FAILED = "The assistant couldn't get an answer right now. Please try again in a moment."


def handle(db: Session, user: User, payload: AskIn) -> AskOut:
    require(db, user, Perm.ASSISTANT_ASK)
    if not llm.is_configured():
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=NOT_CONFIGURED)

    context = assistant_context(db, user)
    fields = {
        "user_id": str(user.id),
        "question_chars": len(payload.question),
        "projects_in_context": len(context["projects"]),
    }
    started = time.perf_counter()
    try:
        answer = llm.ask(payload.question, to_prompt_json(context))
    except llm.LLMNotConfiguredError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=NOT_CONFIGURED
        ) from None
    except Exception:
        latency_ms = round((time.perf_counter() - started) * 1000)
        logger.exception("assistant_provider_error", extra={**fields, "latency_ms": latency_ms})
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=PROVIDER_FAILED
        ) from None

    latency_ms = round((time.perf_counter() - started) * 1000)
    logger.info("assistant_answered", extra={**fields, "latency_ms": latency_ms})
    return AskOut(answer=answer)
