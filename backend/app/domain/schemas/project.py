"""Validated project contracts shared with the renderer via JSON Schema."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Language = Literal["en", "ar"]
PresentationLanguage = Literal["en", "ar", "mixed"]
TrainingLevel = Literal["beginner", "intermediate", "advanced", "expert"]
ProjectStatus = Literal["draft", "in_progress", "complete"]
ProjectSort = Literal["updated", "created", "name", "recent"]

MAX_NAME = 200
MAX_DESCRIPTION = 4000
MAX_SUBJECT = 200
MAX_AUDIENCE = 500
MAX_LOCATION = 1000


class ProjectBase(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=MAX_NAME)
    description: str = Field(default="", max_length=MAX_DESCRIPTION)
    main_subject: str = Field(default="", max_length=MAX_SUBJECT)
    presentation_language: PresentationLanguage = Field(default="en")
    interface_language: Language = Field(default="en")
    target_audience: str = Field(default="", max_length=MAX_AUDIENCE)
    training_level: TrainingLevel = Field(default="intermediate")
    training_days: int = Field(default=5, ge=1, le=60)
    location: str = Field(default="", max_length=MAX_LOCATION)


class ProjectCreate(ProjectBase):
    """Payload accepted when creating a training project."""


class ProjectUpdate(BaseModel):
    """Partial update: only the supplied fields change, omitted fields keep their value.

    ``null`` is treated as "leave unchanged" so a rename cannot wipe a project.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=MAX_NAME)
    description: str | None = Field(default=None, max_length=MAX_DESCRIPTION)
    main_subject: str | None = Field(default=None, max_length=MAX_SUBJECT)
    presentation_language: PresentationLanguage | None = None
    interface_language: Language | None = None
    target_audience: str | None = Field(default=None, max_length=MAX_AUDIENCE)
    training_level: TrainingLevel | None = None
    training_days: int | None = Field(default=None, ge=1, le=60)
    location: str | None = Field(default=None, max_length=MAX_LOCATION)


class Project(ProjectBase):
    id: str
    status: ProjectStatus = "draft"
    schema_version: str = "2"
    created_at: datetime
    updated_at: datetime
    last_opened_at: datetime | None = None


class ProjectList(BaseModel):
    items: list[Project]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
    query: str | None = None
