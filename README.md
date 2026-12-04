# AI Presentation Studio

Windows desktop application foundation for creating multi-day training presentations with hybrid local/cloud AI.

## Phase 0 status
This repository contains the initial project skeleton, documentation, development scripts, and smoke tests. It is a foundation, not yet the complete application.

## Technology
- Desktop shell: Electron
- Frontend: React + TypeScript + Vite
- Backend: Python + FastAPI
- Database: SQLite (foundation only)
- Presentation generation: PptxGenJS (dependency reserved for later phases)
- Local AI: Ollama adapter (to be implemented in Phase 3)

## Prerequisites
- Windows 11
- Node.js 20 LTS or newer
- Python 3.11 or newer
- Git
- Optional for later phases: Ollama

## Setup

### 1. Frontend and desktop
```powershell
npm install
npm run dev
```

### 2. Backend
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend health endpoint: http://127.0.0.1:8000/health

## Security notes
- Never commit API keys, tokens, passwords, or user documents.
- The Electron renderer must not have direct Node.js access.
- All privileged desktop operations must pass through a narrowly scoped preload API.
- Cloud AI requests must require explicit user consent in a later implementation phase.

## Development
See `docs/ROADMAP.md`, `docs/ARCHITECTURE.md`, and `AGENTS.md`.
