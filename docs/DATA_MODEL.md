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

## 4. Training planner schema (v3, Phase 2)

Migration `0003_training_planner.sql` adds the planner tree. Every child row
cascades from its parent, so deleting a project removes the whole plan.

```
projects 1─n training_plans 1─n training_days 1─n training_sessions 1─n topics 1─n topics (parent_id)
                                                   training_sessions 1─n session_activities
                                                   topics 1─n learning_objectives
training_plans 1─n plan_revisions          (revision, change_summary, JSON snapshot)
training_plans 1─n plan_validation_results (level, code, message, path)
```

| Table | Purpose | Key columns |
| --- | --- | --- |
| `training_plans` | Programme header | `project_id`, `title`, `main_subject`, `training_level`, `training_language`, `total_training_days`, `daily_training_hours`, `planned_total_minutes`, `status`, `revision`, `archived_at` |
| `training_days` | One training day | `plan_id`, `day_number`, `scheduled_date`, `start_time`, `end_time`, `objectives`, `summary`, `position` |
| `training_sessions` | Time-boxed block inside a day | `day_id`, `title`, `start_time`, `end_time`, `session_type`, `trainer_notes`, `position` |
| `topics` | Topic / subtopic tree | `session_id`, `parent_id` (self-reference), `title`, `estimated_minutes`, `is_flexible`, `difficulty`, `priority`, `prerequisites`, `completion_status`, `position` |
| `learning_objectives` | Measurable objectives per topic | `topic_id`, `description`, `measurable_outcome`, `bloom_level`, `assessment_method`, `priority`, `position` |
| `session_activities` | Practical activities / exercises per session | `session_id`, `title`, `kind`, `duration_minutes`, `position` |
| `plan_revisions` | Append-only history | `plan_id`, `revision`, `change_summary`, `snapshot` (JSON) |
| `plan_validation_results` | Last validation run | `plan_id`, `level`, `code`, `message`, `path` |

Invariants enforced in the database and the repository:

* `topics.parent_id` references `topics(id)` with `ON DELETE CASCADE`; the
  service rejects cycles, cross-session parents and nesting deeper than
  `MAX_DEPTH` (6).
* `(plan_id, revision)` is unique; every structural write increments the plan
  revision and appends a snapshot in the same transaction.
* Sessions must sit inside their day's working hours and may not overlap; the
  repository rejects both before writing.
* `position` is 0-based and contiguous per sibling group; reorder payloads must
  list every sibling exactly once.

## 5. AI intelligence schema (v4, Phase 3)

Migration `0004_ai_intelligence.sql` adds ten tables:

| Table | Purpose | Notable constraints |
| --- | --- | --- |
| `ai_providers` | provider metadata | `kind` CHECK, `credential_ref` only — never a key, `has_credential` flag, `last_status` CHECK |
| `ai_models` | discovered/manual models | `UNIQUE(provider_id, name)`, `capabilities` JSON array |
| `ai_prompt_templates` | task + locale template header | `UNIQUE(key, locale)`, `active_version` |
| `ai_prompt_versions` | immutable prompt bodies | `UNIQUE(template_id, version)`, `response_schema` JSON |
| `ai_routing_rules` | task → provider preference | one row per task, `providers` JSON list |
| `ai_user_preferences` | singleton settings row | `mode` CHECK, `local_only_locked`, `allow_cloud_fallback`, `local_models_dir`, `local_context_window`, `local_gpu_layers`, `local_threads` |
| `ai_consent_records` | revocable cloud consent | `granted`, `revoked_at`, `expires_at`, scope CHECK |
| `ai_tasks` | one generation request | `status` CHECK, `attempts`/`max_attempts`, `result_json` |
| `ai_task_runs` | every attempt | `UNIQUE(task_id, attempt)`, `error_category`, `latency_ms` |
| `ai_usage_records` | token and cost accounting | `usage_source` (`measured`/`estimated`/`unavailable`), `cost_source` |

Migration `0008_native_gguf.sql` rebuilds `ai_providers` so its `kind` CHECK
accepts `llama_cpp` instead of `ollama`, and adds the local engine settings to
`ai_user_preferences`. The rebuild keeps consent and routing references: SQLite
foreign keys are switched off for the table swap, child rows are copied
unchanged, and `PRAGMA foreign_key_check` is part of the migration test.

Rules:

* Deleting a provider cascades to its models; tasks keep their `provider_id`
  text so history survives a provider removal.
* `ai_tasks.status` moves `pending → running → completed | failed | cancelled |
  timed_out`; only `pending`/`running` rows can be cancelled.
* `result_json` is written only after validation succeeds, so a failed run can
  never leave a half-valid payload behind.
* `local_only_locked` defaults to `0`; the lock is opt-in and, once set, refuses
  every cloud call regardless of stored consent.

## 5a. Presentation schema (v6, Phase 5)

Migration `0006_presentations.sql` adds nine tables:

| Table | Purpose | Notable constraints |
| --- | --- | --- |
| `presentation_themes` | built-in and project themes | partial unique index on `key` (global and per project), `tokens` JSON, `builtin` |
| `presentations` | one deck per plan/package | `status` CHECK, `scope` CHECK, `language`/`direction` CHECK, `theme_id`, `theme_key`, slide size, stored plan JSON |
| `slides` | ordered slide records | index on `(presentation_id, position)`, `layout`, `body` JSON, `notes`, `language`, `direction` |
| `slide_elements` | positioned element boxes | `kind` CHECK (`text`, `image`, `shape`, `table`, `chart`, `diagram`, `footer`), `x/y/w/h` REAL, `z_index`, `payload` JSON |
| `presentation_assets` | uploaded or generated images | `source`/`verification` CHECK, `mime_type`, `byte_size`, `stored_name`, optional `width_px`/`height_px` |
| `slide_sources` | traceability to plan/content rows | `source_type` CHECK, `source_id`, `label` |
| `presentation_versions` | immutable slide snapshots | `UNIQUE(presentation_id, version)`, `snapshot` JSON |
| `presentation_exports` | PPTX/PDF export records | `kind` CHECK (`pptx`/`pdf`), `status` CHECK (`completed`/`failed`), `filename`, `stored_name`, `byte_size`, `error` |
| `presentation_jobs` | plan/generate/export runs | `kind` CHECK, `status` CHECK, `progress` 0–100, `message`, timestamps |

Rules:

* A deck belongs to one plan and optionally one content package; deleting the
  parent cascades to slides, elements, sources, versions, exports and jobs.
* Slide positions are contiguous; reorder rewrites them in one transaction.
* `body` is validated against `SlideBody` (`extra="forbid"`); unsupported
  chart or table payloads are rejected, never silently dropped.
* Assets are copied into the private app data directory; only validated PNG,
  JPEG and WebP uploads are accepted, with size and pixel limits.
* Exports are files plus rows: the row is created first, then the renderer
  writes the file and marks the row `completed` or `failed` with an error.
* Versions are append-only snapshots; restore creates a new version rather than
  rewriting history.

## 6. Remaining planned entities (Phases 6–7)

```
projects 1─n qa_findings       (rule, severity, slide_id, message, resolved)
projects 1─n export_bundles    (manifest, checksum, created_at)
```

All child tables carry their owning key with `ON DELETE CASCADE`, an explicit
`position`, and `schema_version` where the JSON payload shape may evolve.

## 7. Content payloads

Slide content, trainer notes and quiz bodies are stored as validated JSON
(JSON Schema from Pydantic models) rather than free text, so the renderer,
exporter and QA engine share one contract. Unknown fields are rejected
(`extra="forbid"`) to prevent silent drift.

## 8. Versioning and compatibility

| Change | Action |
| --- | --- |
| Add nullable column / table | new migration, no version bump |
| Change semantics of an existing field | bump `SCHEMA_VERSION`, add upgrade path |
| Remove field | keep column, stop writing, migrate later |

## 9. Backup and restore (Phase 4)

A project export is a zip containing `project.json` (row + children), the
`assets/` tree and a manifest with schema versions. Import validates the manifest
before writing anything.
