import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterAll, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiClient } from "../src/api/client";
import { ContentView } from "../src/components/content/ContentView";
import { makeProject, startFakeApi, type FakeApi } from "./helpers/fakeApi";

let api: FakeApi;

beforeAll(async () => {
  api = await startFakeApi();
});

afterAll(async () => {
  await api.close();
});

beforeEach(() => {
  api.projects.length = 0;
  api.planner.plans.length = 0;
  api.content.packages.length = 0;
  api.calls.length = 0;
});

async function post(path: string, body: unknown): Promise<Response> {
  return fetch(`${api.url}${path}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
}

interface SeedPlan {
  id: string;
  days: Array<{ id: string; sessions: Array<{ id: string; topics: Array<{ id: string }> }> }>;
}

async function getPlan(planId: string): Promise<SeedPlan> {
  const response = await fetch(`${api.url}/api/v1/plans/${planId}`);
  return (await response.json()) as SeedPlan;
}

async function seedApprovedPlan(): Promise<void> {
  api.projects.push(makeProject({ id: "p1", name: "Safety programme" }));
  const planResponse = await post("/api/v1/projects/p1/plans", {
    title: "Working at height",
    training_language: "en",
  });
  const plan = (await planResponse.json()) as { id: string };

  await post(`/api/v1/plans/${plan.id}/days`, {});
  const withDay = await getPlan(plan.id);
  const dayId = withDay.days[0]?.id;
  expect(dayId).toBeTruthy();

  await post(`/api/v1/days/${dayId}/sessions`, { title: "Fall protection" });
  const withSession = await getPlan(plan.id);
  const sessionId = withSession.days[0]?.sessions[0]?.id;
  expect(sessionId).toBeTruthy();

  await post(`/api/v1/sessions/${sessionId}/topics`, {
    title: "Anchor points",
    estimated_minutes: 30,
  });
  const withTopic = await getPlan(plan.id);
  const topicId = withTopic.days[0]?.sessions[0]?.topics[0]?.id;
  expect(topicId).toBeTruthy();

  await post(`/api/v1/topics/${topicId}/objectives`, {
    description: "Identify rated anchor points",
    bloom_level: "apply",
  });
  const approve = await post(`/api/v1/plans/${plan.id}/approve`, {});
  expect(approve.status).toBe(200);
}

function renderView() {
  const client = new ApiClient({ baseUrl: api.url, token: "renderer-token" });
  const onNotify = vi.fn();
  const view = render(
    <ContentView client={client} locale="en" onNotify={onNotify} projectId="p1" />,
  );
  return { ...view, onNotify };
}

async function createPackage() {
  const option = await screen.findByRole("option", { name: "Working at height" });
  const select = option.closest("select");
  expect(select).toBeTruthy();
  fireEvent.change(select as HTMLSelectElement, { target: { value: (option as HTMLOptionElement).value } });
  fireEvent.click(screen.getByRole("button", { name: "Create package" }));
  await screen.findByRole("heading", { level: 3, name: "Working at height" });
}

describe("Content engine", () => {
  it("creates a package from an approved plan and shows the counts", async () => {
    await seedApprovedPlan();
    renderView();

    await screen.findByText("Create a content package");
    await createPackage();

    expect(screen.getAllByText("draft").length).toBeGreaterThan(0);
    const stats = document.querySelector(".stat-grid");
    expect(stats?.textContent).toContain("Topics");
    expect(stats?.textContent).toContain("1");
    expect(api.content.packages).toHaveLength(1);
  });

  it("edits topic content and persists it through the API", async () => {
    await seedApprovedPlan();
    renderView();
    await screen.findByText("Create a content package");
    await createPackage();

    fireEvent.click(screen.getByRole("tab", { name: "Topics" }));
    const topicButton = await screen.findByRole("button", { name: /Anchor points/ });
    fireEvent.click(topicButton);

    const introduction = await screen.findByLabelText("Introduction");
    fireEvent.change(introduction, { target: { value: "Anchors must be rated." } });
    const editor = screen.getByRole("heading", { name: "Topic content" }).closest("section");
    expect(editor).toBeTruthy();
    fireEvent.click(within(editor as HTMLElement).getByRole("button", { name: "Save" }));

    await waitFor(() => {
      expect(
        api.calls.some(
          (call) => call.method === "PUT" && call.path.includes("/topics/"),
        ),
      ).toBe(true);
    });
    expect(api.content.packages[0]?.contents).toBeTruthy();
  });

  it("creates a deck from the open package and hands it to the presentation view", async () => {
    const onOpenPresentation = vi.fn();
    const onNotify = vi.fn();
    const detail = {
      id: "pkg-1",
      project_id: "p1",
      plan_id: "plan-1",
      title: "Demo package",
      description: "",
      language: "en",
      training_level: "intermediate",
      target_audience: "",
      content_depth: "standard",
      status: "generated",
      approval_status: "approved",
      current_version: 1,
      last_generated_at: null,
      archived_at: null,
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
      days: [],
      counts: {},
    };
    const client = {
      listProjects: vi.fn().mockResolvedValue({
        items: [{ id: "p1", name: "Demo project" }],
        total: 1,
      }),
      listPlans: vi.fn().mockResolvedValue({ items: [], total: 0 }),
      listContentPackages: vi.fn().mockResolvedValue({ items: [detail], total: 1 }),
      getContentPackage: vi.fn().mockResolvedValue(detail),
      listPresentations: vi.fn().mockResolvedValue({ items: [], total: 0 }),
      createPresentation: vi.fn().mockResolvedValue({ id: "deck-1" }),
      planPresentation: vi.fn().mockResolvedValue({ slides: [] }),
      generatePresentation: vi.fn().mockResolvedValue({ id: "deck-1" }),
    } as unknown as ApiClient;

    render(
      <ContentView
        client={client}
        locale="en"
        onNotify={onNotify}
        projectId="p1"
        onOpenPresentation={onOpenPresentation}
      />,
    );

    await screen.findByRole("heading", { level: 3, name: "Demo package" });
    fireEvent.click(screen.getByRole("button", { name: "Create or open presentation" }));

    await waitFor(() => expect(client.createPresentation).toHaveBeenCalled());
    expect(client.planPresentation).toHaveBeenCalledWith("deck-1");
    expect(client.generatePresentation).toHaveBeenCalledWith("deck-1");
    expect(onOpenPresentation).toHaveBeenCalledWith("deck-1", "p1");
  });

  it("runs validation and lists the findings", async () => {
    await seedApprovedPlan();
    renderView();
    await screen.findByText("Create a content package");
    await createPackage();

    fireEvent.click(screen.getByRole("tab", { name: "Quality" }));
    fireEvent.click(await screen.findByRole("button", { name: "Run validation" }));

    await screen.findByText("topic_content_missing");
    expect(screen.getByText("A topic has no content.")).toBeTruthy();
  });
});
