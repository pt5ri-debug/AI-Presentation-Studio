// @vitest-environment node
import { describe, expect, it } from "vitest";

import { ApiClient, ApiError } from "../src/api/client";
import { sendJson, startServer } from "./helpers/http";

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

  it("creates projects with a JSON body", async () => {
    let receivedBody = "";
    const server = await startServer((_request, response, body) => {
      receivedBody = body;
      sendJson(response, 201, {
        id: "p1",
        title: "Course",
        language: "ar",
        duration_days: 3,
        status: "draft",
        schema_version: "1",
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      });
    });

    try {
      const client = new ApiClient({ baseUrl: server.url, token: "t" });
      const project = await client.createProject({
        title: "Course",
        language: "ar",
        duration_days: 3,
      });
      expect(project.id).toBe("p1");
      expect(JSON.parse(receivedBody)).toMatchObject({ title: "Course", language: "ar" });
    } finally {
      await server.close();
    }
  });
});
