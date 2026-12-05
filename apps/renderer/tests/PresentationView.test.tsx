import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { PresentationDetail, PresentationSummary, Slide } from "@aps/contracts";

import type { ApiClient } from "../src/api/client";
import { PresentationView } from "../src/components/presentation/PresentationView";

function slide(overrides: Partial<Slide> = {}): Slide {
  return {
    id: "s1",
    presentation_id: "deck-1",
    position: 1,
    layout: "title",
    title: "Opening",
    subtitle: "Network security",
    body: { bullets: ["First bullet", "Second bullet"] },
    notes: "Welcome the group.",
    language: "en",
    direction: "ltr",
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
    ...overrides,
  };
}

const detail = {
  id: "deck-1",
  project_id: "p1",
  plan_id: "plan-1",
  package_id: "pkg-1",
  title: "Demo deck",
  language: "en",
  direction: "ltr",
  theme_key: "corporate",
  status: "generated",
  scope: "program",
  include_notes: true,
  slide_width_in: 13.333,
  slide_height_in: 7.5,
  settings: {},
  slide_count: 2,
  current_version: 3,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
  theme: { id: "t1", key: "corporate", name: "Corporate", builtin: true },
  slides: [slide(), slide({ id: "s2", position: 2, layout: "concept", title: "Concepts" })],
} as PresentationDetail;

const summary: PresentationSummary = {
  id: "deck-1",
  project_id: "p1",
  plan_id: "plan-1",
  package_id: "pkg-1",
  title: "Demo deck",
  language: "en",
  direction: "ltr",
  theme_key: "corporate",
  status: "generated",
  scope: "program",
  slide_count: 2,
  current_version: 3,
  updated_at: "2026-01-01T00:00:00Z",
};

function makeClient() {
  return {
    listProjects: vi.fn().mockResolvedValue({
      items: [{ id: "p1", name: "Demo project" }],
      total: 1,
    }),
    listContentPackages: vi.fn().mockResolvedValue({
      items: [{ id: "pkg-1", title: "Package", plan_id: "plan-1" }],
      total: 1,
    }),
    listPresentationThemes: vi.fn().mockResolvedValue({
      items: [{ id: "t1", key: "corporate", name: "Corporate", builtin: true }],
      total: 1,
    }),
    listPresentationLayouts: vi
      .fn()
      .mockResolvedValue([{ key: "title", name: "Title", description: "", chrome: false, slots: [], supports: [] }]),
    listPresentations: vi.fn().mockResolvedValue({ items: [summary], total: 1 }),
    getPresentation: vi.fn().mockResolvedValue(detail),
    listPresentationAssets: vi.fn().mockResolvedValue({ items: [], total: 0 }),
    listPresentationExports: vi.fn().mockResolvedValue({ items: [], total: 0 }),
    listPresentationVersions: vi.fn().mockResolvedValue({ items: [], total: 0 }),
    planPresentation: vi.fn().mockResolvedValue({
      presentation_id: "deck-1",
      scope: "program",
      language: "en",
      direction: "ltr",
      estimated_slide_count: 19,
      slides: [],
      warnings: ["The content package is not approved yet."],
      coverage: { topics: 2, topics_covered: 2 },
    }),
    generatePresentation: vi.fn().mockResolvedValue(detail),
    exportPresentationPptx: vi.fn().mockResolvedValue({
      id: "exp-1",
      presentation_id: "deck-1",
      kind: "pptx",
      filename: "demo.pptx",
      byte_size: 100,
      status: "completed",
      error: "",
      slide_count: 2,
      created_at: "2026-01-01T00:00:00Z",
    }),
    updatePresentationSlide: vi.fn().mockResolvedValue(
      slide({ title: "Edited opening", body: { bullets: ["Edited bullet"] } }),
    ),
  };
}

function renderView(client: ReturnType<typeof makeClient>) {
  const onNotify = vi.fn();
  render(
    <PresentationView
      client={client as unknown as ApiClient}
      locale="en"
      onNotify={onNotify}
      projectId="p1"
    />,
  );
  return { onNotify };
}

describe("PresentationView", () => {
  it("loads a deck, plans it and shows coverage warnings", async () => {
    const client = makeClient();
    renderView(client);

    await waitFor(() => expect(client.getPresentation).toHaveBeenCalledWith("deck-1"));
    expect(screen.getAllByText("Demo deck").length).toBeGreaterThan(0);
    expect(screen.getByText("Concepts")).toBeTruthy();
    expect(screen.getByText(/v3/)).toBeTruthy();
    expect(screen.getByTestId("slide-preview")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Plan slides" }));

    await waitFor(() => expect(client.planPresentation).toHaveBeenCalled());
    expect(
      screen.getByText("19 slides planned · 2 of 2 topics covered."),
    ).toBeTruthy();
    expect(screen.getByText("The content package is not approved yet.")).toBeTruthy();
  });

  it("generates and exports a deck", async () => {
    const client = makeClient();
    renderView(client);

    await waitFor(() => expect(client.getPresentation).toHaveBeenCalled());

    fireEvent.click(screen.getByRole("button", { name: "Generate deck" }));
    await waitFor(() => expect(client.generatePresentation).toHaveBeenCalledWith("deck-1"));

    fireEvent.click(screen.getByRole("button", { name: "Export PPTX" }));
    await waitFor(() => expect(client.exportPresentationPptx).toHaveBeenCalledWith("deck-1"));
  });

  it("opens the requested deck and links back to its content package", async () => {
    const client = makeClient();
    const secondSummary = {
      ...summary,
      id: "deck-2",
      title: "Second deck",
      package_id: "pkg-2",
    };
    const secondDetail = {
      ...detail,
      id: "deck-2",
      title: "Second deck",
      package_id: "pkg-2",
    };
    client.listPresentations.mockResolvedValue({ items: [summary, secondSummary], total: 2 });
    client.getPresentation.mockImplementation(async (id: string) =>
      id === "deck-2" ? secondDetail : detail,
    );
    const onOpenContent = vi.fn();

    render(
      <PresentationView
        client={client as unknown as ApiClient}
        locale="en"
        onNotify={vi.fn()}
        projectId="p1"
        initialPresentationId="deck-2"
        onOpenContent={onOpenContent}
      />,
    );

    await waitFor(() => expect(client.getPresentation).toHaveBeenCalledWith("deck-2"));
    fireEvent.click(screen.getByRole("button", { name: "Open content package" }));
    expect(onOpenContent).toHaveBeenCalledWith("pkg-2", "p1");
  });

  it("edits a slide through the typed client", async () => {
    const client = makeClient();
    renderView(client);

    await waitFor(() => expect(client.getPresentation).toHaveBeenCalled());
    const title = screen.getByLabelText("Slide title") as HTMLInputElement;
    fireEvent.change(title, { target: { value: "Edited opening" } });
    fireEvent.change(screen.getByLabelText("Bullets (one per line)"), {
      target: { value: "Edited bullet" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save slide" }));

    await waitFor(() => expect(client.updatePresentationSlide).toHaveBeenCalled());
    expect(client.updatePresentationSlide).toHaveBeenCalledWith("s1", {
      title: "Edited opening",
      subtitle: "Network security",
      notes: "Welcome the group.",
      layout: "title",
      body: { bullets: ["Edited bullet"] },
    });
  });
});
