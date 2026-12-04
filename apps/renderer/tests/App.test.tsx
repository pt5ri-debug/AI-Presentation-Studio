import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";

import { App } from "../src/App";
import { ApiClient } from "../src/api/client";
import { sendJson, startServer, type RunningServer } from "./helpers/http";

interface StoredProject {
  id: string;
  title: string;
  description: string;
  language: string;
  target_audience: string;
  duration_days: number;
  status: string;
  schema_version: string;
  created_at: string;
  updated_at: string;
}

let server: RunningServer;
let projects: StoredProject[] = [];
let nextId = 1;
let receivedTokens: string[] = [];

beforeAll(async () => {
  server = await startServer((request, response, body) => {
    receivedTokens.push(String(request.headers["x-app-token"] ?? ""));
    const url = new URL(request.url ?? "/", "http://127.0.0.1");

    if (url.pathname === "/health") {
      sendJson(response, 200, {
        status: "ready",
        database: true,
        migrations: ["0001"],
        version: "0.1.0",
        environment: "test",
        uptime_seconds: 2,
      });
      return;
    }

    if (url.pathname === "/api/v1/projects" && request.method === "GET") {
      sendJson(response, 200, {
        items: projects,
        total: projects.length,
        limit: 50,
        offset: 0,
      });
      return;
    }

    if (url.pathname === "/api/v1/projects" && request.method === "POST") {
      const payload = JSON.parse(body) as Partial<StoredProject>;
      const created: StoredProject = {
        id: `id-${nextId++}`,
        title: payload.title ?? "",
        description: payload.description ?? "",
        language: payload.language ?? "en",
        target_audience: payload.target_audience ?? "",
        duration_days: payload.duration_days ?? 1,
        status: "draft",
        schema_version: "1",
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      };
      projects = [created, ...projects];
      sendJson(response, 201, created);
      return;
    }

    if (url.pathname.startsWith("/api/v1/projects/") && request.method === "DELETE") {
      const id = url.pathname.split("/").pop();
      projects = projects.filter((project) => project.id !== id);
      response.writeHead(204);
      response.end();
      return;
    }

    sendJson(response, 404, { error: { code: "not_found", message: "missing" } });
  });
});

afterAll(async () => {
  await server.close();
});

beforeEach(() => {
  projects = [];
  nextId = 1;
  receivedTokens = [];
});

function renderApp() {
  const client = new ApiClient({ baseUrl: server.url, token: "renderer-token" });
  return render(<App client={client} />);
}

describe("App", () => {
  it("shows the connected backend and an empty project list", async () => {
    renderApp();

    await screen.findByText(/Connected/);
    expect(screen.getByText(/No projects yet/)).toBeTruthy();
    expect(receivedTokens.every((token) => token === "renderer-token")).toBe(true);
  });

  it("creates a project and shows it in the list", async () => {
    renderApp();
    await screen.findByText(/Connected/);

    fireEvent.change(screen.getByLabelText("Title"), {
      target: { value: "Cybersecurity Fundamentals" },
    });
    fireEvent.change(screen.getByLabelText("Training days"), { target: { value: "5" } });
    fireEvent.click(screen.getByRole("button", { name: "Create project" }));

    await screen.findByText("Cybersecurity Fundamentals");
    expect(screen.getByText("5 days")).toBeTruthy();
    expect(screen.getByText(/Total: 1/)).toBeTruthy();
  });

  it("blocks creation without a title", async () => {
    renderApp();
    await screen.findByText(/Connected/);

    fireEvent.click(screen.getByRole("button", { name: "Create project" }));
    await screen.findByText("Enter a project title.");
    expect(projects).toHaveLength(0);
  });

  it("deletes a project", async () => {
    projects = [
      {
        id: "id-9",
        title: "To remove",
        description: "",
        language: "en",
        target_audience: "",
        duration_days: 2,
        status: "draft",
        schema_version: "1",
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      },
    ];
    renderApp();

    await screen.findByText("To remove");
    fireEvent.click(screen.getByRole("button", { name: "Delete: To remove" }));

    await waitFor(() => expect(screen.queryByText("To remove")).toBeNull());
    expect(projects).toHaveLength(0);
  });

  it("switches to Arabic and right-to-left layout", async () => {
    renderApp();
    await screen.findByText(/Connected/);

    fireEvent.click(screen.getByRole("button", { name: "العربية" }));

    await screen.findByText("المشاريع التدريبية");
    expect(document.documentElement.dir).toBe("rtl");
    expect(document.documentElement.lang).toBe("ar");
    expect(screen.getByRole("button", { name: "إنشاء المشروع" })).toBeTruthy();
  });

  it("shows an offline banner when the backend is unreachable", async () => {
    const client = new ApiClient({
      baseUrl: "http://127.0.0.1:1",
      token: "t",
      timeoutMs: 200,
    });
    render(<App client={client} />);

    await screen.findByRole("alert");
    expect(screen.getByText(/local backend is not responding/)).toBeTruthy();
  });
});
