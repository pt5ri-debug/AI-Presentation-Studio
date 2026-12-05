import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";

import { App } from "../src/App";
import { ApiClient } from "../src/api/client";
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
  api.calls.length = 0;
  localStorage.clear();
});

function renderApp(options: { locale?: "en" | "ar"; theme?: "light" | "dark" } = {}) {
  const client = new ApiClient({ baseUrl: api.url, token: "renderer-token" });
  return render(
    <App
      client={client}
      initialPreferences={{ locale: options.locale ?? "en", theme: options.theme ?? "light" }}
    />,
  );
}

async function goToProjects() {
  fireEvent.click(screen.getByRole("button", { name: "Projects" }));
  await screen.findByRole("heading", { level: 1, name: "Projects" });
}

async function createProject(name: string, days?: string) {
  fireEvent.click(screen.getByRole("button", { name: "New project" }));
  const dialog = await screen.findByRole("dialog");
  fireEvent.change(within(dialog).getByLabelText("Project name"), { target: { value: name } });
  if (days) {
    fireEvent.change(within(dialog).getByLabelText("Training days"), { target: { value: days } });
  }
  fireEvent.click(within(dialog).getByRole("button", { name: "Create project" }));
  await screen.findByText(name);
}

describe("App shell", () => {
  it("starts on the dashboard with an empty state", async () => {
    renderApp();

    expect(screen.getByRole("heading", { level: 1, name: "Dashboard" })).toBeTruthy();
    await screen.findByText("Start your first training project");
    expect(screen.getByTestId("stat-projects").textContent).toBe("0");
    expect(screen.getByRole("button", { name: "Create your first project" })).toBeTruthy();
  });

  it("navigates between the dashboard, projects and settings", async () => {
    renderApp();

    await goToProjects();
    expect(screen.getByRole("button", { name: "New project" })).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Settings" }));
    await screen.findByRole("heading", { level: 1, name: "Settings" });
    expect(screen.getByText("Appearance")).toBeTruthy();
    await screen.findByText("0001, 0002");
  });

  it("opens the AI engine view from the sidebar", async () => {
    renderApp();

    fireEvent.click(screen.getByRole("button", { name: "AI engine" }));
    await screen.findByRole("heading", { level: 1, name: "AI engine" });

    expect(await screen.findByText("GGUF models (llama.cpp)")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Scan models" })).toBeTruthy();
  });

  it("shows the backend status and version in the sidebar", async () => {
    renderApp();

    await screen.findByText("Connected");
    expect(screen.getByText(/Version 0\.2\.0/)).toBeTruthy();
  });

  it("switches to Arabic and right-to-left layout", async () => {
    renderApp();
    await screen.findByText("Connected");

    fireEvent.click(screen.getByRole("button", { name: "العربية" }));

    await screen.findByRole("heading", { level: 1, name: "لوحة المعلومات" });
    expect(document.documentElement.dir).toBe("rtl");
    expect(document.documentElement.lang).toBe("ar");
    expect(screen.getByRole("button", { name: "المشاريع" })).toBeTruthy();
  });

  it("persists the theme preference and applies it to the document", async () => {
    renderApp();
    await screen.findByText("Connected");
    expect(document.documentElement.dataset.theme).toBe("light");

    fireEvent.click(screen.getByRole("button", { name: /Theme/ }));

    await waitFor(() => expect(document.documentElement.dataset.theme).toBe("dark"));
    expect(JSON.parse(localStorage.getItem("aps.preferences") ?? "{}")).toMatchObject({
      theme: "dark",
    });
  });

  it("shows an offline banner when the backend is unreachable", async () => {
    const client = new ApiClient({ baseUrl: "http://127.0.0.1:1", token: "t", timeoutMs: 200 });
    render(<App client={client} initialPreferences={{ locale: "en", theme: "light" }} />);

    const alert = await screen.findByRole("alert");
    expect(within(alert).getByText("The local backend is not responding")).toBeTruthy();
    expect(alert.getAttribute("class")).toContain("banner-error");
  });
});

describe("Project workflows", () => {
  it("creates a project through the new project dialog", async () => {
    renderApp();
    await goToProjects();
    await createProject("Cybersecurity Fundamentals", "5");

    expect(api.projects).toHaveLength(1);
    expect(api.projects[0]!.name).toBe("Cybersecurity Fundamentals");
    expect(api.projects[0]!.training_days).toBe(5);
    expect(screen.getByText("Project created.")).toBeTruthy();
  });

  it("blocks creation without a name", async () => {
    renderApp();
    await goToProjects();

    fireEvent.click(screen.getByRole("button", { name: "New project" }));
    const dialog = await screen.findByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Create project" }));

    await screen.findByText("Enter a project name.");
    expect(api.projects).toHaveLength(0);
  });

  it("edits a project", async () => {
    api.projects.push(makeProject({ name: "Old name", training_days: 2 }));
    renderApp();
    await goToProjects();

    await screen.findByText("Old name");
    fireEvent.click(screen.getByRole("button", { name: "Edit: Old name" }));
    const dialog = await screen.findByRole("dialog");
    const nameInput = within(dialog).getByLabelText("Project name");
    fireEvent.change(nameInput, { target: { value: "New name" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Save changes" }));

    await screen.findByText("New name");
    expect(api.projects[0]!.name).toBe("New name");
  });

  it("renames a project from the details dialog", async () => {
    api.projects.push(makeProject({ name: "Before" }));
    renderApp();
    await goToProjects();

    fireEvent.click(await screen.findByRole("button", { name: "Before" }));
    const details = await screen.findByRole("dialog");
    fireEvent.click(within(details).getByRole("button", { name: "Rename" }));

    const form = await screen.findByRole("dialog");
    fireEvent.change(within(form).getByLabelText("Project name"), { target: { value: "After" } });
    fireEvent.click(within(form).getByRole("button", { name: "Save changes" }));

    await screen.findByText("After");
    expect(screen.getByText("Project renamed.")).toBeTruthy();
  });

  it("duplicates a project", async () => {
    api.projects.push(makeProject({ name: "Original" }));
    renderApp();
    await goToProjects();

    fireEvent.click(await screen.findByRole("button", { name: "Duplicate: Original" }));

    await screen.findByText("Original (copy)");
    expect(api.projects).toHaveLength(2);
  });

  it("deletes a project only after confirmation", async () => {
    api.projects.push(makeProject({ name: "Temporary" }));
    renderApp();
    await goToProjects();

    fireEvent.click(await screen.findByRole("button", { name: "Delete: Temporary" }));
    const dialog = await screen.findByRole("dialog");
    expect(api.projects).toHaveLength(1);

    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(api.projects).toHaveLength(1);

    fireEvent.click(screen.getByRole("button", { name: "Delete: Temporary" }));
    fireEvent.click(await screen.findByTestId("confirm-delete"));

    await waitFor(() => expect(screen.queryByText("Temporary")).toBeNull());
    expect(api.projects).toHaveLength(0);
  });

  it("opens a project and records it on the dashboard", async () => {
    api.projects.push(makeProject({ name: "Opened course" }));
    renderApp();

    fireEvent.click(await screen.findByRole("button", { name: /Opened course/ }));

    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText("Project ID")).toBeTruthy();
    await waitFor(() => expect(api.projects[0]!.last_opened_at).not.toBeNull());
  });

  it("filters projects with the search field", async () => {
    api.projects.push(makeProject({ name: "Network Security" }));
    api.projects.push(makeProject({ name: "Data Engineering" }));
    renderApp();
    await goToProjects();

    await screen.findByText("Network Security");
    fireEvent.change(screen.getByRole("searchbox", { name: "Search projects" }), {
      target: { value: "data" },
    });

    await waitFor(() => expect(screen.queryByText("Network Security")).toBeNull());
    expect(screen.getByText("Data Engineering")).toBeTruthy();
  });

  it("shows a no-results state for an unmatched search", async () => {
    api.projects.push(makeProject({ name: "Only project" }));
    renderApp();
    await goToProjects();

    await screen.findByText("Only project");
    fireEvent.change(screen.getByRole("searchbox", { name: "Search projects" }), {
      target: { value: "zzz" },
    });

    await screen.findByText("No matching projects");
  });
});
