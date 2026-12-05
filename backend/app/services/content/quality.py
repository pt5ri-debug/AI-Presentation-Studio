"""Deterministic content validation.

The engine checks structure, alignment and separation rules that can be verified
mechanically. It never claims that content is technically or scientifically
correct; that stays a human responsibility.
"""

from __future__ import annotations

import re
import uuid
from typing import Any

from app.domain.repositories.content import ContentRepository
from app.domain.schemas.content import ContentPackage, QualityFinding, QualityReport
from app.services.content.context import PlanContext

WHITESPACE = re.compile(r"\s+")
MIN_REPEAT_LENGTH = 80
VAGUE_VERBS = (
    "understand",
    "know",
    "learn",
    "appreciate",
    "be aware",
    "become familiar",
    "be familiar",
)


def _norm(text: str) -> str:
    return WHITESPACE.sub(" ", text).strip().lower()


class ContentQualityEngine:
    def __init__(self, repo: ContentRepository) -> None:
        self.repo = repo

    def evaluate(
        self, package: ContentPackage, context: PlanContext
    ) -> tuple[str, list[dict[str, Any]]]:
        run_id = uuid.uuid4().hex
        findings: list[dict[str, Any]] = []

        def add(
            level: str,
            code: str,
            message: str,
            *,
            target_type: str = "package",
            target_id: str | None = None,
            reason: str = "",
            suggestion: str = "",
        ) -> None:
            findings.append(
                {
                    "level": level,
                    "code": code,
                    "message": message,
                    "target_type": target_type,
                    "target_id": target_id,
                    "reason": reason,
                    "suggestion": suggestion,
                }
            )

        topics = self.repo.list_topic_contents(package.id)
        by_topic = {content.topic_id: content for content in topics}
        objectives = self.repo.list_objectives(package.id)
        objectives_by_topic: dict[str, list[Any]] = {}
        for objective in objectives:
            objectives_by_topic.setdefault(objective.topic_id, []).append(objective)
        references = self.repo.list_references(package.id)
        references_by_topic: dict[str, list[Any]] = {}
        for reference in references:
            if reference.topic_id:
                references_by_topic.setdefault(reference.topic_id, []).append(reference)
        activities = self.repo.list_activities(package.id)
        questions = self.repo.list_questions(package.id)
        guides = {guide.session_id: guide for guide in self.repo.list_guides(package.id)}
        materials = {
            material.session_id: material for material in self.repo.list_materials(package.id)
        }

        all_topics = context.all_topics()
        if not all_topics:
            add(
                "error",
                "plan_has_no_topics",
                "The training plan has no topics, so no content can be validated.",
                reason="A content package needs at least one topic in its plan.",
                suggestion="Add topics to the training plan in Phase 2, then re-run validation.",
            )

        for topic in all_topics:
            content = by_topic.get(topic.id)
            if content is None:
                add(
                    "warning",
                    "topic_content_missing",
                    f"No content has been written for '{topic.title}'.",
                    target_type="topic",
                    target_id=topic.id,
                    reason="Every topic in the approved plan needs teaching content.",
                    suggestion="Generate content for this topic or write it manually.",
                )
                continue
            if not content.introduction.strip() or not content.detailed_explanation.strip():
                add(
                    "error",
                    "topic_content_incomplete",
                    f"'{content.title}' is missing an introduction or detailed explanation.",
                    target_type="topic_content",
                    target_id=content.id,
                    reason="Core explanatory sections are required before approval.",
                    suggestion="Complete the introduction and detailed explanation.",
                )
            if not objectives_by_topic.get(topic.id) and not topic.objectives:
                add(
                    "warning",
                    "topic_objectives_missing",
                    f"'{content.title}' has no measurable learning objectives.",
                    target_type="topic",
                    target_id=topic.id,
                    reason="Content must be traceable to measurable objectives.",
                    suggestion="Generate or add at least one measurable objective.",
                )
            if not references_by_topic.get(topic.id):
                add(
                    "suggestion",
                    "topic_references_missing",
                    f"'{content.title}' has no linked references.",
                    target_type="topic",
                    target_id=topic.id,
                    reason="Source traceability helps trainers verify claims.",
                    suggestion="Attach a verified reference or mark the topic as practice-only.",
                )

        for objective in objectives:
            text = objective.description.strip().lower()
            if any(text.startswith(verb) for verb in VAGUE_VERBS):
                add(
                    "warning",
                    "objective_not_measurable",
                    f"Objective '{objective.description[:60]}' uses a vague verb.",
                    target_type="objective",
                    target_id=objective.id,
                    reason="Vague verbs cannot be observed or assessed.",
                    suggestion="Rewrite it with an observable action such as identify, explain,"
                    " apply, analyze, evaluate or create.",
                )

        # Repetition: identical long introductions across topics.
        seen: dict[str, list[str]] = {}
        for content in topics:
            key = _norm(content.introduction)[:400]
            if len(key) >= MIN_REPEAT_LENGTH:
                seen.setdefault(key, []).append(content.title)
        for titles in seen.values():
            if len(titles) > 1:
                add(
                    "warning",
                    "repetition_detected",
                    "The same introduction is reused across topics: " + ", ".join(titles[:5]),
                    reason="Repeated explanations waste training time and hide topic differences.",
                    suggestion="Rewrite each introduction around its own topic.",
                )

        for session in context.all_sessions():
            if session.session_type == "break":
                continue
            session_activities = [a for a in activities if a.session_id == session.id]
            minutes = sum(a.duration_minutes for a in session_activities)
            if minutes > session.duration_minutes:
                add(
                    "error",
                    "session_activity_overallocated",
                    f"Activities for '{session.title}' need {minutes} minutes but the session"
                    f" lasts {session.duration_minutes}.",
                    target_type="session",
                    target_id=session.id,
                    reason="Over-allocated activity time cannot be delivered.",
                    suggestion="Shorten activities or ask the owner to extend the session.",
                )
            if (
                session.session_type
                in (
                    "practical_demonstration",
                    "workshop",
                    "case_study",
                )
                and not session_activities
            ):
                add(
                    "suggestion",
                    "activities_missing",
                    f"'{session.title}' is practical but has no activities.",
                    target_type="session",
                    target_id=session.id,
                    reason="Practical sessions need hands-on tasks.",
                    suggestion="Add an individual or group activity.",
                )
            guide = guides.get(session.id)
            if guide is None:
                add(
                    "warning",
                    "trainer_guide_missing",
                    f"'{session.title}' has no trainer guide.",
                    target_type="session",
                    target_id=session.id,
                    reason="Trainers need preparation and a delivery sequence.",
                    suggestion="Generate the trainer guide for this session.",
                )
            else:
                if not guide.preparation.strip() or not guide.sequence:
                    add(
                        "warning",
                        "trainer_guide_incomplete",
                        f"The trainer guide for '{session.title}' lacks preparation or a sequence.",
                        target_type="trainer_guide",
                        target_id=guide.id,
                        reason="A guide without preparation or timing cannot be followed.",
                        suggestion="Fill in the preparation notes and delivery sequence.",
                    )
                if guide.sequence_minutes > session.duration_minutes:
                    add(
                        "error",
                        "guide_time_overrun",
                        f"The trainer guide for '{session.title}' runs {guide.sequence_minutes}"
                        f" minutes against a {session.duration_minutes}-minute session.",
                        target_type="trainer_guide",
                        target_id=guide.id,
                        reason="The delivery sequence does not fit the approved duration.",
                        suggestion="Trim the sequence or request a longer session.",
                    )
            material = materials.get(session.id)
            if material is None:
                add(
                    "warning",
                    "learner_material_missing",
                    f"'{session.title}' has no learner material.",
                    target_type="session",
                    target_id=session.id,
                    reason="Learners need notes and exercises they can keep.",
                    suggestion="Generate learner material for this session.",
                )

        if not questions:
            add(
                "warning",
                "assessment_missing",
                "The package has no assessment questions.",
                reason="Training without assessment cannot show that objectives were met.",
                suggestion="Generate assessment items for the key sessions.",
            )
        for question in questions:
            if question.kind in ("multiple_choice", "true_false"):
                correct = [option for option in question.options if option.is_correct]
                if len(correct) != 1:
                    add(
                        "error",
                        "question_answer_invalid",
                        f"Question '{question.text[:60]}' does not have exactly one"
                        " correct option.",
                        target_type="question",
                        target_id=question.id,
                        reason=(
                            "A choice question with zero or several correct answers"
                            " is unmarkable."
                        ),
                        suggestion="Mark exactly one option as correct.",
                    )
            elif not question.correct_answer.strip() and not question.rubric:
                add(
                    "warning",
                    "open_question_no_criteria",
                    f"Question '{question.text[:60]}' has no answer or marking rubric.",
                    target_type="question",
                    target_id=question.id,
                    reason="Open questions need expected answers or criteria to mark fairly.",
                    suggestion="Add an expected answer or rubric criteria.",
                )

        for reference in references:
            if reference.verification_status in ("ai_generated", "unverified"):
                add(
                    "warning",
                    "reference_unverified",
                    f"Reference '{reference.title}' is not verified.",
                    target_type="reference",
                    target_id=reference.id,
                    reason="Unverified references may be inaccurate or invented.",
                    suggestion="Confirm the source, then mark it verified or user-provided.",
                )

        leak = False
        for material in materials.values():
            if material.include_answers:
                continue
            haystack = _norm(
                " ".join(
                    [
                        material.notes,
                        *material.summaries,
                        *material.definitions,
                        *material.examples,
                        *material.exercises,
                        *material.practice_questions,
                    ]
                )
            )
            for question in questions:
                answer = _norm(question.correct_answer)
                if len(answer) >= 4 and answer in haystack:
                    leak = True
                    add(
                        "error",
                        "learner_answer_leak",
                        f"Learner material for a session contains the answer to"
                        f" '{question.text[:60]}'.",
                        target_type="learner_material",
                        target_id=material.id,
                        reason="Learner handouts must not reveal answer keys.",
                        suggestion="Remove the answer or enable include_answers deliberately.",
                    )

        if all_topics and all(topic.id in by_topic for topic in all_topics):
            add(
                "passed",
                "topics_complete",
                "Every topic in the plan has content.",
            )
        if questions and not any(f["code"] == "question_answer_invalid" for f in findings):
            add("passed", "question_bank_valid", "Choice questions have one correct answer.")
        if not leak:
            add("passed", "answer_key_separated", "Learner material contains no answer keys.")
        if not any(f["code"] == "session_activity_overallocated" for f in findings):
            add("passed", "time_allocation_valid", "Activity time fits every session.")

        return run_id, findings

    def run(self, package: ContentPackage, context: PlanContext) -> QualityReport:
        run_id, findings = self.evaluate(package, context)
        self.repo.replace_quality(package.id, run_id, findings)
        return self.report(package.id, run_id)

    def report(self, package_id: str, run_id: str | None = None) -> QualityReport:
        findings: list[QualityFinding] = self.repo.list_quality(package_id, include_resolved=False)
        if run_id is not None:
            findings = [finding for finding in findings if finding.run_id == run_id]
        errors = sum(1 for finding in findings if finding.level == "error")
        warnings = sum(1 for finding in findings if finding.level == "warning")
        suggestions = sum(1 for finding in findings if finding.level == "suggestion")
        passed = sum(1 for finding in findings if finding.level == "passed")
        level = "error" if errors else "warning" if warnings else "valid"
        return QualityReport(
            package_id=package_id,
            run_id=run_id or (findings[0].run_id if findings else ""),
            level=level,
            findings=findings,
            error_count=errors,
            warning_count=warnings,
            suggestion_count=suggestions,
            passed_count=passed,
            blocking=errors > 0,
        )
