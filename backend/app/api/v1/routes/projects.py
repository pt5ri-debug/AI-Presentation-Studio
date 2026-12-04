"""Project CRUD, search, open and duplicate endpoints."""

from __future__ import annotations

from typing import Annotated

from app.api.deps import get_project_service
from app.domain.schemas.project import (
    Project,
    ProjectCreate,
    ProjectList,
    ProjectSort,
    ProjectUpdate,
)
from app.services.projects import ProjectService
from fastapi import APIRouter, Depends, Path, Query, Response, status

router = APIRouter(prefix="/projects", tags=["projects"])

ServiceDep = Annotated[ProjectService, Depends(get_project_service)]
ProjectId = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$", description="32 hex characters")]


@router.get("", response_model=ProjectList)
def list_projects(
    service: ServiceDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    search: Annotated[str | None, Query(max_length=200)] = None,
    sort: ProjectSort = "updated",
) -> ProjectList:
    return service.list(limit=limit, offset=offset, search=search, sort=sort)


@router.post("", response_model=Project, status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate, service: ServiceDep) -> Project:
    return service.create(payload)


@router.get("/{project_id}", response_model=Project)
def get_project(project_id: ProjectId, service: ServiceDep) -> Project:
    return service.get(project_id)


@router.put("/{project_id}", response_model=Project)
def update_project(project_id: ProjectId, payload: ProjectUpdate, service: ServiceDep) -> Project:
    return service.update(project_id, payload)


@router.post("/{project_id}/open", response_model=Project)
def open_project(project_id: ProjectId, service: ServiceDep) -> Project:
    """Record that the user opened the project and return the updated record."""
    return service.open(project_id)


@router.post(
    "/{project_id}/duplicate",
    response_model=Project,
    status_code=status.HTTP_201_CREATED,
)
def duplicate_project(project_id: ProjectId, service: ServiceDep) -> Project:
    return service.duplicate(project_id)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: ProjectId, service: ServiceDep) -> Response:
    service.delete(project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
