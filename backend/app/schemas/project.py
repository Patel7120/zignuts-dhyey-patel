import uuid

from pydantic import BaseModel, ConfigDict

from app.domain.budget import BudgetStatus
from app.schemas.auth import UserOut
from app.schemas.common import CapIn, HoursOut, NameIn, RatioOut


class ProjectIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: NameIn
    client_name: NameIn
    monthly_hour_cap: CapIn


class AssignManagerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: uuid.UUID


class AddMemberIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: uuid.UUID


class ProjectSummary(BaseModel):
    id: uuid.UUID
    name: str
    client_name: str
    monthly_hour_cap: HoursOut
    manager: UserOut | None
    month_used_hours: HoursOut
    month_pct: RatioOut
    status: BudgetStatus


class ProjectDetail(ProjectSummary):
    members: list[UserOut]
