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

## Phase 3 — AI intelligence

* Provider adapters: Ollama (default), OpenAI-compatible, Azure OpenAI, Anthropic.
* `AIRouter` with task→provider preferences, health checks, fallbacks, retries.
* Job queue with progress, cancellation and resume; one heavy model at a time.
* Consent gate for cloud providers, secret storage abstraction.
* Tests: adapters against fake servers, routing fallbacks, invalid JSON repair,
  cancellation, consent enforcement.

## Phase 4 — Content and trainer engine

* Slide content generation per module with terminology glossary.
* Trainer notes, exercises, quizzes and model answers.
* Research assistance with citation capture (opt-in cloud or local).
* Arabic/English generation with direction-aware content.
* Tests: generator schemas, glossary consistency, answer-key validation.

## Phase 5 — Visual and PowerPoint engine

* Diagram spec → SVG renderer, tables, image placement.
* Design system implementation (masters, layouts, theme tokens).
* PptxGenJS exporter with speaker notes; PDF exporter with embedded fonts.
* Tests: layout constraint checks, PPTX structural validation, PDF font checks.

## Phase 6 — Quality assurance and editing

* Slide preview and editing (text, notes, order, layout switch).
* QA engine: overflow, overlap, missing assets, contrast, direction, answer keys.
* Fix suggestions and bulk re-generation of failing slides.
* Tests: rule coverage, editor round-trip, regression on a reference deck.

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
