"""PowerPoint renderer built on python-pptx.

Every slide is written as native PowerPoint content: text boxes, shapes, tables,
charts and images. Nothing is flattened to a screenshot, so the deck stays fully
editable. The renderer only reads the composed slide model; it contains no
planning or content logic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from lxml import etree
from pptx import Presentation as PptxPresentation
from pptx.chart.data import CategoryChartData, XyChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from app.domain.schemas.presentation import Slide, ThemeTokens
from app.presentation.layouts import get_layout
from app.presentation.media import fit_box
from app.presentation.themes import is_dark

CHART_TYPES = {
    "bar": XL_CHART_TYPE.BAR_CLUSTERED,
    "column": XL_CHART_TYPE.COLUMN_CLUSTERED,
    "line": XL_CHART_TYPE.LINE_MARKERS,
    "pie": XL_CHART_TYPE.PIE,
    "doughnut": XL_CHART_TYPE.DOUGHNUT,
    "area": XL_CHART_TYPE.AREA,
}


@dataclass
class RenderResult:
    path: Path
    slide_count: int
    notes_count: int
    image_count: int
    chart_count: int
    table_count: int
    warnings: list[str] = field(default_factory=list)


def render_pptx(
    *,
    slides: list[Slide],
    title: str,
    author: str,
    language: str,
    theme: ThemeTokens,
    slide_width: float,
    slide_height: float,
    output_path: Path,
    footer_text: str = "",
    include_notes: bool = True,
) -> RenderResult:
    deck = PptxPresentation()
    deck.slide_width = Inches(slide_width)
    deck.slide_height = Inches(slide_height)
    deck.core_properties.title = title
    deck.core_properties.author = author
    deck.core_properties.subject = "AI Presentation Studio training deck"
    deck.core_properties.language = language
    deck.core_properties.keywords = "training, presentation, ai-presentation-studio"

    result = RenderResult(
        path=output_path, slide_count=0, notes_count=0, image_count=0, chart_count=0, table_count=0
    )
    blank = deck.slide_layouts[6]
    for slide in slides:
        page = deck.slides.add_slide(blank)
        layout = get_layout(slide.layout)
        dark = layout.dark or is_dark(theme)
        background = theme.primary if layout.dark else theme.background
        page.background.fill.solid()
        page.background.fill.fore_color.rgb = _rgb(background)
        for element in sorted(slide.elements, key=lambda item: item.z_index):
            payload = element.payload
            box = (element.x, element.y, element.w, element.h)
            if element.kind == "text":
                _text_box(page, box, payload, theme, slide.direction)
            elif element.kind == "shape":
                _shape(page, box, payload, theme)
            elif element.kind == "image":
                _image(page, box, payload, theme, result, dark)
            elif element.kind == "table":
                _table(page, box, payload, theme)
                result.table_count += 1
            elif element.kind == "chart":
                _chart(page, box, payload, theme)
                result.chart_count += 1
            elif element.kind == "diagram":
                _diagram(page, box, payload, theme)
            elif element.kind == "footer":
                _footer(page, box, payload, theme, slide_width, slide_height)
        if include_notes and slide.notes.strip():
            page.notes_slide.notes_text_frame.text = slide.notes.strip()
            result.notes_count += 1
        result.slide_count += 1

    output_path.parent.mkdir(parents=True, exist_ok=True)
    deck.save(str(output_path))
    return result


def _rgb(value: str) -> RGBColor:
    return RGBColor.from_string(value.lstrip("#").upper())


def _font(run, name: str, size: float, bold: bool, color: str, direction: str) -> None:
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = name
    run.font.color.rgb = _rgb(color)
    rpr = run._r.get_or_add_rPr()
    for tag in ("a:cs", "a:ea"):
        node = rpr.find(qn(tag))
        if node is None:
            node = etree.SubElement(rpr, qn(tag))
        node.set("typeface", name)
    if direction == "rtl":
        rpr.set("lang", "ar-SA")


def _paragraph_props(
    paragraph, *, direction: str, align: str, bullets: bool, numbered: bool
) -> None:
    paragraph.alignment = {
        "center": PP_ALIGN.CENTER,
        "end": PP_ALIGN.RIGHT if direction == "ltr" else PP_ALIGN.LEFT,
        "start": PP_ALIGN.RIGHT if direction == "rtl" else PP_ALIGN.LEFT,
    }.get(align, PP_ALIGN.LEFT)
    ppr = paragraph._p.get_or_add_pPr()
    if direction == "rtl":
        ppr.set("rtl", "1")
    if bullets:
        ppr.set("marL", "228600")
        ppr.set("indent", "-228600")
        bu = etree.SubElement(ppr, qn("a:buChar"))
        bu.set("char", "•")
    elif numbered:
        ppr.set("marL", "285750")
        ppr.set("indent", "-285750")
        bu = etree.SubElement(ppr, qn("a:buAutoNum"))
        bu.set("type", "arabicPeriod")


def _text_box(page, box, payload: dict[str, Any], theme: ThemeTokens, slide_direction: str) -> None:
    x, y, w, h = box
    shape = page.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = shape.text_frame
    frame.word_wrap = True
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.vertical_anchor = MSO_ANCHOR.TOP
    frame.margin_left = Inches(0.04)
    frame.margin_right = Inches(0.04)
    frame.margin_top = Inches(0.02)
    frame.margin_bottom = Inches(0.02)
    direction = payload.get("direction", slide_direction)
    role = payload.get("role", "body")
    font_name = (
        payload.get("heading_font") if role in {"title", "subtitle"} else payload.get("font_family")
    )
    font_name = font_name or (theme.arabic_body_font if direction == "rtl" else theme.body_font)
    size = float(payload.get("font_size", theme.body_size))
    color = payload.get("color", theme.text)
    align = payload.get("align", "start")
    bullets = bool(payload.get("bullets"))
    numbered = bool(payload.get("numbered"))
    paragraphs = payload.get("paragraphs") or []
    text = payload.get("text") or ""
    lines = list(paragraphs) if paragraphs else text.split("\n")
    for index, line in enumerate(lines):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.space_after = Pt(4)
        _paragraph_props(
            paragraph, direction=direction, align=align, bullets=bullets, numbered=numbered
        )
        run = paragraph.add_run()
        run.text = line
        _font(run, font_name, size, bool(payload.get("bold")), color, direction)


def _shape(page, box, payload: dict[str, Any], theme: ThemeTokens) -> None:
    x, y, w, h = box
    shape_type = {
        "round_rect": MSO_SHAPE.ROUNDED_RECTANGLE,
        "rect": MSO_SHAPE.RECTANGLE,
        "ellipse": MSO_SHAPE.OVAL,
        "chevron": MSO_SHAPE.CHEVRON,
        "triangle": MSO_SHAPE.ISOSCELES_TRIANGLE,
    }.get(payload.get("shape", "rect"), MSO_SHAPE.RECTANGLE)
    shape = page.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    fill = payload.get("fill")
    if fill:
        shape.fill.solid()
        shape.fill.fore_color.rgb = _rgb(fill)
    else:
        shape.fill.background()
    line = payload.get("line")
    if line:
        shape.line.color.rgb = _rgb(line)
        shape.line.width = Pt(1)
    else:
        shape.line.fill.background()
    shape.shadow.inherit = False
    text = payload.get("text")
    if text:
        frame = shape.text_frame
        frame.word_wrap = True
        direction = payload.get("direction", "ltr")
        paragraph = frame.paragraphs[0]
        paragraph.alignment = PP_ALIGN.RIGHT if direction == "rtl" else PP_ALIGN.LEFT
        run = paragraph.add_run()
        run.text = text
        _font(
            run,
            theme.arabic_body_font if direction == "rtl" else theme.body_font,
            float(payload.get("font_size", theme.body_size)),
            bool(payload.get("bold", False)),
            payload.get("text_color", theme.text),
            direction,
        )


def _image(
    page, box, payload: dict[str, Any], theme: ThemeTokens, result: RenderResult, dark: bool
) -> None:
    x, y, w, h = box
    path = Path(payload.get("path", "")) if payload.get("path") else None
    if path is None or not path.exists():
        result.warnings.append(f"Missing image: {payload.get('asset_id', 'unknown')}")
        placeholder = page.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)
        )
        placeholder.fill.solid()
        placeholder.fill.fore_color.rgb = _rgb(theme.surface if not dark else theme.secondary)
        placeholder.line.color.rgb = _rgb(theme.muted)
        return
    from PIL import Image

    with Image.open(path) as image:
        width_px, height_px = image.size
    offset_x, offset_y, fit_w, fit_h = fit_box(width_px, height_px, w, h)
    page.shapes.add_picture(
        str(path),
        Inches(x + offset_x),
        Inches(y + offset_y),
        Inches(fit_w),
        Inches(fit_h),
    )
    result.image_count += 1
    caption = payload.get("caption")
    if caption:
        caption_box = page.shapes.add_textbox(
            Inches(x), Inches(y + h + 0.04), Inches(w), Inches(0.3)
        )
        paragraph = caption_box.text_frame.paragraphs[0]
        paragraph.alignment = PP_ALIGN.CENTER
        run = paragraph.add_run()
        run.text = caption
        _font(run, theme.body_font, theme.caption_size, False, theme.muted, "ltr")


def _table(page, box, payload: dict[str, Any], theme: ThemeTokens) -> None:
    x, y, w, h = box
    spec = payload["table"]
    columns = spec["columns"]
    rows = spec["rows"]
    shape = page.shapes.add_table(
        len(rows) + 1, len(columns), Inches(x), Inches(y), Inches(w), Inches(h)
    )
    table = shape.table
    widths = payload.get("column_widths") or [w / len(columns)] * len(columns)
    for index, width in enumerate(widths[: len(columns)]):
        table.columns[index].width = Inches(width)
    font_size = float(payload.get("font_size", 12))
    direction = payload.get("direction", "ltr")
    for column_index, header in enumerate(columns):
        cell = table.cell(0, column_index)
        cell.text = ""
        paragraph = cell.text_frame.paragraphs[0]
        _paragraph_props(
            paragraph, direction=direction, align="start", bullets=False, numbered=False
        )
        run = paragraph.add_run()
        run.text = str(header)
        _font(
            run,
            theme.body_font,
            font_size,
            True,
            payload.get("header_text", theme.background),
            direction,
        )
        cell.fill.solid()
        cell.fill.fore_color.rgb = _rgb(payload.get("header_fill", theme.primary))
    for row_index, row in enumerate(rows, start=1):
        for column_index, value in enumerate(row[: len(columns)]):
            cell = table.cell(row_index, column_index)
            cell.text = ""
            paragraph = cell.text_frame.paragraphs[0]
            alignment = (
                (payload.get("alignment") or [])[column_index]
                if column_index < len(payload.get("alignment") or [])
                else "start"
            )
            _paragraph_props(
                paragraph, direction=direction, align=alignment, bullets=False, numbered=False
            )
            run = paragraph.add_run()
            run.text = str(value)
            _font(
                run,
                theme.body_font,
                font_size,
                False,
                payload.get("body_text", theme.text),
                direction,
            )
            cell.fill.solid()
            cell.fill.fore_color.rgb = _rgb(
                payload.get("alt_fill", theme.surface) if row_index % 2 == 0 else theme.background
            )


def _chart(page, box, payload: dict[str, Any], theme: ThemeTokens) -> None:
    x, y, w, h = box
    spec = payload["chart"]
    colors = payload.get("colors") or list(theme.chart_colors)
    kind = spec.get("kind", "column")
    if kind == "scatter":
        data = XyChartData()
        for series in spec["series"]:
            series_data = data.add_series(series["name"])
            for index, value in enumerate(series["values"]):
                series_data.add_data_point(index + 1, value)
        chart_type = XL_CHART_TYPE.XY_SCATTER
    else:
        data = CategoryChartData()
        data.categories = spec["categories"]
        for series in spec["series"]:
            data.add_series(series["name"], series["values"])
        chart_type = CHART_TYPES.get(kind, XL_CHART_TYPE.COLUMN_CLUSTERED)
    graphic = page.shapes.add_chart(chart_type, Inches(x), Inches(y), Inches(w), Inches(h), data)
    chart = graphic.chart
    chart.has_title = bool(spec.get("title"))
    if spec.get("title"):
        chart.chart_title.text_frame.text = spec["title"]
        for paragraph in chart.chart_title.text_frame.paragraphs:
            for run in paragraph.runs:
                run.font.size = Pt(theme.heading_size - 6)
                run.font.name = theme.body_font
    chart.has_legend = bool(spec.get("show_legend", True))
    if chart.has_legend:
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
        chart.legend.include_in_layout = False
    plot = chart.plots[0]
    plot.has_data_labels = bool(spec.get("show_labels", True))
    if plot.has_data_labels:
        plot.data_labels.font.size = Pt(10)
        plot.data_labels.font.name = theme.body_font
    if kind in {"bar", "column", "line", "area"}:
        for index, series in enumerate(chart.series):
            color = colors[index % len(colors)]
            if kind in {"bar", "column", "area"}:
                series.format.fill.solid()
                series.format.fill.fore_color.rgb = _rgb(color)
            else:
                series.format.line.color.rgb = _rgb(color)
                series.format.line.width = Pt(2)
    elif kind in {"pie", "doughnut"} and len(chart.series):
        series = chart.series[0]
        for index, point in enumerate(series.points):
            point.format.fill.solid()
            point.format.fill.fore_color.rgb = _rgb(colors[index % len(colors)])


def _diagram(page, box, payload: dict[str, Any], theme: ThemeTokens) -> None:
    x, y, w, h = box
    nodes = payload.get("nodes", [])
    by_id = {node["id"]: node for node in nodes}
    for edge in payload.get("edges", []):
        connector = page.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT,
            Inches(edge["x1"]),
            Inches(edge["y1"]),
            Inches(edge["x2"]),
            Inches(edge["y2"]),
        )
        connector.line.color.rgb = _rgb(theme.muted)
        connector.line.width = Pt(1.5)
        tail = etree.SubElement(connector.line._get_or_add_ln(), qn("a:tailEnd"))
        tail.set("type", "triangle")
    for node in nodes:
        shape = page.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE,
            Inches(node["x"]),
            Inches(node["y"]),
            Inches(node["w"]),
            Inches(node["h"]),
        )
        shape.fill.solid()
        shape.fill.fore_color.rgb = _rgb(payload.get("primary", theme.primary))
        shape.line.color.rgb = _rgb(payload.get("secondary", theme.secondary))
        shape.line.width = Pt(1)
        shape.shadow.inherit = False
        frame = shape.text_frame
        frame.word_wrap = True
        paragraph = frame.paragraphs[0]
        paragraph.alignment = PP_ALIGN.CENTER
        run = paragraph.add_run()
        run.text = node["label"]
        _font(
            run, theme.body_font, float(node.get("font_size", 14)), False, theme.background, "ltr"
        )
    _ = by_id


def _footer(
    page, box, payload: dict[str, Any], theme: ThemeTokens, slide_width: float, slide_height: float
) -> None:
    x, y, w, h = box
    direction = payload.get("direction", "ltr")
    text = payload.get("text", "")
    number = payload.get("number", "")
    if text:
        shape = page.shapes.add_textbox(Inches(x), Inches(y), Inches(w * 0.75), Inches(h))
        paragraph = shape.text_frame.paragraphs[0]
        paragraph.alignment = PP_ALIGN.RIGHT if direction == "rtl" else PP_ALIGN.LEFT
        run = paragraph.add_run()
        run.text = text
        _font(
            run,
            theme.body_font,
            float(payload.get("font_size", 11)),
            False,
            payload.get("color", theme.muted),
            direction,
        )
    if number:
        shape = page.shapes.add_textbox(
            Inches(x + w * 0.75), Inches(y), Inches(w * 0.25), Inches(h)
        )
        paragraph = shape.text_frame.paragraphs[0]
        paragraph.alignment = PP_ALIGN.LEFT if direction == "rtl" else PP_ALIGN.RIGHT
        run = paragraph.add_run()
        run.text = number
        _font(
            run,
            theme.body_font,
            float(payload.get("font_size", 11)),
            False,
            payload.get("color", theme.muted),
            direction,
        )
    _ = slide_width, slide_height
