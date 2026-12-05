# Test Plan — AI Presentation Studio

## 1. Strategy

Every layer is tested through its real implementation: real SQLite files, real
HTTP servers, real child processes, real browser APIs (jsdom). Mocks are avoided
because the risky parts of this app are precisely the boundaries — process
lifecycle, HTTP, SQLite and text direction.

| Layer | Tool | Location |
| --- | --- | --- |
| Backend units + API | Pytest + httpx/TestClient | `backend/tests` |
| Desktop main process | Vitest (node) | `apps/desktop/tests` |
| Renderer UI + client | Vitest (jsdom) + Testing Library | `apps/renderer/tests` |
| Contract drift | Vitest | `packages/contracts/tests` |
| Backend over real HTTP | Pytest (spawns `python run.py`) | `backend/tests/test_smoke_server.py` |
| Desktop end-to-end | Electron smoke modes | `apps/desktop/src/main/smoke.ts`, `apps/desktop/scripts/smoke.mjs` |
| Dev orchestrator | node:test | `scripts/dev-platform.test.mjs` |
| Lint / types | ruff, tsc | CI |

## 2. Current coverage (Phase 3)

| Suite | Tests | Focus |
| --- | --- | --- |
| `backend/tests` | 367 | paths, config, logging, migrations (0001→0008), token auth, health/meta, project CRUD + search/sort/duplicate/open, partial updates, AI contracts, parent watchdog, training planner (plans, days, sessions, topics, objectives, activities, time allocation, validation, approval), AI engine (native llama.cpp adapter with a fake native module, OpenAI adapter against a stub HTTP server, routing and fallbacks, capability checks, job retries/timeouts/cancellation, JSON repair, privacy and consent, prompt rendering, schema validation, secret store, `/api/v1/ai` surface), Arabic round-trip, real-server smoke |
| `apps/desktop/tests` | 38 | security policy, window guards, permissions, runtime payload, backend supervisor, directory and GGUF folder dialogs, smoke probes |
| `apps/renderer/tests` | 65 | i18n completeness, preferences, API client (queries, verbs, 204, errors, AI payloads, consent errors), App flows, project workflows, search, RTL, theme persistence, training planner (empty state, plan creation, day/session/topic/objective flows, validation, time allocation, Arabic UI), AI engine view (GGUF folder, scan, model selection, engine settings, providers, mode change, consent revoke, usage, Arabic) |
| `packages/contracts/tests` | 2 | schema → TS drift, type exports |
| `scripts/dev-platform.test.mjs` | 13 | npm/Electron/Python resolution per platform, supported Python range, missing-venv hint, process-tree termination |
| **Total** | **464** | |

Commands:

```bash
npm test                                   # all JS workspaces
npm run backend:test                       # pytest (includes the real-server suite)
npm run lint                               # ruff check + format check
npm run typecheck
npm run smoke:api                          # Electron main <-> Python backend, no display
npm run smoke:desktop                      # full window + renderer + preload bridge
```

On headless Linux: `xvfb-run -a npm run smoke:desktop`. In containers without a
Chromium SUID sandbox, append `-- --no-sandbox` to the smoke commands.

### Smoke layers

| Layer | Boots | Asserts |
| --- | --- | --- |
| `test_smoke_server.py` | `python run.py` via subprocess | health payload and migrations, token file permissions, 401 without token, project CRUD over HTTP, 422 envelope |
| `npm run smoke:api` (`APS_SMOKE=backend`) | real Electron main process → real backend | health ready, 401 without token, 200 with token |
| `npm run smoke:desktop` (`APS_SMOKE=full`) | the above plus a BrowserWindow | preload bridge exists, app shell mounted, `dir` is ltr/rtl, renderer reaches the API with the token and is rejected without it |

The smoke entry points exit with a JSON report and a non-zero status on failure,
so CI treats them as regular gates.

## 3. What each suite proves

### Backend

* `test_paths` — data directory resolution honours `APS_DATA_DIR`.
* `test_config` — settings parse env, CORS list parsing, token path.
* `test_logging` — JSON formatter, request id propagation, token masking.
* `test_migrations` — v1 applies once, `schema_versions()` is stable and
  tolerates a missing table, re-running is idempotent.
* `test_security` — token creation/permissions, constant-time compare, empty
  token never matches.
* `test_api_health` — liveness, readiness, aggregate health payload.
* `test_api_auth` — protected routes reject missing/invalid tokens.
* `test_projects_api` — create/list/get/delete, validation errors, 404s,
  pagination bounds, partial update preserving unsupplied fields, duplicate,
  open stamping `last_opened_at`, search escaping, sort orders.
* `test_ai_contracts` — task/provider enums, request/result validation.
* `test_watchdog` — PID liveness checks, watchdog disabled without a parent,
  exit callback on parent loss, real subprocess exits when its parent is killed.
* `test_smoke_server` — the whole API through a real uvicorn process.

### Desktop

* `security` — free port allocation, navigation policy, `file://` limited to the
  renderer directory, https-only external links.
* `window` — hardened `webPreferences`, window sizing, dev vs packaged target,
  popup denial, `will-navigate`/`will-redirect` blocking, webview refusal,
  permission handlers.
* `runtime` — token file waiting/timeout, runtime payload, trusted IPC sender,
  argument rejection.
* `dialogs` — folder picker returns the chosen path, `null` on cancel or empty
  selection, and requests `openDirectory`/`createDirectory` with a default path.
* `backend` — python resolution (venv/PATH/explicit), command env (including
  `APS_PARENT_PID`), health polling success/timeout, real child process
  start → health → stop, crash reporting, missing-interpreter reporting.
* `smoke` — probe results for healthy, unauthenticated-accepted, unhealthy and
  unreachable backends; report summary.
* `runtime` (injected backend) — a dev-injected `APS_API_BASE_URL`/`APS_APP_TOKEN`
  pair is reused; non-loopback or partial configuration is ignored.
* `backend` (CORS) — `APS_CORS_ORIGINS` is absent by default and carries the
  renderer origin when one is supplied.

### Renderer

* `i18n` — identical key sets, no empty strings, fallbacks, direction mapping,
  locale-aware date formatting.
* `preferences` — defaults for missing/malformed storage, save/load round-trip,
  system theme resolution, document root (`data-theme`, `lang`, `dir`).
* `client` — token header, error envelope → `ApiError`, network failure, timeout
  abort, 204 handling, JSON body on create, list query parameters, correct verbs
  for update/duplicate/open.
* `App` — dashboard empty state, navigation, backend status/version, create,
  validation, edit, rename from details, duplicate, delete with confirmation,
  open (records last-opened), search filtering, no-results state, Arabic RTL
  switch, theme persistence, offline banner.

The renderer tests run against `tests/helpers/fakeApi.ts`, an in-memory HTTP
server that implements the same routes, validation and error envelopes as the
backend, so the UI exercises the real `fetch` path and real client code.

### Contracts

* Regenerates types into a temp directory and fails if committed output differs.
* Every schema title is exported from `src/generated/index.ts`.

## 4. Manual verification performed (Phase 1)

* Backend on `127.0.0.1:8756`, Vite dev server proxying `/api` and `/health`,
  application loaded in a browser at desktop width.
* Dashboard rendered with stat cards and an empty state.
* "Create your first project" opened the dialog; a project was created and the
  view switched to the project grid with a success toast.
* Language switch to Arabic mirrored the whole layout (sidebar right, controls
  reversed, logical spacing preserved), dates rendered in Arabic.
* Theme toggle switched to dark mode; the preference persisted in
  `localStorage` under `aps.preferences`.
* Project details dialog opened from the card, showed metadata and actions, and
  stamped "last opened" (toast + updated dashboard).
* Settings view reported backend status, address, platform, schema versions
  (`0001, 0002`) and application version.

## 5. Windows verification

Phases 0 and 1 were verified on Linux only. The Windows checklist below must be
run on the target machine before the release is accepted; results belong in the
phase report.

| Step | Command | Expected |
| --- | --- | --- |
| Install | `npm ci` then `npm run backend:install` | Electron binary present in `node_modules/electron/dist`, `backend\.venv` created |
| Types, units, lint | `npm run typecheck`, `npm test`, `npm run backend:test` | same counts as CI |
| Build | `npm run build` | `apps\desktop\dist`, `apps\renderer\dist` |
| Handshake | `npm run smoke:api` | JSON report `"ok": true` |
| Full window | `npm run smoke:desktop` | report includes renderer checks, `dir` = `ltr` |
| Interactive | `npm run dev` | window opens, create/edit/duplicate/delete a project, switch to Arabic (RTL), toggle dark theme, quit cleanly |
| Orphan check | close the window, then `Get-Process python` | no backend process left behind |
| Arabic rendering | switch language | no tofu boxes, numbers/labels aligned RTL |

## 5a. AI engine suite detail (Phase 3)

| File | Proves |
| --- | --- |
| `test_ai_llama_cpp.py` | GGUF discovery, metadata, path confinement, inference, JSON mode, streaming, timeout/cancellation lock release, missing engine |
| `test_ai_openai.py` | chat completions, JSON mode, auth header, 401/429 handling |
| `test_ai_router.py` | task→provider resolution, capability rejection, fallback order, local-only and cloud-only modes |
| `test_ai_jobs.py` | submit/run, attempt rows, retry on failure, provider timeout floor, no local timeout retry, cancellation, shutdown drain |
| `test_content_presentation_handoff.py` | AI-generated topic content is planned and rendered in a deck |
| `test_ai_privacy.py` | consent required for cloud, revocation stops uploads, local-only lock refuses cloud, no key in responses |
| `test_ai_prompts.py` | EN/AR template selection, interpolation, delimiter stripping |
| `test_ai_validator.py` | valid/invalid payloads, error summary bounds, coercion report |
| `test_ai_secrets.py` | keyring write/read/delete, unavailable backend refuses to store |
| `test_ai_api.py` | every `/api/v1/ai` route, status codes, 404s, validation errors |
| `test_presentation_engine.py` | layout geometry, themes, planning scopes and budgets, composition, diagrams, charts, tables, assets, versions |
| `test_presentation_renderers.py` | PPTX structure, notes, native tables/charts/shapes, PDF validation with pypdf, RTL text |
| `test_presentations_api.py` | CRUD, plan/generate, slide reorder/duplicate/delete, uploads, exports and downloads, EN/AR decks |

## 6. Planned suites by phase

| Phase | New tests |
| --- | --- |
| 2 | Planner CRUD, ordering, migration upgrade paths, project import/export |
| 3 | Provider adapters against fake HTTP servers, routing fallbacks, schema repair, cancellation |
| 4 | Content/trainer/exercise/quiz generators, glossary consistency, Arabic output |
| 5 (done) | Layout constraints, composition, PPTX structure (python-pptx), PDF validation (pypdf), RTL, API flows |
| 6 | QA rules (overflow, overlap, missing assets, direction), editor round-trip |
| 7 | Installer install/uninstall, upgrade from previous version, final acceptance deck |

## 7. Final acceptance test (Phase 7)

1. Generate a five-day deck (≥50 slides) with mixed Arabic/English content.
2. Export PPTX and PDF.
3. Automated validation: slide count, shape bounds within margins, no overlapping
   text boxes, every image present, notes on every content slide, answer keys
   complete, references resolvable.
4. Visual review of rendered pages at 1920×1080 and print size.
5. Performance: generation completes on 16 GB / i7 / integrated GPU without UI
   blocking; progress and cancel verified.

## 8. CI (implemented)

`.github/workflows/ci.yml` runs on every push to `main`, every pull request and
on demand:

| Job | Runner | Steps |
| --- | --- | --- |
| `backend` | ubuntu, Python 3.11 + 3.13 | ruff check, ruff format check, pytest with coverage |
| `frontend` | ubuntu, Node 22 | `npm ci`, typecheck, vitest, build |
| `contracts` | ubuntu | regenerate schemas/types, fail on `git diff` |
| `desktop-smoke` | ubuntu + xvfb | `npm run smoke:api`, `xvfb-run npm run smoke:desktop` |
| `windows` | windows-latest | backend pytest, typecheck, vitest, build (no GUI) |

All six jobs were green on `main` after the Phase 0 verification merge
(`233a1a6`). The CI runs caught four defects that local Linux runs could not:
CRLF in generated contracts on Windows, an empty virtualenv on a fresh clone, a
`file://` CORS refusal and absolute asset URLs that left the packaged window
blank.

Planned additions: coverage gate (≥80%), nightly dependency audit.
