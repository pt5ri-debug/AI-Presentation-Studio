import type { Project } from "@aps/contracts";

import {
  createPlannerState,
  handlePlannerRoute,
  type PlannerState,
} from "./fakePlanner";
import { createContentState, handleContentRoute, type ContentState } from "./fakeContent";
import { sendJson, startServer, type RunningServer } from "./http";

export interface FakeApi {
  url: string;
  projects: Project[];
  planner: PlannerState;
  calls: Array<{ method: string; path: string; body: string }>;
  /** AI engine state the tests can inspect and mutate. */
  ai: FakeAIState;
  /** Phase 4 content packages created by the tests. */
  content: ContentState;
  close: () => Promise<void>;
}

export interface FakeAIState {
  providers: Array<Record<string, unknown>>;
  settings: Record<string, unknown>;
  consent: Array<Record<string, unknown>>;
  models: Array<Record<string, unknown>>;
  tasks: Array<Record<string, unknown>>;
  localEngineAvailable: boolean;
}

function createAIState(): FakeAIState {
  return {
    providers: [
      {
        id: "llama-cpp-local",
        kind: "llama_cpp",
        label: "GGUF models (llama.cpp)",
        base_url: null,
        default_model: "qwen2.5-7b.gguf",
        timeout_seconds: 600,
        max_retries: 0,
        enabled: true,
        has_credential: false,
        last_status: null,
        last_status_message: null,
        last_checked_at: null,
        created_at: now(),
        updated_at: now(),
      },
    ],
    settings: {
      mode: "local_only",
      default_provider_id: "llama-cpp-local",
      fallback_provider_id: null,
      allow_cloud_fallback: false,
      local_only_locked: false,
      max_context_chars: 24000,
      request_timeout_seconds: 600,
      locale: "en",
      local_models_dir: "C:/Models/GGUF",
      local_context_window: 8192,
      local_gpu_layers: 0,
      local_threads: 0,
      updated_at: now(),
    },
    consent: [],
    models: [
      {
        id: "model-1",
        provider_id: "llama-cpp-local",
        name: "qwen2.5-7b.gguf",
        quantization: "Q4_K_M",
        size_bytes: 4_600_000_000,
        capabilities: ["chat", "json", "streaming"],
        source: "discovered",
        discovered_at: now(),
      },
    ],
    tasks: [
      {
        id: "task-1",
        task: "content",
        mode: "local_only",
        provider_id: "llama-cpp-local",
        model: "qwen2.5-7b.gguf",
        status: "completed",
        request_text: "Explain loops",
        result_text: "Loops repeat work.",
        timeout_seconds: 120,
        attempts: 1,
        max_attempts: 1,
        created_at: now(),
        updated_at: now(),
        runs: [],
      },
    ],
    localEngineAvailable: true,
  };
}

function handleAIRoute(
  ai: FakeAIState,
  method: string,
  path: string,
  body: string,
): { status: number; payload?: unknown } | null {
  const json = () => (body ? JSON.parse(body) : {});

  if (path === "/api/v1/ai/providers" && method === "GET") {
    return { status: 200, payload: { items: ai.providers, total: ai.providers.length } };
  }
  if (path === "/api/v1/ai/providers" && method === "POST") {
    const payload = json() as Record<string, unknown>;
    const created = {
      id: String(payload.label ?? "provider").toLowerCase().replace(/[^a-z0-9]+/g, "-"),
      kind: payload.kind ?? "openai",
      label: payload.label,
      base_url: payload.base_url ?? "https://api.openai.com/v1",
      default_model: payload.default_model ?? "gpt-4o-mini",
      timeout_seconds: 60,
      max_retries: 1,
      enabled: true,
      has_credential: Boolean(payload.api_key),
      last_status: null,
      last_status_message: null,
      last_checked_at: null,
      created_at: now(),
      updated_at: now(),
    };
    ai.providers.push(created);
    return { status: 201, payload: created };
  }
  const testMatch = path.match(/^\/api\/v1\/ai\/providers\/([^/]+)\/test$/);
  if (testMatch && method === "POST") {
    const provider = ai.providers.find((item) => item.id === testMatch[1]);
    return {
      status: 200,
      payload: {
        provider_id: testMatch[1],
        ok: Boolean(provider),
        status: provider ? "ready" : "unavailable",
        model_count: ai.models.length,
        message: provider ? null : "Provider not found.",
      },
    };
  }
  if (path === "/api/v1/ai/models" && method === "GET") {
    return { status: 200, payload: { items: ai.models } };
  }
  if (path === "/api/v1/ai/local/status" && method === "GET") {
    const local = ai.providers.find((item) => item.kind === "llama_cpp");
    return {
      status: 200,
      payload: {
        engine: "llama_cpp",
        engine_available: ai.localEngineAvailable,
        models_dir: ai.settings.local_models_dir,
        model_count: ai.models.length,
        models: ai.models.map((model) => model.name),
        selected_model: local?.default_model ?? null,
        loaded_models: [],
        context_window: ai.settings.local_context_window,
        gpu_layers: ai.settings.local_gpu_layers,
        threads: ai.settings.local_threads,
        message: ai.localEngineAvailable ? null : "llama-cpp-python is not installed.",
      },
    };
  }
  if (path === "/api/v1/ai/local/refresh" && method === "POST") {
    return { status: 200, payload: { items: ai.models } };
  }
  const providerMatch = path.match(/^\/api\/v1\/ai\/providers\/([^/]+)$/);
  if (providerMatch && method === "PUT") {
    const index = ai.providers.findIndex((item) => item.id === providerMatch[1]);
    if (index === -1) {
      return { status: 404, payload: { error: { code: "not_found", message: "missing" } } };
    }
    ai.providers[index] = { ...ai.providers[index], ...json(), updated_at: now() };
    return { status: 200, payload: ai.providers[index] };
  }
  if (path === "/api/v1/ai/settings" && method === "GET") {
    return { status: 200, payload: ai.settings };
  }
  if (path === "/api/v1/ai/settings" && method === "PUT") {
    ai.settings = { ...ai.settings, ...json(), updated_at: now() };
    return { status: 200, payload: ai.settings };
  }
  if (path === "/api/v1/ai/consent" && method === "GET") {
    return { status: 200, payload: { items: ai.consent, total: ai.consent.length } };
  }
  if (path === "/api/v1/ai/consent" && method === "POST") {
    const record = {
      id: `consent-${ai.consent.length + 1}`,
      provider_id: "cloud",
      project_id: null,
      scope: "cloud_generation",
      purpose: "Generate",
      data_summary: "Prompt text only.",
      granted: true,
      granted_at: now(),
      revoked_at: null,
      expires_at: null,
    };
    ai.consent.push(record);
    return { status: 201, payload: record };
  }
  const consentMatch = path.match(/^\/api\/v1\/ai\/consent\/([^/]+)$/);
  if (consentMatch && method === "DELETE") {
    const index = ai.consent.findIndex((item) => item.id === consentMatch[1]);
    if (index === -1) {
      return { status: 404, payload: { error: { code: "not_found", message: "missing" } } };
    }
    const record = { ...ai.consent[index], granted: false, revoked_at: now() };
    ai.consent[index] = record;
    return { status: 200, payload: record };
  }
  if (path.startsWith("/api/v1/ai/tasks") && method === "GET") {
    return { status: 200, payload: { items: ai.tasks, total: ai.tasks.length } };
  }
  if (path.startsWith("/api/v1/ai/usage") && method === "GET") {
    return {
      status: 200,
      payload: {
        summary: {
          total_runs: 4,
          successful_runs: 3,
          failed_runs: 1,
          measured_runs: 4,
          total_tokens_measured: 812,
          estimated_cost_usd: null,
        },
        items: [],
      },
    };
  }
  return null;
}

const now = () => new Date().toISOString();

function seed(overrides: Partial<Project> = {}): Project {
  return {
    id: `p${Math.random().toString(16).slice(2, 10)}`,
    name: "Seed project",
    description: "",
    main_subject: "",
    presentation_language: "en",
    interface_language: "en",
    target_audience: "",
    training_level: "intermediate",
    training_days: 5,
    location: "",
    status: "draft",
    schema_version: "2",
    created_at: now(),
    updated_at: now(),
    last_opened_at: null,
    ...overrides,
  };
}

export function makeProject(overrides: Partial<Project> = {}): Project {
  return seed(overrides);
}

/** In-memory stand-in for the FastAPI service, with the same semantics. */
export async function startFakeApi(initial: Project[] = []): Promise<FakeApi> {
  const projects: Project[] = [...initial];
  const planner = createPlannerState();
  const ai = createAIState();
  const content = createContentState();
  const calls: FakeApi["calls"] = [];

  const server: RunningServer = await startServer((request, response, body) => {
    const url = new URL(request.url ?? "/", "http://127.0.0.1");
    const method = request.method ?? "GET";
    calls.push({ method, path: url.pathname + url.search, body });

    if (url.pathname === "/health") {
      sendJson(response, 200, {
        status: "ready",
        database: true,
        migrations: ["0001", "0002"],
        version: "0.2.0",
        environment: "test",
        uptime_seconds: 3,
      });
      return;
    }

    if (url.pathname === "/api/v1/projects" && method === "GET") {
      const search = (url.searchParams.get("search") ?? "").trim().toLowerCase();
      const sort = url.searchParams.get("sort") ?? "updated";
      const limit = Number(url.searchParams.get("limit") ?? 50);
      const offset = Number(url.searchParams.get("offset") ?? 0);
      let items = projects.filter((project) =>
        search
          ? [project.name, project.description ?? "", project.main_subject ?? ""].some((value) =>
              value.toLowerCase().includes(search),
            )
          : true,
      );
      items = [...items].sort((a, b) => {
        if (sort === "name") {
          return a.name.localeCompare(b.name);
        }
        if (sort === "created") {
          return b.created_at.localeCompare(a.created_at);
        }
        if (sort === "recent") {
          return (b.last_opened_at ?? b.updated_at).localeCompare(a.last_opened_at ?? a.updated_at);
        }
        return b.updated_at.localeCompare(a.updated_at);
      });
      sendJson(response, 200, {
        items: items.slice(offset, offset + limit),
        total: items.length,
        limit,
        offset,
        query: search || null,
      });
      return;
    }

    if (url.pathname === "/api/v1/projects" && method === "POST") {
      const payload = JSON.parse(body) as Partial<Project>;
      if (!payload.name || !payload.name.trim()) {
        sendJson(response, 422, {
          error: {
            code: "validation_failed",
            message: "The request payload is invalid.",
            details: { errors: [{ loc: ["body", "name"], msg: "required", type: "value_error" }] },
          },
        });
        return;
      }
      const created = seed({ ...payload, name: payload.name.trim() });
      projects.unshift(created);
      sendJson(response, 201, created);
      return;
    }

    const match = url.pathname.match(/^\/api\/v1\/projects\/([^/]+)(\/open|\/duplicate)?$/);
    if (match) {
      const [, id, action] = match;
      const index = projects.findIndex((project) => project.id === id);
      if (index === -1) {
        sendJson(response, 404, {
          error: { code: "not_found", message: "Project not found.", details: { project_id: id } },
        });
        return;
      }
      const project = projects[index] as Project;

      if (action === "/open" && method === "POST") {
        const opened = { ...project, last_opened_at: now() };
        projects[index] = opened;
        sendJson(response, 200, opened);
        return;
      }

      if (action === "/duplicate" && method === "POST") {
        const copy = seed({ ...project, id: `c${Math.random().toString(16).slice(2, 10)}`, name: `${project.name} (copy)`, last_opened_at: null });
        projects.unshift(copy);
        sendJson(response, 201, copy);
        return;
      }

      if (method === "GET") {
        sendJson(response, 200, project);
        return;
      }

      if (method === "PUT") {
        const payload = JSON.parse(body) as Partial<Project>;
        if (!payload.name || !payload.name.trim()) {
          sendJson(response, 422, {
            error: {
              code: "validation_failed",
              message: "The request payload is invalid.",
              details: { errors: [{ loc: ["body", "name"], msg: "required", type: "value_error" }] },
            },
          });
          return;
        }
        const updated: Project = {
          ...project,
          ...payload,
          name: payload.name.trim(),
          id: project.id,
          updated_at: now(),
        };
        projects[index] = updated;
        sendJson(response, 200, updated);
        return;
      }

      if (method === "DELETE") {
        projects.splice(index, 1);
        response.writeHead(204);
        response.end();
        return;
      }
    }

    const aiResult = handleAIRoute(ai, method, url.pathname, body);
    if (aiResult) {
      if (aiResult.payload === undefined) {
        response.writeHead(aiResult.status);
        response.end();
      } else {
        sendJson(response, aiResult.status, aiResult.payload);
      }
      return;
    }

    const contentResult = handleContentRoute(
      content,
      planner,
      method,
      url.pathname,
      url.searchParams,
      body,
    );
    if (contentResult) {
      if (contentResult.payload === undefined) {
        response.writeHead(contentResult.status);
        response.end();
      } else {
        sendJson(response, contentResult.status, contentResult.payload);
      }
      return;
    }

    const plannerResult = handlePlannerRoute(
      planner,
      method,
      url.pathname,
      url.searchParams,
      body,
    );
    if (plannerResult) {
      if (plannerResult.payload === undefined) {
        response.writeHead(plannerResult.status);
        response.end();
      } else {
        sendJson(response, plannerResult.status, plannerResult.payload);
      }
      return;
    }

    sendJson(response, 404, { error: { code: "not_found", message: "Unknown route" } });
  });

  return {
    url: server.url,
    projects,
    planner,
    ai,
    content,
    calls,
    close: server.close,
  };
}
