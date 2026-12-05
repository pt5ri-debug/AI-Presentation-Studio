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
  LocalModelStatus,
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
  ActivityTimeCheck,
  ApprovalRequest,
  AssessmentQuestion,
  AssessmentQuestionCreate,
  AssessmentQuestionList,
  AssessmentQuestionUpdate,
  ContentActivity,
  ContentActivityCreate,
  ContentActivityUpdate,
  ContentApproval,
  ContentExample,
  ContentExampleCreate,
  ContentExampleUpdate,
  ContentObjective,
  ContentObjectiveCreate,
  ContentObjectiveUpdate,
  ContentPackageCreate,
  ContentPackageDetail,
  ContentPackageList,
  ContentPackageUpdate,
  ContentReference,
  ContentReferenceCreate,
  ContentReferenceList,
  ContentReferenceUpdate,
  ContentSection,
  ContentSectionCreate,
  ContentSectionUpdate,
  ContentVersion,
  ContentVersionList,
  GenerationJob,
  GenerationStartRequest,
  LearnerExport,
  LearnerMaterial,
  LearnerMaterialUpdate,
  ObjectiveComparison,
  QualityReport,
  QualityResolveRequest,
  ReviewComment,
  ReviewCommentCreate,
  TopicContent,
  TopicContentUpdate,
  TrainerGuide,
  TrainerGuideUpdate,
  VersionComparison,
  Asset,
  AssetList,
  ExportList,
  ExportRecord,
  GenerateRequest,
  JobRecord,
  PlanRequest,
  PresentationCreate,
  PresentationDetail,
  PresentationList,
  PresentationUpdate,
  Slide,
  SlideCreate,
  SlidePlan,
  SlideUpdate,
  Theme,
  ThemeCreate,
  ThemeList,
  ThemeUpdate,
  VersionList,
  VersionRecord,
  GlossaryEntry,
  GlossaryEntryCreate,
  GlossaryEntryUpdate,
  GlossaryList,
  PresentationEditEventList,
  PresentationQualityFinding,
  QualityApprovalList,
  QualityApprovalRequest,
  QualityDashboard,
  QualityFindingEvent,
  QualityFindingList,
  QualityFindingUpdate,
  QualityReadiness,
  QualityReportList,
  QualityReportPreview,
  QualityReportRecord,
  QualityReviewRequest,
  QualityReviewRun,
  QualityReviewRunList,
  QualitySettings,
  QualitySettingsUpdate,
  QualityVersionComparison,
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

export interface PresentationLayoutSummary {
  key: string;
  name: string;
  description: string;
  chrome: boolean;
  slots: Array<{ kind: string; x: number; y: number; w: number; h: number }>;
  supports: string[];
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
const AI_SCAN_TIMEOUT_MS = 120_000;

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

  async localAIStatus(): Promise<LocalModelStatus> {
    return this.request<LocalModelStatus>("/api/v1/ai/local/status");
  }

  async refreshLocalModels(providerId?: string): Promise<AIModelList> {
    const suffix = providerId ? `?provider_id=${encodeURIComponent(providerId)}` : "";
    return this.request<AIModelList>(
      `/api/v1/ai/local/refresh${suffix}`,
      { method: "POST" },
      AI_SCAN_TIMEOUT_MS,
    );
  }

  async getAISettings(): Promise<AISettings> {
    return this.request<AISettings>("/api/v1/ai/settings");
  }

  async updateAISettings(payload: AISettingsUpdate): Promise<AISettings> {
    return this.request<AISettings>(
      "/api/v1/ai/settings",
      { method: "PUT", body: JSON.stringify(payload) },
      AI_SCAN_TIMEOUT_MS,
    );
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

  // ---------------------------------------------------------------- content
  async listContentPackages(
    query: { projectId?: string; includeArchived?: boolean } = {},
  ): Promise<ContentPackageList> {
    const params = new URLSearchParams();
    if (query.projectId) {
      params.set("project_id", query.projectId);
    }
    if (query.includeArchived) {
      params.set("include_archived", "true");
    }
    const suffix = params.size > 0 ? `?${params.toString()}` : "";
    return this.request<ContentPackageList>(`/api/v1/content/packages${suffix}`);
  }

  async createContentPackage(payload: ContentPackageCreate): Promise<ContentPackageDetail> {
    return this.request<ContentPackageDetail>("/api/v1/content/packages", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async getContentPackage(packageId: string): Promise<ContentPackageDetail> {
    return this.request<ContentPackageDetail>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}`,
    );
  }

  async updateContentPackage(
    packageId: string,
    payload: ContentPackageUpdate,
  ): Promise<ContentPackageDetail> {
    return this.request<ContentPackageDetail>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}`,
      { method: "PUT", body: JSON.stringify(payload) },
    );
  }

  async deleteContentPackage(packageId: string): Promise<void> {
    await this.request<void>(`/api/v1/content/packages/${encodeURIComponent(packageId)}`, {
      method: "DELETE",
    });
  }

  async archiveContentPackage(packageId: string): Promise<ContentPackageDetail> {
    return this.request<ContentPackageDetail>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/archive`,
      { method: "POST" },
    );
  }

  async restoreContentPackage(packageId: string): Promise<ContentPackageDetail> {
    return this.request<ContentPackageDetail>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/restore`,
      { method: "POST" },
    );
  }

  async submitContentReview(packageId: string): Promise<ContentPackageDetail> {
    return this.request<ContentPackageDetail>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/submit-review`,
      { method: "POST" },
    );
  }

  async listTopicContents(packageId: string): Promise<TopicContent[]> {
    return this.request<TopicContent[]>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/topics`,
    );
  }

  async getTopicContent(packageId: string, topicId: string): Promise<TopicContent> {
    return this.request<TopicContent>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/topics/${encodeURIComponent(topicId)}`,
    );
  }

  async saveTopicContent(
    packageId: string,
    topicId: string,
    payload: TopicContentUpdate,
  ): Promise<TopicContent> {
    return this.request<TopicContent>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/topics/${encodeURIComponent(topicId)}`,
      { method: "PUT", body: JSON.stringify(payload) },
    );
  }

  async deleteTopicContent(contentId: string): Promise<void> {
    await this.request<void>(`/api/v1/content/topics/${encodeURIComponent(contentId)}`, {
      method: "DELETE",
    });
  }

  async addContentSection(
    contentId: string,
    payload: ContentSectionCreate,
  ): Promise<ContentSection> {
    return this.request<ContentSection>(
      `/api/v1/content/topics/${encodeURIComponent(contentId)}/sections`,
      { method: "POST", body: JSON.stringify(payload) },
    );
  }

  async updateContentSection(
    sectionId: string,
    payload: ContentSectionUpdate,
  ): Promise<ContentSection> {
    return this.request<ContentSection>(
      `/api/v1/content/sections/${encodeURIComponent(sectionId)}`,
      { method: "PUT", body: JSON.stringify(payload) },
    );
  }

  async deleteContentSection(sectionId: string): Promise<void> {
    await this.request<void>(`/api/v1/content/sections/${encodeURIComponent(sectionId)}`, {
      method: "DELETE",
    });
  }

  async reorderContentSections(contentId: string, ids: string[]): Promise<void> {
    await this.request<void>(
      `/api/v1/content/topics/${encodeURIComponent(contentId)}/sections/reorder`,
      { method: "POST", body: JSON.stringify(ids) },
    );
  }

  async listContentObjectives(packageId: string, topicId?: string): Promise<ContentObjective[]> {
    const suffix = topicId ? `?topic_id=${encodeURIComponent(topicId)}` : "";
    return this.request<ContentObjective[]>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/objectives${suffix}`,
    );
  }

  async compareContentObjectives(
    packageId: string,
    topicId: string,
  ): Promise<ObjectiveComparison> {
    return this.request<ObjectiveComparison>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/objectives/comparison?topic_id=${encodeURIComponent(topicId)}`,
    );
  }

  async addContentObjective(
    packageId: string,
    payload: ContentObjectiveCreate,
  ): Promise<ContentObjective> {
    return this.request<ContentObjective>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/objectives`,
      { method: "POST", body: JSON.stringify(payload) },
    );
  }

  async updateContentObjective(
    objectiveId: string,
    payload: ContentObjectiveUpdate,
  ): Promise<ContentObjective> {
    return this.request<ContentObjective>(
      `/api/v1/content/objectives/${encodeURIComponent(objectiveId)}`,
      { method: "PUT", body: JSON.stringify(payload) },
    );
  }

  async deleteContentObjective(objectiveId: string): Promise<void> {
    await this.request<void>(`/api/v1/content/objectives/${encodeURIComponent(objectiveId)}`, {
      method: "DELETE",
    });
  }

  async listContentExamples(packageId: string, topicId?: string): Promise<ContentExample[]> {
    const suffix = topicId ? `?topic_id=${encodeURIComponent(topicId)}` : "";
    return this.request<ContentExample[]>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/examples${suffix}`,
    );
  }

  async addContentExample(
    packageId: string,
    payload: ContentExampleCreate,
  ): Promise<ContentExample> {
    return this.request<ContentExample>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/examples`,
      { method: "POST", body: JSON.stringify(payload) },
    );
  }

  async updateContentExample(
    exampleId: string,
    payload: ContentExampleUpdate,
  ): Promise<ContentExample> {
    return this.request<ContentExample>(
      `/api/v1/content/examples/${encodeURIComponent(exampleId)}`,
      { method: "PUT", body: JSON.stringify(payload) },
    );
  }

  async deleteContentExample(exampleId: string): Promise<void> {
    await this.request<void>(`/api/v1/content/examples/${encodeURIComponent(exampleId)}`, {
      method: "DELETE",
    });
  }

  async listContentActivities(packageId: string, sessionId?: string): Promise<ContentActivity[]> {
    const suffix = sessionId ? `?session_id=${encodeURIComponent(sessionId)}` : "";
    return this.request<ContentActivity[]>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/activities${suffix}`,
    );
  }

  async addContentActivity(
    packageId: string,
    payload: ContentActivityCreate,
  ): Promise<ContentActivity> {
    return this.request<ContentActivity>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/activities`,
      { method: "POST", body: JSON.stringify(payload) },
    );
  }

  async updateContentActivity(
    activityId: string,
    payload: ContentActivityUpdate,
  ): Promise<ContentActivity> {
    return this.request<ContentActivity>(
      `/api/v1/content/activities/${encodeURIComponent(activityId)}`,
      { method: "PUT", body: JSON.stringify(payload) },
    );
  }

  async deleteContentActivity(activityId: string): Promise<void> {
    await this.request<void>(`/api/v1/content/activities/${encodeURIComponent(activityId)}`, {
      method: "DELETE",
    });
  }

  async contentTimeCheck(packageId: string, sessionId: string): Promise<ActivityTimeCheck> {
    return this.request<ActivityTimeCheck>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/sessions/${encodeURIComponent(sessionId)}/time-check`,
    );
  }

  async listAssessmentQuestions(
    packageId: string,
    query: { sessionId?: string; learnerOnly?: boolean } = {},
  ): Promise<AssessmentQuestionList> {
    const params = new URLSearchParams();
    if (query.sessionId) {
      params.set("session_id", query.sessionId);
    }
    if (query.learnerOnly) {
      params.set("learner_only", "true");
    }
    const suffix = params.size > 0 ? `?${params.toString()}` : "";
    return this.request<AssessmentQuestionList>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/questions${suffix}`,
    );
  }

  async addAssessmentQuestion(
    packageId: string,
    payload: AssessmentQuestionCreate,
  ): Promise<AssessmentQuestion> {
    return this.request<AssessmentQuestion>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/questions`,
      { method: "POST", body: JSON.stringify(payload) },
    );
  }

  async updateAssessmentQuestion(
    questionId: string,
    payload: AssessmentQuestionUpdate,
  ): Promise<AssessmentQuestion> {
    return this.request<AssessmentQuestion>(
      `/api/v1/content/questions/${encodeURIComponent(questionId)}`,
      { method: "PUT", body: JSON.stringify(payload) },
    );
  }

  async deleteAssessmentQuestion(questionId: string): Promise<void> {
    await this.request<void>(`/api/v1/content/questions/${encodeURIComponent(questionId)}`, {
      method: "DELETE",
    });
  }

  async listTrainerGuides(packageId: string): Promise<TrainerGuide[]> {
    return this.request<TrainerGuide[]>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/trainer-guides`,
    );
  }

  async getTrainerGuide(packageId: string, sessionId: string): Promise<TrainerGuide> {
    return this.request<TrainerGuide>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/sessions/${encodeURIComponent(sessionId)}/trainer-guide`,
    );
  }

  async saveTrainerGuide(
    packageId: string,
    sessionId: string,
    payload: TrainerGuideUpdate,
  ): Promise<TrainerGuide> {
    return this.request<TrainerGuide>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/sessions/${encodeURIComponent(sessionId)}/trainer-guide`,
      { method: "PUT", body: JSON.stringify(payload) },
    );
  }

  async listLearnerMaterials(packageId: string): Promise<LearnerMaterial[]> {
    return this.request<LearnerMaterial[]>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/learner-materials`,
    );
  }

  async getLearnerMaterial(packageId: string, sessionId: string): Promise<LearnerMaterial> {
    return this.request<LearnerMaterial>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/sessions/${encodeURIComponent(sessionId)}/learner-material`,
    );
  }

  async saveLearnerMaterial(
    packageId: string,
    sessionId: string,
    payload: LearnerMaterialUpdate,
  ): Promise<LearnerMaterial> {
    return this.request<LearnerMaterial>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/sessions/${encodeURIComponent(sessionId)}/learner-material`,
      { method: "PUT", body: JSON.stringify(payload) },
    );
  }

  async learnerExport(packageId: string, sessionId: string): Promise<LearnerExport> {
    return this.request<LearnerExport>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/sessions/${encodeURIComponent(sessionId)}/learner-export`,
    );
  }

  async listContentReferences(packageId: string, topicId?: string): Promise<ContentReferenceList> {
    const suffix = topicId ? `?topic_id=${encodeURIComponent(topicId)}` : "";
    return this.request<ContentReferenceList>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/references${suffix}`,
    );
  }

  async addContentReference(
    packageId: string,
    payload: ContentReferenceCreate,
  ): Promise<ContentReference> {
    return this.request<ContentReference>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/references`,
      { method: "POST", body: JSON.stringify(payload) },
    );
  }

  async updateContentReference(
    referenceId: string,
    payload: ContentReferenceUpdate,
  ): Promise<ContentReference> {
    return this.request<ContentReference>(
      `/api/v1/content/references/${encodeURIComponent(referenceId)}`,
      { method: "PUT", body: JSON.stringify(payload) },
    );
  }

  async deleteContentReference(referenceId: string): Promise<void> {
    await this.request<void>(`/api/v1/content/references/${encodeURIComponent(referenceId)}`, {
      method: "DELETE",
    });
  }

  async validateContentPackage(packageId: string): Promise<QualityReport> {
    return this.request<QualityReport>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/validate`,
      { method: "POST" },
    );
  }

  async getContentQuality(packageId: string): Promise<QualityReport> {
    return this.request<QualityReport>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/quality`,
    );
  }

  async resolveQualityFinding(
    findingId: string,
    payload: QualityResolveRequest,
  ): Promise<QualityReport> {
    return this.request<QualityReport>(
      `/api/v1/content/quality/${encodeURIComponent(findingId)}/resolve`,
      { method: "POST", body: JSON.stringify(payload) },
    );
  }

  async listContentVersions(packageId: string): Promise<ContentVersionList> {
    return this.request<ContentVersionList>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/versions`,
    );
  }

  async compareContentVersions(
    packageId: string,
    fromVersion: number,
    toVersion: number,
  ): Promise<VersionComparison> {
    return this.request<VersionComparison>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/versions/compare?from_version=${fromVersion}&to_version=${toVersion}`,
    );
  }

  async restoreContentVersion(packageId: string, version: number): Promise<ContentVersion> {
    return this.request<ContentVersion>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/versions/${version}/restore`,
      { method: "POST" },
    );
  }

  async approveContent(packageId: string, payload: ApprovalRequest): Promise<ContentApproval> {
    return this.request<ContentApproval>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/approve`,
      { method: "POST", body: JSON.stringify(payload) },
    );
  }

  async listContentApprovals(packageId: string): Promise<ContentApproval[]> {
    return this.request<ContentApproval[]>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/approvals`,
    );
  }

  async listContentComments(packageId: string): Promise<ReviewComment[]> {
    return this.request<ReviewComment[]>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/comments`,
    );
  }

  async addContentComment(
    packageId: string,
    payload: ReviewCommentCreate,
  ): Promise<ReviewComment> {
    return this.request<ReviewComment>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/comments`,
      { method: "POST", body: JSON.stringify(payload) },
    );
  }

  async resolveContentComment(commentId: string): Promise<ReviewComment> {
    return this.request<ReviewComment>(
      `/api/v1/content/comments/${encodeURIComponent(commentId)}/resolve`,
      { method: "POST" },
    );
  }

  async startContentGeneration(
    packageId: string,
    payload: GenerationStartRequest,
  ): Promise<GenerationJob> {
    return this.request<GenerationJob>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/generate`,
      { method: "POST", body: JSON.stringify(payload) },
    );
  }

  async listContentJobs(packageId: string, limit = 20): Promise<GenerationJob[]> {
    return this.request<GenerationJob[]>(
      `/api/v1/content/packages/${encodeURIComponent(packageId)}/jobs?limit=${limit}`,
    );
  }

  async getContentJob(jobId: string): Promise<GenerationJob> {
    return this.request<GenerationJob>(`/api/v1/content/jobs/${encodeURIComponent(jobId)}`);
  }

  async cancelContentJob(jobId: string): Promise<GenerationJob> {
    return this.request<GenerationJob>(
      `/api/v1/content/jobs/${encodeURIComponent(jobId)}/cancel`,
      { method: "POST" },
    );
  }


  // ---------------------------------------------------------------- presentations
  async listPresentationLayouts(): Promise<PresentationLayoutSummary[]> {
    return this.request<PresentationLayoutSummary[]>("/api/v1/presentations/layouts");
  }

  async listPresentationThemes(projectId?: string): Promise<ThemeList> {
    const suffix = projectId ? `?project_id=${encodeURIComponent(projectId)}` : "";
    return this.request<ThemeList>(`/api/v1/presentations/themes${suffix}`);
  }

  async createPresentationTheme(payload: ThemeCreate): Promise<Theme> {
    return this.request<Theme>("/api/v1/presentations/themes", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async updatePresentationTheme(themeId: string, payload: ThemeUpdate): Promise<Theme> {
    return this.request<Theme>(`/api/v1/presentations/themes/${encodeURIComponent(themeId)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  }

  async deletePresentationTheme(themeId: string): Promise<void> {
    await this.request<void>(`/api/v1/presentations/themes/${encodeURIComponent(themeId)}`, {
      method: "DELETE",
    });
  }

  async listPresentations(projectId: string, includeArchived = false): Promise<PresentationList> {
    return this.request<PresentationList>(
      `/api/v1/presentations?project_id=${encodeURIComponent(projectId)}&include_archived=${includeArchived}`,
    );
  }

  async createPresentation(payload: PresentationCreate): Promise<PresentationDetail> {
    return this.request<PresentationDetail>("/api/v1/presentations", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async getPresentation(presentationId: string): Promise<PresentationDetail> {
    return this.request<PresentationDetail>(
      `/api/v1/presentations/${encodeURIComponent(presentationId)}`,
    );
  }

  async updatePresentation(
    presentationId: string,
    payload: PresentationUpdate,
  ): Promise<PresentationDetail> {
    return this.request<PresentationDetail>(
      `/api/v1/presentations/${encodeURIComponent(presentationId)}`,
      { method: "PATCH", body: JSON.stringify(payload) },
    );
  }

  async deletePresentation(presentationId: string): Promise<void> {
    await this.request<void>(`/api/v1/presentations/${encodeURIComponent(presentationId)}`, {
      method: "DELETE",
    });
  }

  async archivePresentation(presentationId: string, archived = true): Promise<PresentationDetail> {
    return this.request<PresentationDetail>(
      `/api/v1/presentations/${encodeURIComponent(presentationId)}/archive?archived=${archived}`,
      { method: "POST" },
    );
  }

  async planPresentation(
    presentationId: string,
    payload: PlanRequest = {},
  ): Promise<SlidePlan> {
    return this.request<SlidePlan>(
      `/api/v1/presentations/${encodeURIComponent(presentationId)}/plan`,
      { method: "POST", body: JSON.stringify(payload) },
    );
  }

  async storedPresentationPlan(presentationId: string): Promise<SlidePlan | null> {
    return this.request<SlidePlan | null>(
      `/api/v1/presentations/${encodeURIComponent(presentationId)}/plan`,
    );
  }

  async generatePresentation(
    presentationId: string,
    payload: GenerateRequest = {},
  ): Promise<PresentationDetail> {
    return this.request<PresentationDetail>(
      `/api/v1/presentations/${encodeURIComponent(presentationId)}/generate`,
      { method: "POST", body: JSON.stringify(payload) },
    );
  }

  async previewPresentation(presentationId: string): Promise<PresentationDetail> {
    return this.request<PresentationDetail>(
      `/api/v1/presentations/${encodeURIComponent(presentationId)}/preview`,
      { method: "POST" },
    );
  }

  async addPresentationSlide(presentationId: string, payload: SlideCreate): Promise<Slide> {
    return this.request<Slide>(
      `/api/v1/presentations/${encodeURIComponent(presentationId)}/slides`,
      { method: "POST", body: JSON.stringify(payload) },
    );
  }

  async updatePresentationSlide(
    slideId: string,
    payload: SlideUpdate,
    options: { autosave?: boolean; actor?: string } = {},
  ): Promise<Slide> {
    const params = new URLSearchParams();
    if (options.autosave) params.set("autosave", "true");
    if (options.actor) params.set("actor", options.actor);
    const suffix = params.toString() ? `?${params.toString()}` : "";
    return this.request<Slide>(
      `/api/v1/presentations/slides/${encodeURIComponent(slideId)}${suffix}`,
      {
        method: "PATCH",
        body: JSON.stringify(payload),
      },
    );
  }

  async deletePresentationSlide(slideId: string): Promise<void> {
    await this.request<void>(`/api/v1/presentations/slides/${encodeURIComponent(slideId)}`, {
      method: "DELETE",
    });
  }

  async duplicatePresentationSlide(slideId: string): Promise<Slide> {
    return this.request<Slide>(
      `/api/v1/presentations/slides/${encodeURIComponent(slideId)}/duplicate`,
      { method: "POST" },
    );
  }

  async reorderPresentationSlides(presentationId: string, slideIds: string[]): Promise<Slide[]> {
    return this.request<Slide[]>(
      `/api/v1/presentations/${encodeURIComponent(presentationId)}/slides/reorder`,
      { method: "POST", body: JSON.stringify({ slide_ids: slideIds }) },
    );
  }

  async listPresentationAssets(presentationId: string): Promise<AssetList> {
    return this.request<AssetList>(
      `/api/v1/presentations/${encodeURIComponent(presentationId)}/assets`,
    );
  }

  async uploadPresentationAsset(
    presentationId: string,
    file: File,
    topicId?: string,
  ): Promise<Asset> {
    const form = new FormData();
    form.append("file", file);
    const suffix = topicId ? `?topic_id=${encodeURIComponent(topicId)}` : "";
    return this.request<Asset>(
      `/api/v1/presentations/${encodeURIComponent(presentationId)}/assets${suffix}`,
      { method: "POST", body: form },
    );
  }

  async deletePresentationAsset(assetId: string): Promise<void> {
    await this.request<void>(`/api/v1/presentations/assets/${encodeURIComponent(assetId)}`, {
      method: "DELETE",
    });
  }

  async exportPresentationPptx(presentationId: string): Promise<ExportRecord> {
    return this.request<ExportRecord>(
      `/api/v1/presentations/${encodeURIComponent(presentationId)}/exports/pptx`,
      { method: "POST", body: JSON.stringify({}) },
    );
  }

  async exportPresentationPdf(presentationId: string): Promise<ExportRecord> {
    return this.request<ExportRecord>(
      `/api/v1/presentations/${encodeURIComponent(presentationId)}/exports/pdf`,
      { method: "POST", body: JSON.stringify({}) },
    );
  }

  async listPresentationExports(presentationId: string): Promise<ExportList> {
    return this.request<ExportList>(
      `/api/v1/presentations/${encodeURIComponent(presentationId)}/exports`,
    );
  }

  async downloadPresentationAsset(assetId: string): Promise<Blob> {
    const response = await fetch(
      new URL(
        `/api/v1/presentations/assets/${encodeURIComponent(assetId)}/content`,
        this.config.baseUrl,
      ),
      { headers: { "x-app-token": this.config.token } },
    );
    if (!response.ok) {
      throw new ApiError(response.status, "download_failed", "The image could not be loaded.");
    }
    return response.blob();
  }

  async downloadPresentationExport(exportId: string): Promise<Blob> {
    const response = await fetch(
      new URL(
        `/api/v1/presentations/exports/${encodeURIComponent(exportId)}/download`,
        this.config.baseUrl,
      ),
      { headers: { "x-app-token": this.config.token } },
    );
    if (!response.ok) {
      throw new ApiError(response.status, "download_failed", "The export could not be downloaded.");
    }
    return response.blob();
  }

  async listPresentationVersions(presentationId: string): Promise<VersionList> {
    return this.request<VersionList>(
      `/api/v1/presentations/${encodeURIComponent(presentationId)}/versions`,
    );
  }

  async savePresentationVersion(
    presentationId: string,
    description = "Manual save",
  ): Promise<VersionRecord> {
    return this.request<VersionRecord>(
      `/api/v1/presentations/${encodeURIComponent(presentationId)}/versions?description=${encodeURIComponent(description)}`,
      { method: "POST" },
    );
  }

  async restorePresentationVersion(
    presentationId: string,
    version: number,
  ): Promise<PresentationDetail> {
    return this.request<PresentationDetail>(
      `/api/v1/presentations/${encodeURIComponent(presentationId)}/versions/restore`,
      { method: "POST", body: JSON.stringify({ version }) },
    );
  }

  async listPresentationJobs(presentationId: string): Promise<JobRecord[]> {
    return this.request<JobRecord[]>(
      `/api/v1/presentations/${encodeURIComponent(presentationId)}/jobs`,
    );
  }

  // ------------------------------------------------------------------ quality
  async getQualitySettings(projectId?: string): Promise<QualitySettings> {
    const suffix = projectId ? `?project_id=${encodeURIComponent(projectId)}` : "";
    return this.request<QualitySettings>(`/api/v1/quality/settings${suffix}`);
  }

  async updateQualitySettings(
    payload: QualitySettingsUpdate,
    projectId?: string,
  ): Promise<QualitySettings> {
    const suffix = projectId ? `?project_id=${encodeURIComponent(projectId)}` : "";
    return this.request<QualitySettings>(`/api/v1/quality/settings${suffix}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  }

  async startQualityReview(
    presentationId: string,
    payload: QualityReviewRequest = { scope: "full" },
  ): Promise<QualityReviewRun> {
    return this.request<QualityReviewRun>(
      `/api/v1/quality/presentations/${encodeURIComponent(presentationId)}/reviews`,
      { method: "POST", body: JSON.stringify(payload) },
    );
  }

  async listQualityReviews(
    presentationId: string,
    limit = 50,
  ): Promise<QualityReviewRunList> {
    return this.request<QualityReviewRunList>(
      `/api/v1/quality/presentations/${encodeURIComponent(presentationId)}/reviews?limit=${limit}`,
    );
  }

  async getQualityReview(runId: string): Promise<QualityReviewRun> {
    return this.request<QualityReviewRun>(
      `/api/v1/quality/reviews/${encodeURIComponent(runId)}`,
    );
  }

  async getQualityDashboard(presentationId: string): Promise<QualityDashboard> {
    return this.request<QualityDashboard>(
      `/api/v1/quality/presentations/${encodeURIComponent(presentationId)}/dashboard`,
    );
  }

  async getQualityReadiness(presentationId: string): Promise<QualityReadiness> {
    return this.request<QualityReadiness>(
      `/api/v1/quality/presentations/${encodeURIComponent(presentationId)}/readiness`,
    );
  }

  async listQualityFindings(
    presentationId: string,
    filters: {
      severity?: string;
      category?: string;
      status?: string;
      slideId?: string;
      reviewer?: string;
      dateFrom?: string;
      dateTo?: string;
      search?: string;
      includeStale?: boolean;
      limit?: number;
      offset?: number;
    } = {},
  ): Promise<QualityFindingList> {
    const params = new URLSearchParams();
    if (filters.severity) params.set("severity", filters.severity);
    if (filters.category) params.set("category", filters.category);
    if (filters.status) params.set("status", filters.status);
    if (filters.slideId) params.set("slide_id", filters.slideId);
    if (filters.reviewer) params.set("reviewer", filters.reviewer);
    if (filters.dateFrom) params.set("date_from", filters.dateFrom);
    if (filters.dateTo) params.set("date_to", filters.dateTo);
    if (filters.search) params.set("search", filters.search);
    if (filters.includeStale) params.set("include_stale", "true");
    if (filters.limit !== undefined) params.set("limit", String(filters.limit));
    if (filters.offset !== undefined) params.set("offset", String(filters.offset));
    const suffix = params.toString() ? `?${params.toString()}` : "";
    return this.request<QualityFindingList>(
      `/api/v1/quality/presentations/${encodeURIComponent(presentationId)}/findings${suffix}`,
    );
  }

  async getQualityFinding(findingId: string): Promise<PresentationQualityFinding> {
    return this.request<PresentationQualityFinding>(
      `/api/v1/quality/findings/${encodeURIComponent(findingId)}`,
    );
  }

  async updateQualityFinding(
    findingId: string,
    payload: QualityFindingUpdate,
  ): Promise<PresentationQualityFinding> {
    return this.request<PresentationQualityFinding>(
      `/api/v1/quality/findings/${encodeURIComponent(findingId)}`,
      { method: "PATCH", body: JSON.stringify(payload) },
    );
  }

  async getQualityFindingEvents(findingId: string): Promise<QualityFindingEvent[]> {
    return this.request<QualityFindingEvent[]>(
      `/api/v1/quality/findings/${encodeURIComponent(findingId)}/events`,
    );
  }

  async listGlossary(presentationId: string): Promise<GlossaryList> {
    return this.request<GlossaryList>(
      `/api/v1/quality/presentations/${encodeURIComponent(presentationId)}/glossary`,
    );
  }

  async createGlossary(payload: GlossaryEntryCreate): Promise<GlossaryEntry> {
    return this.request<GlossaryEntry>("/api/v1/quality/glossary", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async updateGlossary(entryId: string, payload: GlossaryEntryUpdate): Promise<GlossaryEntry> {
    return this.request<GlossaryEntry>(
      `/api/v1/quality/glossary/${encodeURIComponent(entryId)}`,
      { method: "PATCH", body: JSON.stringify(payload) },
    );
  }

  async deleteGlossary(entryId: string): Promise<void> {
    await this.request<void>(`/api/v1/quality/glossary/${encodeURIComponent(entryId)}`, {
      method: "DELETE",
    });
  }

  async listQualityApprovals(presentationId: string): Promise<QualityApprovalList> {
    return this.request<QualityApprovalList>(
      `/api/v1/quality/presentations/${encodeURIComponent(presentationId)}/approvals`,
    );
  }

  async decideQualityApproval(
    presentationId: string,
    payload: QualityApprovalRequest,
  ): Promise<QualityApprovalList> {
    return this.request<QualityApprovalList>(
      `/api/v1/quality/presentations/${encodeURIComponent(presentationId)}/approvals`,
      { method: "POST", body: JSON.stringify(payload) },
    );
  }

  async previewQualityReport(
    presentationId: string,
    runId?: string,
  ): Promise<QualityReportPreview> {
    const suffix = runId ? `?run_id=${encodeURIComponent(runId)}` : "";
    return this.request<QualityReportPreview>(
      `/api/v1/quality/presentations/${encodeURIComponent(presentationId)}/report${suffix}`,
    );
  }

  async generateQualityReport(
    presentationId: string,
    runId?: string,
  ): Promise<QualityReportRecord> {
    const suffix = runId ? `?run_id=${encodeURIComponent(runId)}` : "";
    return this.request<QualityReportRecord>(
      `/api/v1/quality/presentations/${encodeURIComponent(presentationId)}/reports${suffix}`,
      { method: "POST" },
    );
  }

  async listQualityReports(presentationId: string): Promise<QualityReportList> {
    return this.request<QualityReportList>(
      `/api/v1/quality/presentations/${encodeURIComponent(presentationId)}/reports`,
    );
  }

  async downloadQualityReport(reportId: string): Promise<Blob> {
    const response = await fetch(
      new URL(
        `/api/v1/quality/reports/${encodeURIComponent(reportId)}/download`,
        this.config.baseUrl,
      ),
      { headers: { "x-app-token": this.config.token } },
    );
    if (!response.ok) {
      throw new ApiError(response.status, "download_failed", "The report could not be downloaded.");
    }
    return response.blob();
  }

  async listPresentationEdits(
    presentationId: string,
    limit = 100,
  ): Promise<PresentationEditEventList> {
    return this.request<PresentationEditEventList>(
      `/api/v1/quality/presentations/${encodeURIComponent(presentationId)}/edits?limit=${limit}`,
    );
  }

  async undoPresentationEdit(presentationId: string): Promise<PresentationDetail> {
    return this.request<PresentationDetail>(
      `/api/v1/quality/presentations/${encodeURIComponent(presentationId)}/undo`,
      { method: "POST" },
    );
  }

  async redoPresentationEdit(presentationId: string): Promise<PresentationDetail> {
    return this.request<PresentationDetail>(
      `/api/v1/quality/presentations/${encodeURIComponent(presentationId)}/redo`,
      { method: "POST" },
    );
  }

  async comparePresentationVersions(
    presentationId: string,
    fromVersion: number,
    toVersion: number,
  ): Promise<QualityVersionComparison> {
    return this.request<QualityVersionComparison>(
      `/api/v1/quality/presentations/${encodeURIComponent(presentationId)}/versions/compare?from_version=${fromVersion}&to_version=${toVersion}`,
    );
  }

  private async request<T>(
    path: string,
    init: RequestInit = {},
    timeoutMs?: number,
  ): Promise<T> {
    const controller = new AbortController();
    const timeout = setTimeout(
      () => controller.abort(),
      timeoutMs ?? this.config.timeoutMs ?? DEFAULT_TIMEOUT_MS,
    );

    let response: Response;
    try {
      response = await fetch(new URL(path, this.config.baseUrl), {
        ...init,
        signal: controller.signal,
        headers: {
          ...(init.body instanceof FormData ? {} : { "content-type": "application/json" }),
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
