import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel
from app.models.user import User


class Project(BaseModel):
    __tablename__ = "projects"
    __table_args__ = (CheckConstraint("monthly_hour_cap > 0", name="monthly_hour_cap_positive"),)

    name: Mapped[str] = mapped_column(String(200))
    client_name: Mapped[str] = mapped_column(String(200))
    monthly_hour_cap: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    manager_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )

    manager: Mapped[User | None] = relationship(foreign_keys=[manager_id])
    # Read-only and active rows only, so soft-deleted members/entries never leak through
    # the relationship. Commands insert ProjectMember / TimeEntry rows directly.
    members: Mapped[list["ProjectMember"]] = relationship(
        primaryjoin="and_(ProjectMember.project_id == Project.id, ProjectMember.is_active)",
        viewonly=True,
    )
    entries: Mapped[list["TimeEntry"]] = relationship(
        primaryjoin="and_(TimeEntry.project_id == Project.id, TimeEntry.is_active)",
        viewonly=True,
    )


class ProjectMember(BaseModel):
    __tablename__ = "project_members"
    __table_args__ = (UniqueConstraint("project_id", "user_id"),)

    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id"))
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))

    project: Mapped[Project] = relationship(foreign_keys=[project_id])
    user: Mapped[User] = relationship(foreign_keys=[user_id])


class TimeEntry(BaseModel):
    __tablename__ = "time_entries"
    __table_args__ = (
        CheckConstraint("hours > 0 AND hours <= 24", name="hours_range"),
        Index("ix_time_entries_project_date", "project_id", "date"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id"))
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    date: Mapped[dt.date] = mapped_column(Date)
    hours: Mapped[Decimal] = mapped_column(Numeric(4, 2))
    note: Mapped[str | None] = mapped_column(Text)

    project: Mapped[Project] = relationship(foreign_keys=[project_id])
    user: Mapped[User] = relationship(foreign_keys=[user_id])
