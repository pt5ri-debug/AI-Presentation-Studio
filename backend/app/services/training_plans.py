"""Training planner use cases: detail assembly, approval gates, time and validation."""

from __future__ import annotations

from app.core.errors import ConflictError, NotFoundError
from app.domain.repositories.projects import ProjectRepository
from app.domain.repositories.training_plans import TrainingPlanRepository
from app.domain.schemas.training_plan import (
    LearningObjective,
    LearningObjectiveCreate,
    LearningObjectiveUpdate,
    PlanAllocation,
    PlanRevision,
    SessionActivity,
    SessionActivityCreate,
    SessionActivityUpdate,
    Topic,
    TopicCreate,
    TopicMove,
    TopicUpdate,
    TrainingDay,
    TrainingDayCreate,
    TrainingDayUpdate,
    TrainingPlan,
    TrainingPlanCreate,
    TrainingPlanDetail,
    TrainingPlanSummary,
    TrainingPlanUpdate,
    TrainingSession,
    TrainingSessionCreate,
    TrainingSessionUpdate,
    ValidationReport,
)
from app.services.plan_validation import validate_plan
from app.services.time_allocation import plan_allocation


class TrainingPlanService:
    def __init__(self, repository: TrainingPlanRepository, projects: ProjectRepository) -> None:
        self._repository = repository
        self._projects = projects

    # ------------------------------------------------------------- detail
    def _detail(self, plan: TrainingPlan, *, persist: bool = False) -> TrainingPlanDetail:
        days = self._repository.load_tree(plan.id)
        allocation = plan_allocation(days)
        detail = TrainingPlanDetail(
            **plan.model_dump(),
            days=days,
            allocation=allocation,
            validation=ValidationReport(level="valid"),
        )
        detail.validation = validate_plan(detail)
        if persist:
            self._repository.replace_validation(plan.id, detail.validation.issues)
        return detail

    def _require(self, plan_id: str) -> TrainingPlan:
        plan = self._repository.get(plan_id)
        if plan is None:
            raise NotFoundError("Training plan not found.", details={"plan_id": plan_id})
        return plan

    # -------------------------------------------------------------- plans
    def list_for_project(
        self, project_id: str, *, include_archived: bool = False
    ) -> list[TrainingPlanSummary]:
        if self._projects.get(project_id) is None:
            raise NotFoundError("Project not found.", details={"project_id": project_id})
        return self._repository.list_for_project(project_id, include_archived=include_archived)

    def create(self, project_id: str, payload: TrainingPlanCreate) -> TrainingPlanDetail:
        if self._projects.get(project_id) is None:
            raise NotFoundError("Project not found.", details={"project_id": project_id})
        return self._detail(self._repository.create(project_id, payload), persist=True)

    def get(self, plan_id: str) -> TrainingPlanDetail:
        return self._detail(self._require(plan_id))

    def update(self, plan_id: str, payload: TrainingPlanUpdate) -> TrainingPlanDetail:
        return self._detail(self._repository.update(plan_id, payload), persist=True)

    def duplicate(self, plan_id: str) -> TrainingPlanDetail:
        return self._detail(self._repository.duplicate(plan_id), persist=True)

    def archive(self, plan_id: str, archived: bool = True) -> TrainingPlanDetail:
        return self._detail(self._repository.archive(plan_id, archived), persist=True)

    def delete(self, plan_id: str) -> None:
        if not self._repository.delete(plan_id):
            raise NotFoundError("Training plan not found.", details={"plan_id": plan_id})

    def revisions(self, plan_id: str) -> list[PlanRevision]:
        self._require(plan_id)
        return self._repository.revisions(plan_id)

    def allocation(self, plan_id: str) -> PlanAllocation:
        return self._detail(self._require(plan_id)).allocation

    def validation(self, plan_id: str) -> ValidationReport:
        return self._detail(self._require(plan_id), persist=True).validation

    def approve(self, plan_id: str) -> TrainingPlanDetail:
        detail = self._detail(self._require(plan_id), persist=True)
        if detail.validation.error_count:
            raise ConflictError(
                "The plan cannot be approved while validation errors remain.",
                details={
                    "error_count": detail.validation.error_count,
                    "issues": [
                        issue.model_dump()
                        for issue in detail.validation.issues
                        if issue.level == "error"
                    ],
                },
            )
        self._repository.set_status(plan_id, "approved")
        return self.get(plan_id)

    # --------------------------------------------------------------- days
    def add_day(self, plan_id: str, payload: TrainingDayCreate) -> TrainingPlanDetail:
        self._repository.add_day(plan_id, payload)
        return self.get(plan_id)

    def update_day(self, day_id: str, payload: TrainingDayUpdate) -> TrainingPlanDetail:
        day = self._repository.update_day(day_id, payload)
        return self.get(day.plan_id)

    def delete_day(self, day_id: str, *, force: bool = False) -> TrainingPlanDetail:
        plan_id = self._repository.plan_id_for_day(day_id)
        self._repository.delete_day(day_id, force=force)
        return self.get(plan_id)

    def duplicate_day(self, day_id: str) -> TrainingPlanDetail:
        day = self._repository.duplicate_day(day_id)
        return self.get(day.plan_id)

    def reorder_days(self, plan_id: str, ids: list[str]) -> TrainingPlanDetail:
        self._repository.reorder_days(plan_id, ids)
        return self.get(plan_id)

    # ----------------------------------------------------------- sessions
    def add_session(self, day_id: str, payload: TrainingSessionCreate) -> TrainingPlanDetail:
        self._repository.add_session(day_id, payload)
        return self.get(self._repository.plan_id_for_day(day_id))

    def update_session(self, session_id: str, payload: TrainingSessionUpdate) -> TrainingPlanDetail:
        session = self._repository.update_session(session_id, payload)
        return self.get(self._repository.plan_id_for_session(session.id))

    def delete_session(self, session_id: str, *, force: bool = False) -> TrainingPlanDetail:
        plan_id = self._repository.plan_id_for_session(session_id)
        self._repository.delete_session(session_id, force=force)
        return self.get(plan_id)

    def duplicate_session(self, session_id: str) -> TrainingPlanDetail:
        self._repository.duplicate_session(session_id)
        return self.get(self._repository.plan_id_for_session(session_id))

    def reorder_sessions(self, day_id: str, ids: list[str]) -> TrainingPlanDetail:
        self._repository.reorder_sessions(day_id, ids)
        return self.get(self._repository.plan_id_for_day(day_id))

    def move_session(
        self, session_id: str, target_day_id: str, position: int
    ) -> TrainingPlanDetail:
        self._repository.move_session(session_id, target_day_id, position)
        return self.get(self._repository.plan_id_for_day(target_day_id))

    # ------------------------------------------------------------- topics
    def add_topic(self, session_id: str, payload: TopicCreate) -> TrainingPlanDetail:
        self._repository.add_topic(session_id, payload)
        return self.get(self._repository.plan_id_for_session(session_id))

    def update_topic(self, topic_id: str, payload: TopicUpdate) -> TrainingPlanDetail:
        self._repository.update_topic(topic_id, payload)
        return self.get(self._repository.plan_id_for_topic(topic_id))

    def delete_topic(self, topic_id: str, *, force: bool = False) -> TrainingPlanDetail:
        plan_id = self._repository.plan_id_for_topic(topic_id)
        self._repository.delete_topic(topic_id, force=force)
        return self.get(plan_id)

    def duplicate_topic(self, topic_id: str) -> TrainingPlanDetail:
        self._repository.duplicate_topic(topic_id)
        return self.get(self._repository.plan_id_for_topic(topic_id))

    def reorder_topics(
        self, session_id: str, parent_id: str | None, ids: list[str]
    ) -> TrainingPlanDetail:
        self._repository.reorder_topics(session_id, parent_id, ids)
        return self.get(self._repository.plan_id_for_session(session_id))

    def move_topic(self, topic_id: str, payload: TopicMove) -> TrainingPlanDetail:
        plan_id = self._repository.plan_id_for_topic(topic_id)
        self._repository.move_topic(
            topic_id,
            session_id=payload.session_id,
            parent_id=payload.parent_id,
            position=payload.position,
        )
        return self.get(plan_id)

    # --------------------------------------------------------- objectives
    def add_objective(self, topic_id: str, payload: LearningObjectiveCreate) -> TrainingPlanDetail:
        self._repository.add_objective(topic_id, payload)
        return self.get(self._repository.plan_id_for_topic(topic_id))

    def update_objective(
        self, objective_id: str, payload: LearningObjectiveUpdate
    ) -> TrainingPlanDetail:
        self._repository.update_objective(objective_id, payload)
        return self.get(self._repository.plan_id_for_objective(objective_id))

    def delete_objective(self, objective_id: str) -> TrainingPlanDetail:
        plan_id = self._repository.plan_id_for_objective(objective_id)
        self._repository.delete_objective(objective_id)
        return self.get(plan_id)

    # --------------------------------------------------------- activities
    def add_activity(self, session_id: str, payload: SessionActivityCreate) -> TrainingPlanDetail:
        self._repository.add_activity(session_id, payload)
        return self.get(self._repository.plan_id_for_session(session_id))

    def update_activity(
        self, activity_id: str, payload: SessionActivityUpdate
    ) -> TrainingPlanDetail:
        self._repository.update_activity(activity_id, payload)
        return self.get(self._repository.plan_id_for_activity(activity_id))

    def delete_activity(self, activity_id: str) -> TrainingPlanDetail:
        plan_id = self._repository.plan_id_for_activity(activity_id)
        self._repository.delete_activity(activity_id)
        return self.get(plan_id)


__all__ = [
    "LearningObjective",
    "PlanRevision",
    "SessionActivity",
    "Topic",
    "TrainingDay",
    "TrainingPlan",
    "TrainingPlanService",
    "TrainingSession",
]
