"""Content and trainer engine endpoints.

Routes validate, delegate to ``ContentService`` and return typed models. Correct
answers are never returned to a learner export; provider credentials never appear
in any response.
"""

from __future__ import annotations

from typing import Annotated

from app.api.deps import get_content_service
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
    ContentExample,
    ContentExampleCreate,
    ContentExampleUpdate,
    ContentObjective,
    ContentObjectiveCreate,
    ContentObjectiveUpdate,
    ContentPackage,
    ContentPackageCreate,
    ContentPackageDetail,
    ContentPackageList,
    ContentPackageUpdate,
    ContentReference,
    ContentReferenceCreate,
    ContentReferenceList,
    ContentReferenceUpdate,
    ContentSection,
    ContentSectionCreate,
    ContentSectionUpdate,
    ContentVersion,
    ContentVersionList,
    GenerationJob,
    GenerationStartRequest,
    LearnerExport,
    LearnerMaterial,
    LearnerMaterialUpdate,
    ObjectiveComparison,
    QualityReport,
    QualityResolveRequest,
    ReviewComment,
    ReviewCommentCreate,
    TopicContent,
    TopicContentUpdate,
    TrainerGuide,
    TrainerGuideUpdate,
    VersionComparison,
)
from app.services.content.service import ContentService
from fastapi import APIRouter, Depends, Path, Query, Response, status

router = APIRouter(prefix="/content", tags=["content"])

ServiceDep = Annotated[ContentService, Depends(get_content_service)]
EntityId = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$", description="32 hex characters")]


# ------------------------------------------------------------------- packages
@router.get("/packages", response_model=ContentPackageList)
def list_packages(
    service: ServiceDep,
    project_id: Annotated[str | None, Query(pattern=r"^[0-9a-f]{32}$")] = None,
    include_archived: Annotated[bool, Query()] = False,
) -> ContentPackageList:
    items: list[ContentPackage] = service.list_packages(
        project_id=project_id, include_archived=include_archived
    )
    return ContentPackageList(items=items, total=len(items))


@router.post("/packages", response_model=ContentPackageDetail, status_code=status.HTTP_201_CREATED)
def create_package(payload: ContentPackageCreate, service: ServiceDep) -> ContentPackageDetail:
    return service.create_package(payload)


@router.get("/packages/{package_id}", response_model=ContentPackageDetail)
def get_package(package_id: EntityId, service: ServiceDep) -> ContentPackageDetail:
    return service.detail(package_id)


@router.put("/packages/{package_id}", response_model=ContentPackageDetail)
def update_package(
    package_id: EntityId, payload: ContentPackageUpdate, service: ServiceDep
) -> ContentPackageDetail:
    return service.update_package(package_id, payload)


@router.delete("/packages/{package_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_package(package_id: EntityId, service: ServiceDep) -> Response:
    service.delete_package(package_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/packages/{package_id}/archive", response_model=ContentPackageDetail)
def archive_package(package_id: EntityId, service: ServiceDep) -> ContentPackageDetail:
    return service.archive(package_id, archived=True)


@router.post("/packages/{package_id}/restore", response_model=ContentPackageDetail)
def restore_package(package_id: EntityId, service: ServiceDep) -> ContentPackageDetail:
    return service.archive(package_id, archived=False)


@router.post("/packages/{package_id}/submit-review", response_model=ContentPackageDetail)
def submit_review(package_id: EntityId, service: ServiceDep) -> ContentPackageDetail:
    return service.submit_for_review(package_id)


# -------------------------------------------------------------- topic content
@router.get("/packages/{package_id}/topics", response_model=list[TopicContent])
def list_topic_contents(package_id: EntityId, service: ServiceDep) -> list[TopicContent]:
    return service.list_topic_contents(package_id)


@router.get("/packages/{package_id}/topics/{topic_id}", response_model=TopicContent)
def get_topic_content(
    package_id: EntityId, topic_id: EntityId, service: ServiceDep
) -> TopicContent:
    return service.get_topic_content_for_topic(package_id, topic_id)


@router.put("/packages/{package_id}/topics/{topic_id}", response_model=TopicContent)
def save_topic_content(
    package_id: EntityId,
    topic_id: EntityId,
    payload: TopicContentUpdate,
    service: ServiceDep,
) -> TopicContent:
    return service.save_topic_content(package_id, topic_id, payload)


@router.delete("/topics/{content_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_topic_content(content_id: EntityId, service: ServiceDep) -> Response:
    service.delete_topic_content(content_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/topics/{content_id}/sections",
    response_model=ContentSection,
    status_code=status.HTTP_201_CREATED,
)
def add_section(
    content_id: EntityId, payload: ContentSectionCreate, service: ServiceDep
) -> ContentSection:
    return service.add_section(content_id, payload)


@router.put("/sections/{section_id}", response_model=ContentSection)
def update_section(
    section_id: EntityId, payload: ContentSectionUpdate, service: ServiceDep
) -> ContentSection:
    return service.update_section(section_id, payload)


@router.delete("/sections/{section_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_section(section_id: EntityId, service: ServiceDep) -> Response:
    service.delete_section(section_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/topics/{content_id}/sections/reorder", status_code=status.HTTP_204_NO_CONTENT)
def reorder_sections(content_id: EntityId, payload: list[str], service: ServiceDep) -> Response:
    service.reorder_sections(content_id, payload)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ----------------------------------------------------------------- objectives
@router.get("/packages/{package_id}/objectives", response_model=list[ContentObjective])
def list_objectives(
    package_id: EntityId,
    service: ServiceDep,
    topic_id: Annotated[str | None, Query(pattern=r"^[0-9a-f]{32}$")] = None,
) -> list[ContentObjective]:
    return service.list_objectives(package_id, topic_id)


@router.get("/packages/{package_id}/objectives/comparison", response_model=ObjectiveComparison)
def compare_objectives(
    package_id: EntityId,
    service: ServiceDep,
    topic_id: Annotated[str, Query(pattern=r"^[0-9a-f]{32}$")],
) -> ObjectiveComparison:
    return service.compare_objectives(package_id, topic_id)


@router.post(
    "/packages/{package_id}/objectives",
    response_model=ContentObjective,
    status_code=status.HTTP_201_CREATED,
)
def add_objective(
    package_id: EntityId, payload: ContentObjectiveCreate, service: ServiceDep
) -> ContentObjective:
    return service.add_objective(package_id, payload)


@router.put("/objectives/{objective_id}", response_model=ContentObjective)
def update_objective(
    objective_id: EntityId, payload: ContentObjectiveUpdate, service: ServiceDep
) -> ContentObjective:
    return service.update_objective(objective_id, payload)


@router.delete("/objectives/{objective_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_objective(objective_id: EntityId, service: ServiceDep) -> Response:
    service.delete_objective(objective_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------- examples
@router.get("/packages/{package_id}/examples", response_model=list[ContentExample])
def list_examples(
    package_id: EntityId,
    service: ServiceDep,
    topic_id: Annotated[str | None, Query(pattern=r"^[0-9a-f]{32}$")] = None,
) -> list[ContentExample]:
    return service.list_examples(package_id, topic_id)


@router.post(
    "/packages/{package_id}/examples",
    response_model=ContentExample,
    status_code=status.HTTP_201_CREATED,
)
def add_example(
    package_id: EntityId, payload: ContentExampleCreate, service: ServiceDep
) -> ContentExample:
    return service.add_example(package_id, payload)


@router.put("/examples/{example_id}", response_model=ContentExample)
def update_example(
    example_id: EntityId, payload: ContentExampleUpdate, service: ServiceDep
) -> ContentExample:
    return service.update_example(example_id, payload)


@router.delete("/examples/{example_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_example(example_id: EntityId, service: ServiceDep) -> Response:
    service.delete_example(example_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ----------------------------------------------------------------- activities
@router.get("/packages/{package_id}/activities", response_model=list[ContentActivity])
def list_activities(
    package_id: EntityId,
    service: ServiceDep,
    session_id: Annotated[str | None, Query(pattern=r"^[0-9a-f]{32}$")] = None,
) -> list[ContentActivity]:
    return service.list_activities(package_id, session_id)


@router.post(
    "/packages/{package_id}/activities",
    response_model=ContentActivity,
    status_code=status.HTTP_201_CREATED,
)
def add_activity(
    package_id: EntityId, payload: ContentActivityCreate, service: ServiceDep
) -> ContentActivity:
    return service.add_activity(package_id, payload)


@router.put("/activities/{activity_id}", response_model=ContentActivity)
def update_activity(
    activity_id: EntityId, payload: ContentActivityUpdate, service: ServiceDep
) -> ContentActivity:
    return service.update_activity(activity_id, payload)


@router.delete("/activities/{activity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_activity(activity_id: EntityId, service: ServiceDep) -> Response:
    service.delete_activity(activity_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/packages/{package_id}/sessions/{session_id}/time-check", response_model=ActivityTimeCheck
)
def activity_time_check(
    package_id: EntityId, session_id: EntityId, service: ServiceDep
) -> ActivityTimeCheck:
    return service.activity_time_check(package_id, session_id)


# ----------------------------------------------------------------- assessment
@router.get("/packages/{package_id}/questions", response_model=AssessmentQuestionList)
def list_questions(
    package_id: EntityId,
    service: ServiceDep,
    session_id: Annotated[str | None, Query(pattern=r"^[0-9a-f]{32}$")] = None,
    learner_only: Annotated[bool, Query()] = False,
) -> AssessmentQuestionList:
    return service.list_questions(package_id, session_id=session_id, learner_only=learner_only)


@router.post(
    "/packages/{package_id}/questions",
    response_model=AssessmentQuestion,
    status_code=status.HTTP_201_CREATED,
)
def add_question(
    package_id: EntityId, payload: AssessmentQuestionCreate, service: ServiceDep
) -> AssessmentQuestion:
    return service.add_question(package_id, payload)


@router.put("/questions/{question_id}", response_model=AssessmentQuestion)
def update_question(
    question_id: EntityId, payload: AssessmentQuestionUpdate, service: ServiceDep
) -> AssessmentQuestion:
    return service.update_question(question_id, payload)


@router.delete("/questions/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_question(question_id: EntityId, service: ServiceDep) -> Response:
    service.delete_question(question_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# -------------------------------------------------------------- trainer guide
@router.get("/packages/{package_id}/trainer-guides", response_model=list[TrainerGuide])
def list_guides(package_id: EntityId, service: ServiceDep) -> list[TrainerGuide]:
    return service.list_guides(package_id)


@router.get(
    "/packages/{package_id}/sessions/{session_id}/trainer-guide",
    response_model=TrainerGuide,
)
def get_guide(package_id: EntityId, session_id: EntityId, service: ServiceDep) -> TrainerGuide:
    return service.get_guide(package_id, session_id)


@router.put(
    "/packages/{package_id}/sessions/{session_id}/trainer-guide",
    response_model=TrainerGuide,
)
def save_guide(
    package_id: EntityId,
    session_id: EntityId,
    payload: TrainerGuideUpdate,
    service: ServiceDep,
) -> TrainerGuide:
    return service.save_guide(package_id, session_id, payload)


# ----------------------------------------------------------- learner material
@router.get("/packages/{package_id}/learner-materials", response_model=list[LearnerMaterial])
def list_materials(package_id: EntityId, service: ServiceDep) -> list[LearnerMaterial]:
    return service.list_materials(package_id)


@router.get(
    "/packages/{package_id}/sessions/{session_id}/learner-material",
    response_model=LearnerMaterial,
)
def get_material(
    package_id: EntityId, session_id: EntityId, service: ServiceDep
) -> LearnerMaterial:
    return service.get_material(package_id, session_id)


@router.put(
    "/packages/{package_id}/sessions/{session_id}/learner-material",
    response_model=LearnerMaterial,
)
def save_material(
    package_id: EntityId,
    session_id: EntityId,
    payload: LearnerMaterialUpdate,
    service: ServiceDep,
) -> LearnerMaterial:
    return service.save_material(package_id, session_id, payload)


@router.get(
    "/packages/{package_id}/sessions/{session_id}/learner-export",
    response_model=LearnerExport,
)
def learner_export(
    package_id: EntityId, session_id: EntityId, service: ServiceDep
) -> LearnerExport:
    return service.learner_export(package_id, session_id)


# ----------------------------------------------------------------- references
@router.get("/packages/{package_id}/references", response_model=ContentReferenceList)
def list_references(
    package_id: EntityId,
    service: ServiceDep,
    topic_id: Annotated[str | None, Query(pattern=r"^[0-9a-f]{32}$")] = None,
) -> ContentReferenceList:
    return service.list_references(package_id, topic_id)


@router.post(
    "/packages/{package_id}/references",
    response_model=ContentReference,
    status_code=status.HTTP_201_CREATED,
)
def add_reference(
    package_id: EntityId, payload: ContentReferenceCreate, service: ServiceDep
) -> ContentReference:
    return service.add_reference(package_id, payload)


@router.put("/references/{reference_id}", response_model=ContentReference)
def update_reference(
    reference_id: EntityId, payload: ContentReferenceUpdate, service: ServiceDep
) -> ContentReference:
    return service.update_reference(reference_id, payload)


@router.delete("/references/{reference_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_reference(reference_id: EntityId, service: ServiceDep) -> Response:
    service.delete_reference(reference_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# -------------------------------------------------------------------- quality
@router.post("/packages/{package_id}/validate", response_model=QualityReport)
def validate_package(package_id: EntityId, service: ServiceDep) -> QualityReport:
    return service.run_quality(package_id)


@router.get("/packages/{package_id}/quality", response_model=QualityReport)
def quality_report(package_id: EntityId, service: ServiceDep) -> QualityReport:
    return service.quality_report(package_id)


@router.post("/quality/{finding_id}/resolve", response_model=QualityReport)
def resolve_finding(
    finding_id: EntityId, payload: QualityResolveRequest, service: ServiceDep
) -> QualityReport:
    return service.resolve_finding(finding_id, payload)


# ------------------------------------------------------------------- versions
@router.get("/packages/{package_id}/versions", response_model=ContentVersionList)
def list_versions(package_id: EntityId, service: ServiceDep) -> ContentVersionList:
    return service.list_versions(package_id)


@router.get("/packages/{package_id}/versions/compare", response_model=VersionComparison)
def compare_versions(
    package_id: EntityId,
    service: ServiceDep,
    from_version: Annotated[int, Query(ge=1)],
    to_version: Annotated[int, Query(ge=1)],
) -> VersionComparison:
    return service.compare_versions(package_id, from_version, to_version)


@router.post("/packages/{package_id}/versions/{version}/restore", response_model=ContentVersion)
def restore_version(
    package_id: EntityId, version: Annotated[int, Path(ge=1)], service: ServiceDep
) -> ContentVersion:
    return service.restore_version(package_id, version)


# ------------------------------------------------------------------- approval
@router.post("/packages/{package_id}/approve", response_model=ContentApproval)
def approve_package(
    package_id: EntityId, payload: ApprovalRequest, service: ServiceDep
) -> ContentApproval:
    return service.approve(package_id, payload)


@router.get("/packages/{package_id}/approvals", response_model=list[ContentApproval])
def list_approvals(package_id: EntityId, service: ServiceDep) -> list[ContentApproval]:
    return service.list_approvals(package_id)


@router.get("/packages/{package_id}/comments", response_model=list[ReviewComment])
def list_comments(package_id: EntityId, service: ServiceDep) -> list[ReviewComment]:
    return service.list_comments(package_id)


@router.post(
    "/packages/{package_id}/comments",
    response_model=ReviewComment,
    status_code=status.HTTP_201_CREATED,
)
def add_comment(
    package_id: EntityId, payload: ReviewCommentCreate, service: ServiceDep
) -> ReviewComment:
    return service.add_comment(package_id, payload)


@router.post("/comments/{comment_id}/resolve", response_model=ReviewComment)
def resolve_comment(comment_id: EntityId, service: ServiceDep) -> ReviewComment:
    return service.resolve_comment(comment_id, True)


# ----------------------------------------------------------------- generation
@router.post(
    "/packages/{package_id}/generate",
    response_model=GenerationJob,
    status_code=status.HTTP_202_ACCEPTED,
)
async def start_generation(
    package_id: EntityId, payload: GenerationStartRequest, service: ServiceDep
) -> GenerationJob:
    return service.start_generation(package_id, payload)


@router.get("/packages/{package_id}/jobs", response_model=list[GenerationJob])
def list_jobs(
    package_id: EntityId,
    service: ServiceDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[GenerationJob]:
    return service.list_jobs(package_id, limit)


@router.get("/jobs/{job_id}", response_model=GenerationJob)
def get_job(job_id: EntityId, service: ServiceDep) -> GenerationJob:
    return service.get_job(job_id)


@router.post("/jobs/{job_id}/cancel", response_model=GenerationJob)
def cancel_job(job_id: EntityId, service: ServiceDep) -> GenerationJob:
    return service.cancel_job(job_id)
