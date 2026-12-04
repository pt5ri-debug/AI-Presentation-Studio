"""Background AI job scheduling.

Jobs are persisted before they run, so a crash cannot lose the record of what was
asked for. Execution is serialised (one heavy model at a time on a 16 GB machine)
and every in-flight job can be cancelled by the user.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from app.domain.repositories.ai import AIRepository
from app.domain.schemas.ai import AITask

logger = logging.getLogger(__name__)

Executor = Callable[[str], Awaitable[None]]
ACTIVE_STATUSES = ("pending", "running")


class JobManager:
    def __init__(self, repo: AIRepository, *, max_concurrency: int = 1) -> None:
        self.repo = repo
        self.max_concurrency = max_concurrency
        self._executor: Executor | None = None
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._semaphore: asyncio.Semaphore | None = None

    def bind(self, executor: Executor) -> None:
        self._executor = executor

    # ------------------------------------------------------------------ create
    def create(self, fields: dict[str, Any]) -> AITask:
        task = self.repo.create_task(fields)
        self.schedule(task.id)
        return task

    def schedule(self, task_id: str) -> None:
        if self._executor is None:
            raise RuntimeError("JobManager has no executor bound.")
        existing = self._tasks.get(task_id)
        if existing is not None and not existing.done():
            return
        self._tasks[task_id] = asyncio.get_running_loop().create_task(self._run_guarded(task_id))

    async def _run_guarded(self, task_id: str) -> None:
        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(self.max_concurrency)
        try:
            async with self._semaphore:
                await self._executor(task_id)  # type: ignore[misc]
        except asyncio.CancelledError:
            self._mark_cancelled(task_id)
            raise
        except Exception:  # noqa: BLE001 - never let a job kill the loop
            logger.exception("ai job crashed", extra={"event": "ai_job_crash", "task_id": task_id})
            self._fail(task_id, "internal_error", "The AI task failed unexpectedly.")
        finally:
            self._tasks.pop(task_id, None)

    # ------------------------------------------------------------------ cancel
    def cancel(self, task_id: str) -> AITask:
        task = self.repo.get_task(task_id)
        if task.status not in ACTIVE_STATUSES:
            return task
        running = self._tasks.get(task_id)
        if running is not None and not running.done():
            running.cancel()
        self._mark_cancelled(task_id)
        return self.repo.get_task(task_id)

    def _mark_cancelled(self, task_id: str) -> None:
        current = self.repo.find_task(task_id)
        if current is None or current.status not in ACTIVE_STATUSES:
            return
        self.repo.update_task(
            task_id,
            {
                "status": "cancelled",
                "error_code": "cancelled",
                "error_message": "The task was cancelled.",
                "finished_at": _now(),
            },
        )

    def _fail(self, task_id: str, code: str, message: str) -> None:
        current = self.repo.find_task(task_id)
        if current is None or current.status not in ACTIVE_STATUSES:
            return
        self.repo.update_task(
            task_id,
            {
                "status": "failed",
                "error_code": code,
                "error_message": message,
                "finished_at": _now(),
            },
        )

    # ------------------------------------------------------------------ tests
    async def wait(self, task_id: str, limit_seconds: float = 10.0) -> AITask:
        """Await one job; used by tests and by shutdown draining."""
        running = self._tasks.get(task_id)
        if running is not None:
            await asyncio.wait_for(asyncio.shield(running), limit_seconds)
        return self.repo.get_task(task_id)

    async def shutdown(self) -> None:
        pending = [task for task in self._tasks.values() if not task.done()]
        for task in pending:
            task.cancel()
        for task in pending:
            try:
                await task
            except asyncio.CancelledError:
                continue
            except Exception:  # noqa: BLE001 - shutdown must not raise
                logger.warning("ai job failed during shutdown", exc_info=True)
        self._tasks.clear()

    # --------------------------------------------------------------- recovery
    def recover(self) -> int:
        """Mark jobs left running by a previous process as failed."""
        return self.repo.fail_interrupted_tasks()


def _now() -> str:
    from app.ai.usage import now_iso

    return now_iso()
