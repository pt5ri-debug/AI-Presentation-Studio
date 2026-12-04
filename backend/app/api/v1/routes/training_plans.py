"""Training planner endpoints: plans, days, sessions, topics, objectives, activities."""

from __future__ import annotations

from typing import Annotated

from app.api.deps import get_training_plan_service
from app.domain.schemas.training_plan import (
    LearningObjectiveCreate,
    LearningObjectiveUpdate,
    PlanAllocation,
    PlanRevision,
    PlanRevisionList,
    ReorderPayload,
    SessionActivityCreate,
    SessionActivityUpdate,
    SessionMove,
    TopicCreate,
    TopicMove,
    TopicUpdate,
    TrainingDayCreate,
    TrainingDayUpdate,
    TrainingPlanCreate,
    TrainingPlanDetail,
    TrainingPlanList,
    TrainingPlanUpdate,
    TrainingSessionCreate,
    TrainingSessionUpdate,
    ValidationReport,
)
from app.services.training_plans import TrainingPlanService
from fastapi import APIRouter, Depends, Path, Query, Response, status

router = APIRouter(tags=["training-planner"])

ServiceDep = Annotated[TrainingPlanService, Depends(get_training_plan_service)]
EntityId = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$", description="32 hex characters")]
ConfirmQuery = Annotated[
    bool,
    Query(alias="confirm", description="Required to delete a record that still has children."),
]


@router.get("/projects/{project_id}/plans", response_model=TrainingPlanList)
def list_plans(
    project_id: EntityId,
    service: ServiceDep,
    include_archived: Annotated[bool, Query()] = False,
) -> TrainingPlanList:
    items = service.list_for_project(project_id, include_archived=include_archived)
    return TrainingPlanList(items=items, total=len(items))


@router.post(
    "/projects/{project_id}/plans",
    response_model=TrainingPlanDetail,
    status_code=status.HTTP_201_CREATED,
)
def create_plan(
    project_id: EntityId, payload: TrainingPlanCreate, service: ServiceDep
) -> TrainingPlanDetail:
    return service.create(project_id, payload)


@router.get("/plans/{plan_id}", response_model=TrainingPlanDetail)
def get_plan(plan_id: EntityId, service: ServiceDep) -> TrainingPlanDetail:
    return service.get(plan_id)


@router.put("/plans/{plan_id}", response_model=TrainingPlanDetail)
def update_plan(
    plan_id: EntityId, payload: TrainingPlanUpdate, service: ServiceDep
) -> TrainingPlanDetail:
    return service.update(plan_id, payload)


@router.delete("/plans/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_plan(plan_id: EntityId, service: ServiceDep) -> Response:
    service.delete(plan_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/plans/{plan_id}/duplicate",
    response_model=TrainingPlanDetail,
    status_code=status.HTTP_201_CREATED,
)
def duplicate_plan(plan_id: EntityId, service: ServiceDep) -> TrainingPlanDetail:
    return service.duplicate(plan_id)


@router.post("/plans/{plan_id}/archive", response_model=TrainingPlanDetail)
def archive_plan(plan_id: EntityId, service: ServiceDep) -> TrainingPlanDetail:
    return service.archive(plan_id, archived=True)


@router.post("/plans/{plan_id}/restore", response_model=TrainingPlanDetail)
def restore_plan(plan_id: EntityId, service: ServiceDep) -> TrainingPlanDetail:
    return service.archive(plan_id, archived=False)


@router.post("/plans/{plan_id}/approve", response_model=TrainingPlanDetail)
def approve_plan(plan_id: EntityId, service: ServiceDep) -> TrainingPlanDetail:
    return service.approve(plan_id)


@router.get("/plans/{plan_id}/revisions", response_model=PlanRevisionList)
def list_revisions(plan_id: EntityId, service: ServiceDep) -> PlanRevisionList:
    items: list[PlanRevision] = service.revisions(plan_id)
    return PlanRevisionList(items=items, total=len(items))


@router.get("/plans/{plan_id}/time-allocation", response_model=PlanAllocation)
def get_allocation(plan_id: EntityId, service: ServiceDep) -> PlanAllocation:
    return service.allocation(plan_id)


@router.get("/plans/{plan_id}/validation", response_model=ValidationReport)
def get_validation(plan_id: EntityId, service: ServiceDep) -> ValidationReport:
    return service.validation(plan_id)


# ------------------------------------------------------------------- days
@router.post(
    "/plans/{plan_id}/days",
    response_model=TrainingPlanDetail,
    status_code=status.HTTP_201_CREATED,
)
def add_day(
    plan_id: EntityId, payload: TrainingDayCreate, service: ServiceDep
) -> TrainingPlanDetail:
    return service.add_day(plan_id, payload)


@router.put("/days/{day_id}", response_model=TrainingPlanDetail)
def update_day(
    day_id: EntityId, payload: TrainingDayUpdate, service: ServiceDep
) -> TrainingPlanDetail:
    return service.update_day(day_id, payload)


@router.delete("/days/{day_id}", response_model=TrainingPlanDetail)
def delete_day(
    day_id: EntityId, service: ServiceDep, confirm: ConfirmQuery = False
) -> TrainingPlanDetail:
    return service.delete_day(day_id, force=confirm)


@router.post(
    "/days/{day_id}/duplicate",
    response_model=TrainingPlanDetail,
    status_code=status.HTTP_201_CREATED,
)
def duplicate_day(day_id: EntityId, service: ServiceDep) -> TrainingPlanDetail:
    return service.duplicate_day(day_id)


@router.post("/plans/{plan_id}/days/reorder", response_model=TrainingPlanDetail)
def reorder_days(
    plan_id: EntityId, payload: ReorderPayload, service: ServiceDep
) -> TrainingPlanDetail:
    return service.reorder_days(plan_id, payload.ids)


# --------------------------------------------------------------- sessions
@router.post(
    "/days/{day_id}/sessions",
    response_model=TrainingPlanDetail,
    status_code=status.HTTP_201_CREATED,
)
def add_session(
    day_id: EntityId, payload: TrainingSessionCreate, service: ServiceDep
) -> TrainingPlanDetail:
    return service.add_session(day_id, payload)


@router.put("/sessions/{session_id}", response_model=TrainingPlanDetail)
def update_session(
    session_id: EntityId, payload: TrainingSessionUpdate, service: ServiceDep
) -> TrainingPlanDetail:
    return service.update_session(session_id, payload)


@router.delete("/sessions/{session_id}", response_model=TrainingPlanDetail)
def delete_session(
    session_id: EntityId, service: ServiceDep, confirm: ConfirmQuery = False
) -> TrainingPlanDetail:
    return service.delete_session(session_id, force=confirm)


@router.post(
    "/sessions/{session_id}/duplicate",
    response_model=TrainingPlanDetail,
    status_code=status.HTTP_201_CREATED,
)
def duplicate_session(session_id: EntityId, service: ServiceDep) -> TrainingPlanDetail:
    return service.duplicate_session(session_id)


@router.post("/days/{day_id}/sessions/reorder", response_model=TrainingPlanDetail)
def reorder_sessions(
    day_id: EntityId, payload: ReorderPayload, service: ServiceDep
) -> TrainingPlanDetail:
    return service.reorder_sessions(day_id, payload.ids)


@router.post("/sessions/{session_id}/move", response_model=TrainingPlanDetail)
def move_session(
    session_id: EntityId, payload: SessionMove, service: ServiceDep
) -> TrainingPlanDetail:
    return service.move_session(session_id, payload.day_id, payload.position)


# ----------------------------------------------------------------- topics
@router.post(
    "/sessions/{session_id}/topics",
    response_model=TrainingPlanDetail,
    status_code=status.HTTP_201_CREATED,
)
def add_topic(
    session_id: EntityId, payload: TopicCreate, service: ServiceDep
) -> TrainingPlanDetail:
    return service.add_topic(session_id, payload)


@router.put("/topics/{topic_id}", response_model=TrainingPlanDetail)
def update_topic(
    topic_id: EntityId, payload: TopicUpdate, service: ServiceDep
) -> TrainingPlanDetail:
    return service.update_topic(topic_id, payload)


@router.delete("/topics/{topic_id}", response_model=TrainingPlanDetail)
def delete_topic(
    topic_id: EntityId, service: ServiceDep, confirm: ConfirmQuery = False
) -> TrainingPlanDetail:
    return service.delete_topic(topic_id, force=confirm)


@router.post(
    "/topics/{topic_id}/duplicate",
    response_model=TrainingPlanDetail,
    status_code=status.HTTP_201_CREATED,
)
def duplicate_topic(topic_id: EntityId, service: ServiceDep) -> TrainingPlanDetail:
    return service.duplicate_topic(topic_id)


@router.post("/sessions/{session_id}/topics/reorder", response_model=TrainingPlanDetail)
def reorder_topics(
    session_id: EntityId,
    payload: ReorderPayload,
    service: ServiceDep,
    parent_id: Annotated[str | None, Query(pattern=r"^[0-9a-f]{32}$")] = None,
) -> TrainingPlanDetail:
    return service.reorder_topics(session_id, parent_id, payload.ids)


@router.post("/topics/{topic_id}/move", response_model=TrainingPlanDetail)
def move_topic(topic_id: EntityId, payload: TopicMove, service: ServiceDep) -> TrainingPlanDetail:
    return service.move_topic(topic_id, payload)


# ------------------------------------------------------------- objectives
@router.post(
    "/topics/{topic_id}/objectives",
    response_model=TrainingPlanDetail,
    status_code=status.HTTP_201_CREATED,
)
def add_objective(
    topic_id: EntityId, payload: LearningObjectiveCreate, service: ServiceDep
) -> TrainingPlanDetail:
    return service.add_objective(topic_id, payload)


@router.put("/objectives/{objective_id}", response_model=TrainingPlanDetail)
def update_objective(
    objective_id: EntityId, payload: LearningObjectiveUpdate, service: ServiceDep
) -> TrainingPlanDetail:
    return service.update_objective(objective_id, payload)


@router.delete("/objectives/{objective_id}", response_model=TrainingPlanDetail)
def delete_objective(objective_id: EntityId, service: ServiceDep) -> TrainingPlanDetail:
    return service.delete_objective(objective_id)


# ------------------------------------------------------------- activities
@router.post(
    "/sessions/{session_id}/activities",
    response_model=TrainingPlanDetail,
    status_code=status.HTTP_201_CREATED,
)
def add_activity(
    session_id: EntityId, payload: SessionActivityCreate, service: ServiceDep
) -> TrainingPlanDetail:
    return service.add_activity(session_id, payload)


@router.put("/activities/{activity_id}", response_model=TrainingPlanDetail)
def update_activity(
    activity_id: EntityId, payload: SessionActivityUpdate, service: ServiceDep
) -> TrainingPlanDetail:
    return service.update_activity(activity_id, payload)


@router.delete("/activities/{activity_id}", response_model=TrainingPlanDetail)
def delete_activity(activity_id: EntityId, service: ServiceDep) -> TrainingPlanDetail:
    return service.delete_activity(activity_id)
