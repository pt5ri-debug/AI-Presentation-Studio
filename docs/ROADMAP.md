# Roadmap — AI Presentation Studio

Each phase ends with: tests green, docs updated, feature branch committed, pull
request opened, owner review before merge.

## Phase 0 — Foundation (complete, verified)

Deliverables: monorepo scaffold, FastAPI backend (health/meta/projects), SQLite
migrations, token auth, structured logging, typed contracts pipeline, Electron
shell with hardened window and backend supervisor, React shell with EN/AR i18n,
documentation set, GitHub Actions CI, 124 automated tests and three smoke layers.

Exit criteria: app launches end-to-end; project CRUD works through the UI;
lint, typecheck and all suites pass.

Verification outcome (branch `feature/phase-0-verification`):

* Clean clone install, typecheck, build, tests, lint and the headless desktop
  smoke all pass.
* Fixed during verification: npm 12 blocked the Electron install script (binary
  missing), a force-killed shell left an orphaned backend, `file://` navigation
  was trusted outside the bundle, `will-redirect` was unguarded, a missing
  Python interpreter crashed the main process instead of showing an error, the
  packaged window rendered blank (absolute asset URLs) and could not call the
  API (`Origin: null` refused by CORS), and development ran two backends at
  once.
* CI (six jobs, Ubuntu + Windows) is green on the verification branch.
* Open: the Windows GUI run and the full-window smoke must be executed on the
  target machine (checklist in TEST_PLAN.md).

## Phase 1 — Desktop application (complete)

Deliverables: full project management in the desktop application — dashboard,
project workspace with create/edit/rename/duplicate/open/delete, server-side
search and four sort orders, schema v2 with migration `0002`, native folder
picker over IPC, settings screen (light/dark/system theme, interface language,
backend and schema information), complete English LTR / Arabic RTL interface,
loading/empty/error/offline states, and 160 automated tests.

Exit criteria: every project workflow works through the UI, the schema upgrades
existing databases, both languages render correctly in both directions, and all
suites, lint and typecheck pass.

Deferred to a later phase (previously listed under Phase 1 hardening):

* Application menu and keyboard shortcuts.
* Window state persistence (size, position, maximised).
* Diagnostics screen (log viewer, backend restart action).
* Additional backend start retries and a recovery dialog when Python fails.

## Phase 2 — Training planner — DONE

* [x] Migration `0003_training_planner.sql`: plans, days, sessions, topics,
      objectives, activities, revisions, validation results.
* [x] Day planner with working hours, session types and trainer notes.
* [x] Topic/subtopic tree with unlimited depth (capped at 6), reordering,
      cross-session moves and cycle rejection.
* [x] Learning objectives per topic with Bloom levels and measurable outcomes.
* [x] Time allocation (instructional, breaks, unallocated, utilisation) and a
      validation engine that gates approval.
* [x] Plan lifecycle: draft → under review → approved, duplicate, archive,
      restore, delete, revision history.
* [x] Renderer planner view with six tabs, dialogs and Arabic/English strings.
* [x] Tests: 141 backend, 41 renderer (ordering invariants, confirmation
      guards, Arabic round-trip, approval gate).
* [ ] Deferred to later phases: project import/export (zip with manifest) and
      slide-bound themes — they depend on the content engine.

## Phase 3 — AI intelligence — DONE

* [x] Provider adapters behind one `AIProvider` protocol: native llama.cpp
      (default) and OpenAI-compatible (OpenAI, Azure OpenAI, local gateways).
      Anthropic is reachable through the OpenAI-compatible adapter only where
      the endpoint accepts that shape; a native adapter is not shipped.
* [x] `AIRouter` with task→provider preference, capability checks, health
      checks, ordered fallbacks and per-task overrides.
* [x] Job queue (`AIJobRunner`) with attempts, retries, timeout, cancellation
      and persisted run history; one in-flight generation per provider.
* [x] Structured output: JSON extraction, Pydantic validation, one repair
      attempt with the validation error, then a typed failure.
* [x] Consent gate for cloud providers, revocable records, local-only lock.
* [x] Secret storage abstraction (`keyring` on Windows, in-memory in tests);
      API keys never enter SQLite or an API response.
* [x] Prompt templates with EN/AR locales, versions and injection delimiters.
* [x] Migration `0004_ai_intelligence.sql` (ten tables).
* [x] API surface: providers, models, settings, routing, prompts, consent,
      tasks (create/get/list/cancel/preview), usage, local engine status/refresh.
* [x] Renderer "AI engine" view: local engine status, providers, execution mode,
      consent records, usage summary, recent tasks; EN/AR.
* [x] Tests: 363 backend, 63 renderer, 38 desktop, 2 contracts, 13 scripts.
* [ ] Deferred: streaming token output, embeddings/semantic search, cost budget
      alerts, and native Anthropic adapter.

## Phase 3b — Native GGUF engine (Option 4) — DONE

* [x] Replaced the Ollama HTTP adapter with `llama-cpp-python`, loaded in-process.
* [x] Recursive `.gguf` discovery, quantisation metadata and a persisted catalogue.
* [x] Folder picker in Electron, model selector, scan action and engine settings
      (context window, GPU layers, CPU threads).
* [x] Path confinement: model names cannot escape the configured folder.
* [x] Optional dependency: the backend and cloud providers still start when the
      native package is absent; the UI reports the missing engine.
* [x] Migration `0008_native_gguf.sql` rebuilds `ai_providers` without losing
      consent or routing references.
* [x] Tests for discovery, inference, streaming, timeout, path traversal and the
      migration.

## Phase 4 — Content and trainer engine

* Slide content generation per module with terminology glossary.
* Trainer notes, exercises, quizzes and model answers.
* Research assistance with citation capture (opt-in cloud or local).
* Arabic/English generation with direction-aware content.
* Tests: generator schemas, glossary consistency, answer-key validation.

## Phase 5 — Visual and PowerPoint engine (complete)

* [x] 28 declarative layouts with slot geometry for 16:9 and 4:3.
* [x] Ten built-in themes plus project themes; theme tokens drive fonts, colours
      and chrome.
* [x] Diagram specs rendered as native shapes: flow, workflow, timeline,
      hierarchy, cycle and matrix, mirrored for RTL.
* [x] Tables from markdown, split with repeated headers; charts only from numeric
      data (column, bar, line, pie, area).
* [x] Image assets: validated uploads, metadata, per-topic attachment.
* [x] Planning for program, day, session and topic scopes with coverage counts
      and explicit warnings; a slide budget never deletes content silently.
* [x] Slide editing, reorder, duplicate, delete, recomposition, version history
      and restore.
* [x] PPTX export through python-pptx: native editable text, tables, charts,
      shapes and speaker notes.
* [x] PDF export through ReportLab with embedded DejaVu fonts and RTL shaping;
      LibreOffice conversion is used when available.
* [x] Presentation API and renderer screen with EN/AR strings.
* [x] Tests: 363 backend and 63 renderer tests, including layout geometry,
      composition overflow, PPTX structure/notes, PDF validation and API flows.

## Phase 6 — Quality assurance and editing

* [x] Slide editing (text, notes, order, layout switch) shipped with Phase 5.
* [ ] Slide preview rendering in the renderer (HTML canvas of the element model).
* [ ] QA engine: contrast, answer keys, cross-slide consistency and fix suggestions.
* [ ] Bulk re-generation of failing slides.
* [ ] Tests: rule coverage, editor round-trip, regression on a reference deck.

## Phase 7 — Packaging and release

* Electron Builder installer (NSIS) + portable build.
* Python backend bundling (PyInstaller/Nuitka) with a frozen data directory.
* Code signing, versioning, release notes, update channel.
* Final acceptance test: five-day, ≥50-slide deck in Arabic and English, PPTX +
  PDF validated end-to-end.
* Tests: installer smoke test, upgrade path, clean-machine run.

## Deferred / candidate

* Terminology glossary editor and translation memory.
* Template marketplace (local packs).
* LMS export (SCORM) — only if demanded.
