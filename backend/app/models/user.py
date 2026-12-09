from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class User(BaseModel):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(320), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    password_hash: Mapped[str] = mapped_column(String(255))
    # FK to roles.code. use_alter: roles also points back at users (created_by_id / updated_by_id),
    # so this constraint is added after both tables exist. Values are app.models.rbac.Role codes.
    role: Mapped[str] = mapped_column(String(20), ForeignKey("roles.code", use_alter=True))
