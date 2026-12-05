# Architecture — AI Presentation Studio

## 1. Process model

Three processes, deliberately independent:

```
┌──────────────────────────── Electron main (Node) ────────────────────────────┐
│  lifecycle · window hardening · backend supervisor · runtime IPC             │
└───────────────┬──────────────────────────────────────────────┬───────────────┘
                │ contextBridge (one channel)                  │ spawn/stop
                ▼                                              ▼
┌───────────────────────────────┐              ┌───────────────────────────────┐
│ Renderer (sandboxed Chromium) │──HTTP+token─▶│ FastAPI backend (127.0.0.1)   │
│ React + TypeScript            │              │ API → services → repositories │
└───────────────────────────────┘              │        → SQLite / AI router   │
                                               └───────────────────────────────┘
```

* The backend binds a **random free loopback port** chosen by the main process,
  so multiple instances or other apps never collide.
* The renderer never spawns processes and never touches the filesystem.
* The main process never implements domain logic; it only supervises.

### Supervision contract

| Direction | Mechanism | Failure covered |
| --- | --- | --- |
| Main → backend | `spawn(python, ["run.py"])` with `APS_PORT`, `APS_DATA_DIR`, `APS_PARENT_PID` | normal start |
| Main → backend | poll `/health/live` until ready, then read `app_token` | slow start, port races |
| Main → backend | `SIGTERM`, then `SIGKILL` after `stopTimeoutMs` | quit, crash of the shell |
| Backend → main | watchdog thread on `APS_PARENT_PID` | shell force-killed, OS session end |
| Main → renderer | single IPC channel returning the runtime config | renderer startup |
| Renderer → backend | HTTP + `x-app-token` | all API traffic |

The watchdog closes the gap where Electron dies without running `before-quit`:
without it the Python process keeps the port, the SQLite file and a loaded
GGUF model alive, and the next launch has to fight a stale instance.

## 2. Repository layout

```
apps/desktop/src
  main/      main.ts, window.ts, backend.ts, security.ts, runtime.ts, smoke.ts
  scripts/   build.mjs (esbuild), smoke.mjs (Electron smoke runner)
  preload/   preload.ts
  shared/    ipc.ts (channel names + payload types)
apps/renderer/src
  api/       typed HTTP client (ApiClient, ApiError, query/sort types)
  components/
    layout/  Sidebar, TopBar
    dashboard/  DashboardView (stats, recent projects)
    projects/   ProjectsView, ProjectCard, ProjectFormDialog,
                ProjectDetailsDialog, ConfirmDeleteDialog
    settings/   SettingsView (theme, language, backend info)
    ui/         Button, Dialog, Field, EmptyState, StatusPill, Toast, Icons
  hooks/     useProjectList, useRecentProjects, useBackendHealth, useDebouncedValue
  state/     preferences (theme + locale) persistence and document application
  i18n/      en/ar dictionaries, direction helpers, date formatting
  runtime.ts preload bridge access (runtime config, folder picker)
  styles/    design tokens, light/dark themes, logical-property layout
packages/contracts
  schemas/   JSON Schema exported from Pydantic
  src/generated/  TypeScript interfaces (do not edit)
backend/app
  core/      paths, config, errors, logging, security, watchdog
  db/        engine (connections, transactions), migrations + SQL files
  domain/    schemas (Pydantic), repositories (SQL)
  services/  use cases
  api/       deps, v1 router, routes
  ai/        provider/task contracts
```

Dependency direction is strictly inward: `api → services → domain → db/core`.
`ai` depends only on `core`. Nothing imports `api` except the app factory.

## 3. Request lifecycle

1. Renderer calls `ApiClient` with `x-app-token` from the preload bridge.
2. Middleware assigns a request id, logs method/path/status/duration (never the token).
3. `app.api.deps` resolves settings, database and services from `app.state`.
4. Route validates input with Pydantic models, calls a service.
5. Service applies business rules, calls a repository.
6. Repository runs parameterised SQL inside a transaction.
7. Errors bubble as `AppError` and are rendered as
   `{"error": {code, message, details, request_id}}`.

## 4. Desktop shell

* `buildWindowOptions` fixes hardened `webPreferences` (context isolation,
  sandbox, no node integration, no insecure content).
* `installWebContentsGuards` denies window.open, blocks off-origin navigation,
  blocks `<webview>` attachment and denies every permission request.
* Production loads `file://` and injects a strict CSP through response headers;
  dev loads the Vite server whose CSP is relaxed only for HMR.
* `ManagedBackend` spawns `python run.py` with `APS_PORT`/`APS_DATA_DIR`, waits
  for `/health/live`, and terminates the child on quit (SIGTERM then SIGKILL).
* `before-quit` defers shutdown until the backend exits, preventing orphaned
  Python processes on Windows.

### IPC surface

The renderer holds no privileges beyond these two channels; both reject extra
arguments and untrusted sender frames:

| Channel | Payload | Purpose |
| --- | --- | --- |
| `runtime:config` | `RuntimeConfigPayload` | API base URL, application token, platform, version |
| `dialog:choose-directory` | none | native folder picker; returns the chosen path or `null` |

`dialog:choose-directory` (`apps/desktop/src/main/dialogs.ts`) is the only path
by which the renderer learns about the filesystem, and it only ever receives a
path string the user explicitly picked.

## 5. Renderer composition

```
App
├── Sidebar            navigation, backend status, version
├── TopBar             page title, language switch, theme toggle
├── view               DashboardView | ProjectsView | SettingsView
├── dialogs            ProjectFormDialog | ProjectDetailsDialog | ConfirmDeleteDialog
└── Toast              success/error feedback
```

* `App` owns view selection, search/sort state, the open dialog and the toast.
* Data flows through hooks (`useProjectList`, `useRecentProjects`,
  `useBackendHealth`); every mutation calls the API and then refetches, so the
  SQLite store stays the single source of truth.
* `ApiClient` is the only module that talks HTTP; it maps error envelopes to
  `ApiError` and distinguishes network failures (`status === 0`).
* Preferences (`theme`, `locale`) live in `localStorage` under `aps.preferences`,
  are validated on read, and are applied to `<html>` (`data-theme`, `lang`,
  `dir`) so CSS and screen readers follow the choice.
* All copy comes from `i18n`; `en` and `ar` key sets must stay identical (tested).
  Layout uses logical properties (`margin-inline-*`, `inset-inline-*`) so RTL
  needs no per-component overrides.

## 6. Contracts

Pydantic models are the single source of truth:

```
Pydantic model → backend/scripts/export_schemas.py → packages/contracts/schemas/*.json
              → json-schema-to-typescript → packages/contracts/src/generated/*.ts
```

A Vitest test regenerates into a temp directory and fails on drift.

## 7. Error handling and logging

* `AppError(code, message, status_code, details)` for expected failures.
* Unhandled exceptions are logged with the request id and returned as a generic
  500 payload — no stack traces or paths leak to the renderer.
* Logging is structured JSON (`event`, `request_id`, `duration_ms`) with secret
  masking for tokens; log files rotate per app session (Phase 7).

## 8. Data layer

* SQLite in WAL mode, `foreign_keys=ON`, `busy_timeout` set, `row_factory=Row`.
* `Database.connection()` yields autocommit connections; `transaction()` commits
  or rolls back.
* `schema_migrations` records applied versions. `0001_initial.sql` created
  `projects`; `0002_projects_v2.sql` rebuilds it with the Phase 1 fields
  (see [DATA_MODEL.md](DATA_MODEL.md)). New migrations are additive files.

## 9. Extensibility points

| Concern | Extension point |
| --- | --- |
| AI providers | `backend/app/ai/providers/*` implementing `AIProvider` (Phase 3) |
| Task routing | `AI_ROUTING.md` matrix + router service |
| Slide layouts | `backend/app/presentation/layouts.py` (Phase 5) |
| Exporters | `app/presentation/pptx_renderer.py` and `pdf_export.py` behind the service |
| UI screens | Renderer route table; each screen owns its API client calls |

## 10. Deliberate non-goals in Phase 1

No AI calls, no PPTX/PDF generation, no installer, no application menu or window
state persistence yet. Contracts and seams exist so these land without
restructuring.

## 11. Training planner (Phase 2)

The planner is a vertical slice that follows the same layering as projects:

```
app/domain/schemas/training_plan.py      Pydantic models + TIME_PATTERN, MAX_DEPTH
app/domain/repositories/training_plans.py SQLite access, transactional tree writes
app/services/time_allocation.py          pure minute accounting (shared)
app/services/plan_validation.py          pure rule engine (ERROR / WARNING)
app/services/training_plans.py           use cases, detail assembly, approval gate
app/api/v1/routes/training_plans.py      HTTP surface (37 endpoints)
```

Key decisions:

* **One aggregate read.** `GET /plans/{id}` returns the whole tree plus
  `allocation` and `validation`, so the renderer never has to stitch state and
  the client cannot display a stale total.
* **Mutations return the aggregate.** Every write (day, session, topic,
  objective, activity, reorder, move) responds with the refreshed
  `TrainingPlanDetail`. The UI replaces state in one step.
* **Revision per structural write.** `_touch_plan` recomputes
  `planned_total_minutes`, bumps `revision` and appends a JSON snapshot inside
  the same transaction. `PUT /plans/{id}` accepts `expected_revision` for
  optimistic concurrency and answers 409 when stale.
* **Allocation and validation are pure functions.** `plan_allocation(days)` and
  `validate_plan(detail)` take models only; the API, the approval gate and the
  tests share them, so a rule cannot drift between layers.
* **Deleting is guarded, not silent.** Deleting a day with sessions, a session
  with topics, or a topic with subtopics/objectives answers 409 with
  `details.requires_confirmation`; the same call with `?confirm=true` proceeds.
* **Time is wall-clock text.** `HH:MM` strings keep SQLite sorting simple and
  match what trainers type. Minute arithmetic lives in `time_allocation.py`.

Renderer: `components/planner/` contains `PlannerView` (state, dialogs, API
calls), `PlannerPanels` (overview, time, validation), `PlannerEditors` (days,
topic tree, objectives) and `PlannerForms` (dialog bodies). The planner is a
top-level view (`navPlanner`) with its own project selector, and project details
offers a shortcut into it.

## 12. AI intelligence layer (Phase 3)

The AI layer is a self-contained package under `app/ai/`; nothing in it imports
FastAPI, and the HTTP surface is a thin adapter over `app/services/ai.py`.

```
app/ai/contracts.py     task/provider enums, request/result/health models, protocol
app/ai/local_models.py  GGUF discovery and path confinement
app/ai/providers/       base + llama_cpp (in-process) + openai (httpx, no SDK dependency)
app/ai/registry.py      row → adapter
app/ai/router.py        task → provider decision, capability and consent gates
app/ai/orchestrator.py  generate → extract JSON → validate → repair once → persist
app/ai/validator.py     Pydantic validation with a bounded error summary
app/ai/jobs.py          background runner (asyncio tasks, retry, timeout, cancel)
app/ai/prompts.py       template render + EN/AR selection
app/ai/consent.py       consent records and the local-only lock
app/ai/secrets.py       SecretStore: keyring (Windows) or memory (tests)
app/ai/usage.py         token/cost accounting
app/domain/repositories/ai.py   all SQL for the ten AI tables
app/services/ai.py              use cases: providers, settings, consent, tasks, usage
app/api/v1/routes/ai.py         26 endpoints under /api/v1/ai
```

Key decisions:

* **No provider SDKs.** Both adapters speak HTTP through `httpx`, so packaging
  stays small and the fake-server tests exercise the same code path as Windows.
* **Jobs are rows plus asyncio tasks.** `ai_tasks` is the durable record;
  `AIJobRunner` holds the in-flight coroutine, and a restart marks orphaned
  `running` rows as failed rather than silently resuming them.
* **Validation is not optional.** `GenerationResult.payload` exists only when
  the model output matched the task schema; otherwise the job fails with
  `validation_failed` and the model text is kept for diagnostics.
* **Consent is checked at the router, not the UI.** A cloud adapter cannot be
  reached without an active record, even from a direct API call.
* **Secrets never round-trip.** `POST /ai/providers` accepts `api_key` once,
  stores it in the OS keyring and answers with `has_credential: true`.

Renderer: `components/ai/AIStudioView.tsx` is a top-level view (`navAI`) with
six panels — local engine, providers, execution mode, consent, usage, recent
tasks. It uses the generated contract types, so a backend field rename breaks
`npm run typecheck` before it breaks a user.

## 13. Presentation engine (Phase 5)

A presentation is a plan plus an editable slide model. Content comes from an
approved Phase 4 package; layout, theme and export are deterministic and do not
call AI.

```
app/presentation/layouts.py     28 layout definitions: slot geometry, chrome, constraints
app/presentation/themes.py      ten built-in themes and token validation
app/presentation/diagrams.py    diagram specs (flow, workflow, timeline, hierarchy, cycle, matrix)
app/presentation/typography.py  font fitting and RTL-aware alignment
app/presentation/composition.py slide composition: title, body, bullets, cards, columns,
                                tables, charts, diagrams, images, footer chrome
app/presentation/charts.py      chart specs and numeric validation
app/presentation/tables.py      markdown tables, splitting and header repetition
app/presentation/media.py       image validation, sizing and placement
app/presentation/storage.py     managed asset and export paths
app/presentation/planning.py    plan generation for program/day/session/topic scopes
app/presentation/pptx_renderer.py  python-pptx writer: native text, tables, charts, shapes, notes
app/presentation/pdf_export.py     ReportLab writer with embedded DejaVu fonts and RTL shaping
app/domain/repositories/presentations.py  all SQL for the nine presentation tables
app/services/presentations.py   use cases: CRUD, plan, generate, slides, assets, exports, versions
app/api/v1/routes/presentations.py  REST surface under /api/v1/presentations
```

Key decisions:

* **Editable output is the contract.** Slides store a layout and a `SlideBody`;
  composition turns that into positioned elements, and both renderers read the
  same elements. Nothing is rasterised into a picture.
* **Diagrams are native shapes.** Flow, timeline and hierarchy nodes are drawn
  as PowerPoint shapes (and ReportLab shapes in PDF), so users can edit them and
  RTL mirroring is a coordinate transform rather than an image flip.
* **Charts require numbers.** A chart is rejected unless its series are numeric;
  the API never fabricates data to fill a visual.
* **The planner never deletes content silently.** A slide budget trims optional
  visual slides and reports a warning with the coverage counts.
* **PDF is a first-class export.** ReportLab embeds DejaVu Sans/Serif so Arabic
  and Latin render without system fonts; LibreOffice conversion is optional.
* **Exports are rows plus files.** A failed render leaves a `failed` row with a
  message instead of a missing download.
* **Versions are snapshots.** Restore writes a new version; history is never
  rewritten.

Renderer: `components/presentation/PresentationView.tsx` is a top-level view
(`navPresentations`). It loads projects, packages, themes and layouts, creates a
deck from a package, plans or generates slides, edits titles, bullets, notes and
layout, reorders/duplicates/deletes slides, uploads images, saves and restores
versions, and downloads PPTX/PDF. All payloads use the generated contract types.
