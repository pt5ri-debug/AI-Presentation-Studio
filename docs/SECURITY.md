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
* CORS is disabled by default; it is enabled only for the dev server origin when
  `APS_CORS_ORIGINS` is set explicitly.
* Unauthenticated endpoints are limited to `/health*` and OpenAPI docs (docs can
  be disabled by environment in production).

## 3. Electron hardening (implemented)

* `contextIsolation: true`, `sandbox: true`, `nodeIntegration: false`,
  `webSecurity: true`, `allowRunningInsecureContent: false`.
* Preload exposes exactly one function (`getRuntimeConfig`) on one channel.
* IPC handlers reject arguments and verify `senderFrame.url` against allowed origins.
* `will-navigate` blocks everything except the bundled file URL or the dev server.
* `setWindowOpenHandler` denies all popups; `https:` links open in the system browser.
* `will-attach-webview` is blocked; all permission requests are denied.
* Production pages receive a strict CSP header (`object-src 'none'`,
  `frame-ancestors 'none'`, `base-uri 'none'`).
* Single-instance lock prevents two backends writing the same database.

## 4. Data protection

* User documents stay under the application data directory; nothing is uploaded
  without explicit consent recorded per project.
* Secrets: API keys are referenced by id in the database and stored in the OS
  credential store (Windows Credential Manager via DPAPI-backed storage).
* Logs exclude prompts by default, mask tokens (`…abcd`), and never contain file
  contents.
* Database backups are user-initiated exports, not automatic cloud copies.

## 5. Application security rules

1. Never execute AI-generated system commands, scripts or shell snippets.
2. Never fetch URLs produced by a model without user confirmation.
3. Validate all input at the API boundary; reject unknown fields.
4. Use parameterised SQL only; no string-built queries with user data.
5. Sanitise any HTML rendered from content; prefer plain text and structured blocks.
6. Keep dependencies minimal and pinned; review new packages before adding.

## 6. Reporting

Report a vulnerability privately to the project owner. Do not open a public issue
containing exploit details, tokens or user data. Include the version, platform and
reproduction steps.

## 7. Residual risks (Phase 0)

* Dev mode relaxes CSP for HMR and allows the Vite server origin.
* The app token protects against other local users/processes but not against a
  compromised OS account.
* Cloud provider adapters are not implemented yet; the consent model is defined
  in AI_ROUTING.md and must be enforced before those adapters ship.
