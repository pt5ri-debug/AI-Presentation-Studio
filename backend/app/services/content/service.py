"""Content and trainer engine use cases.

Routes stay thin: validate, call one method here, return a typed model. This
service owns package lifecycle, manual editing, approval gates and the
trainer/learner separation rules. AI work is delegated to
``ContentGenerationService`` which in turn uses the Phase 3 orchestrator.
"""

from __future__ import annotations

from typing import Any

from app.core.errors import ConflictError, NotFoundError
from app.domain.repositories.content import ContentRepository
from app.domain.schemas.content import (
    ActivityTimeCheck,
    ApprovalRequest,
    AssessmentQuestion,
    AssessmentQuestionCreate,
    AssessmentQuestionList,
    AssessmentQuestionUpdate,
    ContentActivity,
    ContentActivityCreate,
    ContentActivityUpdate,
    ContentApproval,
    ContentCounts,
    ContentDaySummary,
    ContentExample,
    ContentExampleCreate,
    ContentExampleUpdate,
    ContentObjective,
    ContentObjectiveCreate,
    ContentObjectiveUpdate,
    ContentPackage,
    ContentPackageCreate,
    ContentPackageDetail,
    ContentPackageUpdate,
    ContentReference,
    ContentReferenceCreate,
    ContentReferenceList,
    ContentReferenceUpdate,
    ContentSection,
    ContentSectionCreate,
    ContentSectionUpdate,
    ContentSessionSummary,
    ContentVersion,
    ContentVersionList,
    GenerationJob,
    GenerationStartRequest,
    LearnerExport,
    LearnerMaterial,
    LearnerMaterialUpdate,
    ObjectiveComparison,
    PlanObjectiveView,
    QualityReport,
    QualityResolveRequest,
    ReviewComment,
    ReviewCommentCreate,
    TopicContent,
    TopicContentSummary,
    TopicContentUpdate,
    TrainerGuide,
    TrainerGuideUpdate,
    VersionComparison,
)
from app.domain.schemas.training_plan import Topic, TrainingPlanDetail
from app.services.content.context import build_plan_context
from app.services.content.generation import ContentGenerationService
from app.services.content.quality import ContentQualityEngine
from app.services.content.versions import ContentVersionManager
from app.services.time_allocation import session_minutes
from app.services.training_plans import TrainingPlanService


class ContentService:
    def __init__(
        self,
        repo: ContentRepository,
        plans: TrainingPlanService,
        generation: ContentGenerationService,
        quality: ContentQualityEngine,
        versions: ContentVersionManager,
    ) -> None:
        self.repo = repo
        self.plans = plans
        self.generation = generation
        self.quality = quality
        self.versions = versions

    # ---------------------------------------------------------------- packages
    def list_packages(
        self, *, project_id: str | None = None, include_archived: bool = False
    ) -> list[ContentPackage]:
        return self.repo.list_packages(project_id=project_id, include_archived=include_archived)

    def create_package(self, payload: ContentPackageCreate) -> ContentPackageDetail:
        plan = self.plans.get(payload.plan_id)
        if self.repo.find_package_by_plan(plan.id) is not None:
            raise ConflictError(
                "This training plan already has a content package.",
                details={"plan_id": plan.id},
            )
        fields = {
            "title": payload.title or plan.title,
            "description": payload.description
            if payload.description is not None
            else plan.description,
            "language": payload.language or plan.training_language,
            "training_level": payload.training_level or plan.training_level,
            "target_audience": (
                payload.target_audience
                if payload.target_audience is not None
                else plan.target_audience
            ),
            "content_depth": payload.content_depth or "comprehensive",
        }
        package = self.repo.create_package(
            project_id=plan.project_id, plan_id=plan.id, fields=fields
        )
        self.versions.capture(
            package.id,
            scope="package",
            scope_id=None,
            summary="Initial content package created from the training plan",
            created_by="user",
        )
        return self.detail(package.id)

    def get_package(self, package_id: str) -> ContentPackage:
        return self.repo.require_package(package_id)

    def update_package(
        self, package_id: str, payload: ContentPackageUpdate
    ) -> ContentPackageDetail:
        self.repo.require_package(package_id)
        fields = payload.model_dump(exclude_none=True)
        if fields:
            self.repo.update_package(package_id, fields)
        return self.detail(package_id)

    def archive(self, package_id: str, archived: bool = True) -> ContentPackageDetail:
        self.repo.require_package(package_id)
        self.repo.update_package(
            package_id,
            {
                "status": "archived" if archived else "generated",
                "archived_at": _now() if archived else None,
            },
        )
        return self.detail(package_id)

    def delete_package(self, package_id: str) -> None:
        self.repo.require_package(package_id)
        with self.repo.db.transaction() as conn:
            conn.execute("DELETE FROM content_packages WHERE id = ?", (package_id,))

    def detail(self, package_id: str) -> ContentPackageDetail:
        package = self.repo.require_package(package_id)
        plan = self.plans.get(package.plan_id)
        contents = {row.topic_id: row for row in self.repo.list_topic_contents(package_id)}
        objectives = self.repo.list_objectives(package_id)
        objectives_by_topic: dict[str, int] = {}
        for objective in objectives:
            objectives_by_topic[objective.topic_id] = (
                objectives_by_topic.get(objective.topic_id, 0) + 1
            )
        examples = self.repo.list_examples(package_id)
        examples_by_topic: dict[str, int] = {}
        for example in examples:
            examples_by_topic[example.topic_id] = examples_by_topic.get(example.topic_id, 0) + 1
        activities = self.repo.list_activities(package_id)
        questions = self.repo.list_questions(package_id)
        guides = {guide.session_id for guide in self.repo.list_guides(package_id)}
        materials = {material.session_id for material in self.repo.list_materials(package_id)}

        days = [
            ContentDaySummary(
                id=day.id,
                day_number=day.day_number,
                start_time=day.start_time,
                end_time=day.end_time,
                sessions=[
                    self._session_summary(
                        session,
                        day_number=day.day_number,
                        contents=contents,
                        objectives_by_topic=objectives_by_topic,
                        examples_by_topic=examples_by_topic,
                        activities=activities,
                        questions=questions,
                        guides=guides,
                        materials=materials,
                        depth=package.content_depth,
                    )
                    for session in day.sessions
                ],
            )
            for day in plan.days
        ]
        counts = ContentCounts(**self.repo.counts(package_id))
        return ContentPackageDetail(**package.model_dump(), days=days, counts=counts)

    def _session_summary(
        self,
        session: Any,
        *,
        day_number: int,
        contents: dict[str, TopicContent],
        objectives_by_topic: dict[str, int],
        examples_by_topic: dict[str, int],
        activities: list[ContentActivity],
        questions: list[AssessmentQuestion],
        guides: set[str],
        materials: set[str],
        depth: Any,
    ) -> ContentSessionSummary:
        topics: list[TopicContentSummary] = []

        def collect(topic: Topic) -> None:
            content = contents.get(topic.id)
            topics.append(
                TopicContentSummary(
                    topic_id=topic.id,
                    title=topic.title,
                    depth=content.depth if content else depth,
                    has_content=content is not None,
                    manually_edited=bool(content and content.manually_edited),
                    objective_count=objectives_by_topic.get(topic.id, 0),
                    example_count=examples_by_topic.get(topic.id, 0),
                )
            )
            for child in topic.children:
                collect(child)

        for topic in session.topics:
            collect(topic)
        session_activities = [a for a in activities if a.session_id == session.id]
        activity_minutes = sum(a.duration_minutes for a in session_activities)
        return ContentSessionSummary(
            id=session.id,
            day_id=session.day_id,
            day_number=day_number,
            title=session.title,
            session_type=session.session_type,
            duration_minutes=session_minutes(session),
            topics=topics,
            has_trainer_guide=session.id in guides,
            has_learner_material=session.id in materials,
            activity_count=len(session_activities),
            activity_minutes=activity_minutes,
            question_count=sum(1 for q in questions if q.session_id == session.id),
            overallocated_minutes=max(0, activity_minutes - session_minutes(session)),
        )

    # ------------------------------------------------------------------ topics
    def list_topic_contents(self, package_id: str) -> list[TopicContent]:
        self.repo.require_package(package_id)
        return self.repo.list_topic_contents(package_id)

    def get_topic_content(self, content_id: str) -> TopicContent:
        return self.repo.get_topic_content(content_id)

    def get_topic_content_for_topic(self, package_id: str, topic_id: str) -> TopicContent:
        content = self.repo.find_topic_content(package_id, topic_id)
        if content is None:
            raise NotFoundError(
                "No content exists for this topic.",
                details={"package_id": package_id, "topic_id": topic_id},
            )
        return content

    def save_topic_content(
        self, package_id: str, topic_id: str, payload: TopicContentUpdate
    ) -> TopicContent:
        self._require_topic(package_id, topic_id)
        self.versions.capture(
            package_id,
            scope="topic",
            scope_id=topic_id,
            summary="Snapshot before manual topic edit",
            created_by="user",
        )
        fields = payload.model_dump(exclude_none=True)
        if not fields:
            return self.get_topic_content_for_topic(package_id, topic_id)
        fields["origin"] = "manual"
        fields["status"] = "edited"
        fields["manually_edited"] = 1
        return self.repo.upsert_topic_content(package_id, topic_id, fields)

    def create_manual_topic_content(
        self, package_id: str, topic_id: str, title: str
    ) -> TopicContent:
        self._require_topic(package_id, topic_id)
        return self.repo.upsert_topic_content(
            package_id,
            topic_id,
            {"title": title, "origin": "manual", "status": "draft", "manually_edited": 1},
        )

    def delete_topic_content(self, content_id: str) -> None:
        if not self.repo.delete_topic_content(content_id):
            raise NotFoundError("Topic content not found.", details={"content_id": content_id})

    # ---------------------------------------------------------------- sections
    def add_section(self, topic_content_id: str, payload: ContentSectionCreate) -> ContentSection:
        content = self.repo.get_topic_content(topic_content_id)
        self.versions.capture(
            content.package_id,
            scope="section",
            scope_id=topic_content_id,
            summary="Snapshot before adding a section",
            created_by="user",
        )
        return self.repo.create_section(topic_content_id, payload.model_dump())

    def update_section(self, section_id: str, payload: ContentSectionUpdate) -> ContentSection:
        return self.repo.update_section(section_id, payload.model_dump(exclude_none=True))

    def delete_section(self, section_id: str) -> None:
        if not self.repo.delete_section(section_id):
            raise NotFoundError("Content section not found.", details={"section_id": section_id})

    def reorder_sections(self, topic_content_id: str, ids: list[str]) -> None:
        self.repo.reorder_sections(topic_content_id, ids)

    # -------------------------------------------------------------- objectives
    def list_objectives(
        self, package_id: str, topic_id: str | None = None
    ) -> list[ContentObjective]:
        self.repo.require_package(package_id)
        return self.repo.list_objectives(package_id, topic_id)

    def add_objective(self, package_id: str, payload: ContentObjectiveCreate) -> ContentObjective:
        self._require_topic(package_id, payload.topic_id)
        return self.repo.create_objective(package_id, payload.model_dump())

    def update_objective(
        self, objective_id: str, payload: ContentObjectiveUpdate
    ) -> ContentObjective:
        return self.repo.update_objective(objective_id, payload.model_dump(exclude_none=True))

    def delete_objective(self, objective_id: str) -> None:
        if not self.repo.delete_objective(objective_id):
            raise NotFoundError("Objective not found.", details={"objective_id": objective_id})

    def compare_objectives(self, package_id: str, topic_id: str) -> ObjectiveComparison:
        package = self.repo.require_package(package_id)
        plan = self.plans.get(package.plan_id)
        topic = self._find_topic(plan, topic_id)
        existing = [
            PlanObjectiveView(
                id=objective.id,
                topic_id=objective.topic_id,
                description=objective.description,
                measurable_outcome=objective.measurable_outcome,
                bloom_level=objective.bloom_level,
                assessment_method=objective.assessment_method,
                priority=objective.priority,
            )
            for objective in topic.objectives
        ]
        proposed = [
            objective
            for objective in self.repo.list_objectives(package_id, topic_id)
            if objective.status == "proposed"
        ]
        return ObjectiveComparison(topic_id=topic_id, existing=existing, proposed=proposed)

    # ---------------------------------------------------------------- examples
    def list_examples(self, package_id: str, topic_id: str | None = None) -> list[ContentExample]:
        self.repo.require_package(package_id)
        return self.repo.list_examples(package_id, topic_id)

    def add_example(self, package_id: str, payload: ContentExampleCreate) -> ContentExample:
        self._require_topic(package_id, payload.topic_id)
        return self.repo.create_example(package_id, payload.model_dump())

    def update_example(self, example_id: str, payload: ContentExampleUpdate) -> ContentExample:
        return self.repo.update_example(example_id, payload.model_dump(exclude_none=True))

    def delete_example(self, example_id: str) -> None:
        if not self.repo.delete_example(example_id):
            raise NotFoundError("Example not found.", details={"example_id": example_id})

    # -------------------------------------------------------------- activities
    def list_activities(
        self, package_id: str, session_id: str | None = None
    ) -> list[ContentActivity]:
        self.repo.require_package(package_id)
        return self.repo.list_activities(package_id, session_id)

    def add_activity(self, package_id: str, payload: ContentActivityCreate) -> ContentActivity:
        package = self.repo.require_package(package_id)
        plan = self.plans.get(package.plan_id)
        self._find_session(plan, payload.session_id)
        return self.repo.create_activity(package_id, payload.model_dump())

    def update_activity(self, activity_id: str, payload: ContentActivityUpdate) -> ContentActivity:
        return self.repo.update_activity(activity_id, payload.model_dump(exclude_none=True))

    def delete_activity(self, activity_id: str) -> None:
        if not self.repo.delete_activity(activity_id):
            raise NotFoundError("Activity not found.", details={"activity_id": activity_id})

    def activity_time_check(self, package_id: str, session_id: str) -> ActivityTimeCheck:
        package = self.repo.require_package(package_id)
        plan = self.plans.get(package.plan_id)
        session = self._find_session(plan, session_id)
        duration = session_minutes(session)
        minutes = self.repo.activity_minutes_for_session(package_id, session_id)
        return ActivityTimeCheck(
            session_id=session_id,
            session_minutes=duration,
            activity_minutes=minutes,
            overallocated=minutes > duration,
            overallocated_minutes=max(0, minutes - duration),
        )

    # -------------------------------------------------------------- assessment
    def list_questions(
        self,
        package_id: str,
        *,
        session_id: str | None = None,
        learner_only: bool = False,
    ) -> AssessmentQuestionList:
        self.repo.require_package(package_id)
        items = self.repo.list_questions(
            package_id, session_id=session_id, learner_only=learner_only
        )
        return AssessmentQuestionList(items=items, total=len(items))

    def add_question(
        self, package_id: str, payload: AssessmentQuestionCreate
    ) -> AssessmentQuestion:
        package = self.repo.require_package(package_id)
        if payload.session_id:
            plan = self.plans.get(package.plan_id)
            self._find_session(plan, payload.session_id)
        return self.repo.create_question(package_id, payload.model_dump())

    def update_question(
        self, question_id: str, payload: AssessmentQuestionUpdate
    ) -> AssessmentQuestion:
        return self.repo.update_question(question_id, payload.model_dump(exclude_none=True))

    def delete_question(self, question_id: str) -> None:
        if not self.repo.delete_question(question_id):
            raise NotFoundError("Question not found.", details={"question_id": question_id})

    # ------------------------------------------------------------------ guides
    def list_guides(self, package_id: str) -> list[TrainerGuide]:
        self.repo.require_package(package_id)
        return self.repo.list_guides(package_id)

    def get_guide(self, package_id: str, session_id: str) -> TrainerGuide:
        guide = self.repo.find_guide(package_id, session_id)
        if guide is None:
            raise NotFoundError(
                "No trainer guide exists for this session.",
                details={"package_id": package_id, "session_id": session_id},
            )
        return guide

    def save_guide(
        self, package_id: str, session_id: str, payload: TrainerGuideUpdate
    ) -> TrainerGuide:
        package = self.repo.require_package(package_id)
        plan = self.plans.get(package.plan_id)
        session = self._find_session(plan, session_id)
        fields = payload.model_dump(exclude_none=True)
        existing = self.repo.find_guide(package_id, session_id)
        if existing is None:
            self.versions.capture(
                package_id,
                scope="guide",
                scope_id=session_id,
                summary="Snapshot before creating a trainer guide",
                created_by="user",
            )
            fields.setdefault("planned_minutes", session_minutes(session))
            fields.setdefault("preparation", "")
            fields.setdefault("opening", "")
            fields.setdefault("sequence", [])
            fields.setdefault("closing", "")
        return self.repo.upsert_guide(package_id, session_id, fields, manual=True)

    # --------------------------------------------------------------- materials
    def list_materials(self, package_id: str) -> list[LearnerMaterial]:
        self.repo.require_package(package_id)
        return self.repo.list_materials(package_id)

    def get_material(self, package_id: str, session_id: str) -> LearnerMaterial:
        material = self.repo.find_material(package_id, session_id)
        if material is None:
            raise NotFoundError(
                "No learner material exists for this session.",
                details={"package_id": package_id, "session_id": session_id},
            )
        return material

    def save_material(
        self, package_id: str, session_id: str, payload: LearnerMaterialUpdate
    ) -> LearnerMaterial:
        self.repo.require_package(package_id)
        fields = payload.model_dump(exclude_none=True)
        existing = self.repo.find_material(package_id, session_id)
        if existing is None:
            self.versions.capture(
                package_id,
                scope="learner_materials",
                scope_id=session_id,
                summary="Snapshot before creating learner material",
                created_by="user",
            )
            fields.setdefault("notes", "")
        return self.repo.upsert_material(package_id, session_id, fields, manual=True)

    def learner_export(self, package_id: str, session_id: str) -> LearnerExport:
        """What Phase 5 may consume: no answer keys, no trainer-only text."""
        material = self.get_material(package_id, session_id)
        if material.visibility == "trainer":
            raise ConflictError(
                "This material is marked trainer-only and cannot be exported to learners.",
                details={"session_id": session_id},
            )
        questions = self.repo.list_questions(package_id, session_id=session_id, learner_only=True)
        total = len(self.repo.list_questions(package_id, session_id=session_id))
        safe: list[AssessmentQuestion] = []
        for question in questions:
            if material.include_answers:
                safe.append(question)
                continue
            safe.append(
                question.model_copy(
                    update={
                        "correct_answer": "",
                        "explanation": "",
                        "options": [
                            option.model_copy(update={"is_correct": False})
                            for option in question.options
                        ],
                    }
                )
            )
        return LearnerExport(
            package_id=package_id,
            session_id=session_id,
            material=material,
            questions=safe,
            excluded_question_count=max(0, total - len(questions)),
        )

    # -------------------------------------------------------------- references
    def list_references(self, package_id: str, topic_id: str | None = None) -> ContentReferenceList:
        self.repo.require_package(package_id)
        items = self.repo.list_references(package_id, topic_id)
        return ContentReferenceList(
            items=items,
            total=len(items),
            unverified_count=sum(
                1 for item in items if item.verification_status in ("ai_generated", "unverified")
            ),
        )

    def add_reference(self, package_id: str, payload: ContentReferenceCreate) -> ContentReference:
        if payload.topic_id:
            self._require_topic(package_id, payload.topic_id)
        return self.repo.create_reference(package_id, payload.model_dump())

    def update_reference(
        self, reference_id: str, payload: ContentReferenceUpdate
    ) -> ContentReference:
        return self.repo.update_reference(reference_id, payload.model_dump(exclude_none=True))

    def delete_reference(self, reference_id: str) -> None:
        if not self.repo.delete_reference(reference_id):
            raise NotFoundError("Reference not found.", details={"reference_id": reference_id})

    # ----------------------------------------------------------------- quality
    def run_quality(self, package_id: str) -> QualityReport:
        package = self.repo.require_package(package_id)
        plan = self.plans.get(package.plan_id)
        context = build_plan_context(plan, depth=package.content_depth)
        return self.quality.run(package, context)

    def quality_report(self, package_id: str) -> QualityReport:
        self.repo.require_package(package_id)
        return self.quality.report(package_id)

    def resolve_finding(self, finding_id: str, payload: QualityResolveRequest) -> QualityReport:
        finding = self.repo.resolve_quality(finding_id, payload.resolved)
        return self.quality.report(finding.package_id)

    # ---------------------------------------------------------------- versions
    def list_versions(self, package_id: str) -> ContentVersionList:
        self.repo.require_package(package_id)
        items = self.versions.list(package_id)
        return ContentVersionList(items=items, total=len(items))

    def compare_versions(
        self, package_id: str, from_version: int, to_version: int
    ) -> VersionComparison:
        self.repo.require_package(package_id)
        return self.versions.compare(package_id, from_version, to_version)

    def restore_version(self, package_id: str, version: int) -> ContentVersion:
        self.repo.require_package(package_id)
        return self.versions.restore(package_id, version)

    # --------------------------------------------------------------- approval
    def submit_for_review(self, package_id: str) -> ContentPackageDetail:
        package = self.repo.require_package(package_id)
        if package.status == "approved":
            raise ConflictError("Approved content cannot be submitted for review again.")
        self.repo.set_status(package_id, "under_review")
        return self.detail(package_id)

    def approve(self, package_id: str, payload: ApprovalRequest) -> ContentApproval:
        package = self.repo.require_package(package_id)
        report = self.run_quality(package_id)
        if report.blocking:
            if not payload.resolve_errors:
                raise ConflictError(
                    "Content cannot be approved while validation errors remain.",
                    details={
                        "error_count": report.error_count,
                        "findings": [
                            finding.model_dump(mode="json")
                            for finding in report.findings
                            if finding.level == "error"
                        ],
                    },
                )
            for finding in report.findings:
                if finding.level == "error" and not finding.resolved:
                    self.repo.resolve_quality(finding.id, True)
            report = self.quality.report(package_id)
            if report.blocking:
                raise ConflictError("Validation errors could not be resolved.")
        self.versions.capture(
            package_id,
            scope="approval",
            scope_id=None,
            summary=f"Snapshot before {payload.decision}",
            created_by=payload.actor,
        )
        approval = self.repo.create_approval(
            package_id,
            version=package.current_version,
            decision=payload.decision,
            actor=payload.actor,
            notes=payload.notes,
        )
        if payload.decision == "approved":
            self.repo.update_package(
                package_id, {"status": "approved", "approval_status": "approved"}
            )
        elif payload.decision == "rejected":
            self.repo.update_package(
                package_id, {"status": "revision_required", "approval_status": "rejected"}
            )
        else:
            self.repo.update_package(
                package_id,
                {"status": "revision_required", "approval_status": "revision_required"},
            )
        return approval

    def list_approvals(self, package_id: str) -> list[ContentApproval]:
        self.repo.require_package(package_id)
        return self.repo.list_approvals(package_id)

    # --------------------------------------------------------------- comments
    def list_comments(self, package_id: str) -> list[ReviewComment]:
        self.repo.require_package(package_id)
        return self.repo.list_comments(package_id)

    def add_comment(self, package_id: str, payload: ReviewCommentCreate) -> ReviewComment:
        self.repo.require_package(package_id)
        return self.repo.create_comment(
            package_id,
            body=payload.body,
            target_type=payload.target_type,
            target_id=payload.target_id,
            author=payload.author,
        )

    def resolve_comment(self, comment_id: str, resolved: bool = True) -> ReviewComment:
        return self.repo.resolve_comment(comment_id, resolved)

    # ------------------------------------------------------------- generation
    def start_generation(self, package_id: str, payload: GenerationStartRequest) -> GenerationJob:
        return self.generation.start(package_id, payload)

    def get_job(self, job_id: str) -> GenerationJob:
        return self.repo.get_job(job_id)

    def list_jobs(self, package_id: str, limit: int = 20) -> list[GenerationJob]:
        self.repo.require_package(package_id)
        return self.repo.list_jobs(package_id, limit=limit)

    def cancel_job(self, job_id: str) -> GenerationJob:
        return self.generation.cancel(job_id)

    async def tick_generation(self) -> None:
        await self.generation.tick()

    # ----------------------------------------------------------------- helpers
    def _require_topic(self, package_id: str, topic_id: str) -> Topic:
        package = self.repo.require_package(package_id)
        plan = self.plans.get(package.plan_id)
        return self._find_topic(plan, topic_id)

    @staticmethod
    def _find_topic(plan: TrainingPlanDetail, topic_id: str) -> Topic:
        def walk(topics: list[Topic]) -> Topic | None:
            for topic in topics:
                if topic.id == topic_id:
                    return topic
                found = walk(topic.children)
                if found is not None:
                    return found
            return None

        for day in plan.days:
            for session in day.sessions:
                found = walk(session.topics)
                if found is not None:
                    return found
        raise NotFoundError(
            "The topic is not part of this training plan.", details={"topic_id": topic_id}
        )

    @staticmethod
    def _find_session(plan: TrainingPlanDetail, session_id: str) -> Any:
        for day in plan.days:
            for session in day.sessions:
                if session.id == session_id:
                    return session
        raise NotFoundError(
            "The session is not part of this training plan.", details={"session_id": session_id}
        )

    def _require_plan_of(self, package_id: str) -> TrainingPlanDetail:
        package = self.repo.require_package(package_id)
        return self.plans.get(package.plan_id)


def _now() -> str:
    from app.ai.usage import now_iso

    return now_iso()
