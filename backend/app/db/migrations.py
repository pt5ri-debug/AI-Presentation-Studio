"""Forward-only SQL migration runner.

Each ``NNNN_name.sql`` file is applied once and recorded with a checksum so that
editing an already-applied migration fails loudly instead of drifting silently.
Statements are split on ``;`` so migration files must not contain triggers or
``BEGIN ... END`` blocks with embedded semicolons.
"""

from __future__ import annotations

import hashlib
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from app.core.errors import AppError

MIGRATIONS_DIR = Path(__file__).parent / "migrations"


class MigrationError(AppError):
    code = "migration_failed"
    status_code = 500
    message = "Database migration failed."


@dataclass(frozen=True)
class Migration:
    version: str
    name: str
    path: Path
    sql: str

    @property
    def checksum(self) -> str:
        return hashlib.sha256(self.sql.encode("utf-8")).hexdigest()


def _split_statements(sql: str) -> list[str]:
    lines = [line for line in sql.splitlines() if not line.strip().startswith("--")]
    return [stmt.strip() for stmt in "\n".join(lines).split(";") if stmt.strip()]


def discover_migrations(directory: Path | None = None) -> list[Migration]:
    """Return migrations ordered by numeric version prefix."""
    source = Path(directory) if directory else MIGRATIONS_DIR
    if not source.is_dir():
        raise MigrationError(f"Migrations directory not found: {source}")

    migrations: list[Migration] = []
    for path in sorted(source.glob("*.sql")):
        version, _, name = path.stem.partition("_")
        if not version.isdigit():
            raise MigrationError(f"Invalid migration filename: {path.name}")
        migrations.append(
            Migration(
                version=version,
                name=name or path.stem,
                path=path,
                sql=path.read_text(encoding="utf-8"),
            )
        )

    versions = [m.version for m in migrations]
    if len(versions) != len(set(versions)):
        raise MigrationError("Duplicate migration versions detected.")
    return migrations


def apply_migrations(conn: sqlite3.Connection, migrations: Sequence[Migration]) -> list[str]:
    """Apply pending migrations; must run inside a transaction."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version    TEXT PRIMARY KEY,
            name       TEXT NOT NULL,
            checksum   TEXT NOT NULL,
            applied_at TEXT NOT NULL
        )
        """
    )
    applied = {
        row["version"]: row["checksum"]
        for row in conn.execute("SELECT version, checksum FROM schema_migrations")
    }

    newly_applied: list[str] = []
    for migration in migrations:
        recorded = applied.get(migration.version)
        if recorded is not None:
            if recorded != migration.checksum:
                raise MigrationError(
                    f"Migration {migration.version} changed after being applied.",
                    details={"version": migration.version},
                )
            continue

        for statement in _split_statements(migration.sql):
            try:
                conn.execute(statement)
            except sqlite3.Error as exc:
                raise MigrationError(
                    f"Migration {migration.version} ({migration.name}) failed.",
                    details={"version": migration.version, "statement": statement[:200]},
                ) from exc

        conn.execute(
            "INSERT INTO schema_migrations (version, name, checksum, applied_at)"
            " VALUES (?, ?, ?, ?)",
            (
                migration.version,
                migration.name,
                migration.checksum,
                datetime.now(UTC).isoformat(timespec="seconds"),
            ),
        )
        newly_applied.append(migration.version)

    return newly_applied
