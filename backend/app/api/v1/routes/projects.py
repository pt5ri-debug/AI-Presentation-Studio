"""Project CRUD endpoints (foundation vertical slice)."""

from __future__ import annotations

from typing import Annotated

from app.api.deps import get_project_service
from app.domain.schemas.project import Project, ProjectCreate, ProjectList
from app.services.projects import ProjectService
from fastapi import APIRouter, Depends, Query, Response, status

router = APIRouter(prefix="/projects", tags=["projects"])

ServiceDep = Annotated[ProjectService, Depends(get_project_service)]


@router.get("", response_model=ProjectList)
def list_projects(
    service: ServiceDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ProjectList:
    return service.list(limit=limit, offset=offset)


@router.post("", response_model=Project, status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate, service: ServiceDep) -> Project:
    return service.create(payload)


@router.get("/{project_id}", response_model=Project)
def get_project(project_id: str, service: ServiceDep) -> Project:
    return service.get(project_id)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: str, service: ServiceDep) -> Response:
    service.delete(project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
