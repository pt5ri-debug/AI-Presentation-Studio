# Test Plan – Phase 0

## Frontend / desktop
- TypeScript type checking
- Vite production build
- Electron startup smoke test (manual on Windows)

## Backend
- FastAPI health endpoint test
- Import and startup smoke test

## Security checks
- Verify nodeIntegration is false
- Verify contextIsolation is true
- Verify sandbox is true
- Verify backend binds to loopback in documented local run command

## Release gate
Do not mark Phase 0 accepted until dependencies install, frontend builds,
backend tests pass, and a Windows desktop startup check is completed.
