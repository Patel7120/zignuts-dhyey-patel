"""GET /projects/{id}/time-entries?month=YYYY-MM (default: current month in APP_TIMEZONE)."""

import datetime as dt
import uuid

from sqlalchemy.orm import Session, selectinload

from app.access.scope import get_scoped_project_or_404, scoped_time_entries
from app.core.clock import today
from app.domain.budget import month_bounds
from app.models import TimeEntry, User
from app.schemas.time_entry import TimeEntryOut


def handle(db: Session, user: User, project_id: uuid.UUID, month: str | None) -> list[TimeEntryOut]:
    project = get_scoped_project_or_404(db, user, project_id)
    anchor = dt.date(int(month[:4]), int(month[5:7]), 1) if month else today()
    start, end = month_bounds(anchor)
    entries = db.scalars(
        scoped_time_entries(user)
        .where(TimeEntry.project_id == project.id, TimeEntry.date >= start, TimeEntry.date < end)
        .options(selectinload(TimeEntry.user))
        .order_by(TimeEntry.date.desc(), TimeEntry.created_at.desc())
    )
    return [TimeEntryOut.model_validate(entry) for entry in entries]
