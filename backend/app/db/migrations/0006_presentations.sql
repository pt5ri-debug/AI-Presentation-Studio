-- Phase 5: visual and PowerPoint engine.
-- A presentation is built from an approved Phase 4 content package and the
-- Phase 2 plan structure it came from. Slides and their composed elements are
-- stored separately so the editable model stays in sync with the rendered PPTX.
-- Files (PPTX, PDF, images) live in the managed project directory; only relative
-- names are stored here.

CREATE TABLE presentation_themes (
    id          TEXT PRIMARY KEY,
    project_id  TEXT REFERENCES projects (id) ON DELETE CASCADE,
    key         TEXT NOT NULL CHECK (length(key) BETWEEN 1 AND 60),
    name        TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 120),
    description TEXT NOT NULL DEFAULT '',
    tokens      TEXT NOT NULL,
    builtin     INTEGER NOT NULL DEFAULT 0 CHECK (builtin IN (0, 1)),
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

CREATE UNIQUE INDEX idx_presentation_themes_builtin_key
    ON presentation_themes (key) WHERE project_id IS NULL;
CREATE UNIQUE INDEX idx_presentation_themes_project_key
    ON presentation_themes (project_id, key) WHERE project_id IS NOT NULL;

CREATE TABLE presentations (
    id                 TEXT PRIMARY KEY,
    project_id         TEXT NOT NULL REFERENCES projects (id) ON DELETE CASCADE,
    plan_id            TEXT NOT NULL REFERENCES training_plans (id) ON DELETE CASCADE,
    package_id         TEXT REFERENCES content_packages (id) ON DELETE SET NULL,
    title              TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 200),
    description        TEXT NOT NULL DEFAULT '',
    language           TEXT NOT NULL DEFAULT 'en' CHECK (language IN ('en', 'ar', 'mixed')),
    direction          TEXT NOT NULL DEFAULT 'ltr' CHECK (direction IN ('ltr', 'rtl')),
    theme_id           TEXT REFERENCES presentation_themes (id) ON DELETE SET NULL,
    theme_key          TEXT NOT NULL DEFAULT 'corporate',
    status             TEXT NOT NULL DEFAULT 'draft'
                       CHECK (status IN ('draft', 'planned', 'generated', 'edited',
                                         'exported', 'archived')),
    scope              TEXT NOT NULL DEFAULT 'program'
                       CHECK (scope IN ('program', 'day', 'session', 'topic')),
    scope_id           TEXT,
    include_notes      INTEGER NOT NULL DEFAULT 1 CHECK (include_notes IN (0, 1)),
    target_slide_count INTEGER CHECK (target_slide_count IS NULL OR target_slide_count > 0),
    slide_width_in     REAL NOT NULL DEFAULT 13.333,
    slide_height_in    REAL NOT NULL DEFAULT 7.5,
    settings           TEXT NOT NULL DEFAULT '{}',
    plan               TEXT NOT NULL DEFAULT '{}',
    slide_count        INTEGER NOT NULL DEFAULT 0 CHECK (slide_count >= 0),
    current_version    INTEGER NOT NULL DEFAULT 0 CHECK (current_version >= 0),
    archived_at        TEXT,
    created_at         TEXT NOT NULL,
    updated_at         TEXT NOT NULL
);

CREATE INDEX idx_presentations_project ON presentations (project_id, updated_at DESC);
CREATE INDEX idx_presentations_plan ON presentations (plan_id);
CREATE INDEX idx_presentations_package ON presentations (package_id);

CREATE TABLE slides (
    id             TEXT PRIMARY KEY,
    presentation_id TEXT NOT NULL REFERENCES presentations (id) ON DELETE CASCADE,
    position       INTEGER NOT NULL CHECK (position >= 0),
    layout         TEXT NOT NULL,
    title          TEXT NOT NULL DEFAULT '',
    subtitle       TEXT NOT NULL DEFAULT '',
    body           TEXT NOT NULL DEFAULT '{}',
    notes          TEXT NOT NULL DEFAULT '',
    language       TEXT NOT NULL DEFAULT 'en' CHECK (language IN ('en', 'ar', 'mixed')),
    direction      TEXT NOT NULL DEFAULT 'ltr' CHECK (direction IN ('ltr', 'rtl')),
    source_kind    TEXT NOT NULL DEFAULT 'manual',
    source_id      TEXT,
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL
);

CREATE INDEX idx_slides_presentation ON slides (presentation_id, position);

CREATE TABLE slide_elements (
    id         TEXT PRIMARY KEY,
    slide_id   TEXT NOT NULL REFERENCES slides (id) ON DELETE CASCADE,
    kind       TEXT NOT NULL
               CHECK (kind IN ('text', 'image', 'shape', 'table', 'chart', 'diagram', 'footer')),
    x          REAL NOT NULL,
    y          REAL NOT NULL,
    w          REAL NOT NULL,
    h          REAL NOT NULL,
    z_index    INTEGER NOT NULL DEFAULT 0,
    payload    TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX idx_slide_elements_slide ON slide_elements (slide_id, z_index);

CREATE TABLE presentation_assets (
    id              TEXT PRIMARY KEY,
    presentation_id TEXT NOT NULL REFERENCES presentations (id) ON DELETE CASCADE,
    project_id      TEXT NOT NULL REFERENCES projects (id) ON DELETE CASCADE,
    filename        TEXT NOT NULL,
    stored_name     TEXT NOT NULL,
    mime_type       TEXT NOT NULL,
    byte_size       INTEGER NOT NULL CHECK (byte_size > 0),
    width_px        INTEGER,
    height_px       INTEGER,
    source          TEXT NOT NULL DEFAULT 'user_upload'
                    CHECK (source IN ('user_upload', 'verified_external', 'ai_generated',
                                      'unverified')),
    attribution     TEXT NOT NULL DEFAULT '',
    license         TEXT NOT NULL DEFAULT '',
    verification    TEXT NOT NULL DEFAULT 'unverified'
                    CHECK (verification IN ('verified', 'user_provided', 'ai_generated',
                                            'unverified')),
    topic_id        TEXT,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);

CREATE INDEX idx_presentation_assets_presentation
    ON presentation_assets (presentation_id, created_at DESC);

CREATE TABLE slide_sources (
    id          TEXT PRIMARY KEY,
    slide_id    TEXT NOT NULL REFERENCES slides (id) ON DELETE CASCADE,
    source_type TEXT NOT NULL CHECK (source_type IN ('topic', 'session', 'day', 'plan',
                                                     'reference', 'activity', 'question')),
    source_id   TEXT NOT NULL,
    label       TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL
);

CREATE INDEX idx_slide_sources_slide ON slide_sources (slide_id);

CREATE TABLE presentation_versions (
    id              TEXT PRIMARY KEY,
    presentation_id TEXT NOT NULL REFERENCES presentations (id) ON DELETE CASCADE,
    version         INTEGER NOT NULL CHECK (version >= 1),
    description     TEXT NOT NULL DEFAULT '',
    snapshot        TEXT NOT NULL,
    created_at      TEXT NOT NULL,
    UNIQUE (presentation_id, version)
);

CREATE TABLE presentation_exports (
    id              TEXT PRIMARY KEY,
    presentation_id TEXT NOT NULL REFERENCES presentations (id) ON DELETE CASCADE,
    kind            TEXT NOT NULL CHECK (kind IN ('pptx', 'pdf')),
    filename        TEXT NOT NULL,
    stored_name     TEXT NOT NULL,
    byte_size       INTEGER NOT NULL DEFAULT 0,
    status          TEXT NOT NULL DEFAULT 'completed'
                    CHECK (status IN ('completed', 'failed')),
    error           TEXT NOT NULL DEFAULT '',
    slide_count     INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT NOT NULL,
    completed_at    TEXT
);

CREATE INDEX idx_presentation_exports_presentation
    ON presentation_exports (presentation_id, created_at DESC);

CREATE TABLE presentation_jobs (
    id              TEXT PRIMARY KEY,
    presentation_id TEXT NOT NULL REFERENCES presentations (id) ON DELETE CASCADE,
    kind            TEXT NOT NULL CHECK (kind IN ('plan', 'generate', 'export')),
    status          TEXT NOT NULL DEFAULT 'queued'
                    CHECK (status IN ('queued', 'running', 'completed', 'failed', 'cancelled')),
    progress        INTEGER NOT NULL DEFAULT 0 CHECK (progress BETWEEN 0 AND 100),
    message         TEXT NOT NULL DEFAULT '',
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    completed_at    TEXT
);

CREATE INDEX idx_presentation_jobs_presentation
    ON presentation_jobs (presentation_id, created_at DESC);
