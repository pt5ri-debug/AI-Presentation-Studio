# AGENTS.md — working in this repository

Guidance for AI agents and contributors. Keep it short, accurate and current.

## Commands

| Task | Command |
| --- | --- |
| Install JS deps | `npm install` |
| Install Python deps | `npm run backend:install` |
| Run app | `npm run dev` |
| All JS tests | `npm test` |
| Backend tests | `npm run backend:test` |
| Typecheck | `npm run typecheck` |
| Lint + format check | `npm run lint` |
| Auto-format backend | `node scripts/python.mjs format` |
| Regenerate contracts | `npm run contracts:generate` |
| Build desktop bundles | `npm run build -w @aps/desktop` |
| Build renderer | `npm run build -w @aps/renderer` |

Single test: `node scripts/python.mjs test -- -k create` for pytest
(`cd backend && .venv/bin/python -m pytest tests/test_projects_api.py -k create`
on POSIX) and `npx vitest run tests/client.test.ts` inside the workspace.

## Layout

```
apps/desktop   Electron main + preload (TypeScript, bundled with esbuild)
apps/renderer  React UI (Vite, Vitest, jsdom)
packages/contracts  Generated TS types from backend JSON Schema
backend        FastAPI app: core/, db/, domain/, services/, api/, ai/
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
   arguments and check the sender origin (see `apps/desktop/src/main/runtime.ts`).
5. **Tests.** Every feature gets automated tests that exercise real code paths
   (real HTTP servers, real SQLite files, real child processes). Avoid mocks.
6. **i18n.** All user-visible strings go through `apps/renderer/src/i18n` for both
   `en` and `ar`; keep key sets identical (there is a test for it). Use logical
   CSS properties so RTL works without overrides.
7. **Style.** Python: ruff (`E,F,I,UP,B,SIM,ASYNC,S`, line length 100). TypeScript:
   strict mode, `noUncheckedIndexedAccess`, no `any` in new code.
8. **No new dependencies** without a clear justification recorded in the PR.

## Gotchas

* The Electron main process reads the backend token from `<data-dir>/app_token`;
  the backend writes it at startup, so the token is read *after* `/health/live`.
* `scripts/dev.mjs` chooses a free port per run; hard-coding 8756 only works when
  starting the backend manually.
* jsdom provides its own `AbortController`, which Node's `fetch` rejects. The
  renderer test setup bridges that mismatch — do not "fix" it in `ApiClient`.
* Vitest must be v3 with Vite 6; v2 pulls its own Vite copy and breaks typings.
