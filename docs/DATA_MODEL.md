# Data Model — AI Presentation Studio

## 1. Storage strategy

* **SQLite** (`<data-dir>/studio.sqlite3`) holds structured project data.
* **Filesystem** (`<data-dir>/projects/<project-id>/`) holds generated assets
  (images, diagrams, exported PPTX/PDF). Paths are stored relative to the project
  directory so the store can be moved or backed up.
* **`<data-dir>/app_token`** holds the local API token (owner-only permissions).
* WAL mode, foreign keys on, 5 s busy timeout.

## 2. Migration policy

* Migrations live in `backend/app/db/migrations/NNNN_description.sql`.
* `schema_migrations(version, applied_at)` records each applied file.
* Applied migrations are immutable; changes require a new file.
* `SCHEMA_VERSION` (in `backend/app/__init__.py`) is written into every project
  row so future code can upgrade individual records.
* Migrations run inside a transaction; a failure leaves the database untouched.

## 3. Schema v1 (current)

```sql
CREATE TABLE projects (
    id              TEXT PRIMARY KEY,          -- uuid4 hex
    title           TEXT NOT NULL,
    description     TEXT NOT NULL DEFAULT '',
    language        TEXT NOT NULL DEFAULT 'en' CHECK (language IN ('en','ar')),
    target_audience TEXT NOT NULL DEFAULT '',
    duration_days   INTEGER NOT NULL DEFAULT 1 CHECK (duration_days BETWEEN 1 AND 60),
    status          TEXT NOT NULL DEFAULT 'draft'
                    CHECK (status IN ('draft','in_progress','complete')),
    schema_version  TEXT NOT NULL,
    created_at      TEXT NOT NULL,             -- ISO-8601 UTC
    updated_at      TEXT NOT NULL
);

CREATE INDEX idx_projects_updated_at ON projects(updated_at DESC);
```

## 4. Planned entities (Phases 2–6)

```
projects 1─n training_days 1─n modules 1─n topics 1─n subtopics
projects 1─n slides            (order, layout, content JSON, notes)
projects 1─n objectives        (day, bloom_level, statement, assessment)
projects 1─n exercises         (instructions, solution, difficulty)
projects 1─n quiz_questions    (type, options, answer, explanation, points)
projects 1─n assets            (kind, relative_path, mime, checksum, source)
projects 1─n references        (title, authors, year, url, doi, verified)
projects 1─n ai_jobs           (task, provider, status, tokens, cost, error)
projects 1─n qa_findings       (rule, severity, slide_id, message, resolved)
providers                      (kind, base_url, model, encrypted_secret_ref)
```

All child tables carry `project_id` with `ON DELETE CASCADE`, an explicit
`order_index`, and `schema_version` where the JSON payload shape may evolve.

## 5. Content payloads

Slide content, trainer notes and quiz bodies are stored as validated JSON
(JSON Schema from Pydantic models) rather than free text, so the renderer,
exporter and QA engine share one contract. Unknown fields are rejected
(`extra="forbid"`) to prevent silent drift.

## 6. Versioning and compatibility

| Change | Action |
| --- | --- |
| Add nullable column / table | new migration, no version bump |
| Change semantics of an existing field | bump `SCHEMA_VERSION`, add upgrade path |
| Remove field | keep column, stop writing, migrate later |

## 7. Backup and restore (Phase 2)

A project export is a zip containing `project.json` (row + children), the
`assets/` tree and a manifest with schema versions. Import validates the manifest
before writing anything.
