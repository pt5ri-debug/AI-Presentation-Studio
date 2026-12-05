"""Slide planning engine.

Reads the approved plan structure and the Phase 4 content package and produces a
reviewable slide plan: which layout each slide uses, what it says, and which
trainer notes belong to it. The plan is deterministic, preserves every topic, and
reports when a requested slide budget cannot be met without deleting content.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.domain.schemas.content import (
    AssessmentQuestion,
    ContentActivity,
    ContentExample,
    ContentObjective,
    ContentPackage,
    ContentReference,
    ContentSection,
    TopicContent,
    TrainerGuide,
)
from app.domain.schemas.presentation import (
    CardSpec,
    ColumnSpec,
    DiagramSpec,
    PresentationScope,
    SlideBody,
    SlidePlan,
    SlidePlanItem,
    TableSpec,
)
from app.domain.schemas.training_plan import Topic, TrainingPlanDetail
from app.presentation import charts, diagrams
from app.presentation.layouts import get_layout
from app.presentation.typography import (
    detect_direction,
    normalise_whitespace,
    split_bullets,
)

DEFAULT_BODY_WIDTH = 12.3
DEFAULT_BODY_HEIGHT = 3.75
DEFAULT_BODY_SIZE = 17
MAX_BULLETS = 6


@dataclass
class PlanInputs:
    plan: TrainingPlanDetail
    package: ContentPackage | None
    contents: dict[str, TopicContent] = field(default_factory=dict)
    sections: dict[str, list[ContentSection]] = field(default_factory=dict)
    objectives: list[ContentObjective] = field(default_factory=list)
    examples: list[ContentExample] = field(default_factory=list)
    activities: list[ContentActivity] = field(default_factory=list)
    questions: list[AssessmentQuestion] = field(default_factory=list)
    guides: dict[str, TrainerGuide] = field(default_factory=dict)
    references: list[ContentReference] = field(default_factory=list)
    scope: PresentationScope = "program"
    scope_id: str | None = None
    language: str = "en"
    target_slide_count: int | None = None
    include_notes: bool = True
    depth: str = "standard"
    audience: str = ""
    visual_style: str = "clean"


def build_plan(inputs: PlanInputs) -> SlidePlan:
    plan = inputs.plan
    language = inputs.language
    direction = _direction(plan, language)
    slides: list[SlidePlanItem] = []
    warnings: list[str] = []

    days = _selected_days(plan, inputs.scope, inputs.scope_id)
    sessions = [session for day in days for session in day.sessions]
    if inputs.scope == "session" and inputs.scope_id:
        sessions = [session for session in sessions if session.id == inputs.scope_id]
    if inputs.scope == "topic" and inputs.scope_id:
        sessions = [
            session
            for session in sessions
            if any(topic.id == inputs.scope_id for topic in _flatten(session.topics))
        ]

    if not sessions:
        warnings.append("The selected scope contains no sessions to present.")

    if inputs.scope == "program":
        slides.append(
            SlidePlanItem(
                layout="title",
                title=plan.title,
                subtitle=_subtitle(plan, inputs.audience),
                source_kind="plan",
                source_id=plan.id,
                notes=_program_notes(inputs) if inputs.include_notes else "",
            )
        )
        slides.append(_overview_slide(plan, sessions, inputs))

    for day in days:
        day_sessions = [session for session in day.sessions if session in sessions]
        if not day_sessions:
            continue
        if inputs.scope in {"program", "day"}:
            slides.append(
                SlidePlanItem(
                    layout="section_divider",
                    title=f"Day {day.day_number}",
                    subtitle=day.objectives or _day_session_titles(day_sessions),
                    source_kind="day",
                    source_id=day.id,
                    notes=_guide_notes(inputs, day_sessions, "opening")
                    if inputs.include_notes
                    else "",
                )
            )
            slides.append(_agenda_slide(day, day_sessions, inputs))

        for session in day_sessions:
            topics = _selected_topics(session.topics, inputs.scope, inputs.scope_id)
            if inputs.scope in {"program", "day", "session"}:
                slides.append(
                    SlidePlanItem(
                        layout="section_divider",
                        title=session.title,
                        subtitle=_session_times(session),
                        source_kind="session",
                        source_id=session.id,
                        notes=_guide_notes(inputs, [session], "opening")
                        if inputs.include_notes
                        else "",
                    )
                )
            objective_items = _session_objectives(inputs, session)
            if objective_items:
                slides.extend(
                    _bullets_slides(
                        "objectives",
                        "Learning objectives",
                        objective_items,
                        notes=_guide_notes(inputs, [session], "key_points")
                        if inputs.include_notes
                        else "",
                        source_kind="session",
                        source_id=session.id,
                    )
                )
            for topic in topics:
                slides.extend(_topic_slides(inputs, session, topic, warnings, direction))
            slides.extend(_session_activity_slides(inputs, session))
            slides.extend(_session_question_slides(inputs, session))
            if inputs.scope in {"program", "day", "session"}:
                takeaways = _session_takeaways(inputs, session)
                if takeaways:
                    slides.extend(
                        _bullets_slides(
                            "summary",
                            "Session summary",
                            takeaways,
                            notes=_guide_notes(inputs, [session], "closing")
                            if inputs.include_notes
                            else "",
                            source_kind="session",
                            source_id=session.id,
                        )
                    )

    if inputs.scope == "program":
        slides.extend(_reference_slides(inputs))
        slides.append(
            SlidePlanItem(
                layout="closing",
                title="Thank you",
                subtitle=plan.title,
                source_kind="plan",
                source_id=plan.id,
                notes=_program_notes(inputs) if inputs.include_notes else "",
            )
        )

    if inputs.target_slide_count:
        slides, budget_warnings = _fit_budget(slides, inputs.target_slide_count)
        warnings.extend(budget_warnings)

    slides = _drop_empty(slides)
    return SlidePlan(
        presentation_id="",
        scope=inputs.scope,
        scope_id=inputs.scope_id,
        language=language,  # type: ignore[arg-type]
        direction=direction,  # type: ignore[arg-type]
        target_slide_count=inputs.target_slide_count,
        estimated_slide_count=len(slides),
        slides=slides,
        warnings=warnings,
        coverage=_coverage(inputs, sessions, slides),
    )


# --------------------------------------------------------------------- helpers
def _direction(plan: TrainingPlanDetail, language: str) -> str:
    if language == "ar":
        return "rtl"
    if language == "en":
        return "ltr"
    return detect_direction(f"{plan.title} {plan.description}", language)


def _subtitle(plan: TrainingPlanDetail, audience: str) -> str:
    parts = [plan.main_subject or plan.title]
    if audience:
        parts.append(audience)
    if plan.total_training_days:
        parts.append(f"{plan.total_training_days} day(s)")
    return " · ".join(part for part in parts if part)


def _selected_days(plan: TrainingPlanDetail, scope: str, scope_id: str | None):
    if scope == "day" and scope_id:
        return [day for day in plan.days if day.id == scope_id]
    if scope == "session" and scope_id:
        return [day for day in plan.days if any(s.id == scope_id for s in day.sessions)]
    if scope == "topic" and scope_id:
        return [
            day
            for day in plan.days
            if any(
                any(topic.id == scope_id for topic in _flatten(session.topics))
                for session in day.sessions
            )
        ]
    return list(plan.days)


def _selected_topics(topics: list[Topic], scope: str, scope_id: str | None) -> list[Topic]:
    if scope == "topic" and scope_id:
        return [topic for topic in _flatten(topics) if topic.id == scope_id]
    return _flatten(topics)


def _flatten(topics: list[Topic], depth: int = 0) -> list[Topic]:
    result: list[Topic] = []
    for topic in topics:
        result.append(topic)
        if depth < 5:
            result.extend(_flatten(topic.children, depth + 1))
    return result


def _day_session_titles(sessions) -> str:
    return " · ".join(session.title for session in sessions)


def _session_times(session) -> str:
    return f"{session.start_time}–{session.end_time} · {session.duration_minutes} min"


def _overview_slide(plan, sessions, inputs: PlanInputs) -> SlidePlanItem:
    bullets = [
        f"{len(plan.days)} training day(s)",
        f"{len(sessions)} session(s)",
    ]
    if plan.expected_outcomes:
        bullets.extend(_paragraphs(plan.expected_outcomes)[:3])
    if inputs.audience:
        bullets.append(f"Audience: {inputs.audience}")
    return SlidePlanItem(
        layout="course_overview",
        title="Course overview",
        subtitle=plan.main_subject,
        body=SlideBody(bullets=bullets[:6]),
        source_kind="plan",
        source_id=plan.id,
        notes=_program_notes(inputs) if inputs.include_notes else "",
    )


def _agenda_slide(day, sessions, inputs: PlanInputs) -> SlidePlanItem:
    bullets = [
        f"{session.start_time} — {session.title} ({session.duration_minutes} min)"
        for session in sessions
    ]
    return SlidePlanItem(
        layout="agenda",
        title=f"Agenda — Day {day.day_number}",
        body=SlideBody(bullets=bullets[:8]),
        source_kind="day",
        source_id=day.id,
        notes=_guide_notes(inputs, sessions, "time_management") if inputs.include_notes else "",
    )


def _session_objectives(inputs: PlanInputs, session) -> list[str]:
    topic_ids = {topic.id for topic in _flatten(session.topics)}
    from_content = [
        objective.description for objective in inputs.objectives if objective.topic_id in topic_ids
    ]
    if from_content:
        return from_content
    return [
        objective.description
        for topic in _flatten(session.topics)
        for objective in topic.objectives
    ]


def _topic_slides(
    inputs: PlanInputs, session, topic: Topic, warnings: list[str], direction: str
) -> list[SlidePlanItem]:
    content = inputs.contents.get(topic.id)
    slides: list[SlidePlanItem] = []
    notes = _topic_notes(inputs, session, topic) if inputs.include_notes else ""
    source = {"source_kind": "topic", "source_id": topic.id}

    title = content.title if content else topic.title
    intro = (content.introduction if content else "") or topic.description
    key_concepts = list(content.key_concepts) if content else []
    explanation = content.detailed_explanation if content else ""
    procedures = list(content.procedures) if content else []
    mistakes = list(content.common_mistakes) if content else []
    practices = list(content.best_practices) if content else []
    takeaways = list(content.key_takeaways) if content else []
    summary = content.summary if content else ""

    intro_bullets = key_concepts[:4] or _paragraphs(intro)[:4]
    if intro_bullets:
        slides.append(
            SlidePlanItem(
                layout="topic_intro",
                title=title,
                subtitle=_shorten(intro, 120) if intro else "",
                body=SlideBody(
                    bullets=intro_bullets, note=_shorten(intro, 400) if not key_concepts else ""
                ),
                notes=notes,
                **source,
            )
        )

    explanation_bullets = _paragraphs(explanation)
    if explanation_bullets:
        slides.extend(_bullets_slides("concept", title, explanation_bullets, notes=notes, **source))

    if procedures:
        slides.append(
            SlidePlanItem(
                layout="process_flow",
                title=f"{title} — process",
                body=SlideBody(
                    steps=procedures[:8],
                    diagram=diagrams.flow_from_steps(procedures[:8], direction),
                ),
                notes=notes,
                **source,
            )
        )
        if len(procedures) > 8:
            slides.extend(
                _bullets_slides(
                    "procedure",
                    f"{title} — procedure",
                    [f"{index}. {step}" for index, step in enumerate(procedures, start=1)],
                    notes=notes,
                    **source,
                )
            )

    if mistakes and practices:
        slides.append(
            SlidePlanItem(
                layout="two_column",
                title=f"{title} — mistakes and best practice",
                body=SlideBody(
                    columns=[
                        ColumnSpec(heading="Common mistakes", items=mistakes[:5]),
                        ColumnSpec(heading="Best practice", items=practices[:5]),
                    ]
                ),
                notes=notes,
                **source,
            )
        )
    elif practices:
        slides.append(
            SlidePlanItem(
                layout="cards",
                title=f"{title} — best practice",
                body=SlideBody(
                    cards=[
                        CardSpec(title=f"Practice {index}", text=item[:200])
                        for index, item in enumerate(practices[:4], start=1)
                    ]
                ),
                notes=notes,
                **source,
            )
        )
    elif mistakes:
        slides.extend(
            _bullets_slides(
                "concept", f"{title} — common mistakes", mistakes, notes=notes, **source
            )
        )

    if topic.children:
        slides.append(
            SlidePlanItem(
                layout="hierarchy",
                title=f"{title} — structure",
                body=SlideBody(
                    diagram=DiagramSpec(
                        kind="hierarchy",
                        nodes=[
                            {"id": "root", "label": title[:120], "group": "0"},
                            *[
                                {
                                    "id": f"child-{index}",
                                    "label": child.title[:120],
                                    "group": "1",
                                }
                                for index, child in enumerate(topic.children[:6])
                            ],
                        ],
                        edges=[
                            {"source": "root", "target": f"child-{index}"}
                            for index in range(len(topic.children[:6]))
                        ],
                        direction=direction,  # type: ignore[arg-type]
                    )
                ),
                notes=notes,
                **source,
            )
        )

    table = _topic_table(inputs, topic, content)
    if table is not None:
        chart = charts.table_to_chart(table, "column")
        if chart is not None and not charts.validate_chart(chart):
            slides.append(
                SlidePlanItem(
                    layout="chart",
                    title=f"{title} — data",
                    body=SlideBody(chart=chart),
                    notes=notes,
                    **source,
                )
            )
        for chunk in _split_table(table):
            slides.append(
                SlidePlanItem(
                    layout="table",
                    title=f"{title} — table" if chunk is table else f"{title} — table (cont.)",
                    body=SlideBody(table=chunk),
                    notes=notes,
                    **source,
                )
            )

    for example in [item for item in inputs.examples if item.topic_id == topic.id]:
        slides.append(
            SlidePlanItem(
                layout="case_study",
                title=example.title,
                body=SlideBody(
                    bullets=_paragraphs(example.description)[:5],
                    quote=_shorten(example.description, 300),
                ),
                notes=notes,
                **source,
            )
        )

    if takeaways:
        slides.extend(
            _bullets_slides(
                "takeaways", f"{title} — key takeaways", takeaways, notes=notes, **source
            )
        )
    if summary and summary not in explanation:
        slides.extend(
            _bullets_slides(
                "summary", f"{title} — summary", _paragraphs(summary), notes=notes, **source
            )
        )
    if not slides:
        warnings.append(f"Topic '{title}' has no approved content; only the title is planned.")
        slides.append(
            SlidePlanItem(
                layout="concept",
                title=title,
                body=SlideBody(
                    bullets=[_shorten(topic.description, 200)] if topic.description else []
                ),
                notes=notes,
                **source,
            )
        )
    return slides


def _topic_table(inputs: PlanInputs, topic: Topic, content: TopicContent | None):
    texts = [section.body for section in inputs.sections.get(topic.id, [])]
    if content:
        texts.extend([content.detailed_explanation, content.summary])
    for text in texts:
        if text and "|" in text:
            table = charts.parse_markdown_table(text)
            if table is not None:
                return table
    return None


def _split_table(table: TableSpec) -> list[TableSpec]:
    from app.presentation.tables import split_table

    return split_table(table, 8)


def _session_activity_slides(inputs: PlanInputs, session) -> list[SlidePlanItem]:
    slides: list[SlidePlanItem] = []
    for activity in [item for item in inputs.activities if item.session_id == session.id]:
        layout = "group_activity" if activity.format == "group" else "exercise"
        steps = _paragraphs(activity.instructions)[:8]
        if activity.format == "group":
            body = SlideBody(
                cards=[
                    CardSpec(title=f"Step {index}", text=step[:200])
                    for index, step in enumerate(steps[:4], start=1)
                ],
                note=activity.expected_output or activity.purpose,
            )
        else:
            body = SlideBody(steps=steps, note=activity.expected_output or activity.purpose)
        slides.append(
            SlidePlanItem(
                layout=layout,
                title=activity.title,
                subtitle=f"{activity.duration_minutes} min · {activity.kind.replace('_', ' ')}",
                body=body,
                notes=activity.trainer_instructions if inputs.include_notes else "",
                source_kind="activity",
                source_id=activity.id,
            )
        )
    return slides


def _session_question_slides(inputs: PlanInputs, session) -> list[SlidePlanItem]:
    slides: list[SlidePlanItem] = []
    session_topic_ids = {topic.id for topic in _flatten(session.topics)}
    questions = [
        question
        for question in inputs.questions
        if question.session_id == session.id
        or (question.topic_id is not None and question.topic_id in session_topic_ids)
    ]
    for question in questions:
        options = [f"{index}. {option.text}" for index, option in enumerate(question.options, 1)]
        if not options:
            options = ["Answer in the trainer notes."]
        notes = ""
        if inputs.include_notes:
            notes = "\n".join(
                part for part in (question.correct_answer, question.explanation) if part
            )
        slides.append(
            SlidePlanItem(
                layout="quiz" if question.kind != "final_assessment" else "assessment",
                title=question.text,
                body=SlideBody(
                    bullets=options, answer=question.correct_answer, note=question.explanation
                ),
                notes=notes,
                source_kind="question",
                source_id=question.id,
            )
        )
    return slides


def _session_takeaways(inputs: PlanInputs, session) -> list[str]:
    items: list[str] = []
    for topic in _flatten(session.topics):
        content = inputs.contents.get(topic.id)
        if content:
            items.extend(content.key_takeaways)
    if not items:
        for topic in _flatten(session.topics):
            content = inputs.contents.get(topic.id)
            if content and content.summary:
                items.append(_shorten(content.summary, 160))
    return items[:12]


def _reference_slides(inputs: PlanInputs) -> list[SlidePlanItem]:
    if not inputs.references:
        return []
    bullets = []
    for reference in inputs.references[:12]:
        label = reference.title
        if reference.author:
            label = f"{reference.author} — {label}"
        if reference.publication_date:
            label = f"{label} ({reference.publication_date})"
        bullets.append(label)
    return [
        SlidePlanItem(
            layout="references",
            title="References",
            body=SlideBody(bullets=bullets),
            source_kind="plan",
            source_id=inputs.plan.id,
        )
    ]


def _bullets_slides(
    layout: str,
    title: str,
    bullets: list[str],
    *,
    notes: str = "",
    source_kind: str = "topic",
    source_id: str | None = None,
) -> list[SlidePlanItem]:
    clean = [normalise_whitespace(item) for item in bullets if normalise_whitespace(item)]
    if not clean:
        return []
    layout_def = get_layout(layout)
    groups = split_bullets(
        clean,
        DEFAULT_BODY_WIDTH,
        DEFAULT_BODY_HEIGHT,
        DEFAULT_BODY_SIZE,
        "ltr",
    )
    merged: list[list[str]] = []
    for group in groups:
        for start in range(0, len(group), layout_def.max_bullets):
            merged.append(group[start : start + layout_def.max_bullets])
    slides: list[SlidePlanItem] = []
    for index, group in enumerate(merged):
        slides.append(
            SlidePlanItem(
                layout=layout,  # type: ignore[arg-type]
                title=title if index == 0 else f"{title} (continued)",
                body=SlideBody(bullets=group),
                notes=notes if index == 0 else "",
                source_kind=source_kind,
                source_id=source_id,
            )
        )
    return slides


def _fit_budget(slides: list[SlidePlanItem], target: int) -> tuple[list[SlidePlanItem], list[str]]:
    warnings: list[str] = []
    if len(slides) <= target:
        return slides, warnings
    working = list(slides)
    mergeable = {"concept", "summary", "takeaways", "objectives"}
    changed = True
    while len(working) > target and changed:
        changed = False
        for index in range(len(working) - 1):
            first, second = working[index], working[index + 1]
            if (
                first.layout in mergeable
                and second.layout in mergeable
                and len(first.body.bullets) + len(second.body.bullets) <= MAX_BULLETS
            ):
                merged = first.model_copy(
                    update={
                        "body": first.body.model_copy(
                            update={"bullets": first.body.bullets + second.body.bullets}
                        ),
                        "notes": "\n".join(part for part in (first.notes, second.notes) if part),
                    }
                )
                working[index : index + 2] = [merged]
                changed = True
                break
    if len(working) > target:
        warnings.append(
            f"The plan has {len(working)} slides; the requested budget of {target} cannot be "
            "met without deleting approved content, so the larger plan is kept."
        )
    return working, warnings


def _drop_empty(slides: list[SlidePlanItem]) -> list[SlidePlanItem]:
    kept: list[SlidePlanItem] = []
    for slide in slides:
        body = slide.body
        if (
            not slide.title
            and not body.bullets
            and not body.cards
            and not body.columns
            and not body.steps
            and not body.table
            and not body.chart
            and not body.diagram
        ):
            continue
        kept.append(slide)
    return kept


def _coverage(inputs: PlanInputs, sessions, slides: list[SlidePlanItem]) -> dict[str, int]:
    covered_topics = {
        slide.source_id for slide in slides if slide.source_kind == "topic" and slide.source_id
    }
    topic_count = sum(len(_flatten(session.topics)) for session in sessions)
    return {
        "topics": topic_count,
        "topics_covered": len(covered_topics),
        "objectives": sum(
            1 for objective in inputs.objectives if objective.topic_id in covered_topics
        ),
        "examples": sum(1 for item in inputs.examples if item.topic_id in covered_topics),
        "activities": len(
            [item for item in inputs.activities if item.session_id in {s.id for s in sessions}]
        ),
        "questions": len(
            [item for item in inputs.questions if item.session_id in {s.id for s in sessions}]
        ),
        "tables": len([slide for slide in slides if slide.body.table]),
        "charts": len([slide for slide in slides if slide.body.chart]),
        "diagrams": len([slide for slide in slides if slide.body.diagram]),
        "slides": len(slides),
    }


def _paragraphs(text: str) -> list[str]:
    if not text:
        return []
    blocks = [block.strip() for block in re.split(r"\n{2,}", text) if block.strip()]
    if len(blocks) <= 1:
        blocks = [line.strip() for line in text.splitlines() if line.strip()]
    items: list[str] = []
    for block in blocks:
        for sentence in re.split(r"(?<=[.!?؟])\s+", block):
            sentence = normalise_whitespace(sentence)
            if sentence:
                items.append(sentence)
    return items


def _shorten(text: str, limit: int) -> str:
    clean = normalise_whitespace(text)
    if len(clean) <= limit:
        return clean
    return f"{clean[:limit].rsplit(' ', 1)[0]}…"


def _guide_notes(inputs: PlanInputs, sessions, attribute: str) -> str:
    parts: list[str] = []
    for session in sessions:
        guide = inputs.guides.get(session.id)
        if guide is None:
            continue
        value = getattr(guide, attribute, "")
        if isinstance(value, str) and value:
            parts.append(value)
        elif isinstance(value, list):
            parts.extend(str(item) for item in value if item)
    return "\n".join(parts)


def _topic_notes(inputs: PlanInputs, session, topic: Topic) -> str:
    guide = inputs.guides.get(session.id)
    parts: list[str] = []
    if guide is not None:
        parts.extend(guide.suggested_explanations[:2])
        parts.extend(guide.questions[:2])
        if guide.demonstration:
            parts.append(guide.demonstration)
    content = inputs.contents.get(topic.id)
    if content and content.discussion_questions:
        parts.extend(content.discussion_questions[:2])
    return "\n".join(part for part in parts if part)


def _program_notes(inputs: PlanInputs) -> str:
    guide_parts: list[str] = []
    for guide in inputs.guides.values():
        if guide.preparation:
            guide_parts.append(guide.preparation)
        if guide.closing:
            guide_parts.append(guide.closing)
    return "\n".join(dict.fromkeys(guide_parts))
