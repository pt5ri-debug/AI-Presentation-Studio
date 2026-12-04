# Agent Instructions

## Before changing code
1. Read `README.md` and the relevant documents under `docs/`.
2. Inspect the existing implementation before editing.
3. Keep changes within the active phase.
4. Do not silently remove existing functionality or user data.

## Engineering rules
- Use TypeScript in the frontend and Electron code.
- Keep Electron `nodeIntegration` disabled and `contextIsolation` enabled.
- Expose only explicitly approved methods through the preload bridge.
- Bind the backend to `127.0.0.1` during local development.
- Validate all API inputs with Pydantic.
- Keep secrets in environment variables or an OS-backed secret store; never commit them.
- Do not upload user documents without explicit consent.
- Do not execute AI-generated shell commands.
- Add or update tests for every meaningful behavior change.
- Keep UI, API, AI orchestration, persistence, and presentation generation separated.

## Git workflow
- Use feature branches.
- Do not commit directly to `main`.
- Run relevant tests before proposing a merge.
- Report changed files, commands run, test results, and known limitations.

## Phase control
Implement only the phase explicitly authorized by the project owner.
Do not start Phase 1 until Phase 0 has been reviewed and accepted.
