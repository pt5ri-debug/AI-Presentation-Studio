"""PDF export.

Two engines, in order of fidelity:

1. LibreOffice headless converts the generated PPTX (best font fidelity, used on
   Windows when LibreOffice is installed).
2. A native vector renderer draws the same composed slide model with ReportLab,
   including Arabic shaping, so PDF export still works without LibreOffice.

The result is validated (PDF header, page count, page size) before it is recorded;
a failed conversion is reported as an error, never as a renamed PPTX.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from arabic_reshaper import reshape as shape_arabic
from bidi.algorithm import get_display
from PIL import Image
from pypdf import PdfReader
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as pdf_canvas

from app.core.errors import ValidationFailed
from app.domain.schemas.presentation import Slide, ThemeTokens
from app.presentation.layouts import get_layout
from app.presentation.media import fit_box
from app.presentation.themes import is_dark
from app.presentation.typography import has_arabic, wrap_text

SOFFICE_CANDIDATES = (
    "soffice",
    "libreoffice",
    r"C:\Program Files\LibreOffice\program\soffice.exe",
    r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
)
FONT_CANDIDATES = {
    "regular": (
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/Library/Fonts/Arial.ttf",
    ),
    "bold": (
        r"C:\Windows\Fonts\seguisb.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/Library/Fonts/Arial Bold.ttf",
    ),
}


@dataclass
class PdfResult:
    path: Path
    engine: str
    page_count: int
    page_width_pt: float
    page_height_pt: float
    warnings: list[str] = field(default_factory=list)


def find_soffice() -> str | None:
    override = os.environ.get("APS_SOFFICE_PATH")
    if override and Path(override).exists():
        return override
    for candidate in SOFFICE_CANDIDATES:
        found = shutil.which(candidate) if not candidate.startswith("C:") else candidate
        if found and Path(found).exists():
            return found
    return None


def export_pdf(
    *,
    slides: list[Slide],
    theme: ThemeTokens,
    slide_width: float,
    slide_height: float,
    output_path: Path,
    pptx_path: Path | None = None,
    title: str = "",
) -> PdfResult:
    soffice = find_soffice()
    if soffice and pptx_path and pptx_path.exists():
        try:
            return _convert_with_soffice(soffice, pptx_path, output_path, slide_width, slide_height)
        except (OSError, subprocess.SubprocessError, ValidationFailed):
            pass
    result = _render_native(slides, theme, slide_width, slide_height, output_path, title)
    return result


def _convert_with_soffice(
    soffice: str, pptx_path: Path, output_path: Path, width: float, height: float
) -> PdfResult:
    with tempfile.TemporaryDirectory() as tmp:
        completed = subprocess.run(  # noqa: S603 - fixed binary, generated input
            [soffice, "--headless", "--convert-to", "pdf", "--outdir", tmp, str(pptx_path)],
            capture_output=True,
            timeout=180,
            check=False,
        )
        produced = Path(tmp) / f"{pptx_path.stem}.pdf"
        if completed.returncode != 0 or not produced.exists():
            raise ValidationFailed("LibreOffice could not convert the presentation.")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(produced, output_path)
    page_count, page_w, page_h = _validate_pdf(output_path, width, height)
    return PdfResult(output_path, "libreoffice", page_count, page_w, page_h)


def _validate_pdf(path: Path, width: float, height: float) -> tuple[int, float, float]:
    if not path.exists() or path.stat().st_size < 500:
        raise ValidationFailed("The PDF export is empty.")
    with path.open("rb") as handle:
        if handle.read(5) != b"%PDF-":
            raise ValidationFailed("The exported file is not a PDF.")
    reader = PdfReader(str(path))
    if not reader.pages:
        raise ValidationFailed("The exported PDF has no pages.")
    box = reader.pages[0].mediabox
    expected_w = width * 72
    expected_h = height * 72
    page_w, page_h = float(box.width), float(box.height)
    if abs(page_w - expected_w) > 6 or abs(page_h - expected_h) > 6:
        raise ValidationFailed(
            f"PDF page size {page_w:.0f}x{page_h:.0f} pt does not match the slide size."
        )
    return len(reader.pages), page_w, page_h


# --------------------------------------------------------------------- native
def _register_fonts() -> tuple[str, str, str]:
    regular = next((path for path in FONT_CANDIDATES["regular"] if Path(path).exists()), "")
    bold = next((path for path in FONT_CANDIDATES["bold"] if Path(path).exists()), "")
    if not regular:
        return "Helvetica", "Helvetica-Bold", "Helvetica"
    if "ApsLatin" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("ApsLatin", regular))
        pdfmetrics.registerFont(TTFont("ApsLatin-Bold", bold or regular))
        pdfmetrics.registerFont(TTFont("ApsArabic", regular))
        pdfmetrics.registerFont(TTFont("ApsArabic-Bold", bold or regular))
    return "ApsLatin", "ApsLatin-Bold", "ApsArabic"


def _shaped(text: str, direction: str) -> str:
    if has_arabic(text):
        shaped = get_display(shape_arabic(text))
        return shaped
    return text


def _render_native(
    slides: list[Slide],
    theme: ThemeTokens,
    slide_width: float,
    slide_height: float,
    output_path: Path,
    title: str,
) -> PdfResult:
    latin, latin_bold, arabic = _register_fonts()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    width_pt = slide_width * 72
    height_pt = slide_height * 72
    pdf = pdf_canvas.Canvas(str(output_path), pagesize=(width_pt, height_pt))
    pdf.setTitle(title)
    pdf.setAuthor("AI Presentation Studio")
    warnings: list[str] = []
    for slide in slides:
        layout = get_layout(slide.layout)
        dark = layout.dark or is_dark(theme)
        background = theme.primary if layout.dark else theme.background
        pdf.setFillColor(HexColor(background))
        pdf.rect(0, 0, width_pt, height_pt, stroke=0, fill=1)
        for element in sorted(slide.elements, key=lambda item: item.z_index):
            payload = element.payload
            box = (
                element.x * 72,
                height_pt - (element.y + element.h) * 72,
                element.w * 72,
                element.h * 72,
            )
            if element.kind == "text":
                _draw_text(pdf, box, payload, theme, latin, latin_bold, arabic)
            elif element.kind == "shape":
                _draw_shape(pdf, box, payload, theme)
            elif element.kind == "image":
                _draw_image(pdf, box, payload, theme, dark, warnings)
            elif element.kind == "table":
                _draw_table(pdf, box, payload, theme, latin, latin_bold, arabic)
            elif element.kind == "chart":
                _draw_chart(pdf, box, payload, theme, latin, arabic)
            elif element.kind == "diagram":
                _draw_diagram(pdf, box, payload, theme, latin, arabic, height_pt)
            elif element.kind == "footer":
                _draw_footer(pdf, box, payload, theme, latin, arabic)
        pdf.showPage()
    pdf.save()
    page_count, page_w, page_h = _validate_pdf(output_path, slide_width, slide_height)
    return PdfResult(output_path, "native", page_count, page_w, page_h, warnings)


def _draw_text(
    pdf, box, payload, theme: ThemeTokens, latin: str, latin_bold: str, arabic: str
) -> None:
    x, y, w, h = box
    direction = payload.get("direction", "ltr")
    text = payload.get("text") or ""
    paragraphs = payload.get("paragraphs") or text.split("\n")
    size = float(payload.get("font_size", theme.body_size))
    color = payload.get("color", theme.text)
    font = arabic if direction == "rtl" else (latin_bold if payload.get("bold") else latin)
    pdf.setFillColor(HexColor(color))
    pdf.setFont(font, size)
    line_height = size * 1.22
    cursor = y + h - size
    align = payload.get("align", "start")
    bullets = bool(payload.get("bullets"))
    for paragraph in paragraphs:
        indent = 12 if bullets else 0
        lines = wrap_text(str(paragraph), (w - indent) / 72, size, direction)
        first = True
        for line in lines:
            display = _shaped(line, direction)
            if cursor < y - line_height:
                return
            if direction == "rtl" or align == "center":
                if align == "center" and direction != "rtl":
                    pdf.drawCentredString(x + w / 2, cursor, display)
                else:
                    pdf.drawRightString(x + w, cursor, display)
            else:
                prefix = "• " if bullets and first else ""
                pdf.drawString(x + indent, cursor, prefix + display)
            cursor -= line_height
            first = False
        cursor -= 2


def _draw_shape(pdf, box, payload, theme: ThemeTokens) -> None:
    x, y, w, h = box
    fill = payload.get("fill")
    line = payload.get("line")
    if fill:
        pdf.setFillColor(HexColor(fill))
    if line:
        pdf.setStrokeColor(HexColor(line))
        pdf.setLineWidth(1)
    shape = payload.get("shape", "rect")
    if shape == "ellipse":
        pdf.ellipse(x, y, x + w, y + h, stroke=1 if line else 0, fill=1 if fill else 0)
    elif shape == "round_rect":
        pdf.roundRect(x, y, w, h, 8, stroke=1 if line else 0, fill=1 if fill else 0)
    else:
        pdf.rect(x, y, w, h, stroke=1 if line else 0, fill=1 if fill else 0)
    text = payload.get("text")
    if text:
        size = float(payload.get("font_size", theme.body_size))
        pdf.setFillColor(HexColor(payload.get("text_color", theme.text)))
        pdf.setFont("Helvetica", size)
        pdf.drawCentredString(x + w / 2, y + h / 2 - size / 3, str(text)[:80])


def _draw_image(pdf, box, payload, theme: ThemeTokens, dark: bool, warnings: list[str]) -> None:
    x, y, w, h = box
    path = Path(payload.get("path", "")) if payload.get("path") else None
    if path is None or not path.exists():
        warnings.append(f"Missing image: {payload.get('asset_id', 'unknown')}")
        pdf.setFillColor(HexColor(theme.surface if not dark else theme.secondary))
        pdf.setStrokeColor(HexColor(theme.muted))
        pdf.roundRect(x, y, w, h, 8, stroke=1, fill=1)
        return
    with Image.open(path) as image:
        width_px, height_px = image.size
    offset_x, offset_y, fit_w, fit_h = fit_box(width_px, height_px, w / 72, h / 72)
    pdf.drawImage(
        str(path),
        x + offset_x * 72,
        y + offset_y * 72,
        width=fit_w * 72,
        height=fit_h * 72,
        preserveAspectRatio=True,
        mask="auto",
    )


def _draw_table(
    pdf, box, payload, theme: ThemeTokens, latin: str, latin_bold: str, arabic: str
) -> None:
    x, y, w, h = box
    spec = payload["table"]
    columns = spec["columns"]
    rows = spec["rows"]
    size = float(payload.get("font_size", 12))
    widths = payload.get("column_widths") or [w / 72 / len(columns)] * len(columns)
    widths_pt = [width * 72 for width in widths]
    header_height = max(18, size * 1.4)
    row_height = max(16, size * 1.4)
    pdf.setFillColor(HexColor(payload.get("header_fill", theme.primary)))
    pdf.rect(x, y + h - header_height, w, header_height, stroke=0, fill=1)
    pdf.setFillColor(HexColor(payload.get("header_text", theme.background)))
    font = arabic if payload.get("direction") == "rtl" else latin_bold
    pdf.setFont(font, size)
    cursor_x = x
    for index, column in enumerate(columns):
        pdf.drawString(cursor_x + 3, y + h - header_height + 4, str(column)[:40])
        cursor_x += widths_pt[index] if index < len(widths_pt) else w / len(columns)
    pdf.setFont(font, size - 0.5)
    cursor_y = y + h - header_height
    for row_index, row in enumerate(rows):
        cursor_y -= row_height
        if cursor_y < y:
            break
        if row_index % 2 == 0:
            pdf.setFillColor(HexColor(payload.get("alt_fill", theme.surface)))
            pdf.rect(x, cursor_y, w, row_height, stroke=0, fill=1)
        pdf.setFillColor(HexColor(payload.get("body_text", theme.text)))
        cursor_x = x
        for index, value in enumerate(row[: len(columns)]):
            pdf.drawString(cursor_x + 3, cursor_y + 4, str(value)[:48])
            cursor_x += widths_pt[index] if index < len(widths_pt) else w / len(columns)


def _draw_chart(pdf, box, payload, theme: ThemeTokens, latin: str, arabic: str) -> None:
    x, y, w, h = box
    spec = payload["chart"]
    colors = payload.get("colors") or list(theme.chart_colors)
    categories = spec.get("categories", [])
    series = spec.get("series", [])
    if not categories or not series:
        return
    kind = spec.get("kind", "column")
    title = spec.get("title")
    if title:
        pdf.setFillColor(HexColor(theme.text))
        pdf.setFont(latin, 12)
        pdf.drawString(x, y + h - 12, str(title)[:70])
        h -= 20
    values = [value for item in series for value in item["values"]]
    maximum = max(values) if values else 1
    maximum = maximum or 1
    label_size = 8
    plot_h = h - 24
    plot_w = w - 12
    if kind in {"pie", "doughnut"}:
        total = sum(values) or 1
        start = 90
        radius = max(10, min(w, plot_h) / 2 - 6)
        cx, cy = x + w / 2, y + plot_h / 2
        for index, value in enumerate(values):
            extent = 360 * (value / total)
            pdf.setFillColor(HexColor(colors[index % len(colors)]))
            pdf.wedge(
                cx - radius, cy - radius, cx + radius, cy + radius, start, -extent, stroke=0, fill=1
            )
            start -= extent
        return
    if kind == "bar":
        row_h = plot_h / max(1, len(categories))
        for s_index, item in enumerate(series):
            pdf.setFillColor(HexColor(colors[s_index % len(colors)]))
            for index, value in enumerate(item["values"]):
                length = plot_w * (value / maximum)
                pdf.rect(
                    x + 2,
                    y + 16 + index * row_h + s_index * (row_h * 0.12),
                    length,
                    max(4, row_h * 0.4),
                    stroke=0,
                    fill=1,
                )
    elif kind in {"column", "area", "line"}:
        slot = plot_w / max(1, len(categories))
        series_count = len(series)
        for s_index, item in enumerate(series):
            color = HexColor(colors[s_index % len(colors)])
            pdf.setFillColor(color)
            pdf.setStrokeColor(color)
            points: list[tuple[float, float]] = []
            for index, value in enumerate(item["values"]):
                bar_w = slot * 0.62 / series_count
                bar_x = x + index * slot + slot * 0.19 + s_index * bar_w
                bar_h = plot_h * (value / maximum)
                if kind == "column":
                    pdf.rect(bar_x, y + 16, bar_w, bar_h, stroke=0, fill=1)
                points.append((bar_x + bar_w / 2, y + 16 + bar_h))
            if kind in {"line", "area"} and len(points) > 1:
                pdf.setLineWidth(2)
                path = pdf.beginPath()
                path.moveTo(*points[0])
                for point in points[1:]:
                    path.lineTo(*point)
                pdf.drawPath(path, stroke=1, fill=0)
    elif kind == "scatter":
        for s_index, item in enumerate(series):
            pdf.setFillColor(HexColor(colors[s_index % len(colors)]))
            for index, value in enumerate(item["values"]):
                px = x + 16 + (index / max(1, len(item["values"]) - 1)) * (w - 32)
                py = y + 16 + plot_h * (value / maximum)
                pdf.circle(px, py, 3, stroke=0, fill=1)
    pdf.setFillColor(HexColor(theme.muted))
    pdf.setFont(arabic if payload.get("direction") == "rtl" else latin, label_size)
    if kind in {"bar"}:
        for index, category in enumerate(categories):
            label = _shaped(str(category), payload.get("direction", "ltr"))[:18]
            pdf.drawString(x + 2, y + 16 + index * (plot_h / max(1, len(categories))), label)
    else:
        slot = plot_w / max(1, len(categories))
        for index, category in enumerate(categories):
            label = _shaped(str(category), payload.get("direction", "ltr"))[:18]
            pdf.drawCentredString(x + index * slot + slot / 2, y + 4, label)


def _draw_diagram(
    pdf, box, payload, theme: ThemeTokens, latin: str, arabic: str, page_height: float
) -> None:
    nodes = payload.get("nodes", [])
    pdf.setStrokeColor(HexColor(theme.muted))
    pdf.setLineWidth(1.4)
    for edge in payload.get("edges", []):
        pdf.line(
            edge["x1"] * 72,
            page_height - edge["y1"] * 72,
            edge["x2"] * 72,
            page_height - edge["y2"] * 72,
        )
    for node in nodes:
        nx = node["x"] * 72
        ny = page_height - (node["y"] + node["h"]) * 72
        nw = node["w"] * 72
        nh = node["h"] * 72
        pdf.setFillColor(HexColor(payload.get("primary", theme.primary)))
        pdf.roundRect(nx, ny, nw, nh, 6, stroke=0, fill=1)
        pdf.setFillColor(HexColor(theme.background))
        pdf.setFont(latin, float(node.get("font_size", 14)))
        pdf.drawCentredString(nx + nw / 2, ny + nh / 2 - 4, str(node["label"])[:60])


def _draw_footer(pdf, box, payload, theme: ThemeTokens, latin: str, arabic: str) -> None:
    x, y, w, h = box
    direction = payload.get("direction", "ltr")
    pdf.setFillColor(HexColor(payload.get("color", theme.muted)))
    pdf.setFont(arabic if direction == "rtl" else latin, float(payload.get("font_size", 10)))
    if payload.get("text"):
        if direction == "rtl":
            pdf.drawRightString(x + w, y + 4, _shaped(payload["text"], direction))
        else:
            pdf.drawString(x, y + 4, payload["text"])
    if payload.get("number"):
        if direction == "rtl":
            pdf.drawString(x, y + 4, payload["number"])
        else:
            pdf.drawRightString(x + w, y + 4, payload["number"])
