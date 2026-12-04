-- Phase 0 foundation schema: projects and application settings.
-- Keep migrations forward-only; never edit a migration that has shipped.

CREATE TABLE projects (
    id              TEXT PRIMARY KEY,
    title           TEXT NOT NULL,
    description     TEXT NOT NULL DEFAULT '',
    language        TEXT NOT NULL DEFAULT 'en' CHECK (language IN ('en', 'ar')),
    target_audience TEXT NOT NULL DEFAULT '',
    duration_days   INTEGER NOT NULL DEFAULT 1 CHECK (duration_days BETWEEN 1 AND 60),
    status          TEXT NOT NULL DEFAULT 'draft'
                    CHECK (status IN ('draft', 'in_progress', 'complete')),
    schema_version  TEXT NOT NULL DEFAULT '1',
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);

CREATE INDEX idx_projects_updated_at ON projects (updated_at DESC);

CREATE TABLE app_settings (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
