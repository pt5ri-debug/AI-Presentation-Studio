"""Deterministic presentation quality checks.

The engine inspects the stored editable model, not a rendered screenshot. That
means visual findings are measurements of the element boxes and typography, not
claims that PowerPoint rendered the slide correctly. Arabic spelling and factual
accuracy are never asserted as verified by these rules; they remain human or
AI-assisted review items.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

from app.domain.schemas.content import ContentPackage, ContentReference
from app.domain.schemas.presentation import (
    Asset,
    ChartSpec,
    ExportRecord,
    Presentation,
    Slide,
    TableSpec,
    Theme,
)
from app.domain.schemas.quality import GlossaryEntry, QualityCategory, QualityRules
from app.domain.schemas.training_plan import TrainingPlanDetail
from app.presentation.typography import text_height_in

ARABIC_RANGE = re.compile(r"[\u0600-\u06FF]")
LATIN_RANGE = re.compile(r"[A-Za-z]")
WHITESPACE = re.compile(r"\s+")
REPEATED_EN = re.compile(r"\b([A-Za-z][A-Za-z'-]*)\s+\1\b", re.IGNORECASE)
REPEATED_AR = re.compile(r"([\u0600-\u06FF]+)\s+\1")
DOUBLE_SPACE = re.compile(r"[ \t]{2,}")
SPACE_BEFORE_PUNCT = re.compile(r"\s+[.,;:!?]")
MISSING_SPACE_AFTER = re.compile(r"[.,;:!?][A-Za-z]")
URL = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
PLACEHOLDER = re.compile(
    r"\b(TODO|TBD|FIXME|XXX|Lorem ipsum|placeholder)\b|\{\{[^}]+\}\}|"
    r"\[(?:insert|add|todo|tbd)[^\]]*\]|\?{3,}",
    re.IGNORECASE,
)
NUMBER_UNIT = re.compile(r"\d(?:kg|mm|cm|km|ml|GB|MB|KB)\b")
CITATION_NUMERIC = re.compile(r"\[\d+\]")
CITATION_YEAR = re.compile(r"\((?:19|20)\d{2}\)")
MIN_IMAGE_DPI = 90.0

TEXT_LAYOUTS_SKIPPING_NOTES = {"title", "section_divider", "closing"}


@dataclass
class ReviewContext:
    presentation: Presentation
    slides: list[Slide]
    theme: Theme
    rules: QualityRules
    glossary: list[GlossaryEntry] = field(default_factory=list)
    assets: list[Asset] = field(default_factory=list)
    exports: list[ExportRecord] = field(default_factory=list)
    plan: TrainingPlanDetail | None = None
    package: ContentPackage | None = None
    references: list[ContentReference] = field(default_factory=list)
    export_files: dict[str, bool] = field(default_factory=dict)


@dataclass
class ReviewResult:
    findings: list[dict[str, Any]] = field(default_factory=list)
    checks_total: int = 0
    checks_passed: int = 0
    checks_failed: int = 0


class QualityEngine:
    def __init__(self) -> None:
        self.context: ReviewContext | None = None
        self.result = ReviewResult()
        self._seen: set[str] = set()
        self._slide_ids: set[str] = set()
        self._element_ids: set[str] = set()
        self._categories: set[str] = set()
        self._full = True

    def run(
        self,
        context: ReviewContext,
        *,
        categories: Iterable[QualityCategory] | None = None,
        slide_ids: Iterable[str] | None = None,
        element_ids: Iterable[str] | None = None,
        full: bool = True,
    ) -> ReviewResult:
        self.context = context
        self.result = ReviewResult()
        self._seen = set()
        self._slide_ids = set(slide_ids or [])
        self._element_ids = set(element_ids or [])
        self._categories = set(categories or [])
        self._full = full
        slides = context.slides
        if self._slide_ids:
            slides = [slide for slide in slides if slide.id in self._slide_ids]

        self._check("content", self._global_content)
        for slide in slides:
            self._check("content", lambda slide=slide: self._slide_content(slide))
            self._check("language", lambda slide=slide: self._slide_language(slide))
            self._check("visual", lambda slide=slide: self._slide_visual(slide))
            self._check("data", lambda slide=slide: self._slide_data(slide))
            self._check("notes", lambda slide=slide: self._slide_notes(slide))
            self._check("direction", lambda slide=slide: self._slide_direction(slide))
        if full:
            self._check("content", self._cross_slide_content)
        self._check("references", self._references)
        self._check("integrity", self._integrity)
        return self.result

    # ------------------------------------------------------------------ driver
    def _check(self, category: QualityCategory, fn) -> None:
        if self._categories and category not in self._categories:
            return
        before = len(self.result.findings)
        fn()
        self.result.checks_total += 1
        if len(self.result.findings) > before:
            self.result.checks_failed += 1
        else:
            self.result.checks_passed += 1

    def _add(
        self,
        code: str,
        category: QualityCategory,
        severity: str,
        title: str,
        *,
        slide: Slide | None = None,
        element_id: str | None = None,
        description: str = "",
        reason: str = "",
        recommendation: str = "",
        confidence: str = "verified",
        detection: str = "deterministic",
        source: str = "deterministic",
        key_suffix: str = "",
    ) -> None:
        if self.context is None:
            return
        if self._element_ids and (element_id is None or element_id not in self._element_ids):
            return
        fingerprint = self._fingerprint(
            code,
            slide.id if slide else None,
            element_id,
            key_suffix,
        )
        if fingerprint in self._seen:
            return
        self._seen.add(fingerprint)
        self.result.findings.append(
            {
                "code": code,
                "category": category,
                "severity": severity,
                "title": title,
                "description": description,
                "reason": reason,
                "recommendation": recommendation,
                "slide_id": slide.id if slide else None,
                "element_id": element_id,
                "fingerprint": fingerprint,
                "confidence": confidence,
                "detection_method": detection,
                "source": source,
            }
        )

    @staticmethod
    def _fingerprint(code: str, slide_id: str | None, element_id: str | None, suffix: str) -> str:
        raw = f"{code}|{slide_id or ''}|{element_id or ''}|{suffix}"
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()  # noqa: S324 - stable id only

    # ---------------------------------------------------------------- content
    def _global_content(self) -> None:
        assert self.context is not None
        ctx = self.context
        if not ctx.slides:
            self._add(
                "deck_empty",
                "content",
                "CRITICAL",
                "The presentation has no slides.",
                reason="A deck cannot be reviewed or approved without slides.",
                recommendation="Plan and generate the presentation, or add slides manually.",
            )
            return
        layouts = {slide.layout for slide in ctx.slides}
        if ctx.rules.require_objectives_slide and "objectives" not in layouts:
            self._add(
                "objectives_slide_missing",
                "content",
                "MAJOR",
                "The deck has no learning-objectives slide.",
                reason="Training decks must state what learners will be able to do.",
                recommendation="Add an 'objectives' slide with measurable outcomes.",
            )
        if ctx.rules.require_summary_slide and not layouts & {"summary", "takeaways", "closing"}:
            self._add(
                "summary_slide_missing",
                "content",
                "MAJOR",
                "The deck has no summary or takeaways slide.",
                reason="Learners need a closing recap of the key points.",
                recommendation="Add a summary or takeaways slide before the closing slide.",
            )
        if ctx.rules.require_references and "references" not in layouts:
            self._add(
                "references_slide_missing",
                "content",
                "MAJOR",
                "The deck has no references slide.",
                reason="Project rules require source traceability.",
                recommendation="Add a references slide and mark each source's verification status.",
            )
        if ctx.rules.require_exercises and not layouts & {"exercise", "group_activity", "quiz"}:
            self._add(
                "exercise_missing",
                "content",
                "MAJOR",
                "The deck has no exercise or activity slide.",
                reason="The project requires practical learner activity.",
                recommendation="Add an exercise or group activity slide.",
            )
        if ctx.rules.require_case_studies and "case_study" not in layouts:
            self._add(
                "case_study_missing",
                "content",
                "MINOR",
                "The deck has no case-study slide.",
                reason="The project requires at least one applied case study.",
                recommendation="Add a case-study slide with a scenario and expected output.",
            )
        if ctx.plan is not None:
            planned = self._plan_topics(ctx.plan)
            covered = {
                slide.source_id
                for slide in ctx.slides
                if slide.source_kind == "topic" and slide.source_id
            }
            for topic_id, topic_title in planned.items():
                if topic_id not in covered:
                    self._add(
                        "topic_not_covered",
                        "content",
                        "MAJOR",
                        f"Planned topic '{topic_title}' has no slide.",
                        reason="Every approved topic needs at least one slide in the deck.",
                        recommendation="Add or regenerate a slide for this topic.",
                        key_suffix=topic_id,
                    )

    def _slide_content(self, slide: Slide) -> None:
        assert self.context is not None
        rules = self.context.rules
        body = slide.body
        if not slide.title.strip() and slide.layout not in {"section_divider", "image_focus"}:
            self._add(
                "slide_title_missing",
                "content",
                "MINOR",
                "A slide has no title.",
                slide=slide,
                reason="Titles give the audience and reviewer a navigation anchor.",
                recommendation="Add a short descriptive title.",
            )
        if self._is_empty_slide(slide):
            self._add(
                "slide_empty",
                "content",
                "MAJOR",
                "A slide has no visible content.",
                slide=slide,
                reason="An empty slide wastes training time and usually signals a generation gap.",
                recommendation="Add content or delete the slide.",
            )
        bullets = [bullet for bullet in body.bullets if bullet.strip()]
        if len(bullets) > rules.max_bullets:
            self._add(
                "too_many_bullets",
                "content",
                "MINOR",
                f"A slide has {len(bullets)} bullets; the limit is {rules.max_bullets}.",
                slide=slide,
                reason="Dense bullet lists are hard to read during training.",
                recommendation="Split the slide or move detail into trainer notes.",
            )
        for index, bullet in enumerate(bullets):
            if len(bullet) > rules.max_chars_per_bullet:
                self._add(
                    "bullet_too_long",
                    "content",
                    "MINOR",
                    f"Bullet {index + 1} is {len(bullet)} characters long.",
                    slide=slide,
                    description=bullet[:120],
                    reason="Long bullets are read as paragraphs, not talking points.",
                    recommendation="Shorten the bullet and put the explanation in the notes.",
                    key_suffix=str(index),
                )
        total_chars = len(self._slide_text(slide))
        if total_chars > rules.max_text_chars_per_slide:
            self._add(
                "slide_text_dense",
                "content",
                "MINOR",
                f"A slide contains {total_chars} characters of text.",
                slide=slide,
                reason="Text-heavy slides reduce readability.",
                recommendation="Move detail into trainer notes or split the slide.",
            )
        for sentence in self._sentences(self._slide_text(slide)):
            if len(sentence.split()) > 45:
                self._add(
                    "sentence_too_long",
                    "content",
                    "SUGGESTION",
                    "A sentence is longer than 45 words.",
                    slide=slide,
                    description=sentence[:120],
                    reason="Long sentences are harder to follow in a live session.",
                    recommendation="Split the sentence into shorter statements.",
                    confidence="suggestion",
                )
                break

    def _cross_slide_content(self) -> None:
        assert self.context is not None
        titles: dict[str, list[Slide]] = {}
        for slide in self.context.slides:
            key = WHITESPACE.sub(" ", slide.title).strip().lower()
            if key:
                titles.setdefault(key, []).append(slide)
        for group in titles.values():
            if len(group) < 2:
                continue
            source_ids = {slide.source_id for slide in group}
            if len(source_ids) == 1 and None not in source_ids:
                continue
            bodies = {self._normalise(self._slide_text(slide)) for slide in group}
            self._add(
                "duplicate_slide_title",
                "content",
                "MINOR",
                f"The title '{group[0].title}' is used on {len(group)} slides.",
                slide=group[1],
                reason="Duplicate titles make navigation and review ambiguous.",
                recommendation="Give each slide a distinct title.",
                key_suffix=group[0].title,
            )
            if len(bodies) > 1:
                self._add(
                    "possible_contradiction",
                    "content",
                    "MINOR",
                    f"Slides sharing the title '{group[0].title}' have different content.",
                    slide=group[1],
                    reason="This can indicate contradictory explanations of the same concept.",
                    recommendation="Review both slides and align the explanation.",
                    confidence="probable",
                    key_suffix=group[0].title,
                )
        long_texts: dict[str, list[Slide]] = {}
        for slide in self.context.slides:
            text = self._normalise(self._slide_text(slide))
            if len(text) >= 120:
                long_texts.setdefault(text[:500], []).append(slide)
        for group in long_texts.values():
            if len(group) > 1:
                self._add(
                    "repeated_slide_content",
                    "content",
                    "MINOR",
                    f"The same long content appears on {len(group)} slides.",
                    slide=group[1],
                    reason="Repetition wastes time and hides the difference between topics.",
                    recommendation="Rewrite or remove the duplicate slide.",
                    key_suffix=group[0].id,
                )

    # --------------------------------------------------------------- language
    def _slide_language(self, slide: Slide) -> None:
        full_text = self._slide_text(slide)
        if (
            ARABIC_RANGE.search(full_text)
            and LATIN_RANGE.search(full_text)
            and slide.language != "mixed"
        ):
            self._add(
                "mixed_script_text",
                "language",
                "MINOR",
                "Arabic and Latin text are mixed on a single-language slide.",
                slide=slide,
                description=full_text[:160],
                reason=(
                    "Mixed scripts need explicit direction handling and a deliberate glossary."
                ),
                recommendation=(
                    "Mark the slide as mixed-language or move the Latin term into a glossary."
                ),
                key_suffix="slide",
            )
        for location, text, element_id in self._texts(slide):
            if not text.strip():
                continue
            self._language_text(slide, location, text, element_id)
        self._glossary(slide)

    def _language_text(
        self, slide: Slide, location: str, text: str, element_id: str | None
    ) -> None:
        suffix = f"{location}:{text[:40]}"
        arabic = bool(ARABIC_RANGE.search(text))
        for match in list(REPEATED_EN.finditer(text)) + list(REPEATED_AR.finditer(text)):
            self._add(
                "repeated_word",
                "language",
                "MINOR",
                f"Repeated word: '{match.group(0)}'.",
                slide=slide,
                element_id=element_id,
                description=text[:160],
                reason="Repeated words are usually typing errors.",
                recommendation=f"Remove one occurrence of '{match.group(1)}'.",
                key_suffix=f"{suffix}:{match.start()}",
            )
            break
        if DOUBLE_SPACE.search(text):
            self._add(
                "double_space",
                "language",
                "SUGGESTION",
                "Text contains repeated spaces.",
                slide=slide,
                element_id=element_id,
                description=text[:160],
                reason="Extra spaces create uneven spacing after export.",
                recommendation="Replace repeated spaces with a single space.",
                confidence="suggestion",
                key_suffix=suffix,
            )
        if SPACE_BEFORE_PUNCT.search(text):
            self._add(
                "space_before_punctuation",
                "language",
                "MINOR",
                "There is a space before punctuation.",
                slide=slide,
                element_id=element_id,
                description=text[:160],
                reason="This is a typographic error in both Arabic and English.",
                recommendation="Remove the space before the punctuation mark.",
                key_suffix=suffix,
            )
        if MISSING_SPACE_AFTER.search(text):
            self._add(
                "missing_space_after_punctuation",
                "language",
                "MINOR",
                "A sentence continues immediately after punctuation.",
                slide=slide,
                element_id=element_id,
                description=text[:160],
                reason="Missing spaces reduce readability and break text shaping.",
                recommendation="Add a space after the punctuation mark.",
                key_suffix=suffix,
            )
        if self._unbalanced(text):
            self._add(
                "unbalanced_brackets",
                "language",
                "MINOR",
                "Brackets or parentheses are not balanced.",
                slide=slide,
                element_id=element_id,
                description=text[:160],
                reason="Unbalanced brackets usually indicate an incomplete edit.",
                recommendation="Close the bracket or remove the stray character.",
                key_suffix=suffix,
            )
        placeholder = PLACEHOLDER.search(text)
        if placeholder:
            self._add(
                "placeholder_text",
                "language",
                "MAJOR",
                f"Unresolved placeholder: '{placeholder.group(0)}'.",
                slide=slide,
                element_id=element_id,
                description=text[:160],
                reason="Placeholder text must not reach a learner or an approved deck.",
                recommendation="Replace the placeholder with final content or remove it.",
                key_suffix=f"{suffix}:{placeholder.start()}",
            )
        if NUMBER_UNIT.search(text):
            self._add(
                "number_unit_spacing",
                "language",
                "SUGGESTION",
                "A number and its unit have no space.",
                slide=slide,
                element_id=element_id,
                description=text[:160],
                reason="A space between value and unit improves readability.",
                recommendation="Insert a space between the number and the unit.",
                confidence="suggestion",
                key_suffix=suffix,
            )
        if (
            location in {"title", "subtitle"}
            and not arabic
            and text[:1].isalpha()
            and text[:1].islower()
        ):
            self._add(
                "title_capitalisation",
                "language",
                "SUGGESTION",
                "An English title starts with a lowercase letter.",
                slide=slide,
                element_id=element_id,
                description=text[:160],
                reason="Consistent title capitalisation looks professional.",
                recommendation="Capitalise the first letter.",
                confidence="suggestion",
                key_suffix=suffix,
            )

    def _glossary(self, slide: Slide) -> None:
        assert self.context is not None
        for entry in self.context.glossary:
            if not entry.active or entry.source_term == entry.preferred_term:
                continue
            flags = 0 if entry.case_sensitive else re.IGNORECASE
            pattern = re.compile(re.escape(entry.source_term), flags)
            for location, text, element_id in self._texts(slide):
                if not pattern.search(text):
                    continue
                self._add(
                    "terminology_inconsistent",
                    "language",
                    "MINOR",
                    (
                        f"Use the glossary term '{entry.preferred_term}' instead of "
                        f"'{entry.source_term}'."
                    ),
                    slide=slide,
                    element_id=element_id,
                    description=text[:160],
                    reason=(
                        f"The project glossary defines '{entry.preferred_term}' "
                        "for this concept."
                    ),
                    recommendation=f"Replace '{entry.source_term}' with '{entry.preferred_term}'.",
                    key_suffix=f"{entry.id}:{location}",
                )
                break

    # ----------------------------------------------------------------- visual
    def _slide_visual(self, slide: Slide) -> None:
        assert self.context is not None
        ctx = self.context
        visible = [element for element in slide.elements if element.kind != "footer"]
        if not visible:
            self._add(
                "slide_visually_empty",
                "visual",
                "MAJOR",
                "A slide has no visible elements.",
                slide=slide,
                reason="The rendered slide would be blank.",
                recommendation="Add content or remove the slide.",
            )
        for element in slide.elements:
            self._element_bounds(slide, element)
            if element.kind == "text":
                self._element_text_visual(slide, element)
            elif element.kind == "image":
                self._element_image_visual(slide, element)
            elif element.kind == "table":
                self._element_table_visual(slide, element)
            elif element.kind == "diagram":
                self._element_diagram_visual(slide, element)
        self._overlaps(slide)
        if len(slide.elements) > ctx.rules.max_elements_per_slide:
            self._add(
                "slide_element_density",
                "visual",
                "MINOR",
                f"A slide has {len(slide.elements)} elements.",
                slide=slide,
                reason="Too many elements make a slide visually noisy.",
                recommendation="Group or remove decorative elements.",
            )
        self._slide_numbering(slide)

    def _element_bounds(self, slide: Slide, element) -> None:
        assert self.context is not None
        width = self.context.presentation.slide_width_in
        height = self.context.presentation.slide_height_in
        tolerance = self.context.rules.overlap_tolerance_in
        if (
            element.x < -tolerance
            or element.y < -tolerance
            or element.x + element.w > width + tolerance
            or element.y + element.h > height + tolerance
        ):
            self._add(
                "element_out_of_bounds",
                "visual",
                "MAJOR",
                f"A {element.kind} element extends outside the slide.",
                slide=slide,
                element_id=element.id,
                description=(
                    f"x={element.x:.2f}, y={element.y:.2f}, "
                    f"w={element.w:.2f}, h={element.h:.2f}"
                ),
                reason="Content outside the slide is clipped in PPTX and PDF exports.",
                recommendation="Move or resize the element inside the slide margins.",
            )

    def _element_text_visual(self, slide: Slide, element) -> None:
        assert self.context is not None
        payload = element.payload
        text = str(payload.get("text") or "")
        paragraphs = payload.get("paragraphs") or []
        if paragraphs:
            text = "\n".join(str(item) for item in paragraphs)
        if not text.strip():
            return
        size = float(payload.get("font_size") or self.context.rules.min_font_pt)
        direction = str(payload.get("direction") or slide.direction)
        if text_height_in(text, element.w, size, direction) > element.h + 0.05:
            self._add(
                "text_overflow",
                "visual",
                "MAJOR",
                "Text overflows its placeholder.",
                slide=slide,
                element_id=element.id,
                description=text[:160],
                reason="Overflowing text is clipped or spills into neighbouring content.",
                recommendation=(
                    "Shorten the text, reduce the font size, or enlarge the placeholder."
                ),
            )
        if size < self.context.rules.min_font_pt:
            self._add(
                "font_too_small",
                "visual",
                "MINOR",
                f"Text is {size:.1f} pt; the minimum is {self.context.rules.min_font_pt:.1f} pt.",
                slide=slide,
                element_id=element.id,
                description=text[:120],
                reason="Small text is unreadable from the back of a training room.",
                recommendation="Increase the font size or split the slide.",
            )
        color = str(payload.get("color") or "")
        background = self.context.theme.tokens.background
        if color and color.lower() != background.lower():
            ratio = _contrast_ratio(color, background)
            if ratio is not None and ratio < self.context.rules.min_contrast_ratio:
                self._add(
                    "low_contrast",
                    "visual",
                    "MINOR",
                    f"Text contrast is {ratio:.2f}:1 against the slide background.",
                    slide=slide,
                    element_id=element.id,
                    description=text[:120],
                    reason="Low contrast text is hard to read and fails accessibility guidance.",
                    recommendation="Use a darker text colour or a lighter background.",
                )

    def _element_image_visual(self, slide: Slide, element) -> None:
        assert self.context is not None
        payload = element.payload
        asset_id = str(payload.get("asset_id") or "")
        path = str(payload.get("path") or "")
        asset = next((item for item in self.context.assets if item.id == asset_id), None)
        if not asset_id or asset is None or not path:
            self._add(
                "missing_image_asset",
                "visual",
                "CRITICAL",
                "An image placeholder has no usable asset.",
                slide=slide,
                element_id=element.id,
                description=f"asset_id={asset_id or '(none)'}",
                reason="The PPTX and PDF would contain a broken or empty image area.",
                recommendation="Upload an image and attach it to this slide.",
            )
            return
        if asset.width_px and element.w > 0:
            dpi = asset.width_px / element.w
            if dpi < MIN_IMAGE_DPI:
                self._add(
                    "low_resolution_image",
                    "visual",
                    "MINOR",
                    f"The image provides about {dpi:.0f} DPI at this size.",
                    slide=slide,
                    element_id=element.id,
                    description=asset.filename,
                    reason="Low-resolution images look blurry in presentation and print.",
                    recommendation="Use a higher-resolution image or display it smaller.",
                )
        if asset.width_px and asset.height_px and element.w and element.h:
            asset_ratio = asset.width_px / asset.height_px
            box_ratio = element.w / element.h
            if abs(asset_ratio - box_ratio) / max(asset_ratio, 0.01) > 0.3:
                self._add(
                    "possible_image_distortion",
                    "visual",
                    "SUGGESTION",
                    "The image aspect ratio differs substantially from its box.",
                    slide=slide,
                    element_id=element.id,
                    description=asset.filename,
                    reason=(
                        "The current fit is 'contain', but a future stretch setting "
                        "could distort it."
                    ),
                    recommendation="Verify the rendered image or crop it to the box ratio.",
                    confidence="probable",
                )
        if not str(payload.get("alt") or "").strip():
            self._add(
                "image_alt_missing",
                "visual",
                "SUGGESTION",
                "An image has no alternative text.",
                slide=slide,
                element_id=element.id,
                description=asset.filename,
                reason="Alt text supports accessibility and review.",
                recommendation="Add a short description of the image.",
                confidence="suggestion",
            )

    def _element_table_visual(self, slide: Slide, element) -> None:
        size = float(element.payload.get("font_size") or 0)
        if size and size < 9:
            self._add(
                "table_font_too_small",
                "visual",
                "MINOR",
                f"Table text is {size:.1f} pt.",
                slide=slide,
                element_id=element.id,
                reason="Small table text is unreadable when projected.",
                recommendation="Reduce the number of columns or split the table.",
            )

    def _element_diagram_visual(self, slide: Slide, element) -> None:
        nodes = element.payload.get("nodes") or []
        for index, node in enumerate(nodes):
            for other in nodes[index + 1 :]:
                if _rectangles_overlap(node, other, 0.01):
                    self._add(
                        "diagram_node_overlap",
                        "visual",
                        "MINOR",
                        "Two diagram nodes overlap.",
                        slide=slide,
                        element_id=element.id,
                        description=f"{node.get('label')} / {other.get('label')}",
                        reason="Overlapping nodes hide labels and relationships.",
                        recommendation="Reduce the node count or adjust the diagram layout.",
                        key_suffix=f"{node.get('id')}:{other.get('id')}",
                    )

    def _overlaps(self, slide: Slide) -> None:
        assert self.context is not None
        tolerance = self.context.rules.overlap_tolerance_in
        elements = [
            element
            for element in slide.elements
            if element.kind in {"text", "image", "table", "chart", "diagram", "shape"}
        ]
        for index, first in enumerate(elements):
            for second in elements[index + 1 :]:
                if first.kind == "shape" and second.kind in {"text", "shape"}:
                    continue
                if _rectangles_overlap(
                    {"x": first.x, "y": first.y, "w": first.w, "h": first.h},
                    {"x": second.x, "y": second.y, "w": second.w, "h": second.h},
                    tolerance,
                ):
                    self._add(
                        "element_overlap",
                        "visual",
                        "MAJOR",
                        f"A {first.kind} element overlaps a {second.kind} element.",
                        slide=slide,
                        element_id=first.id,
                        description=f"{first.kind}#{first.id[:6]} / {second.kind}#{second.id[:6]}",
                        reason="Overlapping boxes cause clipped or unreadable content.",
                        recommendation="Move or resize one of the overlapping elements.",
                        key_suffix=second.id,
                    )

    def _slide_numbering(self, slide: Slide) -> None:
        assert self.context is not None
        if not self.context.presentation.settings.show_slide_numbers:
            return
        footer = next((element for element in slide.elements if element.kind == "footer"), None)
        expected = f"{slide.position + 1} / {len(self.context.slides)}"
        if footer is None:
            self._add(
                "slide_number_missing",
                "visual",
                "MINOR",
                "A slide has no slide-number footer.",
                slide=slide,
                reason="Slide numbers help trainers and reviewers navigate the deck.",
                recommendation="Enable slide numbers in the presentation settings.",
            )
        elif str(footer.payload.get("number") or "") != expected:
            self._add(
                "slide_number_incorrect",
                "visual",
                "MINOR",
                "The slide number does not match the slide position.",
                slide=slide,
                element_id=footer.id,
                description=f"expected {expected}, found {footer.payload.get('number')!r}",
                reason="Incorrect numbering confuses navigation and references.",
                recommendation="Recompose the slide after reordering it.",
            )

    # ------------------------------------------------------------------- data
    def _slide_data(self, slide: Slide) -> None:
        if slide.body.chart is not None:
            self._chart_checks(slide, slide.body.chart)
        if slide.body.table is not None:
            self._table_checks(slide, slide.body.table)
        if slide.body.diagram is not None:
            self._diagram_checks(slide, slide.body.diagram)

    def _chart_checks(self, slide: Slide, chart: ChartSpec) -> None:
        if not chart.categories:
            self._add(
                "chart_categories_missing",
                "data",
                "MAJOR",
                "A chart has no categories.",
                slide=slide,
                reason="A chart without categories cannot be interpreted.",
                recommendation="Add the category labels that match the source data.",
            )
        if not chart.series:
            self._add(
                "chart_series_missing",
                "data",
                "MAJOR",
                "A chart has no data series.",
                slide=slide,
                reason="The chart would render empty.",
                recommendation="Add the measured series from the source data.",
            )
        names = [series.name.strip().lower() for series in chart.series]
        if len(names) != len(set(names)):
            self._add(
                "chart_duplicate_series",
                "data",
                "MINOR",
                "Two chart series share the same name.",
                slide=slide,
                reason="Duplicate series names make the legend ambiguous.",
                recommendation="Give every series a unique name.",
            )
        categories = [category.strip().lower() for category in chart.categories]
        if len(categories) != len(set(categories)):
            self._add(
                "chart_duplicate_categories",
                "data",
                "MINOR",
                "Two chart categories share the same label.",
                slide=slide,
                reason="Duplicate categories make the chart misleading.",
                recommendation="Make category labels unique.",
            )
        values = [value for series in chart.series for value in series.values]
        if values and not all(math.isfinite(value) for value in values):
            self._add(
                "chart_non_finite_value",
                "data",
                "CRITICAL",
                "A chart contains a non-finite value.",
                slide=slide,
                reason="The chart cannot be rendered reliably and the data is invalid.",
                recommendation="Replace the invalid value with the actual measured number.",
            )
        if chart.kind == "pie" and any(value < 0 for value in values):
            self._add(
                "chart_negative_pie_value",
                "data",
                "MAJOR",
                "A pie chart contains a negative value.",
                slide=slide,
                reason="Pie charts cannot represent negative shares.",
                recommendation="Use a bar or column chart, or correct the data.",
            )
        if values and all(value == 0 for value in values):
            self._add(
                "chart_all_zero",
                "data",
                "MINOR",
                "Every chart value is zero.",
                slide=slide,
                reason="A chart with no variation conveys no information.",
                recommendation="Verify the source data before presenting the chart.",
            )
        if not chart.unit.strip():
            self._add(
                "chart_unit_missing",
                "data",
                "SUGGESTION",
                "A chart has no unit.",
                slide=slide,
                reason=(
                    "Readers cannot tell whether values are counts, percentages or measurements."
                ),
                recommendation="Add the unit used by the source data.",
                confidence="suggestion",
            )
        if not chart.show_labels:
            self._add(
                "chart_labels_hidden",
                "data",
                "SUGGESTION",
                "Chart data labels are hidden.",
                slide=slide,
                reason="Labels help readers verify values without guessing.",
                recommendation="Enable data labels or add a source table.",
                confidence="suggestion",
            )

    def _table_checks(self, slide: Slide, table: TableSpec) -> None:
        if any(not column.strip() for column in table.columns):
            self._add(
                "table_header_missing",
                "data",
                "MAJOR",
                "A table has an empty header cell.",
                slide=slide,
                reason="Every column needs a header so readers know what the values mean.",
                recommendation="Name every column, including units where relevant.",
            )
        if not table.rows:
            self._add(
                "table_rows_missing",
                "data",
                "MINOR",
                "A table has headers but no rows.",
                slide=slide,
                reason="An empty table cannot convey information.",
                recommendation="Add the source rows or remove the table.",
            )
        empty_cells = 0
        long_cells = 0
        for row in table.rows:
            for cell in row:
                if not str(cell).strip():
                    empty_cells += 1
                elif len(str(cell)) > 160:
                    long_cells += 1
        if empty_cells:
            self._add(
                "table_empty_cells",
                "data",
                "MINOR",
                f"A table has {empty_cells} empty cell(s).",
                slide=slide,
                reason=(
                    "Empty cells may mean missing data or an intentional blank; "
                    "the reviewer must decide."
                ),
                recommendation="Fill the cell, or mark it explicitly as not applicable.",
            )
        if long_cells:
            self._add(
                "table_cell_overflow",
                "data",
                "MINOR",
                f"A table has {long_cells} cell(s) longer than 160 characters.",
                slide=slide,
                reason="Long cells overflow or shrink the text below a readable size.",
                recommendation="Shorten the cell text or split the table.",
            )

    def _diagram_checks(self, slide: Slide, diagram) -> None:
        if not diagram.nodes:
            self._add(
                "diagram_nodes_missing",
                "data",
                "MAJOR",
                "A diagram has no nodes.",
                slide=slide,
                reason="The diagram would render empty.",
                recommendation="Add the nodes that make up the process or structure.",
            )
        ids = [node.id for node in diagram.nodes]
        if len(ids) != len(set(ids)):
            self._add(
                "diagram_duplicate_node",
                "data",
                "MAJOR",
                "Two diagram nodes share an id.",
                slide=slide,
                reason="Duplicate ids make connections ambiguous.",
                recommendation="Give every node a unique id.",
            )
        edges = list(diagram.edges)
        if not edges and diagram.kind == "flow" and slide.body.steps:
            edges = [
                _SequentialEdge(first.id, second.id)
                for first, second in zip(diagram.nodes, diagram.nodes[1:], strict=False)
            ]
        connected = {edge.source for edge in edges} | {edge.target for edge in edges}
        if len(diagram.nodes) > 1 and diagram.kind in {"flow", "workflow", "hierarchy"}:
            isolated = [node.label for node in diagram.nodes if node.id not in connected]
            if isolated:
                self._add(
                    "diagram_disconnected_nodes",
                    "data",
                    "MINOR",
                    f"{len(isolated)} diagram node(s) have no connection.",
                    slide=slide,
                    description=", ".join(isolated[:5]),
                    reason="Disconnected nodes may be missing arrows or relationships.",
                    recommendation="Connect every node or remove the unused node.",
                )
            if not edges:
                self._add(
                    "diagram_edges_missing",
                    "data",
                    "MAJOR",
                    "A flow diagram has no connections.",
                    slide=slide,
                    reason="A flow without arrows does not show the process.",
                    recommendation="Add the relationships between the nodes.",
                )
        for node in diagram.nodes:
            if len(node.label) > 80:
                self._add(
                    "diagram_label_too_long",
                    "data",
                    "MINOR",
                    "A diagram label is longer than 80 characters.",
                    slide=slide,
                    description=node.label[:120],
                    reason="Long labels overflow node boxes and become unreadable.",
                    recommendation="Shorten the label and explain it in the body or notes.",
                    key_suffix=node.id,
                )

    # ------------------------------------------------------------------ notes
    def _slide_notes(self, slide: Slide) -> None:
        assert self.context is not None
        notes = slide.notes.strip()
        if (
            self.context.rules.require_notes
            and slide.layout not in TEXT_LAYOUTS_SKIPPING_NOTES
            and slide.layout not in {"exercise", "group_activity", "quiz", "assessment"}
            and not notes
        ):
            self._add(
                "trainer_notes_missing",
                "notes",
                "MAJOR",
                "A content slide has no trainer notes.",
                slide=slide,
                reason="Trainers need guidance for timing, explanation and questions.",
                recommendation="Add speaker notes with the delivery guidance for this slide.",
            )
        placeholder = PLACEHOLDER.search(notes) if notes else None
        if placeholder:
            self._add(
                "trainer_notes_placeholder",
                "notes",
                "MAJOR",
                f"Trainer notes contain an unresolved placeholder: '{placeholder.group(0)}'.",
                slide=slide,
                reason="Placeholders indicate unfinished trainer guidance.",
                recommendation="Replace the placeholder with final instructions.",
            )
        answer = slide.body.answer.strip()
        if answer and len(answer) >= 4 and slide.layout not in {"quiz", "assessment"}:
            learner_text = self._normalise(self._slide_text(slide))
            if self._normalise(answer) in learner_text:
                self._add(
                    "answer_leak",
                    "notes",
                    "CRITICAL",
                    "A trainer answer appears in learner-facing slide content.",
                    slide=slide,
                    description=answer[:160],
                    reason="Learner-facing content must not reveal answer keys.",
                    recommendation="Remove the answer from the slide and keep it in trainer notes.",
                )
        if slide.layout in {"exercise", "group_activity", "quiz", "assessment"} and not notes:
            self._add(
                "activity_notes_missing",
                "notes",
                "MAJOR",
                "An activity or quiz slide has no trainer notes.",
                slide=slide,
                reason="Trainers need instructions, timing and the expected answer.",
                recommendation="Add activity instructions and the expected response.",
            )
        if notes:
            minutes = [
                int(value) for value in re.findall(r"(\d+)\s*(?:min|minute|minutes)", notes, re.I)
            ]
            if minutes and max(minutes) > 480:
                self._add(
                    "notes_timing_excessive",
                    "notes",
                    "MINOR",
                    "Trainer notes allocate more than eight hours to one activity.",
                    slide=slide,
                    reason="This is inconsistent with a normal training session.",
                    recommendation="Verify the timing against the approved plan.",
                )
            if slide.body.bullets and self._normalise(notes) in {
                self._normalise(bullet) for bullet in slide.body.bullets if bullet.strip()
            }:
                self._add(
                    "notes_duplicate_slide",
                    "notes",
                    "SUGGESTION",
                    "Trainer notes simply repeat a slide bullet.",
                    slide=slide,
                    reason="Notes should add delivery guidance, not duplicate the slide.",
                    recommendation="Explain how to teach the point, or add an example or question.",
                    confidence="suggestion",
                )

    # -------------------------------------------------------------- direction
    def _slide_direction(self, slide: Slide) -> None:
        if slide.language == "ar" and slide.direction != "rtl":
            self._add(
                "arabic_slide_not_rtl",
                "direction",
                "CRITICAL",
                "An Arabic slide is not marked right-to-left.",
                slide=slide,
                reason="Arabic text will render with the wrong paragraph direction.",
                recommendation="Set the slide direction to rtl.",
            )
        elif slide.language == "en" and slide.direction != "ltr":
            self._add(
                "english_slide_not_ltr",
                "direction",
                "MAJOR",
                "An English slide is not marked left-to-right.",
                slide=slide,
                reason="Paragraph alignment and punctuation placement will be wrong.",
                recommendation="Set the slide direction to ltr.",
            )
        text = self._slide_text(slide)
        if ARABIC_RANGE.search(text) and not LATIN_RANGE.search(text) and slide.direction != "rtl":
            self._add(
                "arabic_text_wrong_direction",
                "direction",
                "MAJOR",
                "The slide contains Arabic text but uses left-to-right direction.",
                slide=slide,
                reason="The text engine will reorder the Arabic text incorrectly.",
                recommendation="Set the slide direction to rtl.",
            )

    # -------------------------------------------------------------- references
    def _references(self) -> None:
        assert self.context is not None
        ctx = self.context
        reference_slides = [slide for slide in ctx.slides if slide.layout == "references"]
        if reference_slides and all(not slide.body.bullets for slide in reference_slides):
            self._add(
                "references_slide_empty",
                "references",
                "MAJOR",
                "The references slide has no entries.",
                slide=reference_slides[0],
                reason="An empty references slide falsely suggests sources were provided.",
                recommendation="Add the verified sources or remove the slide.",
            )
        if ctx.package is not None and ctx.references and not reference_slides:
            self._add(
                "references_slide_missing",
                "references",
                "SUGGESTION",
                "The content package has references but the deck has no references slide.",
                reason="Learners cannot trace the sources used in the training.",
                recommendation="Add a references slide and keep the source verification status.",
                confidence="suggestion",
            )
        all_text = "\n".join(
            [self._slide_text(slide) for slide in ctx.slides]
            + [slide.notes for slide in ctx.slides]
        )
        for url in URL.findall(all_text):
            if not self._valid_url(url):
                self._add(
                    "invalid_reference_url",
                    "references",
                    "MINOR",
                    f"Malformed URL: {url[:120]}",
                    reason="A broken URL cannot be verified or followed by a learner.",
                    recommendation="Correct the URL or remove it.",
                    key_suffix=url,
                )
        numeric = bool(CITATION_NUMERIC.search(all_text))
        year = bool(CITATION_YEAR.search(all_text))
        if numeric and year:
            self._add(
                "citation_format_inconsistent",
                "references",
                "SUGGESTION",
                "The deck mixes numeric and author-year citation styles.",
                reason="Inconsistent citation styles make the references hard to follow.",
                recommendation="Choose one citation style and apply it throughout.",
                confidence="suggestion",
            )
        for asset in ctx.assets:
            if (
                asset.source in {"verified_external", "unverified"}
                and not asset.attribution.strip()
            ):
                self._add(
                    "asset_attribution_missing",
                    "references",
                    "MINOR",
                    f"Image '{asset.filename}' has no attribution.",
                    reason="Externally sourced assets need attribution and licence information.",
                    recommendation="Record the source and licence for this asset.",
                    key_suffix=asset.id,
                )
            if (
                asset.verification in {"unverified", "ai_generated"}
                and asset.source != "user_upload"
            ):
                self._add(
                    "asset_unverified",
                    "references",
                    "SUGGESTION",
                    f"Image '{asset.filename}' is not verified.",
                    reason="Unverified images may be inaccurate or have unclear rights.",
                    recommendation="Verify the image and record its source.",
                    confidence="suggestion",
                    key_suffix=asset.id,
                )

    # --------------------------------------------------------------- integrity
    def _integrity(self) -> None:
        assert self.context is not None
        ctx = self.context
        for kind, required in (("pptx", ctx.rules.require_pptx), ("pdf", ctx.rules.require_pdf)):
            exports = [export for export in ctx.exports if export.kind == kind]
            completed = [export for export in exports if export.status == "completed"]
            if required and not completed:
                self._add(
                    f"{kind}_export_missing",
                    "integrity",
                    "CRITICAL",
                    f"No completed {kind.upper()} export exists.",
                    reason="The project requires a validated output file before approval.",
                    recommendation=(
                        f"Export the presentation to {kind.upper()} and verify the file."
                    ),
                )
                continue
            if not completed:
                if not exports:
                    self._add(
                        f"{kind}_export_not_run",
                        "integrity",
                        "SUGGESTION",
                        f"The presentation has not been exported to {kind.upper()}.",
                        reason=(
                            "Exporting catches rendering problems that the model review cannot see."
                        ),
                        recommendation=(f"Export and inspect the {kind.upper()} output."),
                        confidence="suggestion",
                    )
                continue
            latest = completed[0]
            if latest.byte_size <= 0:
                self._add(
                    f"{kind}_export_empty",
                    "integrity",
                    "CRITICAL",
                    f"The latest {kind.upper()} export is empty.",
                    reason="An empty export cannot be opened or delivered.",
                    recommendation=(
                        f"Re-export the presentation and verify the {kind.upper()} file."
                    ),
                )
            if not ctx.export_files.get(kind, True):
                self._add(
                    f"{kind}_export_file_missing",
                    "integrity",
                    "CRITICAL",
                    f"The latest {kind.upper()} export file is missing from storage.",
                    reason="The database record points to a file that no longer exists.",
                    recommendation=f"Re-export the presentation to {kind.upper()}.",
                )
            if exports and exports[0].status == "failed":
                self._add(
                    f"{kind}_export_failed",
                    "integrity",
                    "MAJOR",
                    f"The most recent {kind.upper()} export failed.",
                    description=exports[0].error[:300],
                    reason="A failed export means the latest output is not reliable.",
                    recommendation=f"Fix the export error and run {kind.upper()} again.",
                )

    # ----------------------------------------------------------------- helpers
    def _texts(self, slide: Slide) -> Iterable[tuple[str, str, str | None]]:
        body = slide.body
        yield "title", slide.title, None
        yield "subtitle", slide.subtitle, None
        for index, bullet in enumerate(body.bullets):
            yield f"bullet:{index}", bullet, None
        for column_index, column in enumerate(body.columns):
            yield f"column:{column_index}:heading", column.heading, None
            for item_index, item in enumerate(column.items):
                yield f"column:{column_index}:item:{item_index}", item, None
        for card_index, card in enumerate(body.cards):
            yield f"card:{card_index}:title", card.title, None
            yield f"card:{card_index}:text", card.text, None
        for index, step in enumerate(body.steps):
            yield f"step:{index}", step, None
        if body.quote:
            yield "quote", body.quote, None
        if body.note:
            yield "note", body.note, None
        if body.table:
            for index, column in enumerate(body.table.columns):
                yield f"table:column:{index}", column, None
            for row_index, row in enumerate(body.table.rows):
                for cell_index, cell in enumerate(row):
                    yield f"table:{row_index}:{cell_index}", cell, None
        if body.chart:
            yield "chart:title", body.chart.title, None
            yield "chart:unit", body.chart.unit, None
            for index, category in enumerate(body.chart.categories):
                yield f"chart:category:{index}", category, None
            for index, series in enumerate(body.chart.series):
                yield f"chart:series:{index}", series.name, None
        if body.diagram:
            for node in body.diagram.nodes:
                yield f"diagram:node:{node.id}", node.label, None
            for edge in body.diagram.edges:
                if edge.label:
                    yield f"diagram:edge:{edge.source}:{edge.target}", edge.label, None

    def _slide_text(self, slide: Slide) -> str:
        return "\n".join(text for _, text, _ in self._texts(slide) if text.strip())

    @staticmethod
    def _sentences(text: str) -> list[str]:
        return [part.strip() for part in re.split(r"[.!?。؟]+", text) if part.strip()]

    @staticmethod
    def _normalise(text: str) -> str:
        return WHITESPACE.sub(" ", text).strip().lower()

    @staticmethod
    def _is_empty_slide(slide: Slide) -> bool:
        body = slide.body
        return not any(
            [
                slide.title.strip(),
                slide.subtitle.strip(),
                body.bullets,
                body.columns,
                body.cards,
                body.steps,
                body.quote.strip(),
                body.note.strip(),
                body.table,
                body.chart,
                body.diagram,
                body.image,
            ]
        )

    @staticmethod
    def _unbalanced(text: str) -> bool:
        pairs = {"(": ")", "[": "]", "{": "}"}
        return any(text.count(opening) != text.count(closing) for opening, closing in pairs.items())

    @staticmethod
    def _valid_url(url: str) -> bool:
        parsed = urlparse(url)
        return bool(parsed.scheme in {"http", "https"} and parsed.netloc and " " not in url)

    @staticmethod
    def _plan_topics(plan: TrainingPlanDetail) -> dict[str, str]:
        topics: dict[str, str] = {}

        def visit(items) -> None:
            for topic in items:
                topics[topic.id] = topic.title
                visit(topic.children)

        for day in plan.days:
            for session in day.sessions:
                visit(session.topics)
        return topics


@dataclass(frozen=True)
class _SequentialEdge:
    source: str
    target: str


def _rectangles_overlap(first: dict[str, Any], second: dict[str, Any], tolerance: float) -> bool:
    return not (
        float(first["x"]) + float(first["w"]) <= float(second["x"]) + tolerance
        or float(second["x"]) + float(second["w"]) <= float(first["x"]) + tolerance
        or float(first["y"]) + float(first["h"]) <= float(second["y"]) + tolerance
        or float(second["y"]) + float(second["h"]) <= float(first["y"]) + tolerance
    )


def _hex_to_rgb(value: str) -> tuple[int, int, int] | None:
    match = re.fullmatch(r"#?([0-9A-Fa-f]{6})", value.strip())
    if not match:
        return None
    raw = match.group(1)
    return int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16)


def _luminance(rgb: tuple[int, int, int]) -> float:
    channels = []
    for channel in rgb:
        value = channel / 255
        channels.append(value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def _contrast_ratio(first: str, second: str) -> float | None:
    left = _hex_to_rgb(first)
    right = _hex_to_rgb(second)
    if left is None or right is None:
        return None
    l1, l2 = sorted((_luminance(left), _luminance(right)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)
