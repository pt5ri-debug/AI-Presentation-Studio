import type { Project, ProjectCreate, ProjectList, ErrorResponse } from "@aps/contracts";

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

  async listProjects(): Promise<ProjectList> {
    return this.request<ProjectList>("/api/v1/projects");
  }

  async createProject(payload: ProjectCreate): Promise<Project> {
    return this.request<Project>("/api/v1/projects", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async deleteProject(projectId: string): Promise<void> {
    await this.request<void>(`/api/v1/projects/${encodeURIComponent(projectId)}`, {
      method: "DELETE",
    });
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
