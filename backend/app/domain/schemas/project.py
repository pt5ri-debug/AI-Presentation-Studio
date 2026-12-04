"""Validated project contracts shared with the renderer via JSON Schema."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Language = Literal["en", "ar"]
ProjectStatus = Literal["draft", "in_progress", "complete"]


class ProjectBase(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=4000)
    language: Language = Field(default="en")
    target_audience: str = Field(default="", max_length=500)
    duration_days: int = Field(default=1, ge=1, le=60)


class ProjectCreate(ProjectBase):
    """Payload accepted when creating a training project."""


class Project(ProjectBase):
    id: str
    status: ProjectStatus = "draft"
    schema_version: str = "1"
    created_at: datetime
    updated_at: datetime


class ProjectList(BaseModel):
    items: list[Project]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
