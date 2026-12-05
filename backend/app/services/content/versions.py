"""Package version history: capture, compare and restore.

A version is a full JSON snapshot of the package content tables. Full snapshots
are small (SQLite rows for one plan) and make restore exact, which matters more
than a compact diff format for trainer work that must never be lost.
"""

from __future__ import annotations

from app.domain.repositories.content import ContentRepository
from app.domain.schemas.content import ContentVersion, VersionComparison


class ContentVersionManager:
    def __init__(self, repo: ContentRepository) -> None:
        self.repo = repo

    def capture(
        self,
        package_id: str,
        *,
        scope: str,
        scope_id: str | None,
        summary: str,
        created_by: str = "system",
    ) -> ContentVersion:
        version = self.repo.next_version(package_id)
        snapshot = self.repo.build_snapshot(package_id)
        return self.repo.create_version(
            package_id,
            version=version,
            scope=scope,
            scope_id=scope_id,
            change_summary=summary,
            snapshot=snapshot,
            created_by=created_by,
        )

    def list(self, package_id: str) -> list[ContentVersion]:
        return self.repo.list_versions(package_id)

    def compare(self, package_id: str, from_version: int, to_version: int) -> VersionComparison:
        before = self.repo.get_version(package_id, from_version)
        after = self.repo.get_version(package_id, to_version)
        before_topics = {row["topic_id"]: row for row in before.get("topic_contents", [])}
        after_topics = {row["topic_id"]: row for row in after.get("topic_contents", [])}
        added = sorted(set(after_topics) - set(before_topics))
        removed = sorted(set(before_topics) - set(after_topics))
        changed = sorted(
            topic_id
            for topic_id in set(before_topics) & set(after_topics)
            if before_topics[topic_id] != after_topics[topic_id]
        )
        for table in (
            "content_examples",
            "content_activities",
            "assessment_questions",
            "trainer_guides",
            "learner_materials",
            "content_references",
        ):
            if before.get(table) != after.get(table):
                changed.append(table)
        package_before = before.get("package", {})
        package_after = after.get("package", {})
        for key in ("title", "status", "content_depth", "language", "training_level"):
            if package_before.get(key) != package_after.get(key):
                changed.append(f"package.{key}")
        return VersionComparison(
            from_version=from_version,
            to_version=to_version,
            changed=changed,
            added=added,
            removed=removed,
        )

    def restore(self, package_id: str, version: int, *, actor: str = "user") -> ContentVersion:
        """Restore a snapshot, keeping the current state as a new version first."""
        snapshot = self.repo.get_version(package_id, version)
        self.capture(
            package_id,
            scope="restore",
            scope_id=None,
            summary=f"Automatic snapshot before restoring version {version}",
            created_by=actor,
        )
        self.repo.restore_snapshot(package_id, snapshot)
        self.repo.update_package(package_id, {"status": "generated", "approval_status": "pending"})
        restored_version = self.repo.next_version(package_id)
        return self.repo.create_version(
            package_id,
            version=restored_version,
            scope="restore",
            scope_id=str(version),
            change_summary=f"Restored content from version {version}",
            snapshot=self.repo.build_snapshot(package_id),
            created_by=actor,
        )
