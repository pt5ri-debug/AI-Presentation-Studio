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
without it the Python process keeps the port, the SQLite file and (later) an
Ollama session alive, and the next launch has to fight a stale instance.

## 2. Repository layout

```
apps/desktop/src
  main/      main.ts, window.ts, backend.ts, security.ts, runtime.ts, smoke.ts
  scripts/   build.mjs (esbuild), smoke.mjs (Electron smoke runner)
  preload/   preload.ts
  shared/    ipc.ts (channel names + payload types)
apps/renderer/src
  api/       typed HTTP client
  components/ Header, ProjectForm, ProjectList
  i18n/      en/ar dictionaries, direction helpers
  styles/    design tokens + layout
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

## 5. Contracts

Pydantic models are the single source of truth:

```
Pydantic model → backend/scripts/export_schemas.py → packages/contracts/schemas/*.json
              → json-schema-to-typescript → packages/contracts/src/generated/*.ts
```

A Vitest test regenerates into a temp directory and fails on drift.

## 6. Error handling and logging

* `AppError(code, message, status_code, details)` for expected failures.
* Unhandled exceptions are logged with the request id and returned as a generic
  500 payload — no stack traces or paths leak to the renderer.
* Logging is structured JSON (`event`, `request_id`, `duration_ms`) with secret
  masking for tokens; log files rotate per app session (Phase 7).

## 7. Data layer

* SQLite in WAL mode, `foreign_keys=ON`, `busy_timeout` set, `row_factory=Row`.
* `Database.connection()` yields autocommit connections; `transaction()` commits
  or rolls back.
* `schema_migrations` records applied versions; `0001_initial.sql` creates
  `projects`. New migrations are additive files.

## 8. Extensibility points

| Concern | Extension point |
| --- | --- |
| AI providers | `backend/app/ai/providers/*` implementing `AIProvider` (Phase 3) |
| Task routing | `AI_ROUTING.md` matrix + router service |
| Slide layouts | `backend/app/presentation/layouts/*` (Phase 5) |
| Exporters | `PPTXExporter`, `PDFExporter` behind a common interface |
| UI screens | Renderer route table; each screen owns its API client calls |

## 9. Deliberate non-goals in Phase 0

No AI calls, no PPTX/PDF generation, no installer. Contracts and seams exist so
these land without restructuring.
