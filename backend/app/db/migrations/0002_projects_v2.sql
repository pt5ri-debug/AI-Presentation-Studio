-- Phase 1: full project entity. The table is rebuilt because SQLite cannot add
-- CHECK constraints, and the renamed columns need to carry them.
-- Existing rows keep their content; new columns take their defaults.

CREATE TABLE projects_v2 (
    id                    TEXT PRIMARY KEY,
    name                  TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 200),
    description           TEXT NOT NULL DEFAULT '',
    main_subject          TEXT NOT NULL DEFAULT '',
    presentation_language TEXT NOT NULL DEFAULT 'en'
                          CHECK (presentation_language IN ('en', 'ar', 'mixed')),
    interface_language    TEXT NOT NULL DEFAULT 'en'
                          CHECK (interface_language IN ('en', 'ar')),
    target_audience       TEXT NOT NULL DEFAULT '',
    training_level        TEXT NOT NULL DEFAULT 'intermediate'
                          CHECK (training_level IN ('beginner', 'intermediate',
                                                    'advanced', 'expert')),
    training_days         INTEGER NOT NULL DEFAULT 5
                          CHECK (training_days BETWEEN 1 AND 60),
    location              TEXT NOT NULL DEFAULT '',
    status                TEXT NOT NULL DEFAULT 'draft'
                          CHECK (status IN ('draft', 'in_progress', 'complete')),
    schema_version        TEXT NOT NULL DEFAULT '2',
    created_at            TEXT NOT NULL,
    updated_at            TEXT NOT NULL,
    last_opened_at        TEXT
);

INSERT INTO projects_v2 (
    id, name, description, main_subject, presentation_language, interface_language,
    target_audience, training_level, training_days, location, status, schema_version,
    created_at, updated_at, last_opened_at
)
SELECT
    id, title, description, '', language, 'en',
    target_audience, 'intermediate', duration_days, '', status, '2',
    created_at, updated_at, NULL
FROM projects;

DROP TABLE projects;

ALTER TABLE projects_v2 RENAME TO projects;

CREATE INDEX idx_projects_updated_at ON projects (updated_at DESC);
CREATE INDEX idx_projects_created_at ON projects (created_at DESC);
CREATE INDEX idx_projects_last_opened_at ON projects (last_opened_at DESC);
