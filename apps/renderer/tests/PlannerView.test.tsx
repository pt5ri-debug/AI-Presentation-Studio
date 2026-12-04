import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";

import { ApiClient } from "../src/api/client";
import { PlannerView } from "../src/components/planner/PlannerView";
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
  api.calls.length = 0;
});

function renderPlanner(options: { locale?: "en" | "ar"; projectId?: string } = {}) {
  const client = new ApiClient({ baseUrl: api.url, token: "renderer-token" });
  const project = makeProject({ name: "Network security" });
  api.projects.push(project);
  const projectId = options.projectId ?? project.id;
  return render(
    <PlannerView
      client={client}
      locale={options.locale ?? "en"}
      projects={api.projects}
      projectId={projectId}
      onProjectChange={() => undefined}
      onNotify={() => undefined}
    />,
  );
}

async function createPlan(title = "Five-day programme") {
  fireEvent.click(await screen.findByRole("button", { name: "Create training plan" }));
  const dialog = await screen.findByRole("dialog");
  fireEvent.change(within(dialog).getByLabelText("Plan title"), { target: { value: title } });
  fireEvent.click(within(dialog).getByRole("button", { name: "Save" }));
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  return title;
}

describe("Training planner", () => {
  it("asks for a project before planning", () => {
    const client = new ApiClient({ baseUrl: api.url, token: "renderer-token" });
    render(
      <PlannerView
        client={client}
        locale="en"
        projects={[]}
        projectId={null}
        onProjectChange={() => undefined}
        onNotify={() => undefined}
      />,
    );
    expect(screen.getByLabelText("Project")).toBeTruthy();
  });

  it("shows the empty state and creates a plan", async () => {
    renderPlanner();

    expect(await screen.findByText("Start planning this training")).toBeTruthy();
    await createPlan("Network security programme");

    expect(await screen.findByRole("heading", { name: "Network security programme" })).toBeTruthy();
    expect(screen.getByText("Draft")).toBeTruthy();
    expect(api.calls.some((call) => call.method === "POST" && call.path.endsWith("/plans"))).toBe(
      true,
    );
  });

  it("adds a day, a session, a topic and a learning objective", async () => {
    renderPlanner();
    await createPlan();

    fireEvent.click(screen.getByRole("button", { name: "Daily planner" }));
    fireEvent.click(await screen.findByRole("button", { name: "Add day" }));
    expect(await screen.findByRole("heading", { name: /Day 1/ })).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Add session" }));
    let dialog = await screen.findByRole("dialog");
    fireEvent.change(within(dialog).getByLabelText("Session title"), {
      target: { value: "Firewall fundamentals" },
    });
    fireEvent.click(within(dialog).getByRole("button", { name: "Save" }));
    expect(await screen.findByText("Firewall fundamentals")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Topic builder" }));
    fireEvent.click(await screen.findByRole("button", { name: "Add topic" }));
    dialog = await screen.findByRole("dialog");
    fireEvent.change(within(dialog).getByLabelText("Topic title"), {
      target: { value: "Packet filtering" },
    });
    fireEvent.change(within(dialog).getByLabelText("Estimated minutes"), {
      target: { value: "45" },
    });
    fireEvent.click(within(dialog).getByRole("button", { name: "Save" }));
    expect(await screen.findByText("Packet filtering")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: /^Objectives/ }));
    fireEvent.click(await screen.findByRole("button", { name: "Add objective" }));
    dialog = await screen.findByRole("dialog");
    fireEvent.change(within(dialog).getByLabelText("Objective"), {
      target: { value: "Write a rule that blocks telnet" },
    });
    fireEvent.click(within(dialog).getByRole("button", { name: "Save" }));

    expect(await screen.findByText("Write a rule that blocks telnet")).toBeTruthy();
    await waitFor(() =>
      expect(api.calls.some((call) => call.path.includes("/objectives"))).toBe(true),
    );
  });

  it("reports validation errors for a plan without days", async () => {
    renderPlanner();
    await createPlan("Empty plan");

    fireEvent.click(screen.getAllByRole("button", { name: /^Validation/ })[0]!);
    expect(await screen.findByText("no_training_days")).toBeTruthy();
    expect(screen.getAllByText(/Error \(1\)/).length).toBeGreaterThan(0);
  });

  it("blocks approval while errors remain", async () => {
    renderPlanner();
    await createPlan("Empty plan");

    fireEvent.click(screen.getByRole("button", { name: "Approve plan" }));
    await waitFor(() =>
      expect(api.calls.some((call) => call.path.endsWith("/approve"))).toBe(true),
    );
    expect(api.planner.plans[0]?.status).toBe("draft");
  });

  it("shows time allocation for the planned day", async () => {
    renderPlanner();
    await createPlan();

    fireEvent.click(screen.getByRole("button", { name: "Daily planner" }));
    fireEvent.click(await screen.findByRole("button", { name: "Add day" }));
    await screen.findByRole("heading", { name: /Day 1/ });

    fireEvent.click(screen.getByRole("button", { name: "Add session" }));
    const dialog = await screen.findByRole("dialog");
    fireEvent.change(within(dialog).getByLabelText("Session title"), {
      target: { value: "Lecture" },
    });
    fireEvent.change(within(dialog).getByLabelText("Start time"), {
      target: { value: "09:00" },
    });
    fireEvent.change(within(dialog).getByLabelText("End time"), {
      target: { value: "10:30" },
    });
    fireEvent.click(within(dialog).getByRole("button", { name: "Save" }));
    await screen.findByText("Lecture");

    fireEvent.click(screen.getByRole("button", { name: /^Time allocation/ }));
    expect((await screen.findAllByText("1 h 30 min")).length).toBeGreaterThan(0);
  });

  it("renders Arabic labels when the locale is Arabic", async () => {
    renderPlanner({ locale: "ar" });
    expect(await screen.findByText("ابدأ التخطيط لهذا التدريب")).toBeTruthy();
    expect(screen.getByRole("button", { name: "إنشاء خطة تدريب" })).toBeTruthy();
  });
});
