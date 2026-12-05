"""SQLite persistence for Phase 6 quality review, approvals and edit history."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from app.core.errors import NotFoundError
from app.db.engine import Database
from app.domain.schemas.quality import (
    GlossaryEntry,
    PresentationEditEvent,
    QualityApproval,
    QualityException,
    QualityFinding,
    QualityFindingEvent,
    QualityReportRecord,
    QualityReviewRun,
    QualityRules,
    QualitySettings,
)

FINDING_COLUMNS = (
    "id, presentation_id, slide_id, element_id, code, category, severity, title, description,"
    " reason, recommendation, detection_method, confidence, status, fingerprint, source,"
    " first_seen_run_id, last_seen_run_id, stale, stale_since, reviewer, resolution_note,"
    " resolved_at, created_at, updated_at"
)

RUN_COLUMNS = (
    "id, presentation_id, version, scope, status, categories, slide_ids, element_ids,"
    " requested_by, ai_requested, ai_used, checks_total, checks_passed, checks_failed,"
    " critical_count, major_count, minor_count, suggestion_count, error, started_at,"
    " completed_at, created_at"
)

GLOSSARY_COLUMNS = (
    "id, project_id, source_term, preferred_term, language, case_sensitive, notes, active,"
    " created_at, updated_at"
)

APPROVAL_COLUMNS = "id, presentation_id, version, run_id, decision, actor, notes, created_at"

REPORT_COLUMNS = "id, presentation_id, run_id, filename, stored_name, byte_size, created_at"

EDIT_COLUMNS = (
    "id, presentation_id, slide_id, action, actor, summary, before_snapshot, after_snapshot,"
    " undone, redoable, created_at"
)


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


def _new_id() -> str:
    return uuid.uuid4().hex


def _dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _loads(value: Any, fallback: Any) -> Any:
    if isinstance(value, dict | list):
        return value
    if not value:
        return fallback
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return fallback


def _dt(value: Any) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


class QualityRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    # --------------------------------------------------------------- settings
    def get_settings(self, project_id: str | None = None) -> QualitySettings | None:
        with self.db.connection() as conn:
            if project_id:
                row = conn.execute(
                    "SELECT id, project_id, rules, created_at, updated_at"
                    " FROM quality_settings WHERE project_id = ?",
                    (project_id,),
                ).fetchone()
                if row is not None:
                    return _settings_from_row(row)
            row = conn.execute(
                "SELECT id, project_id, rules, created_at, updated_at"
                " FROM quality_settings WHERE id = 'global'"
            ).fetchone()
        return _settings_from_row(row) if row is not None else None

    def upsert_settings(
        self, rules: QualityRules, project_id: str | None = None
    ) -> QualitySettings:
        settings_id = project_id or "global"
        timestamp = _now()
        payload = _dumps(rules.model_dump(mode="json"))
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO quality_settings (id, project_id, rules, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?)"
                " ON CONFLICT(id) DO UPDATE SET rules = excluded.rules,"
                " updated_at = excluded.updated_at",
                (settings_id, project_id, payload, timestamp, timestamp),
            )
            row = conn.execute(
                "SELECT id, project_id, rules, created_at, updated_at"
                " FROM quality_settings WHERE id = ?",
                (settings_id,),
            ).fetchone()
        assert row is not None
        return _settings_from_row(row)

    # ------------------------------------------------------------------- runs
    def create_run(
        self,
        presentation_id: str,
        *,
        version: int,
        scope: str,
        categories: list[str],
        slide_ids: list[str],
        element_ids: list[str],
        requested_by: str,
        ai_requested: bool,
    ) -> QualityReviewRun:
        run_id = _new_id()
        timestamp = _now()
        with self.db.transaction() as conn:
            conn.execute(
                f"INSERT INTO quality_review_runs ({RUN_COLUMNS})"  # noqa: S608
                " VALUES (?, ?, ?, ?, 'running', ?, ?, ?, ?, ?, 0, 0, 0, 0, 0, 0, 0, 0, '',"
                " ?, NULL, ?)",
                (
                    run_id,
                    presentation_id,
                    version,
                    scope,
                    _dumps(categories),
                    _dumps(slide_ids),
                    _dumps(element_ids),
                    requested_by,
                    int(ai_requested),
                    timestamp,
                    timestamp,
                ),
            )
        return self.get_run(run_id)

    def complete_run(
        self,
        run_id: str,
        *,
        checks_total: int,
        checks_passed: int,
        checks_failed: int,
        findings: list[dict[str, Any]],
        ai_used: bool = False,
    ) -> QualityReviewRun:
        counts = {"CRITICAL": 0, "MAJOR": 0, "MINOR": 0, "SUGGESTION": 0}
        for finding in findings:
            counts[finding["severity"]] = counts.get(finding["severity"], 0) + 1
        timestamp = _now()
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE quality_review_runs SET status = 'completed', checks_total = ?,"
                " checks_passed = ?, checks_failed = ?, critical_count = ?, major_count = ?,"
                " minor_count = ?, suggestion_count = ?, ai_used = ?, completed_at = ?"
                " WHERE id = ?",
                (
                    checks_total,
                    checks_passed,
                    checks_failed,
                    counts["CRITICAL"],
                    counts["MAJOR"],
                    counts["MINOR"],
                    counts["SUGGESTION"],
                    int(ai_used),
                    timestamp,
                    run_id,
                ),
            )
        return self.get_run(run_id)

    def fail_run(self, run_id: str, error: str) -> QualityReviewRun:
        timestamp = _now()
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE quality_review_runs SET status = 'failed', error = ?, completed_at = ?"
                " WHERE id = ?",
                (error[:2000], timestamp, run_id),
            )
        return self.get_run(run_id)

    def get_run(self, run_id: str) -> QualityReviewRun:
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {RUN_COLUMNS} FROM quality_review_runs WHERE id = ?",  # noqa: S608
                (run_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError("Quality review run not found.")
        return _run_from_row(row)

    def list_runs(self, presentation_id: str, limit: int = 50) -> list[QualityReviewRun]:
        with self.db.connection() as conn:
            rows = conn.execute(
                f"SELECT {RUN_COLUMNS} FROM quality_review_runs"  # noqa: S608
                " WHERE presentation_id = ? ORDER BY created_at DESC LIMIT ?",
                (presentation_id, limit),
            ).fetchall()
        return [_run_from_row(row) for row in rows]

    def latest_completed_run(
        self, presentation_id: str, version: int | None = None
    ) -> QualityReviewRun | None:
        with self.db.connection() as conn:
            if version is None:
                row = conn.execute(
                    f"SELECT {RUN_COLUMNS} FROM quality_review_runs"  # noqa: S608
                    " WHERE presentation_id = ? AND status = 'completed'"
                    " ORDER BY created_at DESC LIMIT 1",
                    (presentation_id,),
                ).fetchone()
            else:
                row = conn.execute(
                    f"SELECT {RUN_COLUMNS} FROM quality_review_runs"  # noqa: S608
                    " WHERE presentation_id = ? AND version = ? AND status = 'completed'"
                    " ORDER BY created_at DESC LIMIT 1",
                    (presentation_id, version),
                ).fetchone()
        return _run_from_row(row) if row is not None else None

    # --------------------------------------------------------------- findings
    def upsert_findings(
        self,
        presentation_id: str,
        run_id: str,
        findings: list[dict[str, Any]],
    ) -> tuple[list[QualityFinding], set[str]]:
        observed: set[str] = set()
        timestamp = _now()
        reopened: list[tuple[str, str]] = []
        with self.db.transaction() as conn:
            for finding in findings:
                fingerprint = finding["fingerprint"]
                observed.add(fingerprint)
                existing = conn.execute(
                    f"SELECT {FINDING_COLUMNS} FROM quality_findings"  # noqa: S608
                    " WHERE presentation_id = ? AND fingerprint = ?",
                    (presentation_id, fingerprint),
                ).fetchone()
                if existing is None:
                    conn.execute(
                        f"INSERT INTO quality_findings ({FINDING_COLUMNS})"  # noqa: S608
                        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'OPEN', ?, ?, ?, ?,"
                        " 0, NULL, '', '', NULL, ?, ?)",
                        (
                            _new_id(),
                            presentation_id,
                            finding.get("slide_id"),
                            finding.get("element_id"),
                            finding["code"],
                            finding["category"],
                            finding["severity"],
                            finding["title"],
                            finding.get("description", ""),
                            finding.get("reason", ""),
                            finding.get("recommendation", ""),
                            finding.get("detection_method", "deterministic"),
                            finding.get("confidence", "verified"),
                            fingerprint,
                            finding.get("source", "deterministic"),
                            run_id,
                            run_id,
                            timestamp,
                            timestamp,
                        ),
                    )
                else:
                    status = existing["status"]
                    if status == "RESOLVED":
                        status = "OPEN"
                        reopened.append(
                            (existing["id"], "Reopened because the check detected it again.")
                        )
                    conn.execute(
                        "UPDATE quality_findings SET code = ?, category = ?, severity = ?,"  # noqa: S608
                        " title = ?, description = ?, reason = ?, recommendation = ?,"
                        " detection_method = ?, confidence = ?, source = ?, status = ?,"
                        " last_seen_run_id = ?, stale = 0, stale_since = NULL, updated_at = ?"
                        " WHERE id = ?",
                        (
                            finding["code"],
                            finding["category"],
                            finding["severity"],
                            finding["title"],
                            finding.get("description", ""),
                            finding.get("reason", ""),
                            finding.get("recommendation", ""),
                            finding.get("detection_method", "deterministic"),
                            finding.get("confidence", "verified"),
                            finding.get("source", "deterministic"),
                            status,
                            run_id,
                            timestamp,
                            existing["id"],
                        ),
                    )
            for finding_id, note in reopened:
                conn.execute(
                    "INSERT INTO quality_finding_events (id, finding_id, run_id, action,"
                    " from_status, to_status, note, actor, created_at)"
                    " VALUES (?, ?, ?, 'reopened', 'RESOLVED', 'OPEN', ?, 'quality-engine', ?)",
                    (_new_id(), finding_id, run_id, note, timestamp),
                )
        return self.list_findings(presentation_id, include_stale=True, limit=10000).items, observed

    def resolve_missing(
        self,
        presentation_id: str,
        run_id: str,
        observed: set[str],
        *,
        slide_ids: set[str] | None = None,
        element_ids: set[str] | None = None,
        full: bool = True,
    ) -> int:
        timestamp = _now()
        clauses = [
            "presentation_id = ?",
            "status IN ('OPEN', 'IN_PROGRESS')",
            "fingerprint NOT IN ({})".format(",".join("?" for _ in observed))
            if observed
            else "1 = 1",
        ]
        params: list[Any] = [presentation_id, *sorted(observed)]
        if not full:
            if slide_ids:
                clauses.append("slide_id IN ({})".format(",".join("?" for _ in slide_ids)))
                params.extend(sorted(slide_ids))
            elif element_ids:
                clauses.append("element_id IN ({})".format(",".join("?" for _ in element_ids)))
                params.extend(sorted(element_ids))
            else:
                return 0
        with self.db.transaction() as conn:
            rows = conn.execute(
                f"SELECT id FROM quality_findings WHERE {' AND '.join(clauses)}",  # noqa: S608
                tuple(params),
            ).fetchall()
            for row in rows:
                conn.execute(
                    "UPDATE quality_findings SET status = 'RESOLVED', resolved_at = ?,"
                    " resolution_note = ?, reviewer = 'quality-engine', updated_at = ?"
                    " WHERE id = ?",
                    (
                        timestamp,
                        "No longer detected by the recheck.",
                        timestamp,
                        row["id"],
                    ),
                )
                conn.execute(
                    "INSERT INTO quality_finding_events (id, finding_id, run_id, action,"
                    " from_status, to_status, note, actor, created_at)"
                    " VALUES (?, ?, ?, 'resolved', 'OPEN', 'RESOLVED', ?, 'quality-engine', ?)",
                    (
                        _new_id(),
                        row["id"],
                        run_id,
                        "No longer detected by the recheck.",
                        timestamp,
                    ),
                )
        return len(rows)

    def list_findings(
        self,
        presentation_id: str,
        *,
        severity: str | None = None,
        category: str | None = None,
        status: str | None = None,
        slide_id: str | None = None,
        reviewer: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        search: str | None = None,
        include_stale: bool = False,
        limit: int = 200,
        offset: int = 0,
    ) -> Any:
        from app.domain.schemas.quality import QualityFindingList

        clauses = ["presentation_id = ?"]
        params: list[Any] = [presentation_id]
        if not include_stale:
            clauses.append("stale = 0")
        if severity:
            clauses.append("severity = ?")
            params.append(severity)
        if category:
            clauses.append("category = ?")
            params.append(category)
        if status:
            clauses.append("status = ?")
            params.append(status)
        if slide_id:
            clauses.append("slide_id = ?")
            params.append(slide_id)
        if reviewer:
            clauses.append("reviewer = ?")
            params.append(reviewer)
        if date_from:
            clauses.append("created_at >= ?")
            params.append(date_from)
        if date_to:
            clauses.append("created_at <= ?")
            params.append(date_to)
        if search:
            clauses.append("(title LIKE ? OR description LIKE ? OR code LIKE ?)")
            like = f"%{search}%"
            params.extend([like, like, like])
        where = " AND ".join(clauses)
        with self.db.connection() as conn:
            total = conn.execute(
                f"SELECT COUNT(*) AS count FROM quality_findings WHERE {where}",  # noqa: S608
                tuple(params),
            ).fetchone()["count"]
            rows = conn.execute(
                f"SELECT {FINDING_COLUMNS} FROM quality_findings WHERE {where}"  # noqa: S608
                " ORDER BY CASE severity WHEN 'CRITICAL' THEN 0 WHEN 'MAJOR' THEN 1"
                " WHEN 'MINOR' THEN 2 ELSE 3 END, created_at DESC LIMIT ? OFFSET ?",
                (*params, limit, offset),
            ).fetchall()
            severity_rows = conn.execute(
                "SELECT severity, COUNT(*) AS count FROM quality_findings"
                " WHERE presentation_id = ? AND stale = 0 GROUP BY severity",
                (presentation_id,),
            ).fetchall()
            status_rows = conn.execute(
                "SELECT status, COUNT(*) AS count FROM quality_findings"
                " WHERE presentation_id = ? AND stale = 0 GROUP BY status",
                (presentation_id,),
            ).fetchall()
        return QualityFindingList(
            items=[_finding_from_row(row) for row in rows],
            total=total,
            severity_counts={row["severity"]: row["count"] for row in severity_rows},
            status_counts={row["status"]: row["count"] for row in status_rows},
        )

    def all_findings(
        self, presentation_id: str, *, include_stale: bool = True
    ) -> list[QualityFinding]:
        return self.list_findings(presentation_id, include_stale=include_stale, limit=100000).items

    def get_finding(self, finding_id: str) -> QualityFinding:
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {FINDING_COLUMNS} FROM quality_findings WHERE id = ?",  # noqa: S608
                (finding_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError("Quality finding not found.")
        return _finding_from_row(row)

    def update_finding_status(
        self,
        finding_id: str,
        *,
        status: str,
        reviewer: str,
        note: str,
        run_id: str | None = None,
    ) -> QualityFinding:
        finding = self.get_finding(finding_id)
        timestamp = _now()
        resolved_at = timestamp if status in {"RESOLVED", "ACCEPTED_WITH_JUSTIFICATION"} else None
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE quality_findings SET status = ?, reviewer = ?, resolution_note = ?,"
                " resolved_at = ?, stale = 0, updated_at = ? WHERE id = ?",
                (status, reviewer, note, resolved_at, timestamp, finding_id),
            )
            conn.execute(
                "INSERT INTO quality_finding_events (id, finding_id, run_id, action,"
                " from_status, to_status, note, actor, created_at)"
                " VALUES (?, ?, ?, 'status_changed', ?, ?, ?, ?, ?)",
                (
                    _new_id(),
                    finding_id,
                    run_id,
                    finding.status,
                    status,
                    note,
                    reviewer,
                    timestamp,
                ),
            )
        return self.get_finding(finding_id)

    def list_finding_events(self, finding_id: str) -> list[QualityFindingEvent]:
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT id, finding_id, run_id, action, from_status, to_status, note, actor,"
                " created_at FROM quality_finding_events WHERE finding_id = ?"
                " ORDER BY created_at DESC",
                (finding_id,),
            ).fetchall()
        return [_event_from_row(row) for row in rows]

    def mark_all_stale(self, presentation_id: str) -> int:
        timestamp = _now()
        with self.db.transaction() as conn:
            cursor = conn.execute(
                "UPDATE quality_findings SET stale = 1, stale_since = ?, updated_at = ?"
                " WHERE presentation_id = ? AND stale = 0 AND status IN ('OPEN', 'IN_PROGRESS')",
                (timestamp, timestamp, presentation_id),
            )
        return cursor.rowcount

    def mark_stale_for_slide(self, presentation_id: str, slide_id: str) -> int:
        timestamp = _now()
        with self.db.transaction() as conn:
            cursor = conn.execute(
                "UPDATE quality_findings SET stale = 1, stale_since = ?, updated_at = ?"
                " WHERE presentation_id = ? AND stale = 0"
                " AND status IN ('OPEN', 'IN_PROGRESS')"
                " AND (slide_id = ? OR (slide_id IS NULL"
                " AND category IN ('content', 'references', 'integrity')))",
                (timestamp, timestamp, presentation_id, slide_id),
            )
        return cursor.rowcount

    def stale_count(self, presentation_id: str) -> int:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS count FROM quality_findings"
                " WHERE presentation_id = ? AND stale = 1",
                (presentation_id,),
            ).fetchone()
        return int(row["count"])

    # --------------------------------------------------------------- glossary
    def list_glossary(self, project_id: str) -> list[GlossaryEntry]:
        with self.db.connection() as conn:
            rows = conn.execute(
                f"SELECT {GLOSSARY_COLUMNS} FROM terminology_glossary"  # noqa: S608
                " WHERE project_id = ? ORDER BY source_term",
                (project_id,),
            ).fetchall()
        return [_glossary_from_row(row) for row in rows]

    def get_glossary(self, entry_id: str) -> GlossaryEntry:
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {GLOSSARY_COLUMNS} FROM terminology_glossary WHERE id = ?",  # noqa: S608
                (entry_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError("Glossary entry not found.")
        return _glossary_from_row(row)

    def create_glossary(
        self,
        *,
        project_id: str,
        source_term: str,
        preferred_term: str,
        language: str,
        case_sensitive: bool,
        notes: str,
        active: bool,
    ) -> GlossaryEntry:
        entry_id = _new_id()
        timestamp = _now()
        with self.db.transaction() as conn:
            conn.execute(
                f"INSERT INTO terminology_glossary ({GLOSSARY_COLUMNS})"  # noqa: S608
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    entry_id,
                    project_id,
                    source_term,
                    preferred_term,
                    language,
                    int(case_sensitive),
                    notes,
                    int(active),
                    timestamp,
                    timestamp,
                ),
            )
        return self.get_glossary(entry_id)

    def update_glossary(self, entry_id: str, fields: dict[str, Any]) -> GlossaryEntry:
        updates = {key: value for key, value in fields.items() if value is not None}
        if not updates:
            return self.get_glossary(entry_id)
        if "case_sensitive" in updates:
            updates["case_sensitive"] = int(bool(updates["case_sensitive"]))
        if "active" in updates:
            updates["active"] = int(bool(updates["active"]))
        updates["updated_at"] = _now()
        assignments = ", ".join(f"{key} = ?" for key in updates)
        with self.db.transaction() as conn:
            conn.execute(
                f"UPDATE terminology_glossary SET {assignments} WHERE id = ?",  # noqa: S608
                (*updates.values(), entry_id),
            )
        return self.get_glossary(entry_id)

    def delete_glossary(self, entry_id: str) -> None:
        self.get_glossary(entry_id)
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM terminology_glossary WHERE id = ?", (entry_id,))

    # -------------------------------------------------------------- approvals
    def create_approval(
        self,
        presentation_id: str,
        *,
        version: int,
        run_id: str | None,
        decision: str,
        actor: str,
        notes: str,
    ) -> QualityApproval:
        approval_id = _new_id()
        timestamp = _now()
        with self.db.transaction() as conn:
            conn.execute(
                f"INSERT INTO quality_approvals ({APPROVAL_COLUMNS})"  # noqa: S608
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    approval_id,
                    presentation_id,
                    version,
                    run_id,
                    decision,
                    actor,
                    notes,
                    timestamp,
                ),
            )
        return self.get_approval(approval_id)

    def get_approval(self, approval_id: str) -> QualityApproval:
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {APPROVAL_COLUMNS} FROM quality_approvals WHERE id = ?",  # noqa: S608
                (approval_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError("Quality approval not found.")
        return _approval_from_row(row)

    def list_approvals(self, presentation_id: str) -> list[QualityApproval]:
        with self.db.connection() as conn:
            rows = conn.execute(
                f"SELECT {APPROVAL_COLUMNS} FROM quality_approvals"  # noqa: S608
                " WHERE presentation_id = ? ORDER BY created_at DESC",
                (presentation_id,),
            ).fetchall()
        return [_approval_from_row(row) for row in rows]

    def latest_approval(self, presentation_id: str) -> QualityApproval | None:
        approvals = self.list_approvals(presentation_id)
        return approvals[0] if approvals else None

    def create_exception(
        self,
        finding_id: str,
        approval_id: str,
        justification: str,
        actor: str,
    ) -> QualityException:
        exception_id = _new_id()
        timestamp = _now()
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO quality_exceptions (id, finding_id, approval_id, justification,"
                " actor, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (exception_id, finding_id, approval_id, justification, actor, timestamp),
            )
        return self.get_exception(exception_id)

    def get_exception(self, exception_id: str) -> QualityException:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT id, finding_id, approval_id, justification, actor, created_at"
                " FROM quality_exceptions WHERE id = ?",
                (exception_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError("Quality exception not found.")
        return _exception_from_row(row)

    def list_exceptions(self, approval_id: str | None = None) -> list[QualityException]:
        with self.db.connection() as conn:
            if approval_id:
                rows = conn.execute(
                    "SELECT id, finding_id, approval_id, justification, actor, created_at"
                    " FROM quality_exceptions WHERE approval_id = ? ORDER BY created_at DESC",
                    (approval_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT id, finding_id, approval_id, justification, actor, created_at"
                    " FROM quality_exceptions ORDER BY created_at DESC"
                ).fetchall()
        return [_exception_from_row(row) for row in rows]

    # ----------------------------------------------------------------- reports
    def create_report(
        self,
        presentation_id: str,
        *,
        run_id: str | None,
        filename: str,
        stored_name: str,
        byte_size: int,
    ) -> QualityReportRecord:
        report_id = _new_id()
        timestamp = _now()
        with self.db.transaction() as conn:
            conn.execute(
                f"INSERT INTO quality_reports ({REPORT_COLUMNS})"  # noqa: S608
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (report_id, presentation_id, run_id, filename, stored_name, byte_size, timestamp),
            )
        return self.get_report(report_id)

    def get_report(self, report_id: str) -> QualityReportRecord:
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {REPORT_COLUMNS} FROM quality_reports WHERE id = ?",  # noqa: S608
                (report_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError("Quality report not found.")
        return _report_from_row(row)

    def report_stored_name(self, report_id: str) -> str:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT stored_name FROM quality_reports WHERE id = ?", (report_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError("Quality report not found.")
        return row["stored_name"]

    def list_reports(self, presentation_id: str) -> list[QualityReportRecord]:
        with self.db.connection() as conn:
            rows = conn.execute(
                f"SELECT {REPORT_COLUMNS} FROM quality_reports"  # noqa: S608
                " WHERE presentation_id = ? ORDER BY created_at DESC",
                (presentation_id,),
            ).fetchall()
        return [_report_from_row(row) for row in rows]

    # ------------------------------------------------------------- edit events
    def record_edit(
        self,
        presentation_id: str,
        *,
        slide_id: str | None,
        action: str,
        actor: str,
        summary: str,
        before: dict[str, Any] | None = None,
        after: dict[str, Any] | None = None,
    ) -> PresentationEditEvent:
        event_id = _new_id()
        timestamp = _now()
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE presentation_edit_events SET redoable = 0"
                " WHERE presentation_id = ? AND undone = 1",
                (presentation_id,),
            )
            conn.execute(
                f"INSERT INTO presentation_edit_events ({EDIT_COLUMNS})"  # noqa: S608
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 1, ?)",
                (
                    event_id,
                    presentation_id,
                    slide_id,
                    action,
                    actor,
                    summary,
                    _dumps(before or {}),
                    _dumps(after or {}),
                    timestamp,
                ),
            )
        return self.get_edit_event(event_id)

    def get_edit_event(self, event_id: str) -> PresentationEditEvent:
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {EDIT_COLUMNS} FROM presentation_edit_events WHERE id = ?",  # noqa: S608
                (event_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError("Presentation edit event not found.")
        return _edit_from_row(row)

    def edit_snapshots(self, event_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT before_snapshot, after_snapshot FROM presentation_edit_events WHERE id = ?",
                (event_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError("Presentation edit event not found.")
        return _loads(row["before_snapshot"], {}), _loads(row["after_snapshot"], {})

    def list_edit_events(
        self, presentation_id: str, limit: int = 100
    ) -> list[PresentationEditEvent]:
        with self.db.connection() as conn:
            rows = conn.execute(
                f"SELECT {EDIT_COLUMNS} FROM presentation_edit_events"  # noqa: S608
                " WHERE presentation_id = ? ORDER BY created_at DESC LIMIT ?",
                (presentation_id, limit),
            ).fetchall()
        return [_edit_from_row(row) for row in rows]

    def last_undoable(self, presentation_id: str) -> PresentationEditEvent | None:
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {EDIT_COLUMNS} FROM presentation_edit_events"  # noqa: S608
                " WHERE presentation_id = ? AND undone = 0 AND redoable = 1"
                " ORDER BY created_at DESC LIMIT 1",
                (presentation_id,),
            ).fetchone()
        return _edit_from_row(row) if row is not None else None

    def last_redoable(self, presentation_id: str) -> PresentationEditEvent | None:
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {EDIT_COLUMNS} FROM presentation_edit_events"  # noqa: S608
                " WHERE presentation_id = ? AND undone = 1 AND redoable = 1"
                " ORDER BY created_at DESC LIMIT 1",
                (presentation_id,),
            ).fetchone()
        return _edit_from_row(row) if row is not None else None

    def set_undone(self, event_id: str, undone: bool) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE presentation_edit_events SET undone = ? WHERE id = ?",
                (int(undone), event_id),
            )


# ------------------------------------------------------------------- mappers
def _settings_from_row(row: Any) -> QualitySettings:
    return QualitySettings(
        id=row["id"],
        project_id=row["project_id"],
        rules=QualityRules.model_validate(_loads(row["rules"], {})),
        created_at=_dt(row["created_at"]),
        updated_at=_dt(row["updated_at"]),
    )


def _run_from_row(row: Any) -> QualityReviewRun:
    return QualityReviewRun(
        id=row["id"],
        presentation_id=row["presentation_id"],
        version=row["version"],
        scope=row["scope"],
        status=row["status"],
        categories=_loads(row["categories"], []),
        slide_ids=_loads(row["slide_ids"], []),
        element_ids=_loads(row["element_ids"], []),
        requested_by=row["requested_by"],
        ai_requested=bool(row["ai_requested"]),
        ai_used=bool(row["ai_used"]),
        checks_total=row["checks_total"],
        checks_passed=row["checks_passed"],
        checks_failed=row["checks_failed"],
        critical_count=row["critical_count"],
        major_count=row["major_count"],
        minor_count=row["minor_count"],
        suggestion_count=row["suggestion_count"],
        error=row["error"],
        started_at=_dt(row["started_at"]),
        completed_at=_dt(row["completed_at"]),
        created_at=datetime.fromisoformat(row["created_at"]),
    )


def _finding_from_row(row: Any) -> QualityFinding:
    return QualityFinding(
        id=row["id"],
        presentation_id=row["presentation_id"],
        slide_id=row["slide_id"],
        element_id=row["element_id"],
        code=row["code"],
        category=row["category"],
        severity=row["severity"],
        title=row["title"],
        description=row["description"],
        reason=row["reason"],
        recommendation=row["recommendation"],
        detection_method=row["detection_method"],
        confidence=row["confidence"],
        status=row["status"],
        fingerprint=row["fingerprint"],
        source=row["source"],
        first_seen_run_id=row["first_seen_run_id"],
        last_seen_run_id=row["last_seen_run_id"],
        stale=bool(row["stale"]),
        stale_since=_dt(row["stale_since"]),
        reviewer=row["reviewer"],
        resolution_note=row["resolution_note"],
        resolved_at=_dt(row["resolved_at"]),
        created_at=datetime.fromisoformat(row["created_at"]),
        updated_at=datetime.fromisoformat(row["updated_at"]),
    )


def _event_from_row(row: Any) -> QualityFindingEvent:
    return QualityFindingEvent(
        id=row["id"],
        finding_id=row["finding_id"],
        run_id=row["run_id"],
        action=row["action"],
        from_status=row["from_status"],
        to_status=row["to_status"],
        note=row["note"],
        actor=row["actor"],
        created_at=datetime.fromisoformat(row["created_at"]),
    )


def _glossary_from_row(row: Any) -> GlossaryEntry:
    return GlossaryEntry(
        id=row["id"],
        project_id=row["project_id"],
        source_term=row["source_term"],
        preferred_term=row["preferred_term"],
        language=row["language"],
        case_sensitive=bool(row["case_sensitive"]),
        notes=row["notes"],
        active=bool(row["active"]),
        created_at=datetime.fromisoformat(row["created_at"]),
        updated_at=datetime.fromisoformat(row["updated_at"]),
    )


def _approval_from_row(row: Any) -> QualityApproval:
    return QualityApproval(
        id=row["id"],
        presentation_id=row["presentation_id"],
        version=row["version"],
        run_id=row["run_id"],
        decision=row["decision"],
        actor=row["actor"],
        notes=row["notes"],
        created_at=datetime.fromisoformat(row["created_at"]),
    )


def _exception_from_row(row: Any) -> QualityException:
    return QualityException(
        id=row["id"],
        finding_id=row["finding_id"],
        approval_id=row["approval_id"],
        justification=row["justification"],
        actor=row["actor"],
        created_at=datetime.fromisoformat(row["created_at"]),
    )


def _report_from_row(row: Any) -> QualityReportRecord:
    return QualityReportRecord(
        id=row["id"],
        presentation_id=row["presentation_id"],
        run_id=row["run_id"],
        filename=row["filename"],
        byte_size=row["byte_size"],
        created_at=datetime.fromisoformat(row["created_at"]),
    )


def _edit_from_row(row: Any) -> PresentationEditEvent:
    return PresentationEditEvent(
        id=row["id"],
        presentation_id=row["presentation_id"],
        slide_id=row["slide_id"],
        action=row["action"],
        actor=row["actor"],
        summary=row["summary"],
        undone=bool(row["undone"]),
        redoable=bool(row["redoable"]),
        created_at=datetime.fromisoformat(row["created_at"]),
    )
