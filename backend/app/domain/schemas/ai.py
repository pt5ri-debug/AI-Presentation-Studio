"""Typed contracts for the AI intelligence engine.

Secrets never appear here: a provider carries ``has_credential`` and an opaque
``credential_ref`` only. Request models forbid unknown fields so a stray
``api_key`` in a payload cannot reach the database by accident.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from app.ai.contracts import ProviderKind, TaskKind
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ExecutionMode = Literal["local_only", "cloud_only", "hybrid", "manual"]
TaskStatus = Literal["pending", "running", "completed", "failed", "cancelled", "timed_out"]
ProviderStatus = Literal["unknown", "ready", "unavailable", "error"]
UsageSource = Literal["measured", "estimated", "unavailable"]
Capability = Literal["chat", "json", "streaming", "vision", "tools"]
ConsentScope = Literal["cloud_generation"]
Language = Literal["en", "ar"]

MAX_LABEL = 120
MAX_MODEL_NAME = 200
MAX_PROMPT = 8000
MAX_PROMPT_BODY = 20000
MAX_URL = 500
MAX_SUMMARY = 2000

LOCAL_PROVIDER_KINDS: frozenset[ProviderKind] = frozenset({ProviderKind.LLAMA_CPP})


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def is_local_kind(kind: ProviderKind | str) -> bool:
    """Local kinds never leave the machine, so they never need consent."""
    return str(kind) in {str(item) for item in LOCAL_PROVIDER_KINDS}


def _check_http_url(value: str | None) -> str | None:
    if value is None:
        return None
    if not value.startswith(("http://", "https://")):
        raise ValueError("base_url must start with http:// or https://")
    return value.rstrip("/")


class AIProvider(StrictModel):
    id: str
    kind: ProviderKind
    label: str
    base_url: str | None = None
    default_model: str | None = None
    timeout_seconds: float
    max_retries: int
    enabled: bool
    has_credential: bool
    last_status: ProviderStatus
    last_status_message: str | None = None
    last_checked_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    @property
    def is_local(self) -> bool:
        return is_local_kind(self.kind)


class AIProviderCreate(StrictModel):
    id: str | None = Field(default=None, max_length=64, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    kind: ProviderKind
    label: str = Field(min_length=1, max_length=MAX_LABEL)
    base_url: str | None = Field(default=None, max_length=MAX_URL)
    default_model: str | None = Field(default=None, max_length=MAX_MODEL_NAME)
    timeout_seconds: float = Field(default=120.0, gt=0, le=3600)
    max_retries: int = Field(default=2, ge=0, le=5)
    enabled: bool = True
    # Accepted on write only; persisted to the OS credential store, never returned.
    api_key: str | None = Field(default=None, max_length=4096)

    _validate_url = field_validator("base_url")(_check_http_url)


class AIProviderUpdate(StrictModel):
    label: str | None = Field(default=None, min_length=1, max_length=MAX_LABEL)
    base_url: str | None = Field(default=None, max_length=MAX_URL)
    default_model: str | None = Field(default=None, max_length=MAX_MODEL_NAME)
    timeout_seconds: float | None = Field(default=None, gt=0, le=3600)
    max_retries: int | None = Field(default=None, ge=0, le=5)
    enabled: bool | None = None
    api_key: str | None = Field(default=None, max_length=4096)

    _validate_url = field_validator("base_url")(_check_http_url)


class AIProviderList(StrictModel):
    items: list[AIProvider]


class AIModel(StrictModel):
    id: str
    provider_id: str
    name: str
    family: str | None = None
    parameter_size: str | None = None
    quantization: str | None = None
    size_bytes: int | None = None
    context_window: int | None = None
    capabilities: list[Capability] = Field(default_factory=list)
    source: Literal["discovered", "manual"]
    discovered_at: datetime


class AIModelList(StrictModel):
    items: list[AIModel]


class ProviderTestResult(StrictModel):
    provider_id: str
    ok: bool
    status: ProviderStatus
    latency_ms: int | None = None
    model_count: int = 0
    message: str | None = None


class LocalModelStatus(StrictModel):
    """State of the in-process llama.cpp engine and its GGUF catalogue."""

    engine: Literal["llama_cpp"] = "llama_cpp"
    engine_available: bool
    models_dir: str | None = None
    model_count: int = 0
    models: list[str] = Field(default_factory=list)
    selected_model: str | None = None
    loaded_models: list[str] = Field(default_factory=list)
    context_window: int
    gpu_layers: int
    threads: int
    message: str | None = None


class AISettings(StrictModel):
    mode: ExecutionMode
    default_provider_id: str | None = None
    fallback_provider_id: str | None = None
    allow_cloud_fallback: bool
    local_only_locked: bool
    max_context_chars: int
    request_timeout_seconds: float
    locale: Language
    local_models_dir: str | None = None
    local_context_window: int
    local_gpu_layers: int
    local_threads: int
    updated_at: datetime


class AISettingsUpdate(StrictModel):
    mode: ExecutionMode | None = None
    default_provider_id: str | None = None
    fallback_provider_id: str | None = None
    allow_cloud_fallback: bool | None = None
    local_only_locked: bool | None = None
    max_context_chars: int | None = Field(default=None, gt=0, le=200_000)
    request_timeout_seconds: float | None = Field(default=None, gt=0, le=3600)
    locale: Language | None = None
    local_models_dir: str | None = Field(default=None, max_length=MAX_URL)
    local_context_window: int | None = Field(default=None, ge=512, le=1_048_576)
    local_gpu_layers: int | None = Field(default=None, ge=0, le=999)
    local_threads: int | None = Field(default=None, ge=0, le=256)


class RoutingRule(StrictModel):
    id: str
    task: TaskKind
    mode: ExecutionMode
    provider_id: str | None = None
    model: str | None = None
    priority: int
    allow_fallback: bool
    max_context_chars: int | None = None
    enabled: bool
    updated_at: datetime


class RoutingRuleList(StrictModel):
    items: list[RoutingRule]


class RoutingRuleUpdate(StrictModel):
    mode: ExecutionMode
    provider_id: str | None = None
    model: str | None = Field(default=None, max_length=MAX_MODEL_NAME)
    allow_fallback: bool = False
    max_context_chars: int | None = Field(default=None, gt=0, le=200_000)
    enabled: bool = True


class PromptVersion(StrictModel):
    id: str
    template_id: str
    version: int
    system_prompt: str
    user_template: str
    response_schema: dict[str, object] | None = None
    notes: str | None = None
    created_at: datetime


class PromptTemplate(StrictModel):
    id: str
    key: str
    task: TaskKind
    locale: Language
    label: str
    description: str | None = None
    active_version: int
    version: PromptVersion
    created_at: datetime
    updated_at: datetime


class PromptTemplateList(StrictModel):
    items: list[PromptTemplate]


class PromptTemplateUpdate(StrictModel):
    system_prompt: str = Field(min_length=1, max_length=MAX_PROMPT)
    user_template: str = Field(min_length=1, max_length=MAX_PROMPT_BODY)
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("user_template")
    @classmethod
    def _requires_placeholder(cls, value: str) -> str:
        if "{content}" not in value and "{topic}" not in value:
            raise ValueError("user_template must contain {content} or {topic}")
        return value


class ConsentRecord(StrictModel):
    id: str
    scope: ConsentScope
    provider_id: str
    project_id: str | None = None
    purpose: str
    data_summary: str
    granted: bool
    decided_at: datetime
    revoked_at: datetime | None = None
    expires_at: datetime | None = None


class ConsentRecordList(StrictModel):
    items: list[ConsentRecord]


class ConsentRequest(StrictModel):
    scope: ConsentScope = "cloud_generation"
    provider_id: str
    project_id: str | None = None
    purpose: str = Field(min_length=3, max_length=300)
    data_summary: str = Field(min_length=3, max_length=MAX_SUMMARY)
    granted: bool = True


class AITaskCreate(StrictModel):
    task: TaskKind
    prompt: str | None = Field(default=None, max_length=MAX_PROMPT_BODY)
    template_key: str | None = Field(default=None, max_length=120)
    template_variables: dict[str, str] = Field(default_factory=dict)
    project_id: str | None = None
    locale: Language = "en"
    mode: ExecutionMode | None = None
    provider_id: str | None = None
    model: str | None = Field(default=None, max_length=MAX_MODEL_NAME)
    temperature: float = Field(default=0.3, ge=0, le=2)
    max_tokens: int = Field(default=2048, ge=1, le=32768)
    json_schema: dict[str, object] | None = None
    timeout_seconds: float | None = Field(default=None, gt=0, le=3600)
    idempotency_key: str | None = Field(default=None, max_length=120)
    # Verified against discovered provider metadata before any call is made.
    required_capabilities: list[Capability] = Field(default_factory=list, max_length=4)

    @model_validator(mode="after")
    def _prompt_or_template(self) -> AITaskCreate:
        if not self.prompt and not self.template_key:
            raise ValueError("prompt or template_key is required")
        return self


class AITaskRun(StrictModel):
    id: str
    task_id: str
    attempt: int
    provider_id: str | None = None
    model: str | None = None
    status: TaskStatus
    started_at: datetime
    finished_at: datetime | None = None
    latency_ms: int | None = None
    error_category: str | None = None
    error_message: str | None = None


class AITask(StrictModel):
    id: str
    project_id: str | None = None
    task: TaskKind
    mode: ExecutionMode
    provider_id: str | None = None
    model: str | None = None
    status: TaskStatus
    prompt_template_id: str | None = None
    prompt_version: int | None = None
    request_text: str
    result_text: str | None = None
    result_json: dict[str, object] | None = None
    error_code: str | None = None
    error_message: str | None = None
    timeout_seconds: float
    attempts: int
    max_attempts: int
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    updated_at: datetime
    runs: list[AITaskRun] = Field(default_factory=list)


class AITaskList(StrictModel):
    items: list[AITask]
    total: int


class UsageRecord(StrictModel):
    id: str
    task_id: str | None = None
    project_id: str | None = None
    provider_id: str | None = None
    provider_kind: str | None = None
    model: str | None = None
    task: str
    started_at: datetime
    finished_at: datetime | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    usage_source: UsageSource
    estimated_cost_usd: float | None = None
    cost_source: Literal["pricing_table", "none"]
    success: bool
    error_category: str | None = None


class UsageSummary(StrictModel):
    total_runs: int
    successful_runs: int
    failed_runs: int
    measured_runs: int
    total_tokens_measured: int
    estimated_cost_usd: float | None = None


class UsageReport(StrictModel):
    summary: UsageSummary
    items: list[UsageRecord]


class RoutePreview(StrictModel):
    """What the router would do for a task, without running anything."""

    task: TaskKind
    mode: ExecutionMode
    provider_id: str | None = None
    provider_kind: ProviderKind | None = None
    model: str | None = None
    requires_consent: bool = False
    consent_granted: bool = False
    reason: str | None = None
