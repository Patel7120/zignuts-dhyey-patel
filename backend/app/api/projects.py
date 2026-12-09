import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.commands import add_member, assign_manager, create_project, log_time
from app.core.deps import get_current_user, get_db
from app.models import User
from app.queries import list_projects, list_time_entries, project_detail
from app.schemas.project import (
    AddMemberIn,
    AssignManagerIn,
    ProjectDetail,
    ProjectIn,
    ProjectSummary,
)
from app.schemas.time_entry import TimeEntryIn, TimeEntryOut

router = APIRouter(prefix="/projects", tags=["projects"])

MONTH_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"


@router.get("", response_model=list[ProjectSummary])
def list_projects_route(
    db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> list[ProjectSummary]:
    return list_projects.handle(db, user)


@router.post("", response_model=ProjectSummary, status_code=status.HTTP_201_CREATED)
def create_project_route(
    payload: ProjectIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> ProjectSummary:
    return create_project.handle(db, user, payload)


@router.get("/{project_id}", response_model=ProjectDetail)
def project_detail_route(
    project_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> ProjectDetail:
    return project_detail.handle(db, user, project_id)


@router.put("/{project_id}/manager", response_model=ProjectDetail)
def assign_manager_route(
    project_id: uuid.UUID,
    payload: AssignManagerIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProjectDetail:
    return assign_manager.handle(db, user, project_id, payload)


@router.post("/{project_id}/members", response_model=ProjectDetail)
def add_member_route(
    project_id: uuid.UUID,
    payload: AddMemberIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProjectDetail:
    return add_member.handle(db, user, project_id, payload)


@router.get("/{project_id}/time-entries", response_model=list[TimeEntryOut])
def list_time_entries_route(
    project_id: uuid.UUID,
    month: Annotated[str | None, Query(pattern=MONTH_PATTERN)] = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[TimeEntryOut]:
    return list_time_entries.handle(db, user, project_id, month)


@router.post(
    "/{project_id}/time-entries", response_model=TimeEntryOut, status_code=status.HTTP_201_CREATED
)
def log_time_route(
    project_id: uuid.UUID,
    payload: TimeEntryIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> TimeEntryOut:
    return log_time.handle(db, user, project_id, payload)
