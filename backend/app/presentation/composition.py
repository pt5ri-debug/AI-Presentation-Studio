"""Slide composition: content plus layout plus theme to positioned elements.

Composition is renderer-agnostic. The result is the single editable model that
the preview, the PPTX renderer and the PDF renderer all consume, which keeps the
three outputs in sync.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.domain.schemas.presentation import (
    CardSpec,
    ChartSpec,
    ColumnSpec,
    SlideBody,
    TableSpec,
    ThemeTokens,
)
from app.presentation import diagrams
from app.presentation.layouts import Layout, default_footer_slot, get_layout, resolve_geometry
from app.presentation.tables import cell_alignment, column_widths, font_size_for_table
from app.presentation.themes import is_dark
from app.presentation.typography import (
    MIN_FONT_PT,
    detect_direction,
    fit_font_size,
    text_height_in,
    wrap_text,
)

TEXT_ROLES = {"title", "subtitle", "body", "caption", "quote", "note", "footer"}


@dataclass
class ComposedElement:
    kind: str
    x: float
    y: float
    w: float
    h: float
    z: int
    payload: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "x": self.x,
            "y": self.y,
            "w": self.w,
            "h": self.h,
            "z_index": self.z,
            "payload": self.payload,
        }


@dataclass
class ComposedSlide:
    layout: str
    title: str
    subtitle: str
    body: SlideBody
    notes: str
    language: str
    direction: str
    elements: list[ComposedElement] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def compose_slide(
    *,
    layout_key: str,
    title: str,
    subtitle: str,
    body: SlideBody,
    notes: str,
    language: str,
    direction: str,
    tokens: ThemeTokens,
    slide_width: float,
    slide_height: float,
    slide_number: int,
    slide_total: int,
    show_numbers: bool = True,
    footer_text: str = "",
    asset_paths: dict[str, str] | None = None,
) -> ComposedSlide:
    layout = get_layout(layout_key)
    dark = layout.dark or is_dark(tokens)
    ink = tokens.background if layout.dark else tokens.text
    composed = ComposedSlide(
        layout=layout.key,
        title=title,
        subtitle=subtitle,
        body=body,
        notes=notes,
        language=language,
        direction=direction,
        warnings=[],
    )
    asset_paths = asset_paths or {}

    for slot in layout.slots:
        x, y, w, h = resolve_geometry(slot, slide_width, slide_height)
        if slot.kind == "footer":
            _footer(
                composed,
                tokens,
                dark,
                x,
                y,
                w,
                h,
                slide_number,
                slide_total,
                show_numbers,
                footer_text,
            )
        elif slot.name == "title":
            _text(
                composed,
                tokens,
                "title",
                title,
                x,
                y,
                w,
                h,
                ink,
                slot.align,
                direction,
                tokens.title_size,
                bold=True,
            )
        elif slot.name == "subtitle":
            if subtitle:
                _text(
                    composed,
                    tokens,
                    "subtitle",
                    subtitle,
                    x,
                    y,
                    w,
                    h,
                    ink,
                    slot.align,
                    direction,
                    tokens.heading_size - 4,
                )
        elif slot.kind == "image":
            _image(composed, tokens, body, x, y, w, h, asset_paths, dark)
        elif slot.kind == "diagram":
            _diagram(composed, tokens, body, x, y, w, h, direction, layout)
        elif slot.kind == "chart":
            _chart(composed, body, x, y, w, h, direction, dark, tokens)
        elif slot.kind == "table":
            _table(composed, body, x, y, w, h, direction, tokens, dark)
        elif slot.kind == "cards":
            _cards(composed, tokens, body, x, y, w, h, ink, direction, dark)
        elif slot.kind == "quote":
            _quote(composed, tokens, body, x, y, w, h, ink, direction, dark)
        elif slot.kind == "note":
            _note(composed, tokens, body, x, y, w, h, ink, direction, dark)
        elif slot.name == "left":
            _column(
                composed,
                tokens,
                body.columns[0] if body.columns else None,
                x,
                y,
                w,
                h,
                ink,
                direction,
            )
        elif slot.name == "right":
            _column(
                composed,
                tokens,
                body.columns[1] if len(body.columns) > 1 else None,
                x,
                y,
                w,
                h,
                ink,
                direction,
            )
        elif slot.name == "caption":
            caption = _caption_for(body)
            if caption:
                _text(
                    composed,
                    tokens,
                    "caption",
                    caption,
                    x,
                    y,
                    w,
                    h,
                    tokens.muted,
                    "center",
                    direction,
                    tokens.caption_size,
                )
        elif slot.kind == "text":
            _body_slot(composed, tokens, body, layout, x, y, w, h, ink, direction, dark)

    if layout.chrome and not any(element.kind == "footer" for element in composed.elements):
        footer_slot = next((slot for slot in layout.slots if slot.kind == "footer"), None)
        footer_slot = footer_slot or default_footer_slot()
        x, y, w, h = resolve_geometry(footer_slot, slide_width, slide_height)
        _footer(
            composed, tokens, dark, x, y, w, h, slide_number, slide_total, show_numbers, footer_text
        )

    composed.elements.sort(key=lambda element: element.z)
    return composed


def _text(
    composed: ComposedSlide,
    tokens: ThemeTokens,
    role: str,
    text: str,
    x: float,
    y: float,
    w: float,
    h: float,
    color: str,
    align: str,
    direction: str,
    preferred: float,
    *,
    bold: bool = False,
    bullets: bool = False,
    numbered: bool = False,
    paragraphs: list[str] | None = None,
) -> None:
    content = "\n".join(paragraphs) if paragraphs else text
    if not content.strip():
        return
    effective_direction = detect_direction(content, composed.language) if content else direction
    size, fits = fit_font_size(content, w, h, preferred, effective_direction)
    if not fits:
        composed.warnings.append(
            f"Text does not fit the '{role}' area at {MIN_FONT_PT} pt: " f"{content[:60]!r}"
        )
    composed.elements.append(
        ComposedElement(
            kind="text",
            x=x,
            y=y,
            w=w,
            h=h,
            z=2 if role in {"title", "subtitle"} else 3,
            payload={
                "role": role,
                "text": content if paragraphs is None else "",
                "paragraphs": list(paragraphs or []),
                "bullets": bullets,
                "numbered": numbered,
                "font_size": round(size, 1),
                "bold": bold,
                "color": color,
                "align": align,
                "direction": effective_direction,
                "font_family": tokens.arabic_body_font
                if effective_direction == "rtl"
                else tokens.body_font,
                "heading_font": tokens.arabic_heading_font
                if effective_direction == "rtl"
                else tokens.heading_font,
            },
        )
    )


def _body_slot(
    composed: ComposedSlide,
    tokens: ThemeTokens,
    body: SlideBody,
    layout: Layout,
    x: float,
    y: float,
    w: float,
    h: float,
    ink: str,
    direction: str,
    dark: bool,
) -> None:
    if body.image is not None and layout.supports and "image" in layout.supports:
        # Image layouts are handled by their media slot; keep text beside it.
        pass
    if body.steps and layout.key in {"procedure"}:
        paragraphs = [f"{index}. {step}" for index, step in enumerate(body.steps, start=1)]
        _text(
            composed,
            tokens,
            "body",
            "",
            x,
            y,
            w,
            h,
            ink,
            "start",
            direction,
            tokens.body_size,
            paragraphs=paragraphs,
        )
        return
    if body.steps and layout.key in {"exercise", "group_activity"}:
        paragraphs = [f"{index}. {step}" for index, step in enumerate(body.steps, start=1)]
        _text(
            composed,
            tokens,
            "body",
            "",
            x,
            y,
            w,
            h,
            ink,
            "start",
            direction,
            tokens.body_size,
            paragraphs=paragraphs,
        )
        return
    bullets = body.bullets
    if not bullets and body.columns:
        bullets = [item for column in body.columns for item in column.items]
    if not bullets and body.cards:
        bullets = [f"{card.title}: {card.text}" if card.text else card.title for card in body.cards]
    if not bullets and body.quote:
        bullets = [body.quote]
    if not bullets:
        return
    paragraphs = bullets[: layout.max_bullets]
    if len(bullets) > len(paragraphs):
        composed.warnings.append(
            f"{len(bullets) - len(paragraphs)} bullet(s) were moved to a continuation slide."
        )
    _text(
        composed,
        tokens,
        "body",
        "",
        x,
        y,
        w,
        h,
        ink,
        "start",
        direction,
        tokens.body_size,
        bullets=True,
        paragraphs=paragraphs,
    )


def _column(
    composed: ComposedSlide,
    tokens: ThemeTokens,
    column: ColumnSpec | None,
    x: float,
    y: float,
    w: float,
    h: float,
    ink: str,
    direction: str,
) -> None:
    if column is None:
        return
    paragraphs = ([column.heading] if column.heading else []) + list(column.items)
    _text(
        composed,
        tokens,
        "body",
        "",
        x,
        y,
        w,
        h,
        ink,
        "start",
        direction,
        tokens.body_size,
        bullets=True,
        paragraphs=paragraphs,
    )


def _cards(
    composed: ComposedSlide,
    tokens: ThemeTokens,
    body: SlideBody,
    x: float,
    y: float,
    w: float,
    h: float,
    ink: str,
    direction: str,
    dark: bool,
) -> None:
    cards = body.cards or [
        CardSpec(
            title=bullet.split(":", 1)[0][:60],
            text=bullet.split(":", 1)[1].strip() if ":" in bullet else "",
        )
        for bullet in body.bullets[:4]
    ]
    if not cards:
        return
    count = min(4, len(cards))
    gap = 0.18
    card_w = (w - gap * (count - 1)) / count
    for index, card in enumerate(cards[:count]):
        card_x = x + index * (card_w + gap)
        composed.elements.append(
            ComposedElement(
                kind="shape",
                x=card_x,
                y=y,
                w=card_w,
                h=h,
                z=1,
                payload={
                    "shape": "round_rect",
                    "fill": tokens.surface if not dark else tokens.secondary,
                    "line": tokens.primary,
                    "text": card.title,
                    "text_color": ink,
                    "font_size": tokens.body_size,
                    "bold": True,
                    "direction": direction,
                },
            )
        )
        if card.text:
            _text(
                composed,
                tokens,
                "body",
                card.text,
                card_x + 0.12,
                y + h * 0.32,
                card_w - 0.24,
                h * 0.6,
                tokens.muted,
                "start",
                direction,
                tokens.caption_size + 3,
            )


def _quote(
    composed: ComposedSlide,
    tokens: ThemeTokens,
    body: SlideBody,
    x: float,
    y: float,
    w: float,
    h: float,
    ink: str,
    direction: str,
    dark: bool,
) -> None:
    text = body.quote or (body.bullets[0] if body.bullets else "")
    if not text:
        return
    composed.elements.append(
        ComposedElement(
            kind="shape",
            x=x,
            y=y,
            w=w,
            h=h,
            z=1,
            payload={
                "shape": "round_rect",
                "fill": tokens.surface if not dark else tokens.secondary,
                "line": tokens.accent,
            },
        )
    )
    _text(
        composed,
        tokens,
        "quote",
        text,
        x + 0.16,
        y + 0.16,
        w - 0.32,
        h - 0.32,
        ink,
        "start",
        direction,
        tokens.body_size,
    )


def _note(
    composed: ComposedSlide,
    tokens: ThemeTokens,
    body: SlideBody,
    x: float,
    y: float,
    w: float,
    h: float,
    ink: str,
    direction: str,
    dark: bool,
) -> None:
    text = body.note or body.answer
    if not text:
        return
    composed.elements.append(
        ComposedElement(
            kind="shape",
            x=x,
            y=y,
            w=w,
            h=h,
            z=1,
            payload={
                "shape": "round_rect",
                "fill": tokens.surface if not dark else tokens.secondary,
                "line": tokens.muted,
            },
        )
    )
    _text(
        composed,
        tokens,
        "note",
        text,
        x + 0.14,
        y + 0.12,
        w - 0.28,
        h - 0.24,
        ink,
        "start",
        direction,
        tokens.caption_size + 3,
    )


def _image(
    composed: ComposedSlide,
    tokens: ThemeTokens,
    body: SlideBody,
    x: float,
    y: float,
    w: float,
    h: float,
    asset_paths: dict[str, str],
    dark: bool,
) -> None:
    if body.image is None:
        composed.elements.append(
            ComposedElement(
                kind="shape",
                x=x,
                y=y,
                w=w,
                h=h,
                z=1,
                payload={
                    "shape": "round_rect",
                    "fill": tokens.surface if not dark else tokens.secondary,
                    "line": tokens.muted,
                    "text": "Image area",
                    "text_color": tokens.muted,
                    "font_size": tokens.caption_size + 2,
                },
            )
        )
        composed.warnings.append("The image layout has no image; a placeholder is shown.")
        return
    path = asset_paths.get(body.image.asset_id, "")
    if not path:
        composed.warnings.append(f"Missing image asset: {body.image.asset_id}")
    composed.elements.append(
        ComposedElement(
            kind="image",
            x=x,
            y=y,
            w=w,
            h=h,
            z=1,
            payload={
                "asset_id": body.image.asset_id,
                "path": path,
                "caption": body.image.caption,
                "alt": body.image.alt,
                "fit": "contain",
            },
        )
    )


def _diagram(
    composed: ComposedSlide,
    tokens: ThemeTokens,
    body: SlideBody,
    x: float,
    y: float,
    w: float,
    h: float,
    direction: str,
    layout: Layout,
) -> None:
    spec = body.diagram
    if spec is None and body.steps:
        spec = diagrams.flow_from_steps(body.steps, direction)
    if spec is None:
        composed.warnings.append("A diagram layout was requested without diagram data.")
        return
    spec = spec.model_copy(update={"direction": direction})  # type: ignore[arg-type]
    positioned = diagrams.build_diagram(spec, (x, y, w, h), direction=direction)
    composed.warnings.extend(positioned.warnings)
    composed.elements.append(
        ComposedElement(
            kind="diagram",
            x=x,
            y=y,
            w=w,
            h=h,
            z=2,
            payload={
                "kind": positioned.kind,
                "nodes": [
                    {
                        "id": node.id,
                        "label": node.label,
                        "x": node.x,
                        "y": node.y,
                        "w": node.w,
                        "h": node.h,
                        "font_size": node.font_size,
                    }
                    for node in positioned.nodes
                ],
                "edges": [
                    {
                        "source": edge.source,
                        "target": edge.target,
                        "x1": edge.x1,
                        "y1": edge.y1,
                        "x2": edge.x2,
                        "y2": edge.y2,
                    }
                    for edge in positioned.edges
                ],
                "primary": tokens.primary,
                "secondary": tokens.secondary,
                "text_color": tokens.text,
            },
        )
    )


def _chart(
    composed: ComposedSlide,
    body: SlideBody,
    x: float,
    y: float,
    w: float,
    h: float,
    direction: str,
    dark: bool,
    tokens: ThemeTokens,
) -> None:
    spec: ChartSpec | None = body.chart
    if spec is None:
        composed.warnings.append("A chart layout was requested without chart data.")
        return
    composed.elements.append(
        ComposedElement(
            kind="chart",
            x=x,
            y=y,
            w=w,
            h=h,
            z=2,
            payload={
                "chart": spec.model_dump(mode="json"),
                "direction": direction,
                "colors": list(tokens.chart_colors),
                "text_color": tokens.background if dark else tokens.text,
            },
        )
    )


def _table(
    composed: ComposedSlide,
    body: SlideBody,
    x: float,
    y: float,
    w: float,
    h: float,
    direction: str,
    tokens: ThemeTokens,
    dark: bool,
) -> None:
    spec: TableSpec | None = body.table
    if spec is None:
        composed.warnings.append("A table layout was requested without table data.")
        return
    font_size, fits = font_size_for_table(spec, h)
    if not fits:
        composed.warnings.append("The table does not fit; split it across slides.")
    widths = column_widths(spec, w)
    composed.elements.append(
        ComposedElement(
            kind="table",
            x=x,
            y=y,
            w=w,
            h=h,
            z=2,
            payload={
                "table": spec.model_dump(mode="json"),
                "font_size": font_size,
                "column_widths": widths,
                "header_fill": tokens.primary if not dark else tokens.secondary,
                "header_text": tokens.background,
                "body_text": tokens.text,
                "alt_fill": tokens.surface,
                "direction": direction,
                "alignment": [
                    cell_alignment(spec, index, direction) for index in range(len(spec.columns))
                ],
            },
        )
    )


def _caption_for(body: SlideBody) -> str:
    if body.table and body.table.caption:
        return body.table.caption
    if body.chart and body.chart.title:
        return body.chart.title
    if body.image and body.image.caption:
        return body.image.caption
    return ""


def _footer(
    composed: ComposedSlide,
    tokens: ThemeTokens,
    dark: bool,
    x: float,
    y: float,
    w: float,
    h: float,
    slide_number: int,
    slide_total: int,
    show_numbers: bool,
    footer_text: str,
) -> None:
    text = footer_text or tokens.footer_text
    number = f"{slide_number} / {slide_total}" if show_numbers and tokens.show_slide_numbers else ""
    if not text and not number:
        return
    composed.elements.append(
        ComposedElement(
            kind="footer",
            x=x,
            y=y,
            w=w,
            h=h,
            z=5,
            payload={
                "text": text,
                "number": number,
                "color": tokens.muted if not dark else tokens.background,
                "font_size": tokens.caption_size,
                "direction": composed.direction,
            },
        )
    )


def detect_overlaps(elements: list[ComposedElement]) -> list[tuple[int, int]]:
    """Return pairs of visible elements whose boxes overlap by more than a hair."""
    visible = [
        (index, element)
        for index, element in enumerate(elements)
        if element.kind in {"text", "image", "table", "chart", "diagram", "shape"}
    ]
    clashes: list[tuple[int, int]] = []
    for position, (first_index, first) in enumerate(visible):
        for second_index, second in visible[position + 1 :]:
            if first.kind == "shape" and second.kind in {"text", "shape"}:
                # Cards and panels intentionally sit behind their own text.
                continue
            if not (
                first.x + first.w <= second.x + 0.02
                or second.x + second.w <= first.x + 0.02
                or first.y + first.h <= second.y + 0.02
                or second.y + second.h <= first.y + 0.02
            ):
                clashes.append((first_index, second_index))
    return clashes


def text_overflow_warnings(composed: ComposedSlide, tokens: ThemeTokens) -> list[str]:
    warnings: list[str] = []
    for element in composed.elements:
        if element.kind != "text":
            continue
        paragraphs = element.payload.get("paragraphs") or []
        text = "\n".join(paragraphs) if paragraphs else element.payload.get("text", "")
        direction = element.payload.get("direction", "ltr")
        size = float(element.payload.get("font_size", tokens.body_size))
        if text_height_in(text, element.w, size, direction) > element.h + 0.05:
            warnings.append(f"Text overflows its box: {text[:40]!r}")
    return warnings


def wrap_paragraphs(text: str, width: float, size: float, direction: str) -> list[str]:
    return wrap_text(text, width, size, direction)
