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

## Phase 1 — Desktop application hardening

* Application menu, keyboard shortcuts, window state persistence.
* Crash handling and a diagnostics screen (logs, backend status, versions).
* Backend port/token retry and graceful recovery when Python fails to start.
* Auto-update scaffolding decision (deferred to Phase 7).
* Tests: IPC contracts, startup failure paths, window state.

## Phase 2 — Training planner

* Day planner (themes, timings), module/topic/subtopic tree with ordering.
* Learning-objective drafts per day.
* Project import/export (zip with manifest), duplicate project.
* Migrations 0002+: `training_days`, `modules`, `topics`, `subtopics`, `objectives`.
* Tests: planner CRUD, ordering invariants, migration upgrades, round-trip export.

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
