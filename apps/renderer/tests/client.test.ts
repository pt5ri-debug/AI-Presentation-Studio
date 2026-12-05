// @vitest-environment node
import { describe, expect, it } from "vitest";

import { ApiClient, ApiError } from "../src/api/client";
import { sendJson, startServer } from "./helpers/http";

describe("ApiClient AI endpoints", () => {
  it("sends AI payloads as JSON and reads typed responses", async () => {
    const seen: Array<{ method: string; path: string; body: string; token: string }> = [];
    const server = await startServer((request, response, body) => {
      seen.push({
        method: request.method ?? "GET",
        path: request.url ?? "",
        body,
        token: String(request.headers["x-app-token"] ?? ""),
      });
      sendJson(response, 200, {
        id: "task-1",
        task: "content",
        mode: "local_only",
        status: "pending",
        request_text: "Explain loops",
        timeout_seconds: 120,
        attempts: 0,
        max_attempts: 1,
        created_at: "2026-01-01T00:00:00+00:00",
        updated_at: "2026-01-01T00:00:00+00:00",
      });
    });

    try {
      const client = new ApiClient({ baseUrl: server.url, token: "tok" });
      const task = await client.createAITask({
        task: "content",
        prompt: "Explain loops",
        mode: "local_only",
      });

      expect(task.id).toBe("task-1");
      expect(seen[0]?.method).toBe("POST");
      expect(seen[0]?.path).toBe("/api/v1/ai/tasks");
      expect(seen[0]?.token).toBe("tok");
      expect(JSON.parse(seen[0]?.body ?? "{}")).toMatchObject({
        task: "content",
        prompt: "Explain loops",
        mode: "local_only",
      });
    } finally {
      await server.close();
    }
  });

  it("surfaces consent_required details from the backend", async () => {
    const server = await startServer((_request, response) => {
      sendJson(response, 403, {
        error: {
          code: "consent_required",
          message: "Cloud processing requires your consent.",
          details: { provider_id: "cloud", data_summary: "Prompt text only." },
          request_id: "r1",
        },
      });
    });

    try {
      const client = new ApiClient({ baseUrl: server.url, token: "tok" });
      const error = (await client
        .createAITask({ task: "content", prompt: "x", mode: "cloud_only" })
        .catch((caught: unknown) => caught)) as ApiError;

      expect(error.code).toBe("consent_required");
      expect(error.status).toBe(403);
      expect(error.details.data_summary).toBe("Prompt text only.");
    } finally {
      await server.close();
    }
  });
});

describe("ApiClient", () => {
  it("sends the app token and parses health", async () => {
    let receivedToken = "";
    const server = await startServer((request, response) => {
      receivedToken = String(request.headers["x-app-token"] ?? "");
      sendJson(response, 200, {
        status: "ready",
        database: true,
        migrations: ["0001"],
        version: "0.1.0",
        environment: "test",
        uptime_seconds: 1.5,
      });
    });

    try {
      const client = new ApiClient({ baseUrl: server.url, token: "secret-token" });
      const health = await client.health();
      expect(health.status).toBe("ready");
      expect(health.migrations).toEqual(["0001"]);
      expect(receivedToken).toBe("secret-token");
    } finally {
      await server.close();
    }
  });

  it("maps backend error envelopes to ApiError", async () => {
    const server = await startServer((_request, response) => {
      sendJson(response, 401, {
        error: {
          code: "unauthorized",
          message: "A valid application token is required.",
          details: { hint: "missing" },
          request_id: "abc",
        },
      });
    });

    try {
      const client = new ApiClient({ baseUrl: server.url, token: "" });
      const error = await client.health().catch((caught: unknown) => caught);

      expect(error).toBeInstanceOf(ApiError);
      const apiError = error as ApiError;
      expect(apiError.status).toBe(401);
      expect(apiError.code).toBe("unauthorized");
      expect(apiError.requestId).toBe("abc");
      expect(apiError.details).toEqual({ hint: "missing" });
      expect(apiError.isNetworkError).toBe(false);
    } finally {
      await server.close();
    }
  });

  it("reports unreachable backends as network errors", async () => {
    const server = await startServer((_request, response) => sendJson(response, 200, {}));
    const { url } = server;
    await server.close();

    const client = new ApiClient({ baseUrl: url, token: "t", timeoutMs: 500 });
    const error = (await client.health().catch((caught: unknown) => caught)) as ApiError;

    expect(error).toBeInstanceOf(ApiError);
    expect(error.code).toBe("network_error");
    expect(error.status).toBe(0);
    expect(error.isNetworkError).toBe(true);
  });

  it("aborts slow requests", async () => {
    const server = await startServer((_request, response) => {
      setTimeout(() => sendJson(response, 200, { status: "ready" }), 300);
    });

    try {
      const client = new ApiClient({ baseUrl: server.url, token: "t", timeoutMs: 40 });
      const error = (await client.health().catch((caught: unknown) => caught)) as ApiError;
      expect(error).toBeInstanceOf(ApiError);
      expect(error.code).toBe("network_error");
    } finally {
      await server.close();
    }
  });

  it("handles 204 responses without a body", async () => {
    const server = await startServer((_request, response) => {
      response.writeHead(204);
      response.end();
    });

    try {
      const client = new ApiClient({ baseUrl: server.url, token: "t" });
      await expect(client.deleteProject("abc")).resolves.toBeUndefined();
    } finally {
      await server.close();
    }
  });

  it("builds list queries with search, sort and paging", async () => {
    let receivedUrl = "";
    const server = await startServer((request, response) => {
      receivedUrl = request.url ?? "";
      sendJson(response, 200, { items: [], total: 0, limit: 10, offset: 0, query: "net" });
    });

    try {
      const client = new ApiClient({ baseUrl: server.url, token: "t" });
      await client.listProjects({ search: "net", sort: "recent", limit: 10, offset: 20 });
      const url = new URL(receivedUrl, "http://127.0.0.1");
      expect(url.pathname).toBe("/api/v1/projects");
      expect(url.searchParams.get("search")).toBe("net");
      expect(url.searchParams.get("sort")).toBe("recent");
      expect(url.searchParams.get("limit")).toBe("10");
      expect(url.searchParams.get("offset")).toBe("20");
    } finally {
      await server.close();
    }
  });

  it("sends updates, duplicates and opens with the right verbs", async () => {
    const seen: string[] = [];
    const server = await startServer((request, response) => {
      seen.push(`${request.method} ${request.url}`);
      sendJson(response, 200, { id: "abc", name: "x" });
    });

    try {
      const client = new ApiClient({ baseUrl: server.url, token: "t" });
      await client.updateProject("abc", { name: "x" });
      await client.duplicateProject("abc");
      await client.openProject("abc");
      expect(seen).toEqual([
        "PUT /api/v1/projects/abc",
        "POST /api/v1/projects/abc/duplicate",
        "POST /api/v1/projects/abc/open",
      ]);
    } finally {
      await server.close();
    }
  });

  it("treats 204 responses as empty successes", async () => {
    const server = await startServer((_request, response) => {
      response.writeHead(204);
      response.end();
    });

    try {
      const client = new ApiClient({ baseUrl: server.url, token: "t" });
      await expect(client.deleteProject("abc")).resolves.toBeUndefined();
    } finally {
      await server.close();
    }
  });

  it("creates projects with a JSON body", async () => {
    let receivedBody = "";
    const server = await startServer((_request, response, body) => {
      receivedBody = body;
      sendJson(response, 201, {
        id: "p1",
        name: "Course",
        presentation_language: "ar",
        training_days: 3,
        status: "draft",
        schema_version: "2",
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
        last_opened_at: null,
      });
    });

    try {
      const client = new ApiClient({ baseUrl: server.url, token: "t" });
      const project = await client.createProject({
        name: "Course",
        presentation_language: "ar",
        training_days: 3,
      });
      expect(project.id).toBe("p1");
      expect(JSON.parse(receivedBody)).toMatchObject({
        name: "Course",
        presentation_language: "ar",
      });
    } finally {
      await server.close();
    }
  });
});
