"""Capability discovery for the desktop client."""

from __future__ import annotations

from typing import Literal

from app import SCHEMA_VERSION, __version__
from app.ai.contracts import ProviderKind, TaskKind
from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(prefix="/meta", tags=["meta"])


class MetaResponse(BaseModel):
    app_version: str
    schema_version: str
    api_version: Literal["v1"] = "v1"
    supported_languages: list[Literal["en", "ar"]]
    ai_tasks: list[str]
    ai_provider_kinds: list[str]


@router.get("", response_model=MetaResponse)
def get_meta() -> MetaResponse:
    return MetaResponse(
        app_version=__version__,
        schema_version=SCHEMA_VERSION,
        supported_languages=["en", "ar"],
        ai_tasks=[task.value for task in TaskKind],
        ai_provider_kinds=[kind.value for kind in ProviderKind],
    )
