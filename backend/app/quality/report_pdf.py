"""PDF rendering for the Phase 6 quality review report.

The report is generated from persisted review data only. It records the model
measurements that produced each finding and states explicitly that visual checks
are not a substitute for opening the PPTX in Microsoft PowerPoint.
"""

from __future__ import annotations

from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas

from app.domain.schemas.quality import QualityFinding, QualityReportPreview
from app.presentation.pdf_export import _register_fonts, _shaped

PAGE_WIDTH = 595.0
PAGE_HEIGHT = 842.0
MARGIN = 42.0
LINE_HEIGHT = 13.0
BODY_SIZE = 8.5
SMALL_SIZE = 7.5
TITLE_SIZE = 17.0
SEVERITY_COLORS = {
    "CRITICAL": "#B42318",
    "MAJOR": "#B25E09",
    "MINOR": "#7A5AF8",
    "SUGGESTION": "#12805C",
}


def render_quality_report(report: QualityReportPreview, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    regular, bold, _ = _register_fonts()
    pdf = canvas.Canvas(str(output_path), pagesize=(PAGE_WIDTH, PAGE_HEIGHT))
    pdf.setTitle(f"Quality report — {report.title}")
    pdf.setAuthor("AI Presentation Studio")
    state = {"y": PAGE_HEIGHT - MARGIN, "page": 1}

    def new_page() -> None:
        _footer(pdf, state["page"], regular)
        pdf.showPage()
        state["page"] += 1
        state["y"] = PAGE_HEIGHT - MARGIN

    def ensure(height: float) -> None:
        if state["y"] - height < 54:
            new_page()

    def text(
        value: str,
        *,
        size: float = BODY_SIZE,
        font: str = regular,
        color: str = "#131A2A",
        indent: float = 0.0,
        leading: float = LINE_HEIGHT,
    ) -> None:
        if not value:
            return
        width = PAGE_WIDTH - 2 * MARGIN - indent
        for line in _wrap(value, font, size, width):
            ensure(leading)
            pdf.setFont(font, size)
            pdf.setFillColor(HexColor(color))
            pdf.drawString(MARGIN + indent, state["y"], line)
            state["y"] -= leading

    def heading(value: str) -> None:
        state["y"] -= 8
        ensure(24)
        text(value, size=11.5, font=bold, color="#1F6FEB", leading=15)
        pdf.setStrokeColor(HexColor("#D6DEEB"))
        pdf.line(MARGIN, state["y"] + 3, PAGE_WIDTH - MARGIN, state["y"] + 3)
        state["y"] -= 6

    def finding(item: QualityFinding, index: int) -> None:
        ensure(38)
        color = SEVERITY_COLORS.get(item.severity, "#131A2A")
        pdf.setFillColor(HexColor(color))
        pdf.setFont(bold, 9)
        pdf.drawString(
            MARGIN, state["y"], f"{index}. [{item.severity}] {_shaped(item.title, "rtl")}"
        )
        state["y"] -= LINE_HEIGHT
        meta = f"{item.category} · {item.detection_method} · {item.confidence} · {item.status}"
        if item.slide_id:
            meta += f" · slide {item.slide_id[:8]}"
        text(meta, size=SMALL_SIZE, color="#4D5872", indent=12, leading=10)
        if item.description:
            text(f"Evidence: {item.description}", size=SMALL_SIZE, indent=12, leading=10)
        if item.reason:
            text(f"Reason: {item.reason}", size=SMALL_SIZE, indent=12, leading=10)
        if item.recommendation:
            text(
                f"Recommended correction: {item.recommendation}",
                size=SMALL_SIZE,
                indent=12,
                leading=10,
            )
        if item.resolution_note:
            text(f"Resolution: {item.resolution_note}", size=SMALL_SIZE, indent=12, leading=10)
        state["y"] -= 4

    pdf.setFillColor(HexColor("#1F6FEB"))
    pdf.rect(0, PAGE_HEIGHT - 88, PAGE_WIDTH, 88, stroke=0, fill=1)
    pdf.setFillColor(HexColor("#FFFFFF"))
    pdf.setFont(bold, TITLE_SIZE)
    pdf.drawString(MARGIN, PAGE_HEIGHT - 48, "Quality Review Report")
    pdf.setFont(regular, 10)
    pdf.drawString(MARGIN, PAGE_HEIGHT - 67, _shaped(report.title[:90], "rtl"))
    state["y"] = PAGE_HEIGHT - 108

    heading("Presentation")
    text(f"Project: {report.project_name or '—'}")
    text(f"Presentation: {report.title}")
    text(
        f"Version: {report.version} · Review scope: {report.scope} · "
        f"Result: {report.overall_result}"
    )
    text(
        f"Review date: {report.review_date.isoformat() if report.review_date else '—'}"
        f" · Reviewer: {report.reviewer or '—'}"
    )
    text(f"Review run: {report.review_run_id or '—'}")
    text(
        "Checks performed: "
        + (", ".join(report.checks_performed) if report.checks_performed else "—")
    )
    text(
        "Visual checks measure the stored slide model. They do not prove that Microsoft "
        "PowerPoint rendered the file correctly; open the exported PPTX for final visual "
        "verification.",
        size=SMALL_SIZE,
        color="#4D5872",
    )

    heading("Findings summary")
    summary = report.findings_summary
    text(
        f"Total {summary.get('total', 0)} · Open {summary.get('open', 0)} · "
        f"Resolved {summary.get('resolved', 0)} · Critical {summary.get('critical', 0)} · "
        f"Major {summary.get('major', 0)} · Minor {summary.get('minor', 0)} · "
        f"Suggestion {summary.get('suggestion', 0)}"
    )
    text(
        "Severity distribution: "
        + ", ".join(f"{key} {value}" for key, value in report.severity_distribution.items())
    )
    text(
        "Category distribution: "
        + ", ".join(f"{key} {value}" for key, value in report.category_distribution.items())
    )
    text(f"Approval status: {report.approval_status}")

    heading("Detailed findings")
    if not report.findings:
        text("No findings were recorded for this review run.")
    for index, item in enumerate(report.findings, start=1):
        finding(item, index)

    if report.exceptions:
        heading("Approved exceptions")
        for item in report.exceptions:
            text(
                f"{item.finding_id[:8]} · {item.justification} · approved by {item.actor}",
                size=SMALL_SIZE,
                indent=8,
                leading=10,
            )

    _footer(pdf, state["page"], regular)
    pdf.save()


def _footer(pdf: canvas.Canvas, page: int, font: str) -> None:
    pdf.setFont(font, 7)
    pdf.setFillColor(HexColor("#6B7280"))
    pdf.drawString(MARGIN, 28, "AI Presentation Studio · Quality Review Report")
    pdf.drawRightString(PAGE_WIDTH - MARGIN, 28, f"Page {page}")


def _wrap(value: str, font: str, size: float, width: float) -> list[str]:
    shaped = _shaped(value, "rtl")
    words = shaped.split()
    if not words:
        return []
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        if pdfmetrics.stringWidth(candidate, font, size) <= width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines
