"""Project use cases."""

from __future__ import annotations

from app.core.errors import NotFoundError
from app.domain.repositories.projects import ProjectRepository
from app.domain.schemas.project import (
    Project,
    ProjectCreate,
    ProjectList,
    ProjectSort,
    ProjectUpdate,
)


class ProjectService:
    def __init__(self, repository: ProjectRepository) -> None:
        self._repository = repository

    def create(self, payload: ProjectCreate) -> Project:
        return self._repository.create(payload)

    def list(
        self,
        *,
        limit: int,
        offset: int,
        search: str | None = None,
        sort: ProjectSort = "updated",
    ) -> ProjectList:
        items, total = self._repository.list(limit=limit, offset=offset, search=search, sort=sort)
        return ProjectList(
            items=items,
            total=total,
            limit=limit,
            offset=offset,
            query=(search or "").strip() or None,
        )

    def get(self, project_id: str) -> Project:
        project = self._repository.get(project_id)
        if project is None:
            raise NotFoundError("Project not found.", details={"project_id": project_id})
        return project

    def update(self, project_id: str, payload: ProjectUpdate) -> Project:
        project = self._repository.update(project_id, payload)
        if project is None:
            raise NotFoundError("Project not found.", details={"project_id": project_id})
        return project

    def open(self, project_id: str) -> Project:
        project = self._repository.touch(project_id)
        if project is None:
            raise NotFoundError("Project not found.", details={"project_id": project_id})
        return project

    def duplicate(self, project_id: str) -> Project:
        project = self._repository.duplicate(project_id)
        if project is None:
            raise NotFoundError("Project not found.", details={"project_id": project_id})
        return project

    def delete(self, project_id: str) -> None:
        if not self._repository.delete(project_id):
            raise NotFoundError("Project not found.", details={"project_id": project_id})
