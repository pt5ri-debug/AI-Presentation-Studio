# Architecture

## High-level components
- Electron main process: desktop lifecycle and privileged OS integration.
- Preload: minimal, explicit renderer bridge.
- React renderer: user interface.
- FastAPI backend: application services and future orchestration endpoints.
- Persistence: SQLite, introduced in the persistence milestone.
- AI providers: local Ollama and approved cloud adapters.
- Presentation engine: PptxGenJS-based PPTX generation.

## Security boundaries
- Renderer has no Node.js integration.
- Context isolation and sandboxing are enabled.
- Backend binds to loopback for local development.
- Provider credentials must not be stored in source control.
- Cloud transfer requires explicit consent.

## Dependency direction
UI -> typed API client -> backend services -> domain interfaces.
Presentation generation and AI providers are adapters behind stable interfaces.
