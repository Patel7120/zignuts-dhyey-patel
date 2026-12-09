import datetime as dt
import uuid

from pydantic import BaseModel, ConfigDict

from app.schemas.auth import UserOut
from app.schemas.common import HoursIn, HoursOut, NoteIn


class TimeEntryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date: dt.date
    hours: HoursIn
    note: NoteIn | None = None


class TimeEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    user: UserOut
    date: dt.date
    hours: HoursOut
    note: str | None
