import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.models import Role

NO_NUL = r"^[^\x00]*$"  # NUL bytes -> 422, never a 500 from the database


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=320, pattern=NO_NUL)
    password: str = Field(min_length=1, max_length=128, pattern=NO_NUL)


class UserOut(BaseModel):
    """Public view of a user. Never add password_hash here."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    name: str
    role: Role


class MeOut(UserOut):
    """The caller, plus the permission codes they currently hold (sorted)."""

    permissions: list[str]
