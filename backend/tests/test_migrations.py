from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from app.db.engine import Database
from app.db.migrations import (
    MigrationError,
    _split_statements,
    apply_migrations,
    discover_migrations,
)


def test_discover_migrations_is_ordered_and_unique() -> None:
    migrations = discover_migrations()
    versions = [m.version for m in migrations]
    assert versions == sorted(versions)
    assert "0001" in versions
    assert len(versions) == len(set(versions))


def test_discover_rejects_bad_filename(tmp_path: Path) -> None:
    (tmp_path / "init.sql").write_text("CREATE TABLE t (id TEXT);", encoding="utf-8")
    with pytest.raises(MigrationError):
        discover_migrations(tmp_path)


def test_split_statements_ignores_comments() -> None:
    sql = "-- comment\nCREATE TABLE a (id TEXT);\n\n-- another\nCREATE INDEX i ON a (id);\n"
    statements = _split_statements(sql)
    assert len(statements) == 2
    assert statements[0].startswith("CREATE TABLE")


def test_initialize_creates_schema_and_records_version(tmp_path: Path) -> None:
    db = Database(tmp_path / "studio.db")
    applied = db.initialize()

    assert applied == ["0001", "0002", "0003", "0004", "0005", "0006", "0007", "0008"]
    assert db.schema_versions() == [
        "0001",
        "0002",
        "0003",
        "0004",
        "0005",
        "0006",
        "0007",
        "0008",
    ]
    assert db.health()

    with db.connection() as conn:
        tables = {
            row["name"]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        journal_mode = conn.execute("PRAGMA journal_mode").fetchone()[0]

    assert {
        "projects",
        "app_settings",
        "schema_migrations",
        "training_plans",
        "training_days",
        "training_sessions",
        "topics",
        "learning_objectives",
        "plan_revisions",
        "plan_validation_results",
        "content_packages",
        "topic_contents",
        "content_sections",
        "content_objectives",
        "content_examples",
        "content_activities",
        "assessment_questions",
        "assessment_options",
        "trainer_guides",
        "learner_materials",
        "content_references",
        "content_quality_results",
        "content_versions",
        "content_approvals",
        "content_review_comments",
        "content_generation_jobs",
        "quality_settings",
        "quality_review_runs",
        "quality_findings",
        "quality_finding_events",
        "terminology_glossary",
        "quality_approvals",
        "quality_exceptions",
        "quality_reports",
        "presentation_edit_events",
    } <= tables
    assert journal_mode.lower() == "wal"


def test_migration_0002_upgrades_phase0_rows(tmp_path: Path) -> None:
    """An existing 0001 database keeps its projects after the Phase 1 upgrade."""
    migrations_dir = tmp_path / "migrations"
    migrations_dir.mkdir()
    source = discover_migrations()
    first = next(m for m in source if m.version == "0001")
    (migrations_dir / "0001_initial.sql").write_text(first.sql, encoding="utf-8")

    db = Database(tmp_path / "studio.db", migrations_dir=migrations_dir)
    db.initialize()
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO projects (id, title, description, language, target_audience,"
            " duration_days, status, schema_version, created_at, updated_at)"
            " VALUES ('legacy', 'Legacy Course', 'kept', 'ar', 'Staff', 3, 'draft', '1',"
            " '2026-01-01T00:00:00+00:00', '2026-01-01T00:00:00+00:00')"
        )

    upgraded = Database(tmp_path / "studio.db")
    assert upgraded.initialize() == [
        "0002",
        "0003",
        "0004",
        "0005",
        "0006",
        "0007",
        "0008",
    ]
    with upgraded.connection() as conn:
        row = dict(conn.execute("SELECT * FROM projects").fetchone())

    assert row["name"] == "Legacy Course"
    assert row["description"] == "kept"
    assert row["presentation_language"] == "ar"
    assert row["training_days"] == 3
    assert row["interface_language"] == "en"
    assert row["training_level"] == "intermediate"
    assert row["schema_version"] == "2"
    assert row["last_opened_at"] is None


def test_initialize_is_idempotent(tmp_path: Path) -> None:
    db = Database(tmp_path / "studio.db")
    db.initialize()
    assert db.initialize() == []
    assert db.schema_versions() == [
        "0001",
        "0002",
        "0003",
        "0004",
        "0005",
        "0006",
        "0007",
        "0008",
    ]


def test_modified_migration_is_rejected(tmp_path: Path) -> None:
    migrations_dir = tmp_path / "migrations"
    migrations_dir.mkdir()
    migration = migrations_dir / "0001_first.sql"
    migration.write_text("CREATE TABLE t (id TEXT);", encoding="utf-8")

    db = Database(tmp_path / "studio.db", migrations_dir=migrations_dir)
    db.initialize()

    migration.write_text("CREATE TABLE t (id TEXT, extra TEXT);", encoding="utf-8")
    with pytest.raises(MigrationError):
        db.initialize()


def test_failing_migration_rolls_back(tmp_path: Path) -> None:
    migrations_dir = tmp_path / "migrations"
    migrations_dir.mkdir()
    (migrations_dir / "0001_ok.sql").write_text("CREATE TABLE t (id TEXT);", encoding="utf-8")
    (migrations_dir / "0002_broken.sql").write_text(
        "CREATE TABLE u (id TEXT);\nTHIS IS NOT SQL;", encoding="utf-8"
    )

    db = Database(tmp_path / "studio.db", migrations_dir=migrations_dir)
    with pytest.raises(MigrationError):
        db.initialize()

    with db.connection() as conn:
        tables = {
            row["name"]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
    assert "u" not in tables
    assert "t" not in tables
    assert db.schema_versions() == []


def test_foreign_keys_enabled(tmp_path: Path) -> None:
    db = Database(tmp_path / "studio.db")
    db.initialize()
    with db.connection() as conn:
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_transaction_rolls_back_on_error(tmp_path: Path) -> None:
    db = Database(tmp_path / "studio.db")
    db.initialize()
    with pytest.raises(sqlite3.IntegrityError), db.transaction() as conn:
        conn.execute(
            "INSERT INTO projects (id, name, created_at, updated_at)"
            " VALUES ('x', 'dup', 'now', 'now')"
        )
        conn.execute(
            "INSERT INTO projects (id, name, created_at, updated_at)"
            " VALUES ('x', 'dup', 'now', 'now')"
        )
    with db.connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 0


def test_apply_migrations_requires_connection(tmp_path: Path) -> None:
    db = Database(tmp_path / "studio.db")
    with db.connection() as conn:
        conn.execute("BEGIN")
        assert apply_migrations(conn, discover_migrations()) == [
            "0001",
            "0002",
            "0003",
            "0004",
            "0005",
            "0006",
            "0007",
            "0008",
        ]
        conn.execute("COMMIT")


def test_migration_0008_replaces_ollama_without_losing_children(tmp_path: Path) -> None:
    """The provider table rebuild keeps routing rules and preferences intact."""
    migrations_dir = tmp_path / "migrations"
    migrations_dir.mkdir()
    for migration in discover_migrations():
        if migration.version <= "0007":
            (migrations_dir / migration.path.name).write_text(migration.sql, encoding="utf-8")

    db = Database(tmp_path / "studio.db", migrations_dir=migrations_dir)
    db.initialize()
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO ai_providers (id, kind, label, base_url, default_model,"
            " timeout_seconds, max_retries, enabled, has_credential, last_status,"
            " created_at, updated_at)"
            " VALUES ('ollama-local', 'ollama', 'Ollama (local)',"
            " 'http://127.0.0.1:11434', 'llama3.1:8b', 120, 2, 1, 0, 'ready',"
            " '2026-01-01T00:00:00+00:00', '2026-01-01T00:00:00+00:00')"
        )
        conn.execute(
            "INSERT INTO ai_models (id, provider_id, name, discovered_at)"
            " VALUES ('m1', 'ollama-local', 'llama3.1:8b', '2026-01-01T00:00:00+00:00')"
        )
        conn.execute(
            "INSERT INTO ai_routing_rules (id, task, mode, provider_id, priority,"
            " allow_fallback, enabled, updated_at)"
            " VALUES ('r1', 'content', 'local_only', 'ollama-local', 0, 0, 1,"
            " '2026-01-01T00:00:00+00:00')"
        )
        conn.execute(
            "UPDATE ai_user_preferences SET default_provider_id = 'ollama-local' WHERE id = 1"
        )

    upgraded = Database(tmp_path / "studio.db")
    assert upgraded.initialize() == ["0008"]

    with upgraded.connection() as conn:
        provider = dict(conn.execute("SELECT * FROM ai_providers").fetchone())
        rule = dict(conn.execute("SELECT * FROM ai_routing_rules").fetchone())
        prefs = dict(conn.execute("SELECT * FROM ai_user_preferences").fetchone())
        models = conn.execute("SELECT * FROM ai_models").fetchall()
        violations = conn.execute("PRAGMA foreign_key_check").fetchall()

    assert provider["kind"] == "llama_cpp"
    assert provider["label"] == "GGUF models (llama.cpp)"
    assert provider["base_url"] is None
    assert provider["default_model"] is None
    assert rule["provider_id"] == "ollama-local"
    assert prefs["default_provider_id"] == "ollama-local"
    assert prefs["local_context_window"] == 8192
    assert models == []
    assert violations == []
