# AI Presentation Studio

Windows desktop application for authoring professional, multi-day training
presentations with AI assistance. The application plans a curriculum, generates
scientific content, trainer notes, exercises, quizzes, diagrams and slide
layouts, then exports PowerPoint and PDF.

**Status: Phase 0 (foundation) complete.** The desktop shell, local backend,
shared contracts, documentation and test suites are in place. Content
generation, presentation rendering and packaging are planned in later phases —
see [ROADMAP.md](ROADMAP.md).

## Architecture at a glance

```
Electron main process ──spawns──> Python FastAPI backend (127.0.0.1, random port)
        │                                   │
        │ IPC: runtime config only          ├── SQLite (local project store)
        ▼                                   ├── AI orchestration (later phases)
React renderer (sandboxed) ──HTTP+token─────┘
```

* `apps/desktop` — Electron main process, preload bridge, window hardening.
* `apps/renderer` — React + TypeScript UI (English LTR / Arabic RTL).
* `packages/contracts` — TypeScript types generated from the backend JSON Schema.
* `backend` — FastAPI service, SQLite migrations, repositories, AI contracts.
* `docs` — requirements, architecture, data model, routing, design, security, tests.

Details: [ARCHITECTURE.md](docs/ARCHITECTURE.md) · [SRS.md](docs/SRS.md) ·
[DATA_MODEL.md](docs/DATA_MODEL.md) · [SECURITY.md](docs/SECURITY.md).

## Prerequisites

| Tool | Version |
| --- | --- |
| Node.js | 20.19+ (24.x tested) |
| npm | 10+ |
| Python | 3.11+ (3.13 tested) |
| Git | 2.40+ |

Windows is the target platform; development also works on macOS and Linux.

## Setup

```bash
# 1. JavaScript dependencies (workspaces)
npm install

# 2. Python virtual environment and backend dependencies
npm run backend:install
```

`npm run backend:install` creates `backend/.venv` and installs
`backend/requirements-dev.txt` using the platform-appropriate interpreter.

## Run the application

```bash
npm run dev
```

`scripts/dev.mjs` starts the backend on a free loopback port, waits for
`/health/live`, starts the Vite dev server and launches Electron with the API
URL and application token injected through the environment.

Manual alternative:

```bash
# Terminal 1
cd backend && .venv/bin/python run.py

# Terminal 2
npm run dev -w @aps/renderer

# Terminal 3 (after npm run build -w @aps/desktop)
APS_RENDERER_URL=http://127.0.0.1:5173 npx electron apps/desktop/dist/main/main.cjs
```

The backend prints its URL and writes its API token to `<data-dir>/app_token`
(`APS_DATA_DIR`, defaults to the user data directory).

## Tests and quality gates

```bash
npm test                 # desktop + renderer + contracts (Vitest)
npm run backend:test     # Pytest (backend)
npm run typecheck        # TypeScript, all workspaces
npm run lint             # ruff check + format check
```

Current results: 62 backend tests, 20 desktop tests, 18 renderer tests,
2 contract tests. See [TEST_PLAN.md](docs/TEST_PLAN.md).

## Contracts

The backend Pydantic models are the single source of truth:

```bash
npm run contracts:generate
```

This exports JSON Schema to `packages/contracts/schemas` and regenerates the
TypeScript types in `packages/contracts/src/generated`. A Vitest test fails if
the committed types drift from the schemas.

## Local data

* SQLite database and API token live under the application data directory.
* Nothing is uploaded anywhere; cloud AI providers are opt-in per project.
* User documents are never sent to a provider without explicit consent.

## Packaging

Electron Builder and backend bundling arrive in Phase 7. The main process
already resolves packaged resources from `process.resourcesPath`
(`backend/`, `renderer/`).
