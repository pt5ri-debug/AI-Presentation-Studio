# AI Presentation Studio

Windows desktop application for authoring professional, multi-day training
presentations with AI assistance. The application plans a curriculum, generates
scientific content, trainer notes, exercises, quizzes, diagrams and slide
layouts, then exports PowerPoint and PDF.

**Status: Phase 5 (visual and PowerPoint engine) complete.** Phase 0 delivered
the shell, the local backend, contracts, CI and tests. Phase 1 added the desktop
application (dashboard, project management, settings, EN/AR). Phase 2 added the
multi-day training planner. Phase 3 added the local-first AI engine. Phase 4
added the content and trainer engine. Phase 5 turns approved content into an
editable 16:9 deck: 28 layouts, ten themes, diagrams, native charts and tables,
image assets, slide editing, version history, PPTX export with speaker notes,
and PDF export with embedded fonts.

Packaging and release arrive in Phase 7 — see [ROADMAP.md](docs/ROADMAP.md).

| Area | State |
| --- | --- |
| Install (`npm ci` + `npm run backend:install`) | verified on Linux and Windows, clean clone |
| Typecheck / build / lint | verified on Linux and Windows |
| Tests | 367 backend, 38 desktop, 65 renderer, 2 contracts, 13 scripts |
| Desktop smoke (Electron ↔ Python handshake) | green in CI (Ubuntu) |
| Full window smoke (window, preload bridge, RTL, API auth) | green in CI (`xvfb-run`, Ubuntu) |
| Project management UI | create, edit, rename, duplicate, open, delete, search, sort |
| Training planner | days, sessions, topic tree, objectives, time allocation, validation, approval |
| Content engine | packages from approved plans, topic content, activities, assessment questions, trainer guides, references, quality and review |
| Presentation engine | 28 layouts, ten themes, program/day/session/topic scopes, diagrams, charts, tables, images, slide editing, versions, PPTX + PDF export |
| AI engine | Native GGUF models through llama.cpp + OpenAI-compatible providers, routing with fallbacks, job queue, consent gate, keyring secrets, usage report |
| Themes | light, dark, follow system (persisted) |
| CI | `.github/workflows/ci.yml`, six jobs, all green |
| Windows GUI runtime | **not yet verified** — see [TEST_PLAN.md](docs/TEST_PLAN.md#windows-verification) |

The full window smoke proves the packaged path, not just the dev server: the
renderer is loaded from `file://`, mounts, reads its runtime config through the
preload bridge, and reaches the backend with the token while being rejected
without it.

## Architecture at a glance

```
Electron main process ──spawns──> Python FastAPI backend (127.0.0.1, random port)
        │                                   │
        │ IPC: runtime config only          ├── SQLite (local project store)
        ▼                                   ├── AI orchestration (llama.cpp / cloud)
React renderer (sandboxed) ──HTTP+token─────┘
```

* `apps/desktop` — Electron main process, preload bridge, window hardening.
* `apps/renderer` — React + TypeScript UI (English LTR / Arabic RTL): dashboard,
  project workspace, training planner, content engine, presentation engine, AI
  engine, settings.
* `packages/contracts` — TypeScript types generated from the backend JSON Schema.
* `backend` — FastAPI service, SQLite migrations, repositories, AI engine,
  content and presentation engines (python-pptx, ReportLab, pypdf).
* `docs` — requirements, architecture, data model, routing, design, security, tests.

Details: [ARCHITECTURE.md](docs/ARCHITECTURE.md) · [SRS.md](docs/SRS.md) ·
[DATA_MODEL.md](docs/DATA_MODEL.md) · [SECURITY.md](docs/SECURITY.md).

## What the application does today

| Screen | Capability |
| --- | --- |
| Dashboard | Project and training-day totals, last opened, five most recent projects |
| Projects | Search (name, subject, description), sort (modified, newest, name, recently opened), grid of project cards |
| Project dialog | Name, description, main subject, target audience, training level, training days, presentation and interface language, project folder |
| Project actions | Open (records last-opened), edit, rename, duplicate, delete with confirmation |
| Training planner | Six tabs: overview, daily planner, topic builder, objectives, time allocation, validation. Days with working hours, sessions with types, unlimited-depth topic tree, Bloom-tagged objectives, revision history, approval gate |
| Content engine | Create a package from an approved plan, edit topic content, add activities, assessment questions, trainer guides and references, run quality checks, review and approve, then create or open the linked presentation |
| Presentation engine | Create a deck from a content package, plan or generate slides, edit titles, bullets and notes, reorder or duplicate slides, upload images, save and restore versions, export PPTX and PDF |
| AI engine | Native GGUF folder picker and model list, in-app model selection, engine settings (context window, GPU layers, threads), provider list with connection test, add a cloud provider (key stored in the OS keyring), execution mode (local only / hybrid / cloud only / manual), cloud consent records with revoke, usage summary, recent tasks |
| Settings | Light/dark/system theme, interface language (English/Arabic), backend address, platform, database schema, version |
| Everywhere | English LTR and Arabic RTL, keyboard-operable dialogs, offline banner, toasts |

## Prerequisites

| Tool | Version |
| --- | --- |
| Node.js | 20.19+ (24.x tested) |
| npm | 10+ (12.x tested; see the install note below) |
| Python | 3.11 – 3.13 (3.13 recommended; 3.14+ has no `pydantic-core` wheels yet) |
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

**npm 12+ install note.** Recent npm releases block dependency lifecycle
scripts unless they are explicitly allowed. Electron downloads its binary from
a `postinstall` script, so a blocked install leaves the app unable to launch
(`Electron failed to install correctly`). The root `package.json` therefore
contains:

```json
"allowScripts": { "electron": true, "esbuild": true }
```

If you installed before that entry existed, run `npm rebuild electron`. npm 10
ignores the key, so the same manifest works on older versions.

## Run the application

```bash
npm run dev
```

Run it from the repository root. `scripts/dev.mjs` starts the backend on a free
loopback port, waits for `/health/live`, starts the Vite dev server, waits for it,
builds the desktop bundle and launches Electron with the API URL and application
token injected through the environment. Arguments are forwarded to Electron, so
containers without a Chromium sandbox can use `npm run dev -- --no-sandbox`.
The dev server uses port 5173. If that port is busy, close the old dev server and
Electron window instead of reusing it; the script refuses to attach to a stale
server. Set `APS_RENDERER_PORT` to choose another port.

To work on the interface in a plain browser (no Electron), run the backend and
then the Vite dev server; Vite proxies `/api` and `/health` to
`VITE_BACKEND_ORIGIN` (default `http://127.0.0.1:8756`), so the page and the API
share an origin:

```bash
cd backend && APS_PORT=8756 .venv/bin/python run.py     # terminal 1
VITE_APP_TOKEN=$(cat <data-dir>/app_token) \
  npm run dev -w @aps/renderer -- --port 5173           # terminal 2
```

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
npm run test:scripts     # dev orchestrator platform logic (node:test)
npm run backend:test     # Pytest (backend), includes the real-server smoke suite
npm run typecheck        # TypeScript, all workspaces
npm run lint             # ruff check + format check
npm run smoke:api        # Electron main process <-> Python backend handshake
npm run smoke:desktop    # full window + preload bridge + API calls (needs a display)
```

Current results: 367 backend tests, 38 desktop tests, 65 renderer tests,
2 contract tests, 13 dev-script tests, plus the two smoke runs. See
[TEST_PLAN.md](docs/TEST_PLAN.md).

`npm run smoke:api` starts the real backend through the real Electron main
process and asserts health, token rejection and token acceptance. It needs no
display. `npm run smoke:desktop` additionally loads the renderer and checks the
preload bridge, document direction and API access from inside the page; on
headless Linux run it under `xvfb-run -a`.

## Contracts

The backend Pydantic models are the single source of truth:

```bash
npm run contracts:generate
```

This exports JSON Schema to `packages/contracts/schemas` and regenerates the
TypeScript types in `packages/contracts/src/generated`. A Vitest test fails if
the committed types drift from the schemas.

## AI engine

The default engine runs GGUF files in-process through
[`llama-cpp-python`](https://github.com/abetlen/llama-cpp-python). No separate
Ollama service is needed.

1. Install the optional native runtime on Windows:

   ```powershell
   npm run backend:install
   npm run backend:install-llama
   ```

   The script downloads the official Windows CPU wheel from the
   `llama-cpp-python` release page. It pins 0.3.36 because the 0.3.38 Windows
   wheel is compiled with AVX-512; CPUs without AVX-512 fail at model load with
   Windows error `0xc000001d`. If you already installed 0.3.38, run the script
   again: it force-reinstalls the portable wheel. For CUDA, build from source
   with `CMAKE_ARGS="-DGGML_CUDA=on -DGGML_AVX512=off"` and `FORCE_CMAKE=1`.
   The package is optional: without it the backend still starts and the AI
   screen explains that the engine is missing.

2. Put one or more `.gguf` files in a folder, for example `C:\Models\GGUF`.
3. Open **AI engine**, choose **Choose models folder**, then press **Scan models**.
   Saving the folder does not scan it, so selecting a large folder never blocks
   the backend.
4. Pick the model in **Selected model**. Context window, GPU layers and CPU
   threads are saved next to the model choice.

CPU generation can take several minutes per topic. The task is given a one-hour
budget, shows a progress message while it writes, and can be cancelled from the
content screen. Cancelling or timing out stops the native loop instead of
leaving it running in the background.

Folder scans are bounded: they stop after 500 models, ten directory levels or
eight seconds, so selecting a large folder cannot block or exhaust the backend.

Model paths are confined to the selected folder. The backend rejects `..`
segments and symlinks that escape it.

* **Execution mode** — `local only` (default) never leaves the machine;
  `hybrid` allows a cloud fallback; `cloud only` skips local models; `manual`
  requires an explicit provider per task.
* **Cloud consent** — a cloud call needs a saved consent record for the project.
  Revoking it stops future uploads immediately. "Lock to local AI" refuses every
  cloud call regardless of stored consent.
* **API keys** — written to the Windows credential store through the `keyring`
  package and never returned by the API. Set `AI_SECRET_BACKEND=memory` only for
  tests.

## Local data

* SQLite database and API token live under the application data directory.
* Nothing is uploaded anywhere; cloud AI providers are opt-in per project.
* User documents are never sent to a provider without explicit consent.
* Model output is treated as data: it is validated against a schema and never
  executed, fetched or used to build a command.

## Windows verification

The application targets Windows but the Phase 0 verification ran on Linux. To
validate on a Windows machine, follow
[TEST_PLAN.md](docs/TEST_PLAN.md#windows-verification):

```powershell
npm ci
npm run backend:install
npm run typecheck; npm test; npm run backend:test
npm run build
npm run smoke:api
npm run smoke:desktop
npm run dev
```

## Packaging

Electron Builder and backend bundling arrive in Phase 7. The main process
already resolves packaged resources from `process.resourcesPath`
(`backend/`, `renderer/`).
