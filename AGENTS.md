# AGENTS.md — working in this repository

Guidance for AI agents and contributors. Keep it short, accurate and current.

## Commands

| Task | Command |
| --- | --- |
| Install JS deps | `npm install` (or `npm ci` on a clean clone) |
| Install Python deps | `npm run backend:install` |
| Run app | `npm run dev` |
| All JS tests | `npm test` |
| Dev-script tests | `npm run test:scripts` (node:test) |
| Backend tests | `npm run backend:test` |
| Typecheck | `npm run typecheck` |
| Lint + format check | `npm run lint` |
| Auto-format backend | `node scripts/python.mjs format` |
| Regenerate contracts | `npm run contracts:generate` |
| Build desktop bundles | `npm run build -w @aps/desktop` |
| Build renderer | `npm run build -w @aps/renderer` |
| Desktop smoke, no display | `npm run smoke:api` |
| Full window smoke | `npm run smoke:desktop` (needs a display or `xvfb-run -a`) |

Single test: `node scripts/python.mjs test -- -k create` for pytest
(`cd backend && .venv/bin/python -m pytest tests/test_projects_api.py -k create`
on POSIX) and `npx vitest run tests/client.test.ts` inside the workspace.

## Layout

```
apps/desktop   Electron main + preload (TypeScript, bundled with esbuild)
apps/renderer  React UI (Vite, Vitest, jsdom): components/{layout,dashboard,projects,planner,ai,settings,ui},
               hooks/ (data fetching), state/preferences.ts, api/client.ts, i18n/
packages/contracts  Generated TS types from backend JSON Schema
backend        FastAPI app: core/, db/, domain/, services/, api/, ai/
               ai/: contracts, providers/{base,ollama,openai}, registry, router, orchestrator,
               validator, jobs, prompts, consent, secrets, usage
docs           SRS, architecture, data model, AI routing, design, security, tests
scripts        dev orchestrator
```

## Rules

1. **Layering.** Renderer → HTTP → API routes → services → repositories → SQLite.
   Never import backend internals into the renderer; use `@aps/contracts` types.
2. **Schemas first.** Add or change Pydantic models in `backend/app/domain/schemas`,
   then run `npm run contracts:generate`. Do not hand-edit
   `packages/contracts/src/generated`.
3. **Migrations.** Schema changes require a new `backend/app/db/migrations/NNNN_*.sql`
   file. Never edit an applied migration; bump `SCHEMA_VERSION` when the shape changes.
4. **Security.** No `nodeIntegration`, no `remote`, no shell execution of
   AI output, no secrets in code or logs. New IPC channels must validate their
   arguments and check the sender origin (see `apps/desktop/src/main/runtime.ts`
   and `dialogs.ts`). The renderer may only learn about the filesystem through
   `dialog:choose-directory`, which returns a path string and nothing else.
5. **Tests.** Every feature gets automated tests that exercise real code paths
   (real HTTP servers, real SQLite files, real child processes). Avoid mocks.
6. **i18n.** All user-visible strings go through `apps/renderer/src/i18n` for both
   `en` and `ar`; keep key sets identical (there is a test for it). Use logical
   CSS properties so RTL works without overrides.
7. **Style.** Python: ruff (`E,F,I,UP,B,SIM,ASYNC,S`, line length 100). TypeScript:
   strict mode, `noUncheckedIndexedAccess`, no `any` in new code.
8. **Renderer state.** `App` owns navigation, search/sort, dialogs and toasts;
   screens are presentational and receive data + callbacks. Data comes from
   `hooks/useProjects.ts`; every mutation calls `ApiClient` and then refetches so
   the database stays the source of truth. Preferences (theme, locale) persist in
   `localStorage` under `aps.preferences` and are applied to `<html>`
   (`data-theme`, `lang`, `dir`) — do not set them anywhere else.
9. **No new dependencies** without a clear justification recorded in the PR.

## Training planner (Phase 2)

* Layering is the same as projects, plus two pure services that must stay pure:
  `services/time_allocation.py` (minute maths) and `services/plan_validation.py`
  (ERROR/WARNING rules). The API, the approval gate and the tests all call them;
  do not re-implement minute or rule logic in routes or in the renderer.
* Every planner mutation returns the refreshed `TrainingPlanDetail`
  (`GET /api/v1/plans/{id}`). The renderer replaces state with that payload —
  never patch nested arrays by hand.
* `_touch_plan()` in the repository recomputes `planned_total_minutes`, bumps
  `revision` and appends a `plan_revisions` snapshot. Any new write path must go
  through it, inside the same transaction, or history and totals drift.
* Root-level topics need `parent_id IS NULL`; the repository uses the sentinel
  `ROOT = "__root__"` for `parent=` filters because `None` already means "no
  parent filter". Do not collapse the two.
* Deletes that would orphan children answer 409 with
  `details.requires_confirmation`; the UI repeats the call with `?confirm=true`.
* Tests live in `backend/tests/test_training_plans_api.py` (API),
  `test_time_allocation.py` and `test_plan_validation.py` (pure), and
  `apps/renderer/tests/PlannerView.test.tsx` (UI against
  `tests/helpers/fakePlanner.ts`). When you add an endpoint, add it to the fake
  planner too or the UI tests will 404.

## Gotchas

* **npm 12 blocks install scripts by default.** Electron downloads its binary in
  a `postinstall`; the root `package.json` lists `electron` and `esbuild` under
  `allowScripts` (RFC npm/rfcs#868). If `node_modules/electron/dist` is missing,
  run `npm rebuild electron`. Add new packages there only after review.
* **CI runs on GitHub Actions** (`.github/workflows/ci.yml`): backend 3.11+3.13,
  frontend, contract drift, xvfb desktop smoke, and a Windows job without GUI.
  Reproduce a red job locally with the same commands before pushing.
* **Smoke modes.** `APS_SMOKE=backend` runs the main-process/backend handshake
  and exits with a JSON report; `APS_SMOKE=full` also loads the window. Both exit
  non-zero on failure. In containers without a Chromium SUID sandbox add
  `-- --no-sandbox` (never in CI or production).
* **`base: './'` in `apps/renderer/vite.config.ts` is load-bearing.** The
  packaged window loads `file://.../index.html`; absolute `/assets/...` URLs
  resolve to the filesystem root and the window renders blank. The full smoke
  catches it by asserting the mounted heading.
* **CORS for `file://`.** A `file://` page sends `Origin: null`, so the shell
  passes `APS_CORS_ORIGINS` for the renderer origin. Do not widen it further;
  the token remains the authentication boundary.
* **Backend lifetime.** The backend gets `APS_PARENT_PID` and exits by itself
  when the shell disappears; do not remove the watchdog or the setting.

* The Electron main process reads the backend token from `<data-dir>/app_token`;
  the backend writes it at startup, so the token is read *after* `/health/live`.
* `scripts/dev.mjs` chooses a free port per run; hard-coding 8756 only works when
  starting the backend manually.
* jsdom provides its own `AbortController`, which Node's `fetch` rejects. The
  renderer test setup bridges that mismatch — do not "fix" it in `ApiClient`.
* Vitest must be v3 with Vite 6; v2 pulls its own Vite copy and breaks typings.
* **Windows spawns.** `npm`/`npx` are `.cmd` shims there and `spawn()` cannot
  execute them without a shell, so `scripts/dev.mjs` resolves commands through
  `scripts/dev-platform.mjs` (npm's own entry point via `npm_execpath`, Electron's
  binary from the package export). Never call `spawn("npm", …)` directly.
* **Python range.** The backend needs CPython 3.11–3.13 (`pydantic 2.10` pins
  `pydantic-core`, which has no wheels beyond 3.13). A newer interpreter installs
  pydantic without its compiled extension, so `dev.mjs` and `scripts/python.mjs`
  both refuse to run outside the range and print the recovery steps.
* `npm run dev` must be started from the repository root; extra arguments are
  forwarded to Electron (`npm run dev -- --no-sandbox` in containers).
* The Vite dev server proxies `/api` and `/health` to `VITE_BACKEND_ORIGIN`
  (default `http://127.0.0.1:8756`) so a plain browser shares an origin with the
  API. Set `VITE_APP_TOKEN` to the backend's `app_token` when developing in a
  browser; Electron injects both through the preload bridge instead.
* Project updates are partial: `PUT /api/v1/projects/{id}` only changes the
  supplied fields (`ProjectUpdate` fields are optional, `null` means "unchanged").
  The rename dialog sends `{"name": ...}` only — do not send defaults for
  untouched fields or you will overwrite stored values.

## AI layer conventions (Phase 3)

* **Providers are adapters, not services.** A new provider implements
  `app.ai.contracts.AIProvider` (list_models, generate, health) and registers in
  `app/ai/registry.py`. No FastAPI or SQL imports inside `app/ai/providers`.
* **Route, then generate.** Resolution belongs in `AIRouter`; the orchestrator
  only executes a decision. Consent and the local-only lock are checked there,
  never in the renderer.
* **Structured output.** Each task declares a Pydantic response schema; the
  orchestrator extracts JSON, validates, repairs once, then fails the job. Never
  write unvalidated model output to a table.
* **Jobs.** Long calls go through `AIJobRunner` (attempts, timeout, cancel,
  persisted runs) — do not `await` a generation inside a request handler.
* **Local generation is slow by design.** The task timeout comes from the
  provider, with a one-hour floor for `llama_cpp`; content scopes cap
  `max_tokens` so a topic cannot ask for a whole program's output. A local
  timeout is never retried, and the streaming loop checks a cancellation event
  between chunks so a timeout or user cancel releases the model lock.
* **Secrets.** Only `SecretStore` touches keys. `ai_providers` stores
  `credential_ref` and `has_credential`; never log, echo or return a key.
* **Local models stay local.** `app/ai/local_models.py` owns `.gguf` discovery
  and path confinement. `app/ai/providers/llama_cpp.py` imports
  `llama-cpp-python` lazily because the wheel is optional; the backend must start
  without it.
* **Tests use fakes, not the native package.** `backend/tests/support/ai_stub.py`
  serves OpenAI HTTP shapes and `llama_stub.py` installs a fake `llama_cpp`
  module; adapter control flow is still exercised for real.
* **Windows wheel pin.** `llama-cpp-python` 0.3.38 Windows wheels are compiled
  with AVX-512 and fail on CPUs without it (`0xc000001d`). Keep the install
  script on 0.3.36 or build from source with `-DGGML_AVX512=off`; the adapter
  maps the raw illegal-instruction error to `provider_build_mismatch`.

## Content engine conventions (Phase 4)

* **One package per approved plan.** `content_packages` references the plan and
  stores the editable layer; the plan stays the source of truth for structure.
  Package creation is the only place that reads plan structure.
* **Generated content is a draft.** Every AI write goes through the content
  service and lands with `origin="ai"`. A manual save flips `origin="manual"` and
  `manually_edited=true`; regeneration must skip those rows unless `force=true`.
* **Quality gates approval.** `QualityReport.blocking` is true while unresolved
  `error` findings exist. `POST /approve` returns 409 unless
  `resolve_errors=true`; do not bypass the report in the UI without the explicit
  override action.
* **Trainer vs learner.** `learner-export` filters trainer-only questions and
  hides answer keys unless `include_answers` is set. Never expose
  `learner_visible=false` questions through learner routes.
* **Routes.** All Phase 4 endpoints live under `/api/v1/content/*` in
  `app/api/v1/routes/content.py`; the service is injected via
  `get_content_service`, never constructed in the route.
* **Renderer.** `apps/renderer/src/components/content/` holds the views
  (`ContentView` orchestrates tabs; panels own one API area). Add client methods
  to `api/client.ts`; contract types come from `npm run contracts:generate`.
* **Renderer tests** extend `tests/helpers/fakeContent.ts` and the shared fake
  API; keep the fake's status codes and 404 semantics aligned with FastAPI.
* **Handoff to the deck.** The content screen's "Create or open presentation"
  reuses a deck whose `package_id` matches; otherwise it creates the deck, plans
  it and generates it before opening. `App` owns `plannerProjectId` and the
  focus ids; both screens report project changes and open the requested package
  or deck, so content and presentation never drift to different projects.

## Quality assurance conventions (Phase 6)

* **Reviews are immutable.** A quality run snapshots the presentation version
  and the checks that produced it. Never edit a completed run; re-run instead.
* **Findings are stable.** A finding is keyed by presentation + fingerprint, so
  repeated reviews update the same row and keep its resolution history. Edits
  mark affected findings stale instead of deleting them.
* **Approval is server-side.** Readiness, blocking severities, exception
  justification and edit invalidation live in `QualityService`. The renderer
  may explain a decision but must not bypass these checks.
* **Reports use the stored run.** Generate PDFs from a specific review run and
  keep the report record; download through the authenticated quality route.
* **Export does not edit.** PPTX/PDF export updates presentation status and job
  records, but never bumps the version or invalidates a completed review.
* **Edit history.** Slide updates record before/after snapshots and support
  undo/redo. Autosave and manual saves use the same path; do not write slides
  directly from the renderer.
* **Routes and UI.** Phase 6 endpoints live under `/api/v1/quality/*`; the
  renderer workspace is `components/quality/QualityView.tsx`, with the visual
  slide preview in `components/presentation/SlidePreview.tsx`.
