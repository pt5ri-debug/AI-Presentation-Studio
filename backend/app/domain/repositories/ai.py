"""SQLite persistence for the AI engine.

Rows map to the typed schemas in ``app.domain.schemas.ai``. Nothing here performs
network I/O or reads secrets: credentials are an opaque reference resolved by
``app.ai.secrets``.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from app.core.errors import NotFoundError
from app.db.engine import Database
from app.domain.schemas.ai import (
    AIModel,
    AIProvider,
    AISettings,
    AITask,
    AITaskRun,
    ConsentRecord,
    PromptTemplate,
    PromptVersion,
    RoutingRule,
    UsageRecord,
)


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


def _new_id() -> str:
    return uuid.uuid4().hex


def _json(value: object | None) -> str | None:
    return None if value is None else json.dumps(value, ensure_ascii=False)


def _loads(value: str | None) -> Any:
    if value is None or value == "":
        return None
    try:
        return json.loads(value)
    except json.JSONDecodeError:  # pragma: no cover - corrupt row, keep running
        return None


class AIRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ------------------------------------------------------------ providers
    def list_providers(self) -> list[AIProvider]:
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM ai_providers ORDER BY kind, label COLLATE NOCASE"
            ).fetchall()
        return [self._provider(row) for row in rows]

    def get_provider(self, provider_id: str) -> AIProvider:
        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM ai_providers WHERE id = ?", (provider_id,)).fetchone()
        if row is None:
            raise NotFoundError("AI provider not found.", details={"provider_id": provider_id})
        return self._provider(row)

    def get_credential_ref(self, provider_id: str) -> str | None:
        """Opaque credential-store key for a provider; never leaves the backend."""
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT credential_ref FROM ai_providers WHERE id = ?", (provider_id,)
            ).fetchone()
        return None if row is None else row["credential_ref"]

    def find_provider(self, provider_id: str) -> AIProvider | None:
        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM ai_providers WHERE id = ?", (provider_id,)).fetchone()
        return None if row is None else self._provider(row)

    def create_provider(
        self,
        *,
        provider_id: str,
        kind: str,
        label: str,
        base_url: str | None,
        default_model: str | None,
        timeout_seconds: float,
        max_retries: int,
        enabled: bool,
        credential_ref: str | None,
    ) -> AIProvider:
        now = _now()
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO ai_providers (
                    id, kind, label, base_url, default_model, timeout_seconds,
                    max_retries, enabled, credential_ref, has_credential,
                    last_status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'unknown', ?, ?)
                """,
                (
                    provider_id,
                    kind,
                    label,
                    base_url,
                    default_model,
                    timeout_seconds,
                    max_retries,
                    int(enabled),
                    credential_ref,
                    int(credential_ref is not None),
                    now,
                    now,
                ),
            )
        return self.get_provider(provider_id)

    def update_provider(self, provider_id: str, fields: dict[str, Any]) -> AIProvider:
        allowed = {
            "label",
            "base_url",
            "default_model",
            "timeout_seconds",
            "max_retries",
            "enabled",
            "credential_ref",
            "has_credential",
            "last_status",
            "last_status_message",
            "last_checked_at",
        }
        updates = {key: value for key, value in fields.items() if key in allowed}
        if not updates:
            return self.get_provider(provider_id)
        assignments = ", ".join(f"{key} = ?" for key in updates)
        values = [int(value) if isinstance(value, bool) else value for value in updates.values()]
        with self.db.transaction() as conn:
            cursor = conn.execute(
                f"UPDATE ai_providers SET {assignments}, updated_at = ? WHERE id = ?",  # noqa: S608 - keys filtered above
                (*values, _now(), provider_id),
            )
            if cursor.rowcount == 0:
                raise NotFoundError("AI provider not found.", details={"provider_id": provider_id})
        return self.get_provider(provider_id)

    def delete_provider(self, provider_id: str) -> None:
        with self.db.transaction() as conn:
            cursor = conn.execute("DELETE FROM ai_providers WHERE id = ?", (provider_id,))
            if cursor.rowcount == 0:
                raise NotFoundError("AI provider not found.", details={"provider_id": provider_id})

    def _provider(self, row: Any) -> AIProvider:
        return AIProvider(
            id=row["id"],
            kind=row["kind"],
            label=row["label"],
            base_url=row["base_url"],
            default_model=row["default_model"],
            timeout_seconds=row["timeout_seconds"],
            max_retries=row["max_retries"],
            enabled=bool(row["enabled"]),
            has_credential=bool(row["has_credential"]),
            last_status=row["last_status"],
            last_status_message=row["last_status_message"],
            last_checked_at=row["last_checked_at"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    # --------------------------------------------------------------- models
    def list_models(self, provider_id: str | None = None) -> list[AIModel]:
        query = "SELECT * FROM ai_models"
        params: tuple[object, ...] = ()
        if provider_id:
            query += " WHERE provider_id = ?"
            params = (provider_id,)
        query += " ORDER BY provider_id, name COLLATE NOCASE"
        with self.db.connection() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._model(row) for row in rows]

    def get_model(self, provider_id: str, name: str) -> AIModel | None:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM ai_models WHERE provider_id = ? AND name = ?",
                (provider_id, name),
            ).fetchone()
        return None if row is None else self._model(row)

    def replace_models(self, provider_id: str, models: list[dict[str, Any]]) -> list[AIModel]:
        """Refresh the discovered catalogue for one provider in a transaction."""
        now = _now()
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM ai_models WHERE provider_id = ?", (provider_id,))
            for model in models:
                conn.execute(
                    """
                    INSERT INTO ai_models (
                        id, provider_id, name, family, parameter_size, quantization,
                        size_bytes, context_window, capabilities, source, discovered_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'discovered', ?)
                    """,
                    (
                        _new_id(),
                        provider_id,
                        model["name"],
                        model.get("family"),
                        model.get("parameter_size"),
                        model.get("quantization"),
                        model.get("size_bytes"),
                        model.get("context_window"),
                        _json(model.get("capabilities", [])),
                        now,
                    ),
                )
        return self.list_models(provider_id)

    def _model(self, row: Any) -> AIModel:
        return AIModel(
            id=row["id"],
            provider_id=row["provider_id"],
            name=row["name"],
            family=row["family"],
            parameter_size=row["parameter_size"],
            quantization=row["quantization"],
            size_bytes=row["size_bytes"],
            context_window=row["context_window"],
            capabilities=_loads(row["capabilities"]) or [],
            source=row["source"],
            discovered_at=row["discovered_at"],
        )

    # -------------------------------------------------------------- settings
    def get_settings(self) -> AISettings:
        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM ai_user_preferences WHERE id = 1").fetchone()
        if row is None:
            raise NotFoundError("AI settings are missing from the database.")
        return AISettings(
            mode=row["mode"],
            default_provider_id=row["default_provider_id"],
            fallback_provider_id=row["fallback_provider_id"],
            allow_cloud_fallback=bool(row["allow_cloud_fallback"]),
            local_only_locked=bool(row["local_only_locked"]),
            max_context_chars=row["max_context_chars"],
            request_timeout_seconds=row["request_timeout_seconds"],
            locale=row["locale"],
            local_models_dir=row["local_models_dir"],
            local_context_window=row["local_context_window"],
            local_gpu_layers=row["local_gpu_layers"],
            local_threads=row["local_threads"],
            updated_at=row["updated_at"],
        )

    def update_settings(self, fields: dict[str, Any]) -> AISettings:
        allowed = {
            "mode",
            "default_provider_id",
            "fallback_provider_id",
            "allow_cloud_fallback",
            "local_only_locked",
            "max_context_chars",
            "request_timeout_seconds",
            "locale",
            "local_models_dir",
            "local_context_window",
            "local_gpu_layers",
            "local_threads",
        }
        updates = {key: value for key, value in fields.items() if key in allowed}
        if updates:
            assignments = ", ".join(f"{key} = ?" for key in updates)
            values = [
                int(value) if isinstance(value, bool) else value for value in updates.values()
            ]
            with self.db.transaction() as conn:
                conn.execute(
                    f"UPDATE ai_user_preferences SET {assignments}, updated_at = ? WHERE id = 1",  # noqa: S608 - keys filtered above
                    (*values, _now()),
                )
        return self.get_settings()

    # --------------------------------------------------------------- routing
    def list_rules(self) -> list[RoutingRule]:
        with self.db.connection() as conn:
            rows = conn.execute("SELECT * FROM ai_routing_rules ORDER BY task, mode").fetchall()
        return [self._rule(row) for row in rows]

    def get_rule(self, task: str, mode: str) -> RoutingRule | None:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM ai_routing_rules WHERE task = ? AND mode = ?", (task, mode)
            ).fetchone()
        return None if row is None else self._rule(row)

    def upsert_rule(
        self,
        *,
        task: str,
        mode: str,
        provider_id: str | None,
        model: str | None,
        allow_fallback: bool,
        max_context_chars: int | None,
        enabled: bool,
    ) -> RoutingRule:
        now = _now()
        with self.db.transaction() as conn:
            existing = conn.execute(
                "SELECT id, priority FROM ai_routing_rules WHERE task = ? AND mode = ?",
                (task, mode),
            ).fetchone()
            if existing is None:
                conn.execute(
                    """
                    INSERT INTO ai_routing_rules (
                        id, task, mode, provider_id, model, priority, allow_fallback,
                        max_context_chars, enabled, updated_at
                    ) VALUES (?, ?, ?, ?, ?, 0, ?, ?, ?, ?)
                    """,
                    (
                        _new_id(),
                        task,
                        mode,
                        provider_id,
                        model,
                        int(allow_fallback),
                        max_context_chars,
                        int(enabled),
                        now,
                    ),
                )
            else:
                conn.execute(
                    """
                    UPDATE ai_routing_rules
                       SET provider_id = ?, model = ?, allow_fallback = ?,
                           max_context_chars = ?, enabled = ?, updated_at = ?
                     WHERE id = ?
                    """,
                    (
                        provider_id,
                        model,
                        int(allow_fallback),
                        max_context_chars,
                        int(enabled),
                        now,
                        existing["id"],
                    ),
                )
        rule = self.get_rule(task, mode)
        assert rule is not None
        return rule

    def _rule(self, row: Any) -> RoutingRule:
        return RoutingRule(
            id=row["id"],
            task=row["task"],
            mode=row["mode"],
            provider_id=row["provider_id"],
            model=row["model"],
            priority=row["priority"],
            allow_fallback=bool(row["allow_fallback"]),
            max_context_chars=row["max_context_chars"],
            enabled=bool(row["enabled"]),
            updated_at=row["updated_at"],
        )

    # --------------------------------------------------------------- prompts
    def list_prompts(self) -> list[PromptTemplate]:
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM ai_prompt_templates ORDER BY task, locale"
            ).fetchall()
        return [self._prompt(row) for row in rows]

    def get_prompt(self, template_id: str) -> PromptTemplate:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM ai_prompt_templates WHERE id = ?", (template_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError("Prompt template not found.", details={"prompt_id": template_id})
        return self._prompt(row)

    def find_prompt_by_key(self, key: str, locale: str) -> PromptTemplate | None:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM ai_prompt_templates WHERE key = ? AND locale = ?",
                (key, locale),
            ).fetchone()
        return None if row is None else self._prompt(row)

    def create_prompt_template(
        self,
        *,
        key: str,
        task: str,
        locale: str,
        label: str,
        description: str | None,
        system_prompt: str,
        user_template: str,
        response_schema: dict[str, object] | None,
    ) -> PromptTemplate:
        now = _now()
        template_id = _new_id()
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO ai_prompt_templates (
                    id, key, task, locale, label, description, active_version,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (template_id, key, task, locale, label, description, now, now),
            )
            conn.execute(
                """
                INSERT INTO ai_prompt_versions (
                    id, template_id, version, system_prompt, user_template,
                    response_schema, notes, created_at
                ) VALUES (?, ?, 1, ?, ?, ?, ?, ?)
                """,
                (
                    _new_id(),
                    template_id,
                    system_prompt,
                    user_template,
                    _json(response_schema),
                    "seed",
                    now,
                ),
            )
        return self.get_prompt(template_id)

    def add_prompt_version(
        self,
        template_id: str,
        *,
        system_prompt: str,
        user_template: str,
        notes: str | None,
        response_schema: dict[str, object] | None = None,
    ) -> PromptTemplate:
        now = _now()
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT active_version FROM ai_prompt_templates WHERE id = ?", (template_id,)
            ).fetchone()
            if row is None:
                raise NotFoundError(
                    "Prompt template not found.", details={"prompt_id": template_id}
                )
            version = int(row["active_version"]) + 1
            conn.execute(
                """
                INSERT INTO ai_prompt_versions (
                    id, template_id, version, system_prompt, user_template,
                    response_schema, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    _new_id(),
                    template_id,
                    version,
                    system_prompt,
                    user_template,
                    _json(response_schema),
                    notes,
                    now,
                ),
            )
            conn.execute(
                "UPDATE ai_prompt_templates SET active_version = ?, updated_at = ? WHERE id = ?",
                (version, now, template_id),
            )
        return self.get_prompt(template_id)

    def _prompt(self, row: Any) -> PromptTemplate:
        with self.db.connection() as conn:
            version_row = conn.execute(
                "SELECT * FROM ai_prompt_versions WHERE template_id = ? AND version = ?",
                (row["id"], row["active_version"]),
            ).fetchone()
        if version_row is None:  # pragma: no cover - integrity guard
            raise NotFoundError("Prompt version not found.", details={"prompt_id": row["id"]})
        version = PromptVersion(
            id=version_row["id"],
            template_id=version_row["template_id"],
            version=version_row["version"],
            system_prompt=version_row["system_prompt"],
            user_template=version_row["user_template"],
            response_schema=_loads(version_row["response_schema"]),
            notes=version_row["notes"],
            created_at=version_row["created_at"],
        )
        return PromptTemplate(
            id=row["id"],
            key=row["key"],
            task=row["task"],
            locale=row["locale"],
            label=row["label"],
            description=row["description"],
            active_version=row["active_version"],
            version=version,
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    # --------------------------------------------------------------- consent
    def list_consent(self, provider_id: str | None = None) -> list[ConsentRecord]:
        query = "SELECT * FROM ai_consent_records"
        params: tuple[object, ...] = ()
        if provider_id:
            query += " WHERE provider_id = ?"
            params = (provider_id,)
        query += " ORDER BY decided_at DESC"
        with self.db.connection() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._consent(row) for row in rows]

    def active_consent(
        self, provider_id: str, project_id: str | None, scope: str = "cloud_generation"
    ) -> ConsentRecord | None:
        with self.db.connection() as conn:
            row = conn.execute(
                """
                SELECT * FROM ai_consent_records
                 WHERE provider_id = ? AND scope = ? AND granted = 1 AND revoked_at IS NULL
                   AND (project_id IS ? OR project_id = ?)
                   AND (expires_at IS NULL OR expires_at > ?)
                 ORDER BY decided_at DESC
                 LIMIT 1
                """,
                (provider_id, scope, project_id, project_id, _now()),
            ).fetchone()
        return None if row is None else self._consent(row)

    def create_consent(
        self,
        *,
        provider_id: str,
        project_id: str | None,
        scope: str,
        purpose: str,
        data_summary: str,
        granted: bool,
        expires_at: str | None,
    ) -> ConsentRecord:
        record_id = _new_id()
        now = _now()
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO ai_consent_records (
                    id, scope, provider_id, project_id, purpose, data_summary,
                    granted, decided_at, expires_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record_id,
                    scope,
                    provider_id,
                    project_id,
                    purpose,
                    data_summary,
                    int(granted),
                    now,
                    expires_at,
                ),
            )
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM ai_consent_records WHERE id = ?", (record_id,)
            ).fetchone()
        assert row is not None
        return self._consent(row)

    def revoke_consent(self, consent_id: str) -> ConsentRecord:
        with self.db.transaction() as conn:
            cursor = conn.execute(
                "UPDATE ai_consent_records SET granted = 0, revoked_at = ? WHERE id = ?",
                (_now(), consent_id),
            )
            if cursor.rowcount == 0:
                raise NotFoundError("Consent record not found.", details={"consent_id": consent_id})
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM ai_consent_records WHERE id = ?", (consent_id,)
            ).fetchone()
        assert row is not None
        return self._consent(row)

    def _consent(self, row: Any) -> ConsentRecord:
        return ConsentRecord(
            id=row["id"],
            scope=row["scope"],
            provider_id=row["provider_id"],
            project_id=row["project_id"],
            purpose=row["purpose"],
            data_summary=row["data_summary"],
            granted=bool(row["granted"]),
            decided_at=row["decided_at"],
            revoked_at=row["revoked_at"],
            expires_at=row["expires_at"],
        )

    # ----------------------------------------------------------------- tasks
    def create_task(self, fields: dict[str, Any]) -> AITask:
        task_id = _new_id()
        now = _now()
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO ai_tasks (
                    id, project_id, task, mode, provider_id, model, status,
                    prompt_template_id, prompt_version, idempotency_key, request_json,
                    timeout_seconds, attempts, max_attempts, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?, 0, ?, ?, ?)
                """,
                (
                    task_id,
                    fields.get("project_id"),
                    fields["task"],
                    fields["mode"],
                    fields.get("provider_id"),
                    fields.get("model"),
                    fields.get("prompt_template_id"),
                    fields.get("prompt_version"),
                    fields.get("idempotency_key"),
                    fields["request_json"],
                    fields["timeout_seconds"],
                    fields.get("max_attempts", 2),
                    now,
                    now,
                ),
            )
        return self.get_task(task_id)

    def get_task(self, task_id: str) -> AITask:
        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM ai_tasks WHERE id = ?", (task_id,)).fetchone()
            if row is None:
                raise NotFoundError("AI task not found.", details={"task_id": task_id})
            runs = conn.execute(
                "SELECT * FROM ai_task_runs WHERE task_id = ? ORDER BY attempt",
                (task_id,),
            ).fetchall()
        return self._task(row, runs)

    def find_task(self, task_id: str) -> AITask | None:
        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM ai_tasks WHERE id = ?", (task_id,)).fetchone()
            if row is None:
                return None
            runs = conn.execute(
                "SELECT * FROM ai_task_runs WHERE task_id = ? ORDER BY attempt",
                (task_id,),
            ).fetchall()
        return self._task(row, runs)

    def find_task_by_idempotency(self, key: str) -> AITask | None:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT id FROM ai_tasks WHERE idempotency_key = ?", (key,)
            ).fetchone()
        return None if row is None else self.get_task(row["id"])

    def list_tasks(
        self, *, status: str | None = None, project_id: str | None = None, limit: int = 50
    ) -> tuple[list[AITask], int]:
        clauses: list[str] = []
        params: list[object] = []
        if status:
            clauses.append("status = ?")
            params.append(status)
        if project_id:
            clauses.append("project_id = ?")
            params.append(project_id)
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.db.connection() as conn:
            total = conn.execute(
                f"SELECT COUNT(*) AS count FROM ai_tasks{where}",  # noqa: S608 - fixed clauses
                params,
            ).fetchone()["count"]
            rows = conn.execute(
                f"SELECT id FROM ai_tasks{where} ORDER BY created_at DESC LIMIT ?",  # noqa: S608
                (*params, limit),
            ).fetchall()
        return [self.get_task(row["id"]) for row in rows], int(total)

    def update_task(self, task_id: str, fields: dict[str, Any]) -> AITask:
        allowed = {
            "status",
            "provider_id",
            "model",
            "result_text",
            "result_json",
            "error_code",
            "error_message",
            "attempts",
            "started_at",
            "finished_at",
        }
        updates = {key: value for key, value in fields.items() if key in allowed}
        if updates:
            assignments = ", ".join(f"{key} = ?" for key in updates)
            with self.db.transaction() as conn:
                cursor = conn.execute(
                    f"UPDATE ai_tasks SET {assignments}, updated_at = ? WHERE id = ?",  # noqa: S608
                    (*updates.values(), _now(), task_id),
                )
                if cursor.rowcount == 0:
                    raise NotFoundError("AI task not found.", details={"task_id": task_id})
        return self.get_task(task_id)

    def add_run(
        self,
        *,
        task_id: str,
        attempt: int,
        provider_id: str | None,
        model: str | None,
        status: str,
        started_at: str,
        finished_at: str | None = None,
        latency_ms: int | None = None,
        error_category: str | None = None,
        error_message: str | None = None,
    ) -> AITaskRun:
        run_id = _new_id()
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO ai_task_runs (
                    id, task_id, attempt, provider_id, model, status, started_at,
                    finished_at, latency_ms, error_category, error_message
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    task_id,
                    attempt,
                    provider_id,
                    model,
                    status,
                    started_at,
                    finished_at,
                    latency_ms,
                    error_category,
                    error_message,
                ),
            )
        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM ai_task_runs WHERE id = ?", (run_id,)).fetchone()
        assert row is not None
        return self._run(row)

    def update_run(
        self,
        task_id: str,
        attempt: int,
        *,
        status: str,
        finished_at: str | None = None,
        latency_ms: int | None = None,
        error_category: str | None = None,
        error_message: str | None = None,
    ) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE ai_task_runs
                   SET status = ?, finished_at = ?, latency_ms = ?,
                       error_category = ?, error_message = ?
                 WHERE task_id = ? AND attempt = ?
                """,
                (
                    status,
                    finished_at,
                    latency_ms,
                    error_category,
                    error_message,
                    task_id,
                    attempt,
                ),
            )

    def fail_interrupted_tasks(self, *, statuses: tuple[str, ...] = ("pending", "running")) -> int:
        """Mark jobs that were active when the process stopped as failed."""
        now = _now()
        placeholders = ", ".join("?" for _ in statuses)
        with self.db.transaction() as conn:
            cursor = conn.execute(
                f"""
                UPDATE ai_tasks
                   SET status = 'failed', error_code = 'interrupted',
                       error_message = 'The application stopped before the task finished.',
                       finished_at = ?, updated_at = ?
                 WHERE status IN ({placeholders})
                """,  # noqa: S608 - placeholders only
                (now, now, *statuses),
            )
        return cursor.rowcount

    def _task(self, row: Any, runs: list[Any]) -> AITask:
        return AITask(
            id=row["id"],
            project_id=row["project_id"],
            task=row["task"],
            mode=row["mode"],
            provider_id=row["provider_id"],
            model=row["model"],
            status=row["status"],
            prompt_template_id=row["prompt_template_id"],
            prompt_version=row["prompt_version"],
            request_text=_request_text(row["request_json"]),
            result_text=row["result_text"],
            result_json=_loads(row["result_json"]),
            error_code=row["error_code"],
            error_message=row["error_message"],
            timeout_seconds=row["timeout_seconds"],
            attempts=row["attempts"],
            max_attempts=row["max_attempts"],
            created_at=row["created_at"],
            started_at=row["started_at"],
            finished_at=row["finished_at"],
            updated_at=row["updated_at"],
            runs=[self._run(item) for item in runs],
        )

    def _run(self, row: Any) -> AITaskRun:
        return AITaskRun(
            id=row["id"],
            task_id=row["task_id"],
            attempt=row["attempt"],
            provider_id=row["provider_id"],
            model=row["model"],
            status=row["status"],
            started_at=row["started_at"],
            finished_at=row["finished_at"],
            latency_ms=row["latency_ms"],
            error_category=row["error_category"],
            error_message=row["error_message"],
        )

    # ----------------------------------------------------------------- usage
    def record_usage(self, fields: dict[str, Any]) -> UsageRecord:
        record_id = _new_id()
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO ai_usage_records (
                    id, task_id, project_id, provider_id, provider_kind, model, task,
                    started_at, finished_at, prompt_tokens, completion_tokens,
                    total_tokens, usage_source, estimated_cost_usd, cost_source,
                    success, error_category
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record_id,
                    fields.get("task_id"),
                    fields.get("project_id"),
                    fields.get("provider_id"),
                    fields.get("provider_kind"),
                    fields.get("model"),
                    fields["task"],
                    fields["started_at"],
                    fields.get("finished_at"),
                    fields.get("prompt_tokens"),
                    fields.get("completion_tokens"),
                    fields.get("total_tokens"),
                    fields.get("usage_source", "unavailable"),
                    fields.get("estimated_cost_usd"),
                    fields.get("cost_source", "none"),
                    int(bool(fields.get("success"))),
                    fields.get("error_category"),
                ),
            )
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM ai_usage_records WHERE id = ?", (record_id,)
            ).fetchone()
        assert row is not None
        return self._usage(row)

    def list_usage(self, limit: int = 100) -> tuple[list[UsageRecord], dict[str, Any]]:
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM ai_usage_records ORDER BY started_at DESC LIMIT ?", (limit,)
            ).fetchall()
            totals = conn.execute(
                """
                SELECT COUNT(*) AS total_runs,
                       COALESCE(SUM(success), 0) AS successful_runs,
                       COALESCE(SUM(1 - success), 0) AS failed_runs,
                       COALESCE(SUM(CASE WHEN usage_source = 'measured' THEN 1 ELSE 0 END), 0)
                           AS measured_runs,
                       COALESCE(SUM(CASE WHEN usage_source = 'measured'
                                         THEN COALESCE(total_tokens, 0) ELSE 0 END), 0)
                           AS total_tokens_measured,
                       SUM(CASE WHEN cost_source = 'pricing_table'
                                THEN estimated_cost_usd END) AS estimated_cost_usd
                  FROM ai_usage_records
                """
            ).fetchone()
        return [self._usage(row) for row in rows], dict(totals)

    def _usage(self, row: Any) -> UsageRecord:
        return UsageRecord(
            id=row["id"],
            task_id=row["task_id"],
            project_id=row["project_id"],
            provider_id=row["provider_id"],
            provider_kind=row["provider_kind"],
            model=row["model"],
            task=row["task"],
            started_at=row["started_at"],
            finished_at=row["finished_at"],
            prompt_tokens=row["prompt_tokens"],
            completion_tokens=row["completion_tokens"],
            total_tokens=row["total_tokens"],
            usage_source=row["usage_source"],
            estimated_cost_usd=row["estimated_cost_usd"],
            cost_source=row["cost_source"],
            success=bool(row["success"]),
            error_category=row["error_category"],
        )


def _request_text(raw: str) -> str:
    payload = _loads(raw) or {}
    if not isinstance(payload, dict):
        return ""
    return str(payload.get("prompt") or payload.get("user_prompt") or "")
