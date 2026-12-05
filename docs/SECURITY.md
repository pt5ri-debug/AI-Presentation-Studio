# Security — AI Presentation Studio

## 1. Threat model

| Asset | Threat | Mitigation |
| --- | --- | --- |
| User training documents | Exfiltration via cloud AI or telemetry | Local-only by default; per-project consent; no analytics |
| API keys | Leakage via logs, files, crash reports | OS credential store, masked logging, never in SQLite plaintext |
| Local API | Other local processes calling the backend | Loopback bind + random port + per-install app token |
| Renderer | XSS/remote content reaching Node | Sandbox, context isolation, no node integration, CSP |
| Backend | Injection through project fields | Pydantic validation, parameterised SQL, no dynamic SQL |
| AI output | Prompt injection causing command execution | Output treated as data; no shell, no URL fetch from model text |
| Updates | Supply chain compromise | Pinned dependencies, lockfile, review of new packages |

Assumptions: single-user Windows desktop, the OS account is trusted, the machine
is not shared with untrusted users, and the user's disk is not compromised.

## 2. Local API protection

* The backend binds `127.0.0.1` on a port chosen by the main process.
* Every request must carry `x-app-token`; comparison is constant-time.
* The token is 32 random bytes, base64url encoded, stored at
  `<data-dir>/app_token` with owner-only permissions.
* The renderer receives the token only through the preload bridge, after the main
  process verifies the requesting frame's origin.
* CORS is disabled by default. The shell enables it for exactly one origin: the
  Vite dev server when the renderer is served from HTTP, or `null` when the
  renderer is loaded from `file://`. Without the latter the packaged window
  cannot call the API at all, because the browser sends `Origin: null` and the
  preflight is refused. CORS is not the authentication boundary — the token is;
  an unauthenticated caller still receives 401.
* Unauthenticated endpoints are limited to `/health*` and OpenAPI docs (docs can
  be disabled by environment in production).
* The backend is a child of the Electron main process and receives
  `APS_PARENT_PID`. A watchdog thread exits the process within ~2 s of the shell
  disappearing, so a crash or force-kill cannot leave an orphan holding the
  port, the SQLite file or a model in memory.

## 3. Electron hardening (implemented)

| Control | Where | Test |
| --- | --- | --- |
| `contextIsolation: true`, `sandbox: true`, `nodeIntegration: false`, `webSecurity: true`, `allowRunningInsecureContent: false`, `experimentalFeatures: false` | `window.ts` `buildWindowOptions` | `window.test.ts` |
| Preload exposes exactly one function (`getRuntimeConfig`) on one channel | `preload/preload.ts` | `renderer` tests |
| IPC handler rejects arguments | `shared/ipc.ts` `assertNoArguments` | `runtime.test.ts` |
| IPC handler verifies `senderFrame.url` against the navigation policy | `runtime.ts` `isTrustedSender` | `runtime.test.ts` |
| `file://` navigation limited to the bundled renderer directory | `security.ts` `isAllowedNavigation` | `security.test.ts` |
| `will-navigate` and `will-redirect` blocked off-policy | `window.ts` `installWebContentsGuards` | `window.test.ts` |
| Guards applied to every `webContents` via `web-contents-created` | `main.ts` | smoke |
| `setWindowOpenHandler` denies all popups; `https:` links open in the system browser | `window.ts` | `window.test.ts` |
| `will-attach-webview` blocked | `window.ts` | `window.test.ts` |
| Permission request and permission check handlers deny everything | `window.ts` `installPermissionHandlers` | `window.test.ts` |
| Strict CSP on production pages (`object-src 'none'`, `frame-ancestors 'none'`, `base-uri 'none'`) | `main.ts` `PRODUCTION_CSP` | smoke (full) |
| Single-instance lock prevents two backends writing the same database | `main.ts` | manual |

Phase 0 verification tightened three of these controls:

1. `file://` navigation and IPC sender checks previously trusted *any* `file://`
   URL, so a renderer navigating to `file:///etc/passwd` (or a local HTML file
   outside the bundle) would still be treated as trusted. Navigation and IPC are
   now limited to files inside the bundled renderer directory.
2. `will-redirect` is now guarded, not only `will-navigate`.
3. Guards are installed for every `webContents` through `web-contents-created`,
   so a future window or embedded frame cannot be created without them.

## 4. Data protection

* User documents stay under the application data directory; nothing is uploaded
  without explicit consent recorded per project.
* Secrets: API keys are referenced by id in the database and stored in the OS
  credential store (Windows Credential Manager via DPAPI-backed storage).
* Logs exclude prompts by default, mask tokens (`…abcd`), and never contain file
  contents.
* Database backups are user-initiated exports, not automatic cloud copies.

## 4a. Renderer privileges (Phase 1)

* The renderer is sandboxed and has no Node.js access. Its entire privileged
  surface is two preload channels: `runtime:config` (API URL + token) and
  `dialog:choose-directory` (native folder picker).
* Both handlers reject extra arguments and frames that fail the navigation
  policy, so a navigated or injected frame cannot request them.
* The folder picker returns a single path string the user selected; the renderer
  never lists directories, reads files or writes to the filesystem.
* Interface preferences (theme, language) are the only data stored in
  `localStorage` (`aps.preferences`). They are validated on read and contain no
  project content.
* The renderer displays only text from the API; no HTML from content, models or
  files is rendered as markup (`dangerouslySetInnerHTML` is not used).

## 5. Application security rules

1. Never execute AI-generated system commands, scripts or shell snippets.
2. Never fetch URLs produced by a model without user confirmation.
3. Validate all input at the API boundary; reject unknown fields.
4. Use parameterised SQL only; no string-built queries with user data.
5. Sanitise any HTML rendered from content; prefer plain text and structured blocks.
6. Keep dependencies minimal and pinned; review new packages before adding.

## 5a. AI engine security (Phase 3)

Threats considered: an API key leaking into the database, logs or a response; a
prompt injection steering the app into running code; a user's document leaving
the machine without consent.

Controls implemented:

* **Keys never persist in SQLite.** `POST /api/v1/ai/providers` accepts `api_key`
  once; `SecretStore` writes it to the OS keyring under
  `ai-presentation-studio/<provider-id>` and the row keeps only `credential_ref`
  plus `has_credential`. No endpoint returns the key — `GET` answers
  `has_credential: true|false`.
* **Declared dependency.** `keyring` and `httpx` are pinned in
  `backend/requirements.txt`, so a clean install has a real credential backend
  instead of silently importing nothing.
* **No plaintext fallback.** If the keyring backend is missing or fails,
  `KeyringSecretStore.is_available()` reports false and the store refuses to
  write; it does not silently fall back to a file. Tests use an in-memory store
  selected by `AI_SECRET_BACKEND=memory`.
* **Consent is a server-side gate.** `app/ai/router.py` refuses a cloud provider
  unless an unrevoked, unexpired `ai_consent_records` row matches the scope, and
  refuses *everything* cloud when `local_only_locked` is set. The UI cannot
  bypass it because the check is not in the renderer.
* **Model output is data.** The orchestrator parses JSON and validates it against
  a Pydantic schema. Nothing from a model is executed, fetched, imported or used
  to build SQL. Prompts are never written to logs; only task ids, provider ids,
  error categories and latencies are.
* **Prompt injection is contained.** User text is wrapped in explicit
  `<<<CONTENT_START>>>`/`<<<CONTENT_END>>>` delimiters by `app/ai/prompts.py`;
  the renderer strips those delimiters from interpolated values so content cannot
  forge the boundary. A model that ignores the instruction still cannot do more
  than return bad text, which validation rejects.
* **Bounded blast radius.** Each provider has a timeout and a retry cap
  (`timeout_seconds`, `max_retries` with CHECK constraints), jobs can be
  cancelled, and only one generation per provider runs at a time, so a runaway
  model cannot exhaust a 16 GB machine.

Residual: a compromised OS account can read the keyring entry, and a malicious
custom `base_url` can receive whatever the user consents to send.

## 6. Reporting

Report a vulnerability privately to the project owner. Do not open a public issue
containing exploit details, tokens or user data. Include the version, platform and
reproduction steps.

## 7. Residual risks (Phase 1)

* Dev mode relaxes CSP for HMR and allows the Vite server origin.
* The app token file is protected by owner-only permissions on POSIX. On Windows
  the file inherits the ACL of `%APPDATA%`, which is per-user but not explicitly
  restricted by the application; DPAPI-backed storage is planned with the
  credential store work.
* `allowScripts` in `package.json` permits install scripts for `electron` and
  `esbuild` only. Any new dependency with an install script must be reviewed and
  added deliberately.
* Allowing the `null` origin also matches sandboxed iframes and other local
  `file://` pages. They can reach the port but cannot authenticate, since the
  token is only handed to frames that pass the navigation policy. Serving the
  renderer from a privileged custom scheme would remove the `null` origin
  entirely; that work is still open.
* `location` values chosen through the folder picker are stored verbatim. They
  are never used to read or write files in Phase 1; when Phase 2 starts writing
  project assets, the path must be validated (inside the chosen directory, no
  traversal) before use.
* The app token protects against other local users/processes but not against a
  compromised OS account.
* Cloud provider adapters exist as of Phase 3; the consent model in AI_ROUTING.md
  is enforced at the router, so the remaining risk is a compromised local process
  holding the app token, not an unguarded upload path.
