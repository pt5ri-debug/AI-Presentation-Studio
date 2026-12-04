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
| Lint / types | ruff, tsc | CI |

## 2. Current coverage (Phase 0)

| Suite | Tests | Focus |
| --- | --- | --- |
| `backend/tests` | 62 | paths, config, logging, migrations, token auth, health/meta/projects API, AI contracts |
| `apps/desktop/tests` | 20 | security helpers, window options, runtime payload, backend supervisor |
| `apps/renderer/tests` | 18 | i18n completeness, API client error mapping, App flows |
| `packages/contracts/tests` | 2 | schema → TS drift, type exports |
| **Total** | **102** | |

Commands:

```bash
npm test                                   # all JS workspaces
npm run backend:test                       # pytest
npm run lint                               # ruff check + format check
npm run typecheck
```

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
  pagination bounds.
* `test_ai_contracts` — task/provider enums, request/result validation.

### Desktop

* `security` — free port allocation, origin allow-list, navigation predicate,
  https-only external links.
* `window` — hardened `webPreferences`, window sizing, dev vs packaged target.
* `runtime` — token file waiting/timeout, runtime payload, trusted IPC sender,
  argument rejection.
* `backend` — python resolution (venv/PATH/explicit), command env, health polling
  success/timeout, real child process start → health → stop, crash reporting.

### Renderer

* `i18n` — identical key sets, no empty strings, fallbacks, direction mapping.
* `client` — token header, error envelope → `ApiError`, network failure, timeout
  abort, 204 handling, JSON body on create.
* `App` — connected state, create flow, validation, delete flow, Arabic RTL
  switch (`dir=rtl`, translated labels), offline banner.

### Contracts

* Regenerates types into a temp directory and fails if committed output differs.
* Every schema title is exported from `src/generated/index.ts`.

## 4. Manual verification performed (Phase 0)

* `npm run dev` equivalent: backend on 12001, Vite on 12000, app loaded in a
  browser through the workspace proxy.
* Project created from the UI, appeared in the list with language/day/status chips.
* Language toggle switched every string to Arabic, header/footer mirrored, inputs
  right-aligned, `dir="rtl"` applied.
* Backend stopped → offline banner with retry; restart → reconnect.

## 5. Planned suites by phase

| Phase | New tests |
| --- | --- |
| 1 | IPC contract tests, packaging smoke test, startup/shutdown timing |
| 2 | Planner CRUD, ordering, migration upgrade paths, project import/export |
| 3 | Provider adapters against fake HTTP servers, routing fallbacks, schema repair, cancellation |
| 4 | Content/trainer/exercise/quiz generators, glossary consistency, Arabic output |
| 5 | Slide layout constraints, PPTX structural validation (python-pptx), PDF font embedding |
| 6 | QA rules (overflow, overlap, missing assets, direction), editor round-trip |
| 7 | Installer install/uninstall, upgrade from previous version, final acceptance deck |

## 6. Final acceptance test (Phase 7)

1. Generate a five-day deck (≥50 slides) with mixed Arabic/English content.
2. Export PPTX and PDF.
3. Automated validation: slide count, shape bounds within margins, no overlapping
   text boxes, every image present, notes on every content slide, answer keys
   complete, references resolvable.
4. Visual review of rendered pages at 1920×1080 and print size.
5. Performance: generation completes on 16 GB / i7 / integrated GPU without UI
   blocking; progress and cancel verified.

## 7. CI plan

* `backend`: install requirements, ruff, pytest with coverage gate (≥80%).
* `js`: `npm ci`, typecheck, vitest for all workspaces, build desktop + renderer.
* Nightly: contract drift check, dependency audit.
