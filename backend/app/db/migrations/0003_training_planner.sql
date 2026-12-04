-- Phase 2: training planner. Subtopics are rows in `topics` whose parent_id
-- points at another topic, so the hierarchy has unlimited depth without a
-- parallel table. Every child table cascades from its parent so deleting a plan
-- cannot leave orphaned content; the API asks for confirmation before deleting
-- anything that still has children.

CREATE TABLE training_plans (
    id                    TEXT PRIMARY KEY,
    project_id            TEXT NOT NULL REFERENCES projects (id) ON DELETE CASCADE,
    title                 TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 200),
    main_subject          TEXT NOT NULL DEFAULT '',
    description           TEXT NOT NULL DEFAULT '',
    target_audience       TEXT NOT NULL DEFAULT '',
    training_level        TEXT NOT NULL DEFAULT 'intermediate'
                          CHECK (training_level IN ('beginner', 'intermediate',
                                                    'advanced', 'expert')),
    training_language     TEXT NOT NULL DEFAULT 'en'
                          CHECK (training_language IN ('en', 'ar', 'mixed')),
    total_training_days   INTEGER NOT NULL DEFAULT 1
                          CHECK (total_training_days BETWEEN 1 AND 60),
    daily_training_hours  REAL NOT NULL DEFAULT 6
                          CHECK (daily_training_hours > 0 AND daily_training_hours <= 24),
    planned_total_minutes INTEGER NOT NULL DEFAULT 0
                          CHECK (planned_total_minutes >= 0),
    prerequisites         TEXT NOT NULL DEFAULT '',
    expected_outcomes     TEXT NOT NULL DEFAULT '',
    status                TEXT NOT NULL DEFAULT 'draft'
                          CHECK (status IN ('draft', 'under_review', 'approved')),
    revision              INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    archived_at           TEXT,
    created_at            TEXT NOT NULL,
    updated_at            TEXT NOT NULL
);

CREATE INDEX idx_training_plans_project ON training_plans (project_id, updated_at DESC);

CREATE TABLE training_days (
    id             TEXT PRIMARY KEY,
    plan_id        TEXT NOT NULL REFERENCES training_plans (id) ON DELETE CASCADE,
    day_number     INTEGER NOT NULL CHECK (day_number BETWEEN 1 AND 60),
    scheduled_date TEXT,
    start_time     TEXT NOT NULL CHECK (start_time GLOB '[0-2][0-9]:[0-5][0-9]'),
    end_time       TEXT NOT NULL CHECK (end_time GLOB '[0-2][0-9]:[0-5][0-9]'),
    objectives     TEXT NOT NULL DEFAULT '',
    summary        TEXT NOT NULL DEFAULT '',
    position       INTEGER NOT NULL CHECK (position >= 0),
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL
);

CREATE INDEX idx_training_days_plan ON training_days (plan_id, position);

CREATE TABLE training_sessions (
    id           TEXT PRIMARY KEY,
    day_id       TEXT NOT NULL REFERENCES training_days (id) ON DELETE CASCADE,
    title        TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 200),
    description  TEXT NOT NULL DEFAULT '',
    start_time   TEXT NOT NULL CHECK (start_time GLOB '[0-2][0-9]:[0-5][0-9]'),
    end_time     TEXT NOT NULL CHECK (end_time GLOB '[0-2][0-9]:[0-5][0-9]'),
    session_type TEXT NOT NULL
                 CHECK (session_type IN ('lecture', 'practical_demonstration',
                                         'workshop', 'case_study', 'group_discussion',
                                         'assessment', 'review', 'break')),
    trainer_notes TEXT NOT NULL DEFAULT '',
    position      INTEGER NOT NULL CHECK (position >= 0),
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);

CREATE INDEX idx_training_sessions_day ON training_sessions (day_id, position);

CREATE TABLE topics (
    id                TEXT PRIMARY KEY,
    session_id        TEXT NOT NULL REFERENCES training_sessions (id) ON DELETE CASCADE,
    parent_id         TEXT REFERENCES topics (id) ON DELETE CASCADE,
    title             TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 200),
    description       TEXT NOT NULL DEFAULT '',
    position          INTEGER NOT NULL CHECK (position >= 0),
    estimated_minutes INTEGER NOT NULL DEFAULT 0 CHECK (estimated_minutes >= 0),
    is_flexible       INTEGER NOT NULL DEFAULT 0 CHECK (is_flexible IN (0, 1)),
    difficulty        TEXT NOT NULL DEFAULT 'intermediate'
                      CHECK (difficulty IN ('beginner', 'intermediate', 'advanced', 'expert')),
    priority          TEXT NOT NULL DEFAULT 'normal'
                      CHECK (priority IN ('low', 'normal', 'high', 'critical')),
    prerequisites     TEXT NOT NULL DEFAULT '',
    trainer_notes     TEXT NOT NULL DEFAULT '',
    completion_status TEXT NOT NULL DEFAULT 'not_started'
                      CHECK (completion_status IN ('not_started', 'in_progress', 'complete')),
    created_at        TEXT NOT NULL,
    updated_at        TEXT NOT NULL
);

CREATE INDEX idx_topics_session ON topics (session_id, position);
CREATE INDEX idx_topics_parent ON topics (parent_id, position);

CREATE TABLE learning_objectives (
    id                 TEXT PRIMARY KEY,
    topic_id           TEXT NOT NULL REFERENCES topics (id) ON DELETE CASCADE,
    description        TEXT NOT NULL CHECK (length(description) BETWEEN 1 AND 500),
    measurable_outcome TEXT NOT NULL DEFAULT '',
    bloom_level        TEXT NOT NULL DEFAULT 'understand'
                       CHECK (bloom_level IN ('remember', 'understand', 'apply',
                                              'analyze', 'evaluate', 'create')),
    assessment_method  TEXT NOT NULL DEFAULT '',
    priority           TEXT NOT NULL DEFAULT 'normal'
                       CHECK (priority IN ('low', 'normal', 'high', 'critical')),
    position           INTEGER NOT NULL CHECK (position >= 0),
    created_at         TEXT NOT NULL,
    updated_at         TEXT NOT NULL
);

CREATE INDEX idx_learning_objectives_topic ON learning_objectives (topic_id, position);

CREATE TABLE session_activities (
    id               TEXT PRIMARY KEY,
    session_id       TEXT NOT NULL REFERENCES training_sessions (id) ON DELETE CASCADE,
    title            TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 200),
    kind             TEXT NOT NULL DEFAULT 'lecture'
                     CHECK (kind IN ('lecture', 'practical', 'discussion',
                                     'assessment', 'break')),
    duration_minutes INTEGER NOT NULL DEFAULT 0 CHECK (duration_minutes >= 0),
    description      TEXT NOT NULL DEFAULT '',
    position         INTEGER NOT NULL CHECK (position >= 0),
    created_at       TEXT NOT NULL,
    updated_at       TEXT NOT NULL
);

CREATE INDEX idx_session_activities_session ON session_activities (session_id, position);

CREATE TABLE plan_revisions (
    id             TEXT PRIMARY KEY,
    plan_id        TEXT NOT NULL REFERENCES training_plans (id) ON DELETE CASCADE,
    revision       INTEGER NOT NULL CHECK (revision >= 1),
    change_summary TEXT NOT NULL DEFAULT '',
    snapshot       TEXT NOT NULL,
    created_at     TEXT NOT NULL,
    UNIQUE (plan_id, revision)
);

CREATE INDEX idx_plan_revisions_plan ON plan_revisions (plan_id, revision DESC);

CREATE TABLE plan_validation_results (
    id         TEXT PRIMARY KEY,
    plan_id    TEXT NOT NULL REFERENCES training_plans (id) ON DELETE CASCADE,
    level      TEXT NOT NULL CHECK (level IN ('valid', 'warning', 'error')),
    code       TEXT NOT NULL,
    message    TEXT NOT NULL,
    path       TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE INDEX idx_plan_validation_plan ON plan_validation_results (plan_id, level);
