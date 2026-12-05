"""AI-backed content generation.

Generation is asynchronous and always goes through the Phase 3 orchestrator:
this module builds the plan context, submits one ``ai_tasks`` row, records a
``content_generation_jobs`` row and materialises the validated JSON when the job
completes. Manual editing never depends on any of it.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from typing import Any

from app.core.errors import ConflictError, NotFoundError, ValidationFailed
from app.domain.repositories.content import ContentRepository
from app.domain.schemas.ai import AITaskCreate
from app.domain.schemas.content import (
    ContentPackage,
    GenerationJob,
    GenerationStartRequest,
)
from app.services.ai import AIService
from app.services.content.context import PlanContext, build_plan_context
from app.services.content.quality import ContentQualityEngine
from app.services.content.schemas import SCOPE_SCHEMAS, SCOPE_TEMPLATES
from app.services.content.versions import ContentVersionManager
from app.services.training_plans import TrainingPlanService

logger = logging.getLogger(__name__)

CONTENT_SCOPES = ("program", "day", "session", "topic", "section")

SCOPE_MAX_TOKENS = {
    "program": 8192,
    "day": 8192,
    "session": 8192,
    "topic": 4096,
    "section": 2048,
    "objectives": 2048,
    "guide": 4096,
    "learner_materials": 4096,
    "assessment": 4096,
}

TOPIC_FIELDS = (
    "title",
    "introduction",
    "prerequisites",
    "key_concepts",
    "detailed_explanation",
    "procedures",
    "common_mistakes",
    "best_practices",
    "discussion_questions",
    "key_takeaways",
    "summary",
)


class InvalidAIOutput(Exception):
    """The model answered, but not with usable content."""


class ContentGenerationService:
    def __init__(
        self,
        repo: ContentRepository,
        plans: TrainingPlanService,
        ai: AIService,
        versions: ContentVersionManager,
        quality: ContentQualityEngine,
        *,
        poll_interval: float = 0.4,
    ) -> None:
        self.repo = repo
        self.plans = plans
        self.ai = ai
        self.versions = versions
        self.quality = quality
        self.poll_interval = poll_interval
        self._task: asyncio.Task[None] | None = None

    # ---------------------------------------------------------------- lifecycle
    def startup(self) -> None:
        self.repo.fail_interrupted_jobs()

    def start_poller(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.get_running_loop().create_task(self._run())

    async def stop_poller(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None

    async def _run(self) -> None:
        while True:
            try:
                await self.tick()
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001 - the poller must survive one bad job
                logger.exception("content poller failed", extra={"event": "content_poll_error"})
            await asyncio.sleep(self.poll_interval)

    # ------------------------------------------------------------------- submit
    def start(self, package_id: str, request: GenerationStartRequest) -> GenerationJob:
        package = self.repo.require_package(package_id)
        plan = self.plans.get(package.plan_id)
        if plan.status != "approved":
            raise ConflictError(
                "Content can only be generated from an approved training plan.",
                details={"plan_id": plan.id, "plan_status": plan.status},
            )
        depth = request.depth or package.content_depth
        context = build_plan_context(plan, depth=depth)
        scope_text = self._scope_text(context, request.scope, request.scope_id)
        self._check_scope_has_work(context, request.scope, request.scope_id)

        job = self.repo.create_job(
            package.id,
            {
                "scope": request.scope,
                "scope_id": request.scope_id,
                "depth": depth,
                "options": {
                    "force": request.force,
                    "regenerate_sections": request.regenerate_sections,
                },
            },
        )
        prompt = self._prompt(context, request.scope, scope_text)
        task_payload = AITaskCreate(
            task=self._task_kind(request.scope),
            template_key=SCOPE_TEMPLATES[request.scope],
            template_variables={"topic": prompt},
            project_id=package.project_id,
            locale="ar" if package.language == "ar" else "en",
            mode=request.mode,
            provider_id=request.provider_id,
            model=request.model,
            temperature=0.3,
            max_tokens=SCOPE_MAX_TOKENS.get(request.scope, 4096),
            json_schema=SCOPE_SCHEMAS[request.scope],
            idempotency_key=f"content-job-{job.id}",
        )
        try:
            task = self.ai.orchestrator.submit(task_payload)
        except Exception as exc:
            self.repo.update_job(
                job.id,
                {
                    "status": "failed",
                    "error_code": getattr(exc, "code", "generation_failed"),
                    "error_message": getattr(exc, "message", str(exc)),
                    "finished_at": _now(),
                },
            )
            raise
        self.repo.update_job(
            job.id,
            {
                "status": "running",
                "ai_task_id": task.id,
                "progress": 10,
                "message": "Waiting for the AI provider.",
                "started_at": _now(),
            },
        )
        if package.status in ("draft", "generated", "revision_required"):
            self.repo.set_status(package.id, "generating")
        return self.repo.get_job(job.id)

    def cancel(self, job_id: str) -> GenerationJob:
        job = self.repo.get_job(job_id)
        if job.status not in ("queued", "running"):
            return job
        if job.ai_task_id:
            self.ai.jobs.cancel(job.ai_task_id)
        return self.repo.update_job(
            job.id,
            {
                "status": "cancelled",
                "error_code": "cancelled",
                "error_message": "The generation was cancelled.",
                "finished_at": _now(),
            },
        )

    # -------------------------------------------------------------------- poll
    async def tick(self) -> None:
        for job in self.repo.active_jobs():
            if not job.ai_task_id:
                continue
            try:
                task = self.ai.get_task(job.ai_task_id)
            except NotFoundError:
                self._fail_job(job.id, "ai_task_missing", "The AI task no longer exists.")
                continue
            if task.status == "completed":
                await self._apply(job.id, task.result_json)
            elif task.status in ("failed", "timed_out", "cancelled"):
                self._fail_job(
                    job.id,
                    task.error_code or task.status,
                    task.error_message or "The AI provider did not finish the task.",
                )
            elif job.progress < 50:
                self.repo.update_job(
                    job.id,
                    {
                        "progress": 50,
                        "message": (
                            "The AI provider is writing content. "
                            "CPU generation can take several minutes."
                        ),
                    },
                )

    def _fail_job(self, job_id: str, code: str, message: str) -> None:
        job = self.repo.get_job(job_id)
        self.repo.update_job(
            job_id,
            {
                "status": "failed",
                "message": message,
                "error_code": code,
                "error_message": message,
                "finished_at": _now(),
            },
        )
        package = self.repo.find_package(job.package_id)
        if package is not None and package.status == "generating":
            self.repo.set_status(package.id, "draft")

    # -------------------------------------------------------------- materialise
    async def _apply(self, job_id: str, payload: dict[str, Any] | None) -> None:
        job = self.repo.get_job(job_id)
        package = self.repo.require_package(job.package_id)
        options = job.options
        force = bool(options.get("force"))
        sections = list(options.get("regenerate_sections") or [])
        try:
            if payload is None:
                raise InvalidAIOutput("The provider returned no structured content.")
            if job.scope in CONTENT_SCOPES:
                summary = self._apply_topics(package, job, payload, force=force, sections=sections)
            elif job.scope == "objectives":
                summary = self._apply_objectives(package, job, payload)
            elif job.scope == "guide":
                summary = self._apply_guide(package, job, payload, force=force)
            elif job.scope == "learner_materials":
                summary = self._apply_material(package, job, payload, force=force)
            elif job.scope == "assessment":
                summary = self._apply_assessment(package, job, payload)
            else:
                raise InvalidAIOutput(f"Unsupported scope: {job.scope}")
        except InvalidAIOutput as exc:
            self._fail_job(job.id, "invalid_ai_output", str(exc))
            return
        except Exception:  # noqa: BLE001 - never let a bad payload crash the poller
            logger.exception("content materialisation failed", extra={"job_id": job.id})
            self._fail_job(
                job.id, "materialisation_failed", "The generated content could not be saved."
            )
            return

        self.repo.update_job(
            job.id,
            {
                "status": "completed",
                "progress": 100,
                "message": summary,
                "result_summary": summary,
                "finished_at": _now(),
            },
        )
        if package.status != "approved":
            self.repo.set_status(package.id, "generated", generated=True)
        else:
            self.repo.set_status(package.id, "generated", approval_status="pending", generated=True)

    def _apply_topics(
        self,
        package: ContentPackage,
        job: GenerationJob,
        payload: dict[str, Any],
        *,
        force: bool,
        sections: list[str],
    ) -> str:
        plan = self.plans.get(package.plan_id)
        context = build_plan_context(plan, depth=job.depth)
        items = payload.get("topics")
        if not isinstance(items, list) or not items:
            raise InvalidAIOutput("The provider returned no topics.")
        known = {topic.id for topic in context.all_topics()}
        allowed_sections = [field for field in sections if field in TOPIC_FIELDS]
        applied: list[str] = []
        skipped: list[str] = []
        if self._has_content(package.id):
            self.versions.capture(
                package.id,
                scope=job.scope,
                scope_id=job.scope_id,
                summary=f"Snapshot before AI {job.scope} generation",
            )
        for item in items:
            if not isinstance(item, dict):
                continue
            topic_id = str(item.get("topic_id", ""))
            if topic_id not in known:
                raise InvalidAIOutput(f"The provider referenced an unknown topic: {topic_id}")
            existing = self.repo.find_topic_content(package.id, topic_id)
            if existing is not None and existing.manually_edited and not force:
                skipped.append(existing.title)
                continue
            fields = self._topic_fields(item, allowed_sections)
            if not fields:
                continue
            self.repo.upsert_topic_content(
                package.id,
                topic_id,
                {
                    **fields,
                    "depth": job.depth,
                    "status": "generated",
                    "origin": "ai",
                    "manually_edited": 0,
                    "ai_task_id": job.ai_task_id,
                },
            )
            applied.append(fields.get("title") or topic_id)
        if not applied and skipped:
            return f"Preserved {len(skipped)} manually edited topic(s): " + ", ".join(skipped[:5])
        summary = f"Generated content for {len(applied)} topic(s)."
        if skipped:
            summary += f" Preserved {len(skipped)} manually edited topic(s)."
        return summary

    def _topic_fields(self, item: dict[str, Any], sections: list[str]) -> dict[str, Any]:
        fields: dict[str, Any] = {}
        for name in TOPIC_FIELDS:
            if sections and name not in sections:
                continue
            if name not in item:
                continue
            value = item[name]
            if name in (
                "key_concepts",
                "procedures",
                "common_mistakes",
                "best_practices",
                "discussion_questions",
                "key_takeaways",
            ):
                if not isinstance(value, list):
                    continue
                fields[name] = [str(entry) for entry in value if str(entry).strip()]
            else:
                if not isinstance(value, str):
                    continue
                fields[name] = value
        if not fields.get("title"):
            fields["title"] = "Topic"
        return fields

    def _apply_objectives(
        self, package: ContentPackage, job: GenerationJob, payload: dict[str, Any]
    ) -> str:
        plan = self.plans.get(package.plan_id)
        context = build_plan_context(plan, depth=job.depth)
        known = {topic.id for topic in context.all_topics()}
        items = payload.get("objectives")
        if not isinstance(items, list) or not items:
            raise InvalidAIOutput("The provider returned no objectives.")
        grouped: dict[str, list[dict[str, Any]]] = {}
        for item in items:
            if not isinstance(item, dict):
                continue
            topic_id = str(item.get("topic_id", ""))
            if topic_id not in known:
                raise InvalidAIOutput(f"The provider referenced an unknown topic: {topic_id}")
            description = str(item.get("description", "")).strip()
            if not description:
                continue
            grouped.setdefault(topic_id, []).append(
                {
                    "description": description[:500],
                    "measurable_action": str(item.get("measurable_action", ""))[:500],
                    "bloom_level": str(item.get("bloom_level", "understand")),
                    "assessment_method": str(item.get("assessment_method", ""))[:500],
                    "priority": str(item.get("priority", "normal")),
                }
            )
        for topic_id, objectives in grouped.items():
            self.repo.replace_proposed_objectives(package.id, topic_id, objectives)
        return (
            f"Proposed objectives for {len(grouped)} topic(s)."
            " Existing approved objectives were kept."
        )

    def _apply_guide(
        self,
        package: ContentPackage,
        job: GenerationJob,
        payload: dict[str, Any],
        *,
        force: bool,
    ) -> str:
        session_id = job.scope_id or ""
        existing = self.repo.find_guide(package.id, session_id)
        if existing is not None and existing.manually_edited and not force:
            return "Preserved the manually edited trainer guide."
        plan = self.plans.get(package.plan_id)
        context = build_plan_context(plan, depth=job.depth)
        session = context.find_session(session_id)
        if session is None:
            raise InvalidAIOutput("The session no longer exists.")
        fields: dict[str, Any] = {}
        for key in (
            "preparation",
            "opening",
            "demonstration",
            "facilitation",
            "time_management",
            "closing",
        ):
            if isinstance(payload.get(key), str):
                fields[key] = payload[key]
        for key in _GUIDE_LISTS - {"sequence"}:
            value = payload.get(key)
            if isinstance(value, list):
                fields[key] = [str(entry) for entry in value if str(entry).strip()]
        sequence = []
        raw_sequence = payload.get("sequence")
        if isinstance(raw_sequence, list):
            for entry in raw_sequence:
                if not isinstance(entry, dict) or not str(entry.get("activity", "")).strip():
                    continue
                try:
                    minutes = max(0, int(entry.get("minutes", 0) or 0))
                except (TypeError, ValueError):
                    minutes = 0
                sequence.append(
                    {
                        "minutes": minutes,
                        "activity": str(entry.get("activity"))[:300],
                        "notes": str(entry.get("notes", ""))[:1000],
                    }
                )
        fields["sequence"] = sequence
        fields["planned_minutes"] = session.duration_minutes
        fields["status"] = "generated"
        fields["origin"] = "ai"
        if self._has_content(package.id):
            self.versions.capture(
                package.id, scope="guide", scope_id=session_id, summary="Snapshot before guide"
            )
        self.repo.upsert_guide(package.id, session_id, fields, manual=False)
        return f"Generated the trainer guide for '{session.title}'."

    def _apply_material(
        self,
        package: ContentPackage,
        job: GenerationJob,
        payload: dict[str, Any],
        *,
        force: bool,
    ) -> str:
        session_id = job.scope_id or ""
        existing = self.repo.find_material(package.id, session_id)
        if existing is not None and existing.manually_edited and not force:
            return "Preserved the manually edited learner material."
        plan = self.plans.get(package.plan_id)
        context = build_plan_context(plan, depth=job.depth)
        session = context.find_session(session_id)
        if session is None:
            raise InvalidAIOutput("The session no longer exists.")
        fields: dict[str, Any] = {}
        if isinstance(payload.get("notes"), str):
            fields["notes"] = payload["notes"]
        if isinstance(payload.get("note_areas"), str):
            fields["note_areas"] = payload["note_areas"]
        for key in _MATERIAL_LISTS:
            value = payload.get(key)
            if isinstance(value, list):
                fields[key] = [str(entry) for entry in value if str(entry).strip()]
        fields.setdefault("notes", "")
        fields["visibility"] = "learner"
        fields["include_answers"] = False
        fields["status"] = "generated"
        fields["origin"] = "ai"
        self.repo.upsert_material(package.id, session_id, fields, manual=False)
        return f"Generated learner material for '{session.title}'."

    def _apply_assessment(
        self, package: ContentPackage, job: GenerationJob, payload: dict[str, Any]
    ) -> str:
        items = payload.get("questions")
        if not isinstance(items, list) or not items:
            raise InvalidAIOutput("The provider returned no questions.")
        created = 0
        rejected = 0
        for item in items:
            if not isinstance(item, dict):
                continue
            text = str(item.get("text", "")).strip()
            if not text:
                continue
            options = [
                {
                    "text": str(option.get("text", ""))[:1000],
                    "is_correct": bool(option.get("is_correct")),
                }
                for option in item.get("options", [])
                if isinstance(option, dict) and str(option.get("text", "")).strip()
            ]
            kind = str(item.get("kind", "knowledge_check"))
            if kind not in QUESTION_KINDS:
                kind = "knowledge_check"
            if kind in ("multiple_choice", "true_false"):
                if sum(1 for option in options if option["is_correct"]) != 1:
                    rejected += 1
                    continue
                if kind == "true_false" and len(options) != 2:
                    rejected += 1
                    continue
                if kind == "multiple_choice" and len(options) < 2:
                    rejected += 1
                    continue
            rubric = [
                {
                    "criterion": str(entry.get("criterion", ""))[:200],
                    "description": str(entry.get("description", ""))[:1000],
                    "points": float(entry.get("points", 0) or 0),
                }
                for entry in item.get("rubric", [])
                if isinstance(entry, dict) and str(entry.get("criterion", "")).strip()
            ]
            self.repo.create_question(
                package.id,
                {
                    "session_id": job.scope_id,
                    "kind": kind,
                    "text": text[:4000],
                    "correct_answer": str(item.get("correct_answer", ""))[:20000],
                    "explanation": str(item.get("explanation", ""))[:20000],
                    "difficulty": (
                        str(item.get("difficulty", "intermediate"))
                        if str(item.get("difficulty", "")) in DIFFICULTIES
                        else "intermediate"
                    ),
                    "points": float(item.get("points", 1) or 1),
                    "rubric": rubric,
                    "learner_visible": bool(item.get("learner_visible", True)),
                    "options": options,
                },
            )
            created += 1
        if not created:
            raise InvalidAIOutput("None of the generated questions had a valid structure.")
        summary = f"Added {created} assessment question(s)."
        if rejected:
            summary += f" Rejected {rejected} malformed question(s)."
        return summary

    # ------------------------------------------------------------------ helpers
    def _scope_text(self, context: PlanContext, scope: str, scope_id: str | None) -> str:
        try:
            return context.render_scope(scope, scope_id)  # type: ignore[arg-type]
        except KeyError as exc:
            raise NotFoundError(
                "The selected plan item was not found.", details={"scope_id": scope_id}
            ) from exc

    def _check_scope_has_work(self, context: PlanContext, scope: str, scope_id: str | None) -> None:
        if scope in CONTENT_SCOPES:
            if scope == "program":
                topics = context.all_topics()
            elif scope == "day":
                topics = [
                    topic
                    for session in context.all_sessions()
                    if session.day_id == scope_id
                    for topic in session.topics
                ]
            elif scope in ("session", "guide", "learner_materials", "assessment"):
                session = context.find_session(scope_id or "")
                topics = session.topics if session else []
            else:
                topics = [context.find_topic(scope_id or "")]
            if not [topic for topic in topics if topic is not None]:
                raise ValidationFailed(
                    "The selected scope has no topics to generate content for.",
                    details={"scope": scope, "scope_id": scope_id},
                )

    def _prompt(self, context: PlanContext, scope: str, scope_text: str) -> str:
        header = context.render_header()
        instructions = (
            "Write for the requested depth. Use concrete, teachable language. "
            "Do not invent standards, regulations, statistics, quotations or references. "
            "Return only the JSON object described in the system prompt."
        )
        return f"{header}\n\nScope ({scope}):\n{scope_text}\n\n{instructions}"

    @staticmethod
    def _task_kind(scope: str) -> str:
        return {
            "guide": "trainer_notes",
            "learner_materials": "content",
            "assessment": "quiz",
            "objectives": "objectives",
        }.get(scope, "content")

    def _has_content(self, package_id: str) -> bool:
        counts = self.repo.counts(package_id)
        return any(
            counts[key]
            for key in (
                "topics_with_content",
                "examples",
                "activities",
                "questions",
                "trainer_guides",
                "learner_materials",
                "references",
            )
        )


def _now() -> str:
    from app.ai.usage import now_iso

    return now_iso()


_GUIDE_LISTS = {
    "materials",
    "sequence",
    "key_points",
    "suggested_explanations",
    "questions",
    "expected_responses",
    "misconceptions",
    "transitions",
    "knowledge_checks",
}

QUESTION_KINDS = {
    "multiple_choice",
    "true_false",
    "short_answer",
    "technical",
    "practical",
    "case_study",
    "scenario",
    "knowledge_check",
    "final_assessment",
}
DIFFICULTIES = {"beginner", "intermediate", "advanced", "expert"}

_MATERIAL_LISTS = {
    "summaries",
    "definitions",
    "examples",
    "exercises",
    "reference_list",
    "practice_questions",
}
