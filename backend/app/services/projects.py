"""Project use cases."""

from __future__ import annotations

from app.core.errors import NotFoundError
from app.domain.repositories.projects import ProjectRepository
from app.domain.schemas.project import Project, ProjectCreate, ProjectList


class ProjectService:
    def __init__(self, repository: ProjectRepository) -> None:
        self._repository = repository

    def create(self, payload: ProjectCreate) -> Project:
        return self._repository.create(payload)

    def list(self, *, limit: int, offset: int) -> ProjectList:
        items, total = self._repository.list(limit=limit, offset=offset)
        return ProjectList(items=items, total=total, limit=limit, offset=offset)

    def get(self, project_id: str) -> Project:
        project = self._repository.get(project_id)
        if project is None:
            raise NotFoundError("Project not found.", details={"project_id": project_id})
        return project

    def delete(self, project_id: str) -> None:
        if not self._repository.delete(project_id):
            raise NotFoundError("Project not found.", details={"project_id": project_id})
