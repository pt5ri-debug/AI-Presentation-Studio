import type { Project } from "@aps/contracts";

import {
  createPlannerState,
  handlePlannerRoute,
  type PlannerState,
} from "./fakePlanner";
import { sendJson, startServer, type RunningServer } from "./http";

export interface FakeApi {
  url: string;
  projects: Project[];
  planner: PlannerState;
  calls: Array<{ method: string; path: string; body: string }>;
  close: () => Promise<void>;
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
    calls,
    close: server.close,
  };
}
