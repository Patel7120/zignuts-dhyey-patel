"""POST /projects/{id}/time-entries: time.log AND an active membership of this project.
No future dates (today in APP_TIMEZONE)."""

import logging
import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, selectinload

from app.access.permissions import Perm, require
from app.access.scope import get_scoped_project_or_404, is_project_member, scoped_time_entries
from app.core.clock import today
from app.models import TimeEntry, User
from app.schemas.time_entry import TimeEntryIn, TimeEntryOut

logger = logging.getLogger("app.commands")
authz_logger = logging.getLogger("app.authz")

NOT_A_MEMBER = "Only members of this project can log time on it"
FUTURE_DATE = "Date cannot be in the future"


def handle(db: Session, user: User, project_id: uuid.UUID, payload: TimeEntryIn) -> TimeEntryOut:
    project = get_scoped_project_or_404(db, user, project_id)  # 404 wins over 403
    require(db, user, Perm.TIME_LOG, project.id)
    if not is_project_member(db, user, project):
        authz_logger.warning(
            "forbidden",
            extra={
                "user_id": str(user.id),
                "role": user.role,
                "action": Perm.TIME_LOG.value,
                "project_id": str(project.id),
                "reason": "not_member",
            },
        )
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=NOT_A_MEMBER)

    if payload.date > today():
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=FUTURE_DATE)

    entry = TimeEntry(
        project_id=project.id,
        user_id=user.id,
        date=payload.date,
        hours=payload.hours,
        note=payload.note or None,
        created_by_id=user.id,
        updated_by_id=user.id,
    )
    db.add(entry)
    db.commit()

    logger.info(
        "time_logged",
        extra={"user_id": str(user.id), "project_id": str(project.id), "entry_id": str(entry.id)},
    )
    # Read back through scope (never a bare select(TimeEntry) outside access/scope.py).
    saved = db.scalars(
        scoped_time_entries(user)
        .where(TimeEntry.id == entry.id)
        .options(selectinload(TimeEntry.user))
    ).one()
    return TimeEntryOut.model_validate(saved)
