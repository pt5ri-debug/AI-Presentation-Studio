-- Phase 4: content and trainer engine.
-- One content package per training plan. Everything cascades from the package so
-- deleting a plan cannot leave orphaned content behind. Long prose lives in TEXT
-- columns, list-shaped data in JSON text, and every manual edit is snapshotted in
-- content_versions so regeneration can never silently overwrite trainer work.

CREATE TABLE content_packages (
    id              TEXT PRIMARY KEY,
    project_id      TEXT NOT NULL REFERENCES projects (id) ON DELETE CASCADE,
    plan_id         TEXT NOT NULL UNIQUE REFERENCES training_plans (id) ON DELETE CASCADE,
    title           TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 200),
    description     TEXT NOT NULL DEFAULT '',
    language        TEXT NOT NULL DEFAULT 'en' CHECK (language IN ('en', 'ar', 'mixed')),
    training_level  TEXT NOT NULL DEFAULT 'intermediate'
                    CHECK (training_level IN ('beginner', 'intermediate', 'advanced', 'expert')),
    target_audience TEXT NOT NULL DEFAULT '',
    content_depth   TEXT NOT NULL DEFAULT 'comprehensive'
                    CHECK (content_depth IN ('concise', 'standard', 'detailed', 'comprehensive')),
    status          TEXT NOT NULL DEFAULT 'draft'
                    CHECK (status IN ('draft', 'generating', 'generated', 'under_review',
                                      'revision_required', 'approved', 'archived')),
    approval_status TEXT NOT NULL DEFAULT 'pending'
                    CHECK (approval_status IN ('pending', 'approved', 'rejected',
                                               'revision_required')),
    current_version INTEGER NOT NULL DEFAULT 1 CHECK (current_version >= 1),
    last_generated_at TEXT,
    archived_at     TEXT,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);

CREATE INDEX idx_content_packages_project ON content_packages (project_id, updated_at DESC);

CREATE TABLE topic_contents (
    id                  TEXT PRIMARY KEY,
    package_id          TEXT NOT NULL REFERENCES content_packages (id) ON DELETE CASCADE,
    topic_id            TEXT NOT NULL REFERENCES topics (id) ON DELETE CASCADE,
    title               TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 200),
    introduction        TEXT NOT NULL DEFAULT '',
    prerequisites       TEXT NOT NULL DEFAULT '',
    key_concepts        TEXT NOT NULL DEFAULT '[]',
    detailed_explanation TEXT NOT NULL DEFAULT '',
    procedures          TEXT NOT NULL DEFAULT '[]',
    common_mistakes     TEXT NOT NULL DEFAULT '[]',
    best_practices      TEXT NOT NULL DEFAULT '[]',
    discussion_questions TEXT NOT NULL DEFAULT '[]',
    key_takeaways       TEXT NOT NULL DEFAULT '[]',
    summary             TEXT NOT NULL DEFAULT '',
    depth               TEXT NOT NULL DEFAULT 'comprehensive'
                        CHECK (depth IN ('concise', 'standard', 'detailed', 'comprehensive')),
    status              TEXT NOT NULL DEFAULT 'draft'
                        CHECK (status IN ('draft', 'generated', 'edited', 'approved')),
    origin              TEXT NOT NULL DEFAULT 'manual' CHECK (origin IN ('ai', 'manual')),
    manually_edited     INTEGER NOT NULL DEFAULT 0 CHECK (manually_edited IN (0, 1)),
    version             INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1),
    ai_task_id          TEXT,
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL,
    UNIQUE (package_id, topic_id)
);

CREATE INDEX idx_topic_contents_package ON topic_contents (package_id);
CREATE INDEX idx_topic_contents_topic ON topic_contents (topic_id);

CREATE TABLE content_sections (
    id               TEXT PRIMARY KEY,
    topic_content_id TEXT NOT NULL REFERENCES topic_contents (id) ON DELETE CASCADE,
    section_type     TEXT NOT NULL DEFAULT 'custom',
    heading          TEXT NOT NULL CHECK (length(heading) BETWEEN 1 AND 200),
    body             TEXT NOT NULL DEFAULT '',
    position         INTEGER NOT NULL DEFAULT 0 CHECK (position >= 0),
    origin           TEXT NOT NULL DEFAULT 'manual' CHECK (origin IN ('ai', 'manual')),
    manually_edited  INTEGER NOT NULL DEFAULT 0 CHECK (manually_edited IN (0, 1)),
    created_at       TEXT NOT NULL,
    updated_at       TEXT NOT NULL
);

CREATE INDEX idx_content_sections_topic ON content_sections (topic_content_id, position);

CREATE TABLE content_objectives (
    id                 TEXT PRIMARY KEY,
    package_id         TEXT NOT NULL REFERENCES content_packages (id) ON DELETE CASCADE,
    topic_id           TEXT NOT NULL REFERENCES topics (id) ON DELETE CASCADE,
    source_objective_id TEXT,
    description        TEXT NOT NULL CHECK (length(description) BETWEEN 1 AND 500),
    measurable_action  TEXT NOT NULL DEFAULT '',
    bloom_level        TEXT NOT NULL DEFAULT 'understand'
                       CHECK (bloom_level IN ('remember', 'understand', 'apply', 'analyze',
                                              'evaluate', 'create')),
    assessment_method  TEXT NOT NULL DEFAULT '',
    priority           TEXT NOT NULL DEFAULT 'normal'
                       CHECK (priority IN ('low', 'normal', 'high', 'critical')),
    position           INTEGER NOT NULL DEFAULT 0 CHECK (position >= 0),
    status             TEXT NOT NULL DEFAULT 'proposed'
                       CHECK (status IN ('proposed', 'approved', 'rejected')),
    created_at         TEXT NOT NULL,
    updated_at         TEXT NOT NULL
);

CREATE INDEX idx_content_objectives_topic ON content_objectives (topic_id, position);

CREATE TABLE content_examples (
    id              TEXT PRIMARY KEY,
    package_id      TEXT NOT NULL REFERENCES content_packages (id) ON DELETE CASCADE,
    topic_id        TEXT NOT NULL REFERENCES topics (id) ON DELETE CASCADE,
    title           TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 200),
    description     TEXT NOT NULL DEFAULT '',
    classification  TEXT NOT NULL DEFAULT 'hypothetical'
                    CHECK (classification IN ('hypothetical', 'user_provided', 'source_supported')),
    difficulty      TEXT NOT NULL DEFAULT 'intermediate'
                    CHECK (difficulty IN ('beginner', 'intermediate', 'advanced', 'expert')),
    objective_id    TEXT,
    scenario        TEXT NOT NULL DEFAULT '',
    required_information TEXT NOT NULL DEFAULT '',
    tasks           TEXT NOT NULL DEFAULT '[]',
    expected_answer TEXT NOT NULL DEFAULT '',
    explanation     TEXT NOT NULL DEFAULT '',
    reference_ids   TEXT NOT NULL DEFAULT '[]',
    position        INTEGER NOT NULL DEFAULT 0 CHECK (position >= 0),
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);

CREATE INDEX idx_content_examples_topic ON content_examples (topic_id, position);

CREATE TABLE content_activities (
    id                   TEXT PRIMARY KEY,
    package_id           TEXT NOT NULL REFERENCES content_packages (id) ON DELETE CASCADE,
    session_id           TEXT NOT NULL REFERENCES training_sessions (id) ON DELETE CASCADE,
    topic_id             TEXT REFERENCES topics (id) ON DELETE SET NULL,
    kind                 TEXT NOT NULL DEFAULT 'individual_exercise'
                         CHECK (kind IN ('individual_exercise', 'group_activity', 'workshop',
                                         'practical_demonstration', 'role_play',
                                         'case_study_discussion', 'problem_solving', 'review')),
    title                TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 200),
    purpose              TEXT NOT NULL DEFAULT '',
    instructions         TEXT NOT NULL DEFAULT '',
    materials            TEXT NOT NULL DEFAULT '[]',
    duration_minutes     INTEGER NOT NULL DEFAULT 0 CHECK (duration_minutes >= 0),
    format               TEXT NOT NULL DEFAULT 'individual'
                         CHECK (format IN ('individual', 'group')),
    group_size           TEXT NOT NULL DEFAULT '',
    expected_output      TEXT NOT NULL DEFAULT '',
    evaluation_criteria  TEXT NOT NULL DEFAULT '',
    objective_ids        TEXT NOT NULL DEFAULT '[]',
    trainer_instructions TEXT NOT NULL DEFAULT '',
    position             INTEGER NOT NULL DEFAULT 0 CHECK (position >= 0),
    created_at           TEXT NOT NULL,
    updated_at           TEXT NOT NULL
);

CREATE INDEX idx_content_activities_session ON content_activities (session_id, position);

CREATE TABLE assessment_questions (
    id             TEXT PRIMARY KEY,
    package_id     TEXT NOT NULL REFERENCES content_packages (id) ON DELETE CASCADE,
    session_id     TEXT REFERENCES training_sessions (id) ON DELETE CASCADE,
    topic_id       TEXT REFERENCES topics (id) ON DELETE SET NULL,
    objective_id   TEXT,
    kind           TEXT NOT NULL DEFAULT 'knowledge_check'
                   CHECK (kind IN ('multiple_choice', 'true_false', 'short_answer', 'technical',
                                   'practical', 'case_study', 'scenario', 'knowledge_check',
                                   'final_assessment')),
    text           TEXT NOT NULL CHECK (length(text) BETWEEN 1 AND 4000),
    correct_answer TEXT NOT NULL DEFAULT '',
    explanation    TEXT NOT NULL DEFAULT '',
    difficulty     TEXT NOT NULL DEFAULT 'intermediate'
                   CHECK (difficulty IN ('beginner', 'intermediate', 'advanced', 'expert')),
    points         REAL NOT NULL DEFAULT 1 CHECK (points >= 0),
    position       INTEGER NOT NULL DEFAULT 0 CHECK (position >= 0),
    rubric         TEXT NOT NULL DEFAULT '[]',
    learner_visible INTEGER NOT NULL DEFAULT 0 CHECK (learner_visible IN (0, 1)),
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL
);

CREATE INDEX idx_assessment_questions_package ON assessment_questions (package_id, position);
CREATE INDEX idx_assessment_questions_session ON assessment_questions (session_id);

CREATE TABLE assessment_options (
    id          TEXT PRIMARY KEY,
    question_id TEXT NOT NULL REFERENCES assessment_questions (id) ON DELETE CASCADE,
    text        TEXT NOT NULL CHECK (length(text) BETWEEN 1 AND 1000),
    is_correct  INTEGER NOT NULL DEFAULT 0 CHECK (is_correct IN (0, 1)),
    position    INTEGER NOT NULL DEFAULT 0 CHECK (position >= 0)
);

CREATE INDEX idx_assessment_options_question ON assessment_options (question_id, position);

CREATE TABLE trainer_guides (
    id                   TEXT PRIMARY KEY,
    package_id           TEXT NOT NULL REFERENCES content_packages (id) ON DELETE CASCADE,
    session_id           TEXT NOT NULL REFERENCES training_sessions (id) ON DELETE CASCADE,
    preparation          TEXT NOT NULL DEFAULT '',
    materials            TEXT NOT NULL DEFAULT '[]',
    opening              TEXT NOT NULL DEFAULT '',
    sequence             TEXT NOT NULL DEFAULT '[]',
    key_points           TEXT NOT NULL DEFAULT '[]',
    suggested_explanations TEXT NOT NULL DEFAULT '[]',
    questions            TEXT NOT NULL DEFAULT '[]',
    expected_responses   TEXT NOT NULL DEFAULT '[]',
    misconceptions       TEXT NOT NULL DEFAULT '[]',
    demonstration        TEXT NOT NULL DEFAULT '',
    facilitation         TEXT NOT NULL DEFAULT '',
    time_management      TEXT NOT NULL DEFAULT '',
    transitions          TEXT NOT NULL DEFAULT '[]',
    knowledge_checks     TEXT NOT NULL DEFAULT '[]',
    closing              TEXT NOT NULL DEFAULT '',
    planned_minutes      INTEGER NOT NULL DEFAULT 0 CHECK (planned_minutes >= 0),
    status               TEXT NOT NULL DEFAULT 'draft'
                         CHECK (status IN ('draft', 'generated', 'edited', 'approved')),
    origin               TEXT NOT NULL DEFAULT 'manual' CHECK (origin IN ('ai', 'manual')),
    manually_edited      INTEGER NOT NULL DEFAULT 0 CHECK (manually_edited IN (0, 1)),
    created_at           TEXT NOT NULL,
    updated_at           TEXT NOT NULL,
    UNIQUE (package_id, session_id)
);

CREATE TABLE learner_materials (
    id                 TEXT PRIMARY KEY,
    package_id         TEXT NOT NULL REFERENCES content_packages (id) ON DELETE CASCADE,
    session_id         TEXT NOT NULL REFERENCES training_sessions (id) ON DELETE CASCADE,
    notes              TEXT NOT NULL DEFAULT '',
    summaries          TEXT NOT NULL DEFAULT '[]',
    definitions        TEXT NOT NULL DEFAULT '[]',
    examples           TEXT NOT NULL DEFAULT '[]',
    exercises          TEXT NOT NULL DEFAULT '[]',
    reference_list     TEXT NOT NULL DEFAULT '[]',
    practice_questions TEXT NOT NULL DEFAULT '[]',
    note_areas         TEXT NOT NULL DEFAULT '',
    visibility         TEXT NOT NULL DEFAULT 'learner'
                       CHECK (visibility IN ('trainer', 'learner', 'both')),
    include_answers    INTEGER NOT NULL DEFAULT 0 CHECK (include_answers IN (0, 1)),
    status             TEXT NOT NULL DEFAULT 'draft'
                       CHECK (status IN ('draft', 'generated', 'edited', 'approved')),
    origin             TEXT NOT NULL DEFAULT 'manual' CHECK (origin IN ('ai', 'manual')),
    manually_edited    INTEGER NOT NULL DEFAULT 0 CHECK (manually_edited IN (0, 1)),
    created_at         TEXT NOT NULL,
    updated_at         TEXT NOT NULL,
    UNIQUE (package_id, session_id)
);

CREATE TABLE content_references (
    id                  TEXT PRIMARY KEY,
    package_id          TEXT NOT NULL REFERENCES content_packages (id) ON DELETE CASCADE,
    topic_id            TEXT REFERENCES topics (id) ON DELETE CASCADE,
    title               TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 300),
    author              TEXT NOT NULL DEFAULT '',
    publisher           TEXT NOT NULL DEFAULT '',
    publication_date    TEXT NOT NULL DEFAULT '',
    url                 TEXT NOT NULL DEFAULT '',
    access_date         TEXT NOT NULL DEFAULT '',
    source_type         TEXT NOT NULL DEFAULT 'other'
                        CHECK (source_type IN ('book', 'article', 'standard', 'website',
                                               'documentation', 'video', 'other')),
    related_section     TEXT NOT NULL DEFAULT '',
    notes               TEXT NOT NULL DEFAULT '',
    verification_status TEXT NOT NULL DEFAULT 'unverified'
                        CHECK (verification_status IN ('verified', 'user_provided',
                                                       'ai_generated', 'unverified')),
    position            INTEGER NOT NULL DEFAULT 0 CHECK (position >= 0),
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL
);

CREATE INDEX idx_content_references_package ON content_references (package_id, position);
CREATE INDEX idx_content_references_topic ON content_references (topic_id);

CREATE TABLE content_quality_results (
    id          TEXT PRIMARY KEY,
    package_id  TEXT NOT NULL REFERENCES content_packages (id) ON DELETE CASCADE,
    run_id      TEXT NOT NULL,
    level       TEXT NOT NULL CHECK (level IN ('error', 'warning', 'suggestion', 'passed')),
    code        TEXT NOT NULL,
    message     TEXT NOT NULL,
    target_type TEXT NOT NULL DEFAULT 'package',
    target_id   TEXT,
    reason      TEXT NOT NULL DEFAULT '',
    suggestion  TEXT NOT NULL DEFAULT '',
    resolved    INTEGER NOT NULL DEFAULT 0 CHECK (resolved IN (0, 1)),
    resolved_at TEXT,
    created_at  TEXT NOT NULL
);

CREATE INDEX idx_content_quality_package ON content_quality_results (package_id, level);

CREATE TABLE content_versions (
    id             TEXT PRIMARY KEY,
    package_id     TEXT NOT NULL REFERENCES content_packages (id) ON DELETE CASCADE,
    version        INTEGER NOT NULL CHECK (version >= 1),
    scope          TEXT NOT NULL DEFAULT 'package',
    scope_id       TEXT,
    change_summary TEXT NOT NULL DEFAULT '',
    snapshot       TEXT NOT NULL,
    created_by     TEXT NOT NULL DEFAULT 'system',
    created_at     TEXT NOT NULL,
    UNIQUE (package_id, version)
);

CREATE INDEX idx_content_versions_package ON content_versions (package_id, version DESC);

CREATE TABLE content_approvals (
    id         TEXT PRIMARY KEY,
    package_id TEXT NOT NULL REFERENCES content_packages (id) ON DELETE CASCADE,
    version    INTEGER NOT NULL CHECK (version >= 1),
    decision   TEXT NOT NULL
               CHECK (decision IN ('approved', 'rejected', 'revision_required')),
    actor      TEXT NOT NULL DEFAULT 'user',
    notes      TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE INDEX idx_content_approvals_package ON content_approvals (package_id, created_at DESC);

CREATE TABLE content_review_comments (
    id          TEXT PRIMARY KEY,
    package_id  TEXT NOT NULL REFERENCES content_packages (id) ON DELETE CASCADE,
    target_type TEXT NOT NULL DEFAULT 'package',
    target_id   TEXT,
    body        TEXT NOT NULL CHECK (length(body) BETWEEN 1 AND 4000),
    author      TEXT NOT NULL DEFAULT 'user',
    resolved    INTEGER NOT NULL DEFAULT 0 CHECK (resolved IN (0, 1)),
    created_at  TEXT NOT NULL,
    resolved_at TEXT
);

CREATE INDEX idx_content_comments_package ON content_review_comments (package_id, created_at);

CREATE TABLE content_generation_jobs (
    id             TEXT PRIMARY KEY,
    package_id     TEXT NOT NULL REFERENCES content_packages (id) ON DELETE CASCADE,
    scope          TEXT NOT NULL
                   CHECK (scope IN ('program', 'day', 'session', 'topic', 'section', 'guide',
                                    'learner_materials', 'assessment', 'objectives')),
    scope_id       TEXT,
    depth          TEXT NOT NULL DEFAULT 'comprehensive'
                   CHECK (depth IN ('concise', 'standard', 'detailed', 'comprehensive')),
    status         TEXT NOT NULL DEFAULT 'queued'
                   CHECK (status IN ('queued', 'running', 'completed', 'failed', 'cancelled')),
    progress       INTEGER NOT NULL DEFAULT 0 CHECK (progress BETWEEN 0 AND 100),
    message        TEXT NOT NULL DEFAULT '',
    options        TEXT NOT NULL DEFAULT '{}',
    ai_task_id     TEXT,
    result_summary TEXT NOT NULL DEFAULT '',
    error_code     TEXT,
    error_message  TEXT,
    created_at     TEXT NOT NULL,
    started_at     TEXT,
    finished_at    TEXT,
    updated_at     TEXT NOT NULL
);

CREATE INDEX idx_content_jobs_package ON content_generation_jobs (package_id, created_at DESC);
CREATE INDEX idx_content_jobs_status ON content_generation_jobs (status, created_at);
