"""Reusable slide layout library.

Every layout is a named set of slots expressed as fractions of the slide size, so
the same definition works for 16:9 and 4:3 decks. Composition fills slots with
content; nothing here knows about a rendering library.
"""

from __future__ import annotations

from dataclasses import dataclass

MARGIN = 0.0375
GUTTER = 0.018


@dataclass(frozen=True)
class Slot:
    name: str
    x: float
    y: float
    w: float
    h: float
    kind: str = "text"
    align: str = "start"


@dataclass(frozen=True)
class Layout:
    key: str
    name: str
    slots: tuple[Slot, ...]
    supports: tuple[str, ...] = ("bullets",)
    max_bullets: int = 6
    max_chars: int = 120
    chrome: bool = True
    dark: bool = False


def _title() -> Slot:
    return Slot("title", MARGIN, 0.075, 1 - 2 * MARGIN, 0.16)


def _subtitle() -> Slot:
    return Slot("subtitle", MARGIN, 0.245, 1 - 2 * MARGIN, 0.07)


def _body(x: float = MARGIN, w: float = 1 - 2 * MARGIN) -> Slot:
    return Slot("body", x, 0.34, w, 0.50)


def _media_right() -> Slot:
    return Slot("media", 0.60, 0.30, 0.36, 0.56, kind="image")


def _media_wide() -> Slot:
    return Slot("media", 0.12, 0.27, 0.76, 0.55, kind="image")


def _footer() -> Slot:
    return Slot("footer", MARGIN, 0.915, 1 - 2 * MARGIN, 0.055, kind="footer")


LAYOUTS: dict[str, Layout] = {
    "title": Layout(
        "title",
        "Title slide",
        (
            Slot("title", 0.10, 0.30, 0.80, 0.20, align="center"),
            Slot("subtitle", 0.14, 0.53, 0.72, 0.10, align="center"),
            Slot("footer", 0.10, 0.86, 0.80, 0.06, kind="footer", align="center"),
        ),
        supports=("subtitle", "footer"),
        chrome=False,
        dark=True,
    ),
    "course_overview": Layout(
        "course_overview",
        "Course overview",
        (_title(), _body(0.0375, 0.56), Slot("media", 0.63, 0.32, 0.33, 0.50, kind="card")),
        supports=("bullets", "cards"),
    ),
    "agenda": Layout(
        "agenda",
        "Agenda",
        (_title(), _subtitle(), _body(0.0375, 0.92)),
        supports=("bullets", "table"),
    ),
    "section_divider": Layout(
        "section_divider",
        "Section divider",
        (
            Slot("title", 0.09, 0.34, 0.82, 0.18),
            Slot("subtitle", 0.09, 0.55, 0.82, 0.08),
            Slot("footer", 0.09, 0.86, 0.82, 0.06, kind="footer"),
        ),
        supports=("subtitle", "footer"),
        chrome=False,
        dark=True,
    ),
    "objectives": Layout(
        "objectives",
        "Learning objectives",
        (_title(), _subtitle(), _body()),
        supports=("bullets",),
    ),
    "topic_intro": Layout(
        "topic_intro",
        "Topic introduction",
        (_title(), _subtitle(), _body(0.0375, 0.55), _media_right()),
        supports=("bullets", "image"),
    ),
    "concept": Layout(
        "concept",
        "Concept explanation",
        (_title(), _body()),
        supports=("bullets", "quote"),
    ),
    "text_image": Layout(
        "text_image",
        "Text and image",
        (_title(), _body(0.0375, 0.54), _media_right()),
        supports=("bullets", "image"),
    ),
    "image_focus": Layout(
        "image_focus",
        "Image focus",
        (_title(), _media_wide(), Slot("caption", 0.12, 0.83, 0.76, 0.05, align="center")),
        supports=("image",),
    ),
    "two_column": Layout(
        "two_column",
        "Two-column comparison",
        (
            _title(),
            Slot("left", MARGIN, 0.33, (1 - 2 * MARGIN - GUTTER) / 2, 0.52),
            Slot(
                "right",
                MARGIN + (1 - 2 * MARGIN - GUTTER) / 2 + GUTTER,
                0.33,
                (1 - 2 * MARGIN - GUTTER) / 2,
                0.52,
            ),
        ),
        supports=("columns",),
        max_bullets=5,
    ),
    "cards": Layout(
        "cards",
        "Multi-column cards",
        (_title(), Slot("cards", MARGIN, 0.34, 1 - 2 * MARGIN, 0.50, kind="cards")),
        supports=("cards",),
    ),
    "process_flow": Layout(
        "process_flow",
        "Process flow",
        (_title(), Slot("diagram", 0.06, 0.30, 0.88, 0.56, kind="diagram")),
        supports=("diagram",),
    ),
    "workflow": Layout(
        "workflow",
        "Workflow",
        (_title(), Slot("diagram", 0.06, 0.30, 0.88, 0.56, kind="diagram")),
        supports=("diagram",),
    ),
    "timeline": Layout(
        "timeline",
        "Timeline",
        (_title(), Slot("diagram", 0.05, 0.32, 0.90, 0.52, kind="diagram")),
        supports=("diagram",),
    ),
    "hierarchy": Layout(
        "hierarchy",
        "Hierarchy",
        (_title(), Slot("diagram", 0.08, 0.30, 0.84, 0.56, kind="diagram")),
        supports=("diagram",),
    ),
    "procedure": Layout(
        "procedure",
        "Step-by-step procedure",
        (_title(), _body()),
        supports=("steps", "bullets"),
    ),
    "technical_diagram": Layout(
        "technical_diagram",
        "Technical diagram",
        (
            _title(),
            Slot("diagram", 0.08, 0.28, 0.84, 0.50, kind="diagram"),
            Slot("caption", 0.08, 0.80, 0.84, 0.05),
        ),
        supports=("diagram", "bullets"),
    ),
    "chart": Layout(
        "chart",
        "Data chart",
        (
            _title(),
            Slot("chart", 0.08, 0.28, 0.84, 0.54, kind="chart"),
            Slot("caption", 0.08, 0.83, 0.84, 0.05, align="center"),
        ),
        supports=("chart",),
    ),
    "table": Layout(
        "table",
        "Data table",
        (
            _title(),
            Slot("table", 0.06, 0.28, 0.88, 0.55, kind="table"),
            Slot("caption", 0.06, 0.84, 0.88, 0.05),
        ),
        supports=("table",),
    ),
    "case_study": Layout(
        "case_study",
        "Case study",
        (_title(), _body(0.0375, 0.58), Slot("quote", 0.64, 0.33, 0.32, 0.44, kind="quote")),
        supports=("bullets", "quote"),
    ),
    "exercise": Layout(
        "exercise",
        "Practical exercise",
        (_title(), _body(0.0375, 0.60), Slot("note", 0.64, 0.33, 0.32, 0.44, kind="note")),
        supports=("steps", "bullets", "note"),
    ),
    "group_activity": Layout(
        "group_activity",
        "Group activity",
        (
            _title(),
            Slot("cards", MARGIN, 0.33, 1 - 2 * MARGIN, 0.40, kind="cards"),
            Slot("note", MARGIN, 0.76, 1 - 2 * MARGIN, 0.12, kind="note"),
        ),
        supports=("cards", "note"),
    ),
    "quiz": Layout(
        "quiz",
        "Quiz",
        (_title(), _body(0.0375, 0.60), Slot("note", 0.64, 0.33, 0.32, 0.44, kind="note")),
        supports=("bullets", "note"),
    ),
    "assessment": Layout(
        "assessment",
        "Assessment",
        (_title(), _body(), Slot("note", MARGIN, 0.83, 1 - 2 * MARGIN, 0.07, kind="note")),
        supports=("bullets", "note"),
    ),
    "takeaways": Layout(
        "takeaways",
        "Key takeaways",
        (_title(), _body()),
        supports=("bullets",),
    ),
    "summary": Layout(
        "summary",
        "Summary",
        (_title(), _body()),
        supports=("bullets",),
    ),
    "references": Layout(
        "references",
        "References",
        (_title(), _body()),
        supports=("bullets",),
        max_chars=200,
    ),
    "closing": Layout(
        "closing",
        "Closing slide",
        (
            Slot("title", 0.10, 0.34, 0.80, 0.16, align="center"),
            Slot("subtitle", 0.14, 0.53, 0.72, 0.10, align="center"),
            Slot("footer", 0.10, 0.84, 0.80, 0.06, kind="footer", align="center"),
        ),
        supports=("subtitle", "footer"),
        chrome=False,
        dark=True,
    ),
}

LAYOUT_KEYS = tuple(LAYOUTS)


def get_layout(key: str) -> Layout:
    return LAYOUTS.get(key, LAYOUTS["concept"])


def resolve_geometry(
    slot: Slot, slide_width: float, slide_height: float
) -> tuple[float, float, float, float]:
    """Convert fractional slot geometry to inches for the given slide size."""
    return (
        round(slot.x * slide_width, 3),
        round(slot.y * slide_height, 3),
        round(slot.w * slide_width, 3),
        round(slot.h * slide_height, 3),
    )


def default_footer_slot() -> Slot:
    return _footer()


def layout_summary() -> list[dict[str, object]]:
    return [
        {
            "key": layout.key,
            "name": layout.name,
            "supports": list(layout.supports),
            "max_bullets": layout.max_bullets,
            "max_chars": layout.max_chars,
            "slots": [
                {
                    "name": slot.name,
                    "kind": slot.kind,
                    "x": slot.x,
                    "y": slot.y,
                    "w": slot.w,
                    "h": slot.h,
                }
                for slot in layout.slots
            ],
        }
        for layout in LAYOUTS.values()
    ]
