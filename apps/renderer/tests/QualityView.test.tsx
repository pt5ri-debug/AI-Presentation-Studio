import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type {
  PresentationDetail,
  PresentationQualityFinding,
  QualityDashboard,
  QualityReadiness,
  QualityRules,
  QualitySettings,
} from "@aps/contracts";

import type { ApiClient } from "../src/api/client";
import { QualityView } from "../src/components/quality/QualityView";

const now = "2026-01-01T00:00:00Z";

const rules: QualityRules = {
  max_bullets: 7,
  max_chars_per_bullet: 180,
  max_text_chars_per_slide: 1200,
  max_elements_per_slide: 16,
  min_font_pt: 11,
  min_contrast_ratio: 4.5,
  overlap_tolerance_in: 0.02,
  require_notes: true,
  require_objectives_slide: true,
  require_summary_slide: true,
  require_references: false,
  require_exercises: false,
  require_case_studies: false,
  require_pptx: false,
  require_pdf: false,
  major_blocks_approval: true,
  minor_blocks_approval: false,
  allow_major_exceptions: true,
  ai_review_enabled: false,
};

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
  created_at: now,
  updated_at: now,
  theme: { id: "t1", key: "corporate", name: "Corporate", builtin: true },
  slides: [],
} as PresentationDetail;

const finding: PresentationQualityFinding = {
  id: "f1",
  presentation_id: "deck-1",
  slide_id: "s1",
  element_id: null,
  code: "trainer_notes_missing",
  category: "notes",
  severity: "MAJOR",
  title: "Trainer notes are missing",
  description: "Slide 3 has no notes.",
  reason: "Trainers need delivery guidance.",
  recommendation: "Add speaker notes.",
  detection_method: "deterministic",
  confidence: "verified",
  status: "OPEN",
  fingerprint: "abc",
  source: "deterministic",
  first_seen_run_id: "run-1",
  last_seen_run_id: "run-1",
  stale: false,
  stale_since: null,
  reviewer: "",
  resolution_note: "",
  resolved_at: null,
  created_at: now,
  updated_at: now,
};

const dashboard: QualityDashboard = {
  presentation_id: "deck-1",
  project_id: "p1",
  project_name: "Demo project",
  title: "Demo deck",
  total_slides: 2,
  total_checks: 40,
  checks_passed: 39,
  checks_failed: 1,
  critical: 0,
  major: 1,
  minor: 0,
  suggestions: 0,
  resolved: 0,
  open: 1,
  stale: 0,
  overall_status: "failed",
  approval_status: "CORRECTIONS_REQUIRED",
  current_version: 3,
  latest_run_id: "run-1",
  last_reviewed_at: now,
  category_statuses: [
    { category: "content", status: "passed", open_count: 0, critical: 0, major: 0, minor: 0, suggestion: 0 },
    { category: "language", status: "passed", open_count: 0, critical: 0, major: 0, minor: 0, suggestion: 0 },
    { category: "visual", status: "passed", open_count: 0, critical: 0, major: 0, minor: 0, suggestion: 0 },
    { category: "data", status: "passed", open_count: 0, critical: 0, major: 0, minor: 0, suggestion: 0 },
    { category: "notes", status: "failed", open_count: 1, critical: 0, major: 1, minor: 0, suggestion: 0 },
    { category: "references", status: "passed", open_count: 0, critical: 0, major: 0, minor: 0, suggestion: 0 },
    { category: "direction", status: "passed", open_count: 0, critical: 0, major: 0, minor: 0, suggestion: 0 },
    { category: "integrity", status: "passed", open_count: 0, critical: 0, major: 0, minor: 0, suggestion: 0 },
  ],
};

const readiness: QualityReadiness = {
  presentation_id: "deck-1",
  status: "CORRECTIONS_REQUIRED",
  can_submit: true,
  can_approve: false,
  current_version: 3,
  latest_run_id: "run-1",
  latest_run_version: 3,
  blocking_finding_ids: [],
  reasons: ["1 blocking finding(s) must be resolved or excepted."],
  stale: false,
};

const settings: QualitySettings = { id: "p1", project_id: "p1", rules, created_at: now, updated_at: now };

function makeClient() {
  return {
    listProjects: vi.fn().mockResolvedValue({ items: [{ id: "p1", name: "Demo project" }], total: 1 }),
    listPresentations: vi.fn().mockResolvedValue({ items: [detail], total: 1 }),
    getPresentation: vi.fn().mockResolvedValue(detail),
    getQualityDashboard: vi.fn().mockResolvedValue(dashboard),
    getQualityReadiness: vi.fn().mockResolvedValue(readiness),
    listQualityFindings: vi.fn().mockResolvedValue({
      items: [finding],
      total: 1,
      severity_counts: { MAJOR: 1 },
      status_counts: { OPEN: 1 },
    }),
    listQualityReviews: vi.fn().mockResolvedValue({
      items: [
        {
          id: "run-1",
          presentation_id: "deck-1",
          version: 3,
          scope: "full",
          status: "completed",
          categories: [],
          slide_ids: [],
          element_ids: [],
          requested_by: "owner",
          ai_requested: false,
          ai_used: false,
          checks_total: 40,
          checks_passed: 39,
          checks_failed: 1,
          critical_count: 0,
          major_count: 1,
          minor_count: 0,
          suggestion_count: 0,
          error: "",
          started_at: now,
          completed_at: now,
          created_at: now,
        },
      ],
      total: 1,
    }),
    listGlossary: vi.fn().mockResolvedValue({ items: [], total: 0 }),
    listQualityApprovals: vi.fn().mockResolvedValue({ items: [], total: 0, exceptions: [] }),
    listQualityReports: vi.fn().mockResolvedValue({ items: [], total: 0 }),
    listPresentationEdits: vi.fn().mockResolvedValue({ items: [], total: 0 }),
    getQualitySettings: vi.fn().mockResolvedValue(settings),
    previewQualityReport: vi.fn().mockResolvedValue({
      presentation_id: "deck-1",
      title: "Demo deck",
      project_name: "Demo project",
      generated_at: now,
      review_run_id: "run-1",
      review_date: now,
      version: 3,
      scope: "full",
      checks_performed: ["content", "notes"],
      overall_result: "failed",
      findings_summary: { total: 1, open: 1, resolved: 0, critical: 0, major: 1, minor: 0, suggestion: 0 },
      severity_distribution: { CRITICAL: 0, MAJOR: 1, MINOR: 0, SUGGESTION: 0 },
      category_distribution: { content: 0, language: 0, visual: 0, data: 0, notes: 1, references: 0, direction: 0, integrity: 0 },
      findings: [finding],
      resolved_findings: [],
      unresolved_findings: [finding],
      exceptions: [],
      approval_status: "CORRECTIONS_REQUIRED",
      reviewer: "owner",
    }),
    updateQualityFinding: vi.fn().mockResolvedValue({ ...finding, status: "RESOLVED" }),
    getQualityFindingEvents: vi.fn().mockResolvedValue([
      {
        id: "e1",
        finding_id: "f1",
        run_id: "run-1",
        action: "status_changed",
        from_status: "OPEN",
        to_status: "RESOLVED",
        note: "Fixed",
        actor: "owner",
        created_at: now,
      },
    ]),
    decideQualityApproval: vi.fn().mockResolvedValue({ items: [], total: 0, exceptions: [] }),
    updateQualitySettings: vi.fn().mockResolvedValue(settings),
    createGlossary: vi.fn().mockResolvedValue({
      id: "g1",
      project_id: "p1",
      source_term: "router",
      preferred_term: "routing device",
      language: "en",
      case_sensitive: false,
      notes: "",
      active: true,
      created_at: now,
      updated_at: now,
    }),
    updateGlossary: vi.fn(),
    deleteGlossary: vi.fn().mockResolvedValue(undefined),
    generateQualityReport: vi.fn().mockResolvedValue({
      id: "rep-1",
      presentation_id: "deck-1",
      run_id: "run-1",
      filename: "demo-quality-report.pdf",
      byte_size: 1200,
      created_at: now,
      url: "/api/v1/quality/reports/rep-1/download",
    }),
    downloadQualityReport: vi.fn().mockResolvedValue(new Blob(["%PDF-"])),
    undoPresentationEdit: vi.fn().mockResolvedValue(detail),
    redoPresentationEdit: vi.fn().mockResolvedValue(detail),
    comparePresentationVersions: vi.fn().mockResolvedValue({
      presentation_id: "deck-1",
      from_version: 2,
      to_version: 3,
      added: [],
      removed: [],
      changed: [{ slide_id: "s1", title: "Opening", fields: ["title"] }],
    }),
    startQualityReview: vi.fn().mockResolvedValue({ id: "run-2" }),
  };
}

function renderView(client: ReturnType<typeof makeClient>) {
  const onNotify = vi.fn();
  render(
    <QualityView
      client={client as unknown as ApiClient}
      locale="en"
      onNotify={onNotify}
      projectId="p1"
    />,
  );
  return { onNotify };
}

describe("QualityView", () => {
  it("shows the dashboard, category status and findings", async () => {
    const client = makeClient();
    renderView(client);

    await screen.findByRole("heading", { name: "Demo deck" });
    expect((await screen.findAllByText("Failed")).length).toBeGreaterThan(0);
    expect(screen.getAllByText("Trainer notes").length).toBeGreaterThan(0);

    fireEvent.click(screen.getByRole("tab", { name: "Findings" }));
    const findingTitles = await screen.findAllByText("Trainer notes are missing");
    expect(findingTitles.length).toBeGreaterThan(0);
    fireEvent.click(findingTitles[0]!);
    await screen.findByText("Add speaker notes.");
    fireEvent.click(screen.getByRole("button", { name: "Save finding" }));
    await waitFor(() =>
      expect(client.updateQualityFinding).toHaveBeenCalledWith(
        "f1",
        expect.objectContaining({ reviewer: "owner" }),
      ),
    );
  });

  it("runs a full review and records an approval decision", async () => {
    const client = makeClient();
    renderView(client);
    await screen.findByRole("heading", { name: "Demo deck" });

    fireEvent.click(screen.getByRole("button", { name: "Run full review" }));
    await waitFor(() => expect(client.startQualityReview).toHaveBeenCalled());

    fireEvent.click(screen.getByRole("tab", { name: "Approval" }));
    await screen.findByText("Approval readiness");
    fireEvent.click(screen.getByRole("button", { name: "Approve deck" }));
    await waitFor(() =>
      expect(client.decideQualityApproval).toHaveBeenCalledWith(
        "deck-1",
        expect.objectContaining({ decision: "approve", actor: "owner" }),
      ),
    );
  });

  it("saves rules, adds a glossary term and generates a report", async () => {
    const client = makeClient();
    renderView(client);
    await screen.findByRole("heading", { name: "Demo deck" });

    fireEvent.click(screen.getByRole("tab", { name: "Rules" }));
    await screen.findByText("Max bullets per slide");
    fireEvent.click(screen.getByRole("button", { name: "Save rules" }));
    await waitFor(() => expect(client.updateQualitySettings).toHaveBeenCalled());

    fireEvent.click(screen.getByRole("tab", { name: "Glossary" }));
    fireEvent.change(screen.getByLabelText("Source term"), { target: { value: "router" } });
    fireEvent.change(screen.getByLabelText("Preferred term"), {
      target: { value: "routing device" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Add term" }));
    await waitFor(() =>
      expect(client.createGlossary).toHaveBeenCalledWith(
        expect.objectContaining({ source_term: "router", preferred_term: "routing device" }),
      ),
    );

    fireEvent.click(screen.getByRole("tab", { name: "Report" }));
    fireEvent.click(screen.getByRole("button", { name: "Generate PDF report" }));
    await waitFor(() => expect(client.generateQualityReport).toHaveBeenCalledWith("deck-1", "run-1"));
  });
});
