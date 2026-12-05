"""AI engine endpoints.

Every route is thin: validate, delegate to ``AIService``, return the typed model.
Credentials never appear in a response; providers expose ``has_credential`` only.
"""

from __future__ import annotations

from typing import Annotated

from app.ai.contracts import TaskKind
from app.api.deps import get_ai_service
from app.domain.schemas.ai import (
    AIModelList,
    AIProvider,
    AIProviderCreate,
    AIProviderList,
    AIProviderUpdate,
    AISettings,
    AISettingsUpdate,
    AITask,
    AITaskCreate,
    AITaskList,
    ConsentRecord,
    ConsentRecordList,
    ConsentRequest,
    OllamaStatus,
    PromptTemplate,
    PromptTemplateList,
    PromptTemplateUpdate,
    ProviderTestResult,
    RoutePreview,
    RoutingRule,
    RoutingRuleList,
    RoutingRuleUpdate,
    UsageReport,
)
from app.services.ai import AIService
from fastapi import APIRouter, Depends, Query, Response, status

router = APIRouter(prefix="/ai", tags=["ai"])

ServiceDep = Annotated[AIService, Depends(get_ai_service)]


# --------------------------------------------------------------- providers
@router.get("/providers", response_model=AIProviderList)
def list_providers(service: ServiceDep) -> AIProviderList:
    return service.list_providers()


@router.post("/providers", response_model=AIProvider, status_code=status.HTTP_201_CREATED)
def create_provider(
    payload: AIProviderCreate,
    service: ServiceDep,
) -> AIProvider:
    return service.create_provider(payload)


@router.get("/providers/{provider_id}", response_model=AIProvider)
def get_provider(
    provider_id: str,
    service: ServiceDep,
) -> AIProvider:
    return service.get_provider(provider_id)


@router.put("/providers/{provider_id}", response_model=AIProvider)
def update_provider(
    provider_id: str,
    payload: AIProviderUpdate,
    service: ServiceDep,
) -> AIProvider:
    return service.update_provider(provider_id, payload)


@router.delete("/providers/{provider_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_provider(
    provider_id: str,
    service: ServiceDep,
) -> Response:
    service.delete_provider(provider_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/providers/{provider_id}/test", response_model=ProviderTestResult)
async def test_provider(
    provider_id: str,
    service: ServiceDep,
) -> ProviderTestResult:
    return await service.test_provider(provider_id)


# ------------------------------------------------------------------ models
@router.get("/models", response_model=AIModelList)
def list_models(
    service: ServiceDep,
    provider_id: str | None = Query(default=None, max_length=64),
) -> AIModelList:
    return service.list_models(provider_id)


# ------------------------------------------------------------------- local
@router.get("/local/ollama/status", response_model=OllamaStatus)
async def ollama_status(service: ServiceDep) -> OllamaStatus:
    return await service.ollama_status()


@router.post("/local/ollama/refresh", response_model=AIModelList)
async def refresh_ollama_models(
    service: ServiceDep,
    provider_id: str | None = Query(default=None, max_length=64),
) -> AIModelList:
    return await service.refresh_models(provider_id)


# ---------------------------------------------------------------- settings
@router.get("/settings", response_model=AISettings)
def get_settings(service: ServiceDep) -> AISettings:
    return service.get_settings()


@router.put("/settings", response_model=AISettings)
def update_settings(
    payload: AISettingsUpdate,
    service: ServiceDep,
) -> AISettings:
    return service.update_settings(payload)


# ----------------------------------------------------------------- routing
@router.get("/routing", response_model=RoutingRuleList)
def list_routing(service: ServiceDep) -> RoutingRuleList:
    return service.list_rules()


@router.put("/routing/{task}", response_model=RoutingRule)
def upsert_routing(
    task: TaskKind,
    payload: RoutingRuleUpdate,
    service: ServiceDep,
) -> RoutingRule:
    return service.upsert_rule(str(task), payload)


# ----------------------------------------------------------------- prompts
@router.get("/prompts", response_model=PromptTemplateList)
def list_prompts(service: ServiceDep) -> PromptTemplateList:
    return service.list_prompts()


@router.put("/prompts/{prompt_id}", response_model=PromptTemplate)
def update_prompt(
    prompt_id: str,
    payload: PromptTemplateUpdate,
    service: ServiceDep,
) -> PromptTemplate:
    return service.update_prompt(prompt_id, payload)


# ----------------------------------------------------------------- consent
@router.get("/consent", response_model=ConsentRecordList)
def list_consent(service: ServiceDep) -> ConsentRecordList:
    return service.list_consent()


@router.post("/consent", response_model=ConsentRecord, status_code=status.HTTP_201_CREATED)
def grant_consent(
    payload: ConsentRequest,
    service: ServiceDep,
) -> ConsentRecord:
    return service.grant_consent(payload)


@router.delete("/consent/{consent_id}", response_model=ConsentRecord)
def revoke_consent(
    consent_id: str,
    service: ServiceDep,
) -> ConsentRecord:
    return service.revoke_consent(consent_id)


# ------------------------------------------------------------------- tasks
@router.post("/tasks", response_model=AITask, status_code=status.HTTP_202_ACCEPTED)
async def create_task(
    payload: AITaskCreate,
    service: ServiceDep,
) -> AITask:
    return await service.create_task(payload)


@router.post("/tasks/preview", response_model=RoutePreview)
def preview_task(
    payload: AITaskCreate,
    service: ServiceDep,
) -> RoutePreview:
    return service.preview_route(payload)


@router.get("/tasks", response_model=AITaskList)
def list_tasks(
    service: ServiceDep,
    task_status: str | None = Query(default=None, alias="status", max_length=32),
    project_id: str | None = Query(default=None, max_length=64),
    limit: int = Query(default=50, ge=1, le=200),
) -> AITaskList:
    return service.list_tasks(status=task_status, project_id=project_id, limit=limit)


@router.get("/tasks/{task_id}", response_model=AITask)
def get_task(
    task_id: str,
    service: ServiceDep,
) -> AITask:
    return service.get_task(task_id)


@router.post("/tasks/{task_id}/cancel", response_model=AITask)
async def cancel_task(
    task_id: str,
    service: ServiceDep,
) -> AITask:
    return await service.cancel_task(task_id)


# ------------------------------------------------------------------- usage
@router.get("/usage", response_model=UsageReport)
def usage(
    service: ServiceDep,
    limit: int = Query(default=100, ge=1, le=500),
) -> UsageReport:
    return service.usage_report(limit)
