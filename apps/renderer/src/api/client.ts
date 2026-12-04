import type {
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
  PromptTemplateList,
  ProviderTestResult,
  RoutePreview,
  RoutingRuleList,
  UsageReport,
  ErrorResponse,
  LearningObjectiveCreate,
  LearningObjectiveUpdate,
  PlanAllocation,
  PlanRevisionList,
  Project,
  ProjectCreate,
  ProjectList,
  ProjectUpdate,
  TopicCreate,
  TopicUpdate,
  TrainingDayCreate,
  TrainingDayUpdate,
  TrainingPlanCreate,
  TrainingPlanDetail,
  TrainingPlanList,
  TrainingPlanUpdate,
  TrainingSessionCreate,
  TrainingSessionUpdate,
  ValidationReport,
} from "@aps/contracts";

export interface ApiClientConfig {
  baseUrl: string;
  token: string;
  timeoutMs?: number;
}

export interface HealthStatus {
  status: "ready" | "degraded";
  database: boolean;
  migrations: string[];
  version: string;
  environment: string;
  uptime_seconds: number;
}

export interface MetaInfo {
  app_version: string;
  schema_version: string;
  api_version: string;
  supported_languages: string[];
  ai_tasks: string[];
  ai_provider_kinds: string[];
}

export type ProjectSort = "updated" | "created" | "name" | "recent";

export interface ProjectQuery {
  search?: string;
  sort?: ProjectSort;
  limit?: number;
  offset?: number;
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly details: Record<string, unknown> = {},
    readonly requestId: string | null = null,
  ) {
    super(message);
    this.name = "ApiError";
  }

  get isNetworkError(): boolean {
    return this.status === 0;
  }
}

const DEFAULT_TIMEOUT_MS = 15_000;

/** Thin, typed HTTP client for the local backend. */
export class ApiClient {
  constructor(private readonly config: ApiClientConfig) {}

  get baseUrl(): string {
    return this.config.baseUrl;
  }

  async health(): Promise<HealthStatus> {
    return this.request<HealthStatus>("/health");
  }

  async meta(): Promise<MetaInfo> {
    return this.request<MetaInfo>("/api/v1/meta");
  }

  async listProjects(query: ProjectQuery = {}): Promise<ProjectList> {
    const params = new URLSearchParams();
    if (query.search) {
      params.set("search", query.search);
    }
    if (query.sort) {
      params.set("sort", query.sort);
    }
    if (query.limit !== undefined) {
      params.set("limit", String(query.limit));
    }
    if (query.offset !== undefined) {
      params.set("offset", String(query.offset));
    }
    const suffix = params.size > 0 ? `?${params.toString()}` : "";
    return this.request<ProjectList>(`/api/v1/projects${suffix}`);
  }

  async getProject(projectId: string): Promise<Project> {
    return this.request<Project>(`/api/v1/projects/${encodeURIComponent(projectId)}`);
  }

  async createProject(payload: ProjectCreate): Promise<Project> {
    return this.request<Project>("/api/v1/projects", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async updateProject(projectId: string, payload: ProjectUpdate): Promise<Project> {
    return this.request<Project>(`/api/v1/projects/${encodeURIComponent(projectId)}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  }

  async openProject(projectId: string): Promise<Project> {
    return this.request<Project>(`/api/v1/projects/${encodeURIComponent(projectId)}/open`, {
      method: "POST",
    });
  }

  async duplicateProject(projectId: string): Promise<Project> {
    return this.request<Project>(`/api/v1/projects/${encodeURIComponent(projectId)}/duplicate`, {
      method: "POST",
    });
  }

  async deleteProject(projectId: string): Promise<void> {
    await this.request<void>(`/api/v1/projects/${encodeURIComponent(projectId)}`, {
      method: "DELETE",
    });
  }

  // ------------------------------------------------------------ planner
  async listPlans(projectId: string, includeArchived = false): Promise<TrainingPlanList> {
    const suffix = includeArchived ? "?include_archived=true" : "";
    return this.request<TrainingPlanList>(
      `/api/v1/projects/${encodeURIComponent(projectId)}/plans${suffix}`,
    );
  }

  async createPlan(projectId: string, payload: TrainingPlanCreate): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(
      `/api/v1/projects/${encodeURIComponent(projectId)}/plans`,
      { method: "POST", body: JSON.stringify(payload) },
    );
  }

  async getPlan(planId: string): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(`/api/v1/plans/${encodeURIComponent(planId)}`);
  }

  async updatePlan(planId: string, payload: TrainingPlanUpdate): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(`/api/v1/plans/${encodeURIComponent(planId)}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  }

  async deletePlan(planId: string): Promise<void> {
    await this.request<void>(`/api/v1/plans/${encodeURIComponent(planId)}`, { method: "DELETE" });
  }

  async duplicatePlan(planId: string): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(
      `/api/v1/plans/${encodeURIComponent(planId)}/duplicate`,
      { method: "POST" },
    );
  }

  async archivePlan(planId: string): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(
      `/api/v1/plans/${encodeURIComponent(planId)}/archive`,
      { method: "POST" },
    );
  }

  async restorePlan(planId: string): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(
      `/api/v1/plans/${encodeURIComponent(planId)}/restore`,
      { method: "POST" },
    );
  }

  async approvePlan(planId: string): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(
      `/api/v1/plans/${encodeURIComponent(planId)}/approve`,
      { method: "POST" },
    );
  }

  async planRevisions(planId: string): Promise<PlanRevisionList> {
    return this.request<PlanRevisionList>(
      `/api/v1/plans/${encodeURIComponent(planId)}/revisions`,
    );
  }

  async planAllocation(planId: string): Promise<PlanAllocation> {
    return this.request<PlanAllocation>(
      `/api/v1/plans/${encodeURIComponent(planId)}/time-allocation`,
    );
  }

  async planValidation(planId: string): Promise<ValidationReport> {
    return this.request<ValidationReport>(
      `/api/v1/plans/${encodeURIComponent(planId)}/validation`,
    );
  }

  async addDay(planId: string, payload: TrainingDayCreate): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(`/api/v1/plans/${encodeURIComponent(planId)}/days`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async updateDay(dayId: string, payload: TrainingDayUpdate): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(`/api/v1/days/${encodeURIComponent(dayId)}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  }

  async deleteDay(dayId: string, confirm = false): Promise<TrainingPlanDetail> {
    const suffix = confirm ? "?confirm=true" : "";
    return this.request<TrainingPlanDetail>(
      `/api/v1/days/${encodeURIComponent(dayId)}${suffix}`,
      { method: "DELETE" },
    );
  }

  async duplicateDay(dayId: string): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(
      `/api/v1/days/${encodeURIComponent(dayId)}/duplicate`,
      { method: "POST" },
    );
  }

  async reorderDays(planId: string, ids: string[]): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(
      `/api/v1/plans/${encodeURIComponent(planId)}/days/reorder`,
      { method: "POST", body: JSON.stringify({ ids }) },
    );
  }

  async addSession(
    dayId: string,
    payload: TrainingSessionCreate,
  ): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(
      `/api/v1/days/${encodeURIComponent(dayId)}/sessions`,
      { method: "POST", body: JSON.stringify(payload) },
    );
  }

  async updateSession(
    sessionId: string,
    payload: TrainingSessionUpdate,
  ): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(
      `/api/v1/sessions/${encodeURIComponent(sessionId)}`,
      { method: "PUT", body: JSON.stringify(payload) },
    );
  }

  async deleteSession(sessionId: string, confirm = false): Promise<TrainingPlanDetail> {
    const suffix = confirm ? "?confirm=true" : "";
    return this.request<TrainingPlanDetail>(
      `/api/v1/sessions/${encodeURIComponent(sessionId)}${suffix}`,
      { method: "DELETE" },
    );
  }

  async duplicateSession(sessionId: string): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(
      `/api/v1/sessions/${encodeURIComponent(sessionId)}/duplicate`,
      { method: "POST" },
    );
  }

  async reorderSessions(dayId: string, ids: string[]): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(
      `/api/v1/days/${encodeURIComponent(dayId)}/sessions/reorder`,
      { method: "POST", body: JSON.stringify({ ids }) },
    );
  }

  async moveSession(
    sessionId: string,
    dayId: string,
    position: number,
  ): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(
      `/api/v1/sessions/${encodeURIComponent(sessionId)}/move`,
      { method: "POST", body: JSON.stringify({ day_id: dayId, position }) },
    );
  }

  async addTopic(sessionId: string, payload: TopicCreate): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(
      `/api/v1/sessions/${encodeURIComponent(sessionId)}/topics`,
      { method: "POST", body: JSON.stringify(payload) },
    );
  }

  async updateTopic(topicId: string, payload: TopicUpdate): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(
      `/api/v1/topics/${encodeURIComponent(topicId)}`,
      { method: "PUT", body: JSON.stringify(payload) },
    );
  }

  async deleteTopic(topicId: string, confirm = false): Promise<TrainingPlanDetail> {
    const suffix = confirm ? "?confirm=true" : "";
    return this.request<TrainingPlanDetail>(
      `/api/v1/topics/${encodeURIComponent(topicId)}${suffix}`,
      { method: "DELETE" },
    );
  }

  async duplicateTopic(topicId: string): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(
      `/api/v1/topics/${encodeURIComponent(topicId)}/duplicate`,
      { method: "POST" },
    );
  }

  async reorderTopics(
    sessionId: string,
    ids: string[],
    parentId: string | null,
  ): Promise<TrainingPlanDetail> {
    const suffix = parentId ? `?parent_id=${encodeURIComponent(parentId)}` : "";
    return this.request<TrainingPlanDetail>(
      `/api/v1/sessions/${encodeURIComponent(sessionId)}/topics/reorder${suffix}`,
      { method: "POST", body: JSON.stringify({ ids }) },
    );
  }

  async moveTopic(
    topicId: string,
    target: { session_id: string | null; parent_id: string | null; position: number },
  ): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(
      `/api/v1/topics/${encodeURIComponent(topicId)}/move`,
      { method: "POST", body: JSON.stringify(target) },
    );
  }

  async addObjective(
    topicId: string,
    payload: LearningObjectiveCreate,
  ): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(
      `/api/v1/topics/${encodeURIComponent(topicId)}/objectives`,
      { method: "POST", body: JSON.stringify(payload) },
    );
  }

  async updateObjective(
    objectiveId: string,
    payload: LearningObjectiveUpdate,
  ): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(
      `/api/v1/objectives/${encodeURIComponent(objectiveId)}`,
      { method: "PUT", body: JSON.stringify(payload) },
    );
  }

  async deleteObjective(objectiveId: string): Promise<TrainingPlanDetail> {
    return this.request<TrainingPlanDetail>(
      `/api/v1/objectives/${encodeURIComponent(objectiveId)}`,
      { method: "DELETE" },
    );
  }

  // ------------------------------------------------------------------ AI
  async listAIProviders(): Promise<AIProviderList> {
    return this.request<AIProviderList>("/api/v1/ai/providers");
  }

  async createAIProvider(payload: AIProviderCreate): Promise<AIProvider> {
    return this.request<AIProvider>("/api/v1/ai/providers", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async updateAIProvider(providerId: string, payload: AIProviderUpdate): Promise<AIProvider> {
    return this.request<AIProvider>(
      `/api/v1/ai/providers/${encodeURIComponent(providerId)}`,
      { method: "PUT", body: JSON.stringify(payload) },
    );
  }

  async deleteAIProvider(providerId: string): Promise<void> {
    await this.request<void>(`/api/v1/ai/providers/${encodeURIComponent(providerId)}`, {
      method: "DELETE",
    });
  }

  async testAIProvider(providerId: string): Promise<ProviderTestResult> {
    return this.request<ProviderTestResult>(
      `/api/v1/ai/providers/${encodeURIComponent(providerId)}/test`,
      { method: "POST" },
    );
  }

  async listAIModels(providerId?: string): Promise<AIModelList> {
    const suffix = providerId ? `?provider_id=${encodeURIComponent(providerId)}` : "";
    return this.request<AIModelList>(`/api/v1/ai/models${suffix}`);
  }

  async ollamaStatus(): Promise<OllamaStatus> {
    return this.request<OllamaStatus>("/api/v1/ai/local/ollama/status");
  }

  async refreshOllamaModels(providerId?: string): Promise<AIModelList> {
    const suffix = providerId ? `?provider_id=${encodeURIComponent(providerId)}` : "";
    return this.request<AIModelList>(`/api/v1/ai/local/ollama/refresh${suffix}`, {
      method: "POST",
    });
  }

  async getAISettings(): Promise<AISettings> {
    return this.request<AISettings>("/api/v1/ai/settings");
  }

  async updateAISettings(payload: AISettingsUpdate): Promise<AISettings> {
    return this.request<AISettings>("/api/v1/ai/settings", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  }

  async listAIRouting(): Promise<RoutingRuleList> {
    return this.request<RoutingRuleList>("/api/v1/ai/routing");
  }

  async listAIPrompts(): Promise<PromptTemplateList> {
    return this.request<PromptTemplateList>("/api/v1/ai/prompts");
  }

  async listAIConsent(): Promise<ConsentRecordList> {
    return this.request<ConsentRecordList>("/api/v1/ai/consent");
  }

  async grantAIConsent(payload: ConsentRequest): Promise<ConsentRecord> {
    return this.request<ConsentRecord>("/api/v1/ai/consent", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async revokeAIConsent(consentId: string): Promise<ConsentRecord> {
    return this.request<ConsentRecord>(
      `/api/v1/ai/consent/${encodeURIComponent(consentId)}`,
      { method: "DELETE" },
    );
  }

  async createAITask(payload: AITaskCreate): Promise<AITask> {
    return this.request<AITask>("/api/v1/ai/tasks", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async getAITask(taskId: string): Promise<AITask> {
    return this.request<AITask>(`/api/v1/ai/tasks/${encodeURIComponent(taskId)}`);
  }

  async listAITasks(query: { status?: string; projectId?: string; limit?: number } = {}) {
    const params = new URLSearchParams();
    if (query.status) {
      params.set("status", query.status);
    }
    if (query.projectId) {
      params.set("project_id", query.projectId);
    }
    if (query.limit !== undefined) {
      params.set("limit", String(query.limit));
    }
    const suffix = params.size > 0 ? `?${params.toString()}` : "";
    return this.request<AITaskList>(`/api/v1/ai/tasks${suffix}`);
  }

  async cancelAITask(taskId: string): Promise<AITask> {
    return this.request<AITask>(`/api/v1/ai/tasks/${encodeURIComponent(taskId)}/cancel`, {
      method: "POST",
    });
  }

  async previewAIRoute(payload: AITaskCreate): Promise<RoutePreview> {
    return this.request<RoutePreview>("/api/v1/ai/tasks/preview", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async aiUsage(limit = 100): Promise<UsageReport> {
    return this.request<UsageReport>(`/api/v1/ai/usage?limit=${limit}`);
  }

  private async request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const controller = new AbortController();
    const timeout = setTimeout(
      () => controller.abort(),
      this.config.timeoutMs ?? DEFAULT_TIMEOUT_MS,
    );

    let response: Response;
    try {
      response = await fetch(new URL(path, this.config.baseUrl), {
        ...init,
        signal: controller.signal,
        headers: {
          "content-type": "application/json",
          "x-app-token": this.config.token,
          ...(init.headers ?? {}),
        },
      });
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "Unable to reach the local backend.";
      throw new ApiError(0, "network_error", message);
    } finally {
      clearTimeout(timeout);
    }

    if (response.status === 204) {
      return undefined as T;
    }

    const payload: unknown = await response.json().catch(() => null);

    if (!response.ok) {
      const error = (payload as ErrorResponse | null)?.error;
      throw new ApiError(
        response.status,
        error?.code ?? "http_error",
        error?.message ?? `Request failed with status ${response.status}.`,
        error?.details ?? {},
        error?.request_id ?? null,
      );
    }

    return payload as T;
  }
}
