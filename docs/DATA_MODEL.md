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

## 3. Schema v2 (current)

`0002_projects_v2.sql` rebuilds `projects` because SQLite cannot add CHECK
constraints in place; existing rows are copied across, `title` becomes `name`,
`language` becomes `presentation_language`, and `duration_days` becomes
`training_days`.

```sql
CREATE TABLE projects (
    id                   TEXT PRIMARY KEY,            -- uuid4 hex
    name                 TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 200),
    description          TEXT NOT NULL DEFAULT '',
    main_subject         TEXT NOT NULL DEFAULT '',
    presentation_language TEXT NOT NULL DEFAULT 'en'
                         CHECK (presentation_language IN ('en','ar','mixed')),
    interface_language   TEXT NOT NULL DEFAULT 'en'
                         CHECK (interface_language IN ('en','ar')),
    target_audience      TEXT NOT NULL DEFAULT '',
    training_level       TEXT NOT NULL DEFAULT 'intermediate'
                         CHECK (training_level IN ('beginner','intermediate','advanced','expert')),
    training_days        INTEGER NOT NULL DEFAULT 5 CHECK (training_days BETWEEN 1 AND 60),
    location             TEXT NOT NULL DEFAULT '',
    status               TEXT NOT NULL DEFAULT 'draft'
                         CHECK (status IN ('draft','in_progress','complete')),
    schema_version       TEXT NOT NULL,
    created_at           TEXT NOT NULL,               -- ISO-8601 UTC, microseconds
    updated_at           TEXT NOT NULL,
    last_opened_at       TEXT                          -- null until first open
);

CREATE INDEX idx_projects_updated_at ON projects(updated_at DESC);
CREATE INDEX idx_projects_created_at ON projects(created_at DESC);
CREATE INDEX idx_projects_last_opened_at ON projects(last_opened_at DESC);
```

Field notes:

* `presentation_language` is the language of the deck (`mixed` = bilingual
  Arabic/English); `interface_language` is the language the author prefers for
  this project's UI. They are independent.
* `training_days` is the planned length of the programme, capped at 60.
* `location` is optional; empty means "inside the application data directory".
  The renderer can only obtain a path through the native folder picker.
* Timestamps use microsecond precision so two rapid edits still order stably.
* `last_opened_at` is written by `POST /projects/{id}/open` and drives the
  "recently opened" sort and the dashboard list.

### Query semantics

| Endpoint | Behaviour |
| --- | --- |
| `GET /api/v1/projects` | `search` matches name, subject or description (case-insensitive, LIKE with escaped wildcards); `sort` is `updated` (default), `created`, `name` or `recent`; `limit` 1–200, `offset` ≥ 0; response carries `items`, `total`, `limit`, `offset`, `query` |
| `POST /api/v1/projects` | 201 with the created row; name is trimmed and required |
| `PUT /api/v1/projects/{id}` | partial update of the mutable fields; 404 when unknown |
| `POST /api/v1/projects/{id}/open` | stamps `last_opened_at`, returns the row |
| `POST /api/v1/projects/{id}/duplicate` | copies the row as `"<name> (copy)"` with a new id, empty `last_opened_at` |
| `DELETE /api/v1/projects/{id}` | 204; child data removal arrives with the child tables |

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
