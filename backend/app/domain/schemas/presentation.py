"""Typed contracts for the visual and PowerPoint engine (Phase 5).

A presentation belongs to one project and one approved training plan, and reads
its training material from a Phase 4 content package. Slides are the editable
unit; their composed elements are stored alongside so the preview, the PPTX and
the PDF all come from the same model.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

PresentationLanguage = Literal["en", "ar", "mixed"]
Direction = Literal["ltr", "rtl"]
PresentationStatus = Literal["draft", "planned", "generated", "edited", "exported", "archived"]
PresentationScope = Literal["program", "day", "session", "topic"]
ContentDepth = Literal["concise", "standard", "detailed", "comprehensive"]
TrainingLevel = Literal["beginner", "intermediate", "advanced", "expert"]
VisualStyle = Literal["clean", "technical", "editorial", "bold"]
SlideLayout = Literal[
    "title",
    "course_overview",
    "agenda",
    "section_divider",
    "objectives",
    "topic_intro",
    "concept",
    "text_image",
    "image_focus",
    "two_column",
    "cards",
    "process_flow",
    "workflow",
    "timeline",
    "hierarchy",
    "procedure",
    "technical_diagram",
    "chart",
    "table",
    "case_study",
    "exercise",
    "group_activity",
    "quiz",
    "assessment",
    "takeaways",
    "summary",
    "references",
    "closing",
]
ElementKind = Literal["text", "image", "shape", "table", "chart", "diagram", "footer"]
AssetSource = Literal["user_upload", "verified_external", "ai_generated", "unverified"]
Verification = Literal["verified", "user_provided", "ai_generated", "unverified"]
ExportKind = Literal["pptx", "pdf"]
ExportStatus = Literal["completed", "failed"]
JobKind = Literal["plan", "generate", "export"]
JobStatus = Literal["queued", "running", "completed", "failed", "cancelled"]
DiagramKind = Literal["flow", "hierarchy", "timeline", "comparison", "relationship"]
ChartKind = Literal["bar", "column", "line", "pie", "doughnut", "area", "scatter"]

MAX_TITLE = 200
MAX_TEXT = 40000
MAX_SHORT = 500
MAX_ITEMS = 200
MAX_SLIDES = 400


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# ---------------------------------------------------------------------- themes
class ThemeTokens(StrictModel):
    primary: str = Field(default="#1F6FEB", pattern=r"^#[0-9A-Fa-f]{6}$")
    secondary: str = Field(default="#7B5CF0", pattern=r"^#[0-9A-Fa-f]{6}$")
    accent: str = Field(default="#12805C", pattern=r"^#[0-9A-Fa-f]{6}$")
    background: str = Field(default="#FFFFFF", pattern=r"^#[0-9A-Fa-f]{6}$")
    surface: str = Field(default="#F4F6FB", pattern=r"^#[0-9A-Fa-f]{6}$")
    text: str = Field(default="#131A2A", pattern=r"^#[0-9A-Fa-f]{6}$")
    muted: str = Field(default="#4D5872", pattern=r"^#[0-9A-Fa-f]{6}$")
    heading_font: str = Field(default="Segoe UI Semibold", max_length=80)
    body_font: str = Field(default="Segoe UI", max_length=80)
    arabic_heading_font: str = Field(default="Segoe UI", max_length=80)
    arabic_body_font: str = Field(default="Segoe UI", max_length=80)
    title_size: int = Field(default=34, ge=20, le=48)
    heading_size: int = Field(default=24, ge=14, le=36)
    body_size: int = Field(default=17, ge=11, le=28)
    caption_size: int = Field(default=11, ge=8, le=16)
    show_slide_numbers: bool = True
    footer_text: str = Field(default="", max_length=200)
    chart_colors: list[str] = Field(
        default_factory=lambda: ["#1F6FEB", "#7B5CF0", "#12805C", "#B25E09", "#C0362C"]
    )


class ThemeBase(StrictModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=MAX_SHORT)
    tokens: ThemeTokens = Field(default_factory=ThemeTokens)


class ThemeCreate(ThemeBase):
    key: str | None = Field(default=None, pattern=r"^[a-z0-9][a-z0-9-]{1,59}$")
    project_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")


class ThemeUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=MAX_SHORT)
    tokens: ThemeTokens | None = None


class Theme(ThemeBase):
    id: str
    key: str
    project_id: str | None = None
    builtin: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ThemeList(StrictModel):
    items: list[Theme]
    total: int = Field(ge=0)


# ------------------------------------------------------------------ slide body
class ColumnSpec(StrictModel):
    heading: str = Field(default="", max_length=MAX_TITLE)
    items: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)


class CardSpec(StrictModel):
    title: str = Field(default="", max_length=MAX_TITLE)
    text: str = Field(default="", max_length=MAX_SHORT)


class DiagramNode(StrictModel):
    id: str = Field(min_length=1, max_length=80)
    label: str = Field(min_length=1, max_length=MAX_TITLE)
    group: str = Field(default="", max_length=80)


class DiagramEdge(StrictModel):
    source: str = Field(min_length=1, max_length=80)
    target: str = Field(min_length=1, max_length=80)
    label: str = Field(default="", max_length=80)


class DiagramSpec(StrictModel):
    kind: DiagramKind = "flow"
    nodes: list[DiagramNode] = Field(default_factory=list, max_length=40)
    edges: list[DiagramEdge] = Field(default_factory=list, max_length=60)
    direction: Direction = "ltr"

    @model_validator(mode="after")
    def _edges_reference_nodes(self) -> DiagramSpec:
        known = {node.id for node in self.nodes}
        for edge in self.edges:
            if edge.source not in known or edge.target not in known:
                raise ValueError("Diagram edges must reference existing nodes.")
        return self


class ChartSeries(StrictModel):
    name: str = Field(min_length=1, max_length=80)
    values: list[float] = Field(min_length=1, max_length=60)


class ChartSpec(StrictModel):
    kind: ChartKind = "column"
    title: str = Field(default="", max_length=MAX_TITLE)
    categories: list[str] = Field(default_factory=list, max_length=60)
    series: list[ChartSeries] = Field(default_factory=list, max_length=6)
    unit: str = Field(default="", max_length=40)
    show_legend: bool = True
    show_labels: bool = True

    @model_validator(mode="after")
    def _series_match_categories(self) -> ChartSpec:
        if self.series and not self.categories:
            raise ValueError("A chart with series needs categories.")
        for series in self.series:
            if len(series.values) != len(self.categories):
                raise ValueError("Every chart series must match the category count.")
        return self


class TableSpec(StrictModel):
    columns: list[str] = Field(min_length=1, max_length=12)
    rows: list[list[str]] = Field(default_factory=list, max_length=200)
    column_align: list[Literal["left", "center", "right"]] = Field(default_factory=list)
    caption: str = Field(default="", max_length=MAX_SHORT)

    @model_validator(mode="after")
    def _rows_match_columns(self) -> TableSpec:
        for row in self.rows:
            if len(row) != len(self.columns):
                raise ValueError("Every table row must match the column count.")
        return self


class ImageRef(StrictModel):
    asset_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    caption: str = Field(default="", max_length=MAX_SHORT)
    alt: str = Field(default="", max_length=MAX_SHORT)


class SlideBody(StrictModel):
    bullets: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    columns: list[ColumnSpec] = Field(default_factory=list, max_length=3)
    cards: list[CardSpec] = Field(default_factory=list, max_length=6)
    steps: list[str] = Field(default_factory=list, max_length=20)
    table: TableSpec | None = None
    chart: ChartSpec | None = None
    diagram: DiagramSpec | None = None
    image: ImageRef | None = None
    quote: str = Field(default="", max_length=MAX_TEXT)
    answer: str = Field(default="", max_length=MAX_TEXT)
    note: str = Field(default="", max_length=MAX_TEXT)


# ------------------------------------------------------------------- settings
class PresentationSettings(StrictModel):
    content_depth: ContentDepth = "standard"
    visual_style: VisualStyle = "clean"
    training_level: TrainingLevel = "intermediate"
    target_audience: str = Field(default="", max_length=MAX_SHORT)
    branding_text: str = Field(default="", max_length=200)
    show_slide_numbers: bool = True
    include_notes: bool = True
    preferred_visuals: bool = True
    slide_size: Literal["16:9", "4:3"] = "16:9"


class PresentationCreate(StrictModel):
    project_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    plan_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    package_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    title: str | None = Field(default=None, min_length=1, max_length=MAX_TITLE)
    description: str | None = Field(default=None, max_length=MAX_TEXT)
    language: PresentationLanguage | None = None
    direction: Direction | None = None
    theme_key: str | None = Field(default=None, max_length=60)
    scope: PresentationScope = "program"
    scope_id: str | None = None
    include_notes: bool | None = None
    target_slide_count: int | None = Field(default=None, ge=3, le=MAX_SLIDES)
    settings: PresentationSettings | None = None


class PresentationUpdate(StrictModel):
    title: str | None = Field(default=None, min_length=1, max_length=MAX_TITLE)
    description: str | None = Field(default=None, max_length=MAX_TEXT)
    language: PresentationLanguage | None = None
    direction: Direction | None = None
    theme_key: str | None = Field(default=None, max_length=60)
    include_notes: bool | None = None
    target_slide_count: int | None = Field(default=None, ge=3, le=MAX_SLIDES)
    settings: PresentationSettings | None = None


class Presentation(StrictModel):
    id: str
    project_id: str
    plan_id: str
    package_id: str | None = None
    title: str
    description: str = ""
    language: PresentationLanguage
    direction: Direction
    theme_key: str
    status: PresentationStatus
    scope: PresentationScope
    scope_id: str | None = None
    include_notes: bool
    target_slide_count: int | None = None
    slide_width_in: float
    slide_height_in: float
    settings: PresentationSettings
    slide_count: int = 0
    current_version: int = 0
    archived_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


# ------------------------------------------------------------------- elements
class SlideElement(StrictModel):
    id: str
    kind: ElementKind
    x: float
    y: float
    w: float
    h: float
    z_index: int = 0
    payload: dict[str, Any] = Field(default_factory=dict)


class Slide(StrictModel):
    id: str
    presentation_id: str
    position: int
    layout: SlideLayout
    title: str = ""
    subtitle: str = ""
    body: SlideBody = Field(default_factory=SlideBody)
    notes: str = ""
    language: PresentationLanguage = "en"
    direction: Direction = "ltr"
    source_kind: str = "manual"
    source_id: str | None = None
    elements: list[SlideElement] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class SlideUpdate(StrictModel):
    layout: SlideLayout | None = None
    title: str | None = Field(default=None, max_length=MAX_TITLE)
    subtitle: str | None = Field(default=None, max_length=MAX_TITLE)
    body: SlideBody | None = None
    notes: str | None = Field(default=None, max_length=MAX_TEXT)
    language: PresentationLanguage | None = None
    direction: Direction | None = None


class SlideCreate(StrictModel):
    layout: SlideLayout = "concept"
    title: str = Field(default="", max_length=MAX_TITLE)
    subtitle: str = Field(default="", max_length=MAX_TITLE)
    body: SlideBody | None = None
    notes: str = Field(default="", max_length=MAX_TEXT)
    after_position: int | None = Field(default=None, ge=0)


class SlideReorder(StrictModel):
    slide_ids: list[str] = Field(min_length=1, max_length=MAX_SLIDES)


# ----------------------------------------------------------------------- plan
class SlidePlanItem(StrictModel):
    layout: SlideLayout
    title: str = Field(default="", max_length=MAX_TITLE)
    subtitle: str = Field(default="", max_length=MAX_TITLE)
    body: SlideBody = Field(default_factory=SlideBody)
    notes: str = Field(default="", max_length=MAX_TEXT)
    source_kind: str = "manual"
    source_id: str | None = None


class SlidePlan(StrictModel):
    presentation_id: str
    scope: PresentationScope
    scope_id: str | None = None
    language: PresentationLanguage
    direction: Direction
    target_slide_count: int | None = None
    estimated_slide_count: int
    slides: list[SlidePlanItem] = Field(default_factory=list, max_length=MAX_SLIDES)
    warnings: list[str] = Field(default_factory=list)
    coverage: dict[str, int] = Field(default_factory=dict)


class PlanRequest(StrictModel):
    scope: PresentationScope | None = None
    scope_id: str | None = None
    target_slide_count: int | None = Field(default=None, ge=3, le=MAX_SLIDES)
    include_notes: bool | None = None
    language: PresentationLanguage | None = None
    theme_key: str | None = Field(default=None, max_length=60)


class GenerateRequest(StrictModel):
    plan: list[SlidePlanItem] | None = Field(default=None, max_length=MAX_SLIDES)
    description: str = Field(
        default="Generated from the approved content package.", max_length=MAX_SHORT
    )


# --------------------------------------------------------------------- assets
class Asset(StrictModel):
    id: str
    presentation_id: str
    project_id: str
    filename: str
    mime_type: str
    byte_size: int
    width_px: int | None = None
    height_px: int | None = None
    source: AssetSource
    attribution: str = ""
    license: str = ""
    verification: Verification
    topic_id: str | None = None
    created_at: datetime
    url: str = ""


class AssetUpdate(StrictModel):
    source: AssetSource | None = None
    attribution: str | None = Field(default=None, max_length=MAX_SHORT)
    license: str | None = Field(default=None, max_length=MAX_SHORT)
    verification: Verification | None = None
    topic_id: str | None = None


class AssetList(StrictModel):
    items: list[Asset]
    total: int = Field(ge=0)


# ----------------------------------------------------------- exports/versions
class ExportRequest(StrictModel):
    start_slide: int | None = Field(default=None, ge=1)
    end_slide: int | None = Field(default=None, ge=1)
    quality: Literal["print", "presentation"] = "presentation"

    @model_validator(mode="after")
    def _range_is_ordered(self) -> ExportRequest:
        if (
            self.start_slide is not None
            and self.end_slide is not None
            and self.end_slide < self.start_slide
        ):
            raise ValueError("end_slide must not be before start_slide.")
        return self


class ExportRecord(StrictModel):
    id: str
    presentation_id: str
    kind: ExportKind
    filename: str
    byte_size: int = 0
    status: ExportStatus
    error: str = ""
    slide_count: int = 0
    created_at: datetime
    completed_at: datetime | None = None
    url: str = ""


class ExportList(StrictModel):
    items: list[ExportRecord]
    total: int = Field(ge=0)


class VersionRecord(StrictModel):
    id: str
    presentation_id: str
    version: int
    description: str = ""
    slide_count: int = 0
    created_at: datetime


class VersionList(StrictModel):
    items: list[VersionRecord]
    total: int = Field(ge=0)


class RestoreRequest(StrictModel):
    version: int = Field(ge=1)


class JobRecord(StrictModel):
    id: str
    presentation_id: str
    kind: JobKind
    status: JobStatus
    progress: int = 0
    message: str = ""
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None


class PresentationSummary(StrictModel):
    id: str
    project_id: str
    plan_id: str
    package_id: str | None = None
    title: str
    language: PresentationLanguage
    direction: Direction
    theme_key: str
    status: PresentationStatus
    scope: PresentationScope
    slide_count: int = 0
    target_slide_count: int | None = None
    current_version: int = 0
    updated_at: datetime


class PresentationDetail(Presentation):
    slides: list[Slide] = Field(default_factory=list)
    theme: Theme | None = None
    exports: list[ExportRecord] = Field(default_factory=list)


class PresentationList(StrictModel):
    items: list[PresentationSummary]
    total: int = Field(ge=0)


class PresentationPlanRecord(StrictModel):
    presentation_id: str
    plan: SlidePlan
    updated_at: datetime
