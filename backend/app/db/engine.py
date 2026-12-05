"""SQLite connection management and schema bootstrap."""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from app.core.errors import StorageError
from app.db.migrations import apply_migrations, discover_migrations

logger = logging.getLogger(__name__)


class Database:
    """Thin SQLite wrapper: one short-lived connection per unit of work."""

    def __init__(self, path: Path, migrations_dir: Path | None = None) -> None:
        self.path = Path(path)
        self._migrations_dir = migrations_dir

    def connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            conn = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        except sqlite3.Error as exc:  # pragma: no cover - filesystem failure
            raise StorageError("Unable to open the local database.") from exc
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 5000")
        return conn

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        conn = self.connect()
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self.connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                yield conn
            except BaseException:
                conn.execute("ROLLBACK")
                raise
            conn.execute("COMMIT")

    def initialize(self) -> list[str]:
        """Enable WAL journaling and apply pending migrations.

        SQLite requires foreign keys to be disabled while a migration rebuilds a
        referenced table; otherwise ``DROP TABLE`` cascades into child rows. The
        migration transaction re-checks every foreign key before it commits.
        """
        with self.connection() as conn:
            conn.execute("PRAGMA journal_mode = WAL")
        migrations = discover_migrations(self._migrations_dir)
        with self.connection() as conn:
            conn.execute("PRAGMA foreign_keys = OFF")
            conn.execute("BEGIN IMMEDIATE")
            try:
                applied = apply_migrations(conn, migrations)
                violations = conn.execute("PRAGMA foreign_key_check").fetchall()
                if violations:
                    raise StorageError(
                        "Database migration left invalid foreign keys.",
                        details={"violations": len(violations)},
                    )
            except BaseException:
                conn.execute("ROLLBACK")
                raise
            conn.execute("COMMIT")
        if applied:
            logger.info("database migrated", extra={"event": "db_migrated"})
        return applied

    def schema_versions(self) -> list[str]:
        with self.connection() as conn:
            table = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'schema_migrations'"
            ).fetchone()
            if table is None:
                return []
            rows = conn.execute("SELECT version FROM schema_migrations ORDER BY version").fetchall()
        return [row["version"] for row in rows]

    def health(self) -> bool:
        try:
            with self.connection() as conn:
                conn.execute("SELECT 1").fetchone()
        except sqlite3.Error:
            return False
        return True
