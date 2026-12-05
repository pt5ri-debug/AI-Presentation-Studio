-- Phase 6: quality assurance, findings, terminology, approvals and edit history.
-- Review runs are immutable records of what was checked; findings are stable per
-- presentation and fingerprint so a recheck updates the same row instead of
-- duplicating it. Stale flags keep old results out of current dashboards.

CREATE TABLE quality_settings (
    id          TEXT PRIMARY KEY,
    project_id  TEXT UNIQUE REFERENCES projects (id) ON DELETE CASCADE,
    rules       TEXT NOT NULL DEFAULT '{}',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

CREATE TABLE quality_review_runs (
    id               TEXT PRIMARY KEY,
    presentation_id  TEXT NOT NULL REFERENCES presentations (id) ON DELETE CASCADE,
    version          INTEGER NOT NULL DEFAULT 0 CHECK (version >= 0),
    scope            TEXT NOT NULL DEFAULT 'full' CHECK (scope IN ('full', 'slide', 'element')),
    status           TEXT NOT NULL DEFAULT 'queued'
                     CHECK (status IN ('queued', 'running', 'completed', 'failed', 'cancelled')),
    categories       TEXT NOT NULL DEFAULT '[]',
    slide_ids        TEXT NOT NULL DEFAULT '[]',
    element_ids      TEXT NOT NULL DEFAULT '[]',
    requested_by     TEXT NOT NULL DEFAULT 'user',
    ai_requested     INTEGER NOT NULL DEFAULT 0 CHECK (ai_requested IN (0, 1)),
    ai_used          INTEGER NOT NULL DEFAULT 0 CHECK (ai_used IN (0, 1)),
    checks_total     INTEGER NOT NULL DEFAULT 0 CHECK (checks_total >= 0),
    checks_passed    INTEGER NOT NULL DEFAULT 0 CHECK (checks_passed >= 0),
    checks_failed    INTEGER NOT NULL DEFAULT 0 CHECK (checks_failed >= 0),
    critical_count   INTEGER NOT NULL DEFAULT 0 CHECK (critical_count >= 0),
    major_count      INTEGER NOT NULL DEFAULT 0 CHECK (major_count >= 0),
    minor_count      INTEGER NOT NULL DEFAULT 0 CHECK (minor_count >= 0),
    suggestion_count INTEGER NOT NULL DEFAULT 0 CHECK (suggestion_count >= 0),
    error            TEXT NOT NULL DEFAULT '',
    started_at       TEXT,
    completed_at     TEXT,
    created_at       TEXT NOT NULL
);

CREATE INDEX idx_quality_runs_presentation
    ON quality_review_runs (presentation_id, created_at DESC);
CREATE INDEX idx_quality_runs_version
    ON quality_review_runs (presentation_id, version, status);

CREATE TABLE quality_findings (
    id                  TEXT PRIMARY KEY,
    presentation_id     TEXT NOT NULL REFERENCES presentations (id) ON DELETE CASCADE,
    slide_id            TEXT REFERENCES slides (id) ON DELETE CASCADE,
    element_id          TEXT,
    code                TEXT NOT NULL,
    category            TEXT NOT NULL
                        CHECK (category IN ('content', 'language', 'visual', 'data', 'notes',
                                            'references', 'direction', 'integrity')),
    severity            TEXT NOT NULL
                        CHECK (severity IN ('CRITICAL', 'MAJOR', 'MINOR', 'SUGGESTION')),
    title               TEXT NOT NULL,
    description         TEXT NOT NULL DEFAULT '',
    reason              TEXT NOT NULL DEFAULT '',
    recommendation      TEXT NOT NULL DEFAULT '',
    detection_method    TEXT NOT NULL DEFAULT 'deterministic'
                        CHECK (detection_method IN ('deterministic', 'ai_assisted', 'manual')),
    confidence          TEXT NOT NULL DEFAULT 'verified'
                        CHECK (confidence IN ('verified', 'probable', 'suggestion')),
    status              TEXT NOT NULL DEFAULT 'OPEN'
                        CHECK (status IN ('OPEN', 'IN_PROGRESS', 'RESOLVED', 'REJECTED',
                                          'ACCEPTED_WITH_JUSTIFICATION')),
    fingerprint         TEXT NOT NULL,
    source              TEXT NOT NULL DEFAULT 'deterministic'
                        CHECK (source IN ('deterministic', 'ai_assisted')),
    first_seen_run_id   TEXT,
    last_seen_run_id    TEXT,
    stale               INTEGER NOT NULL DEFAULT 0 CHECK (stale IN (0, 1)),
    stale_since         TEXT,
    reviewer            TEXT NOT NULL DEFAULT '',
    resolution_note     TEXT NOT NULL DEFAULT '',
    resolved_at         TEXT,
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL,
    UNIQUE (presentation_id, fingerprint)
);

CREATE INDEX idx_quality_findings_presentation
    ON quality_findings (presentation_id, status, severity);
CREATE INDEX idx_quality_findings_slide
    ON quality_findings (slide_id, status);
CREATE INDEX idx_quality_findings_category
    ON quality_findings (presentation_id, category, severity);
CREATE INDEX idx_quality_findings_stale
    ON quality_findings (presentation_id, stale);

CREATE TABLE quality_finding_events (
    id          TEXT PRIMARY KEY,
    finding_id  TEXT NOT NULL REFERENCES quality_findings (id) ON DELETE CASCADE,
    run_id      TEXT,
    action      TEXT NOT NULL,
    from_status TEXT,
    to_status   TEXT,
    note        TEXT NOT NULL DEFAULT '',
    actor       TEXT NOT NULL DEFAULT 'user',
    created_at  TEXT NOT NULL
);

CREATE INDEX idx_quality_finding_events_finding
    ON quality_finding_events (finding_id, created_at DESC);

CREATE TABLE terminology_glossary (
    id              TEXT PRIMARY KEY,
    project_id      TEXT NOT NULL REFERENCES projects (id) ON DELETE CASCADE,
    source_term     TEXT NOT NULL CHECK (length(source_term) BETWEEN 1 AND 200),
    preferred_term  TEXT NOT NULL CHECK (length(preferred_term) BETWEEN 1 AND 200),
    language        TEXT NOT NULL DEFAULT 'en' CHECK (language IN ('en', 'ar', 'mixed')),
    case_sensitive  INTEGER NOT NULL DEFAULT 0 CHECK (case_sensitive IN (0, 1)),
    notes           TEXT NOT NULL DEFAULT '',
    active          INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    UNIQUE (project_id, source_term, language)
);

CREATE INDEX idx_glossary_project ON terminology_glossary (project_id, active);

CREATE TABLE quality_approvals (
    id              TEXT PRIMARY KEY,
    presentation_id TEXT NOT NULL REFERENCES presentations (id) ON DELETE CASCADE,
    version         INTEGER NOT NULL CHECK (version >= 0),
    run_id          TEXT,
    decision        TEXT NOT NULL
                    CHECK (decision IN ('submitted', 'approved', 'rejected',
                                        'revision_required', 'invalidated')),
    actor           TEXT NOT NULL DEFAULT 'user',
    notes           TEXT NOT NULL DEFAULT '',
    created_at      TEXT NOT NULL
);

CREATE INDEX idx_quality_approvals_presentation
    ON quality_approvals (presentation_id, created_at DESC);

CREATE TABLE quality_exceptions (
    id             TEXT PRIMARY KEY,
    finding_id     TEXT NOT NULL REFERENCES quality_findings (id) ON DELETE CASCADE,
    approval_id    TEXT NOT NULL REFERENCES quality_approvals (id) ON DELETE CASCADE,
    justification  TEXT NOT NULL CHECK (length(justification) BETWEEN 3 AND 4000),
    actor          TEXT NOT NULL DEFAULT 'user',
    created_at     TEXT NOT NULL
);

CREATE INDEX idx_quality_exceptions_approval ON quality_exceptions (approval_id);

CREATE TABLE quality_reports (
    id              TEXT PRIMARY KEY,
    presentation_id TEXT NOT NULL REFERENCES presentations (id) ON DELETE CASCADE,
    run_id          TEXT,
    filename        TEXT NOT NULL,
    stored_name     TEXT NOT NULL,
    byte_size       INTEGER NOT NULL DEFAULT 0 CHECK (byte_size >= 0),
    created_at      TEXT NOT NULL
);

CREATE INDEX idx_quality_reports_presentation
    ON quality_reports (presentation_id, created_at DESC);

CREATE TABLE presentation_edit_events (
    id              TEXT PRIMARY KEY,
    presentation_id TEXT NOT NULL REFERENCES presentations (id) ON DELETE CASCADE,
    slide_id        TEXT,
    action          TEXT NOT NULL,
    actor           TEXT NOT NULL DEFAULT 'user',
    summary         TEXT NOT NULL DEFAULT '',
    before_snapshot TEXT NOT NULL DEFAULT '{}',
    after_snapshot  TEXT NOT NULL DEFAULT '{}',
    undone          INTEGER NOT NULL DEFAULT 0 CHECK (undone IN (0, 1)),
    redoable        INTEGER NOT NULL DEFAULT 1 CHECK (redoable IN (0, 1)),
    created_at      TEXT NOT NULL
);

CREATE INDEX idx_edit_events_presentation
    ON presentation_edit_events (presentation_id, created_at DESC);
CREATE INDEX idx_edit_events_undo
    ON presentation_edit_events (presentation_id, undone, redoable, created_at DESC);
