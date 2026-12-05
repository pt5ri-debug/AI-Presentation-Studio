"""Unit tests for the planning, composition, diagram, chart and table engines."""

from __future__ import annotations

from app.domain.schemas.presentation import (
    CardSpec,
    ChartSeries,
    ChartSpec,
    DiagramEdge,
    DiagramNode,
    DiagramSpec,
    ImageRef,
    SlideBody,
    TableSpec,
    ThemeTokens,
)
from app.presentation import charts, diagrams, layouts, tables, typography
from app.presentation.composition import compose_slide, detect_overlaps


def test_every_documented_layout_is_registered() -> None:
    assert len(layouts.LAYOUTS) == 28
    for key in (
        "title",
        "agenda",
        "objectives",
        "concept",
        "two_column",
        "process_flow",
        "timeline",
        "hierarchy",
        "table",
        "chart",
        "exercise",
        "quiz",
        "summary",
        "references",
    ):
        assert key in layouts.LAYOUTS
    assert len(set(layouts.LAYOUT_KEYS)) == len(layouts.LAYOUTS)


def test_layout_geometry_converts_to_both_slide_sizes() -> None:
    slot = layouts.get_layout("concept").slots[0]
    wide = layouts.resolve_geometry(slot, 13.333, 7.5)
    standard = layouts.resolve_geometry(slot, 10.0, 7.5)
    assert wide[0] < wide[2]
    assert wide[0] < standard[2]


def test_direction_detection_handles_arabic_and_mixed_text() -> None:
    assert typography.detect_direction("أمن الشبكات", "ar") == "rtl"
    assert typography.detect_direction("Network security", "en") == "ltr"
    assert typography.detect_direction("أمن الشبكات", "mixed") == "rtl"
    assert typography.detect_direction("Network security", "mixed") == "ltr"


def test_text_fitting_shrinks_before_it_reports_overflow() -> None:
    text = "A long explanation " * 30
    size, fits = typography.fit_font_size(text, 5.0, 3.0, 24, "ltr")
    assert size <= 24
    assert fits is True
    _, impossible = typography.fit_font_size("word " * 2000, 2.0, 1.0, 24, "ltr")
    assert impossible is False


def test_bullet_splitting_never_drops_content() -> None:
    bullets = [f"Bullet number {index} " * 8 for index in range(12)]
    groups = typography.split_bullets(bullets, 6.0, 2.0, 17, "ltr")
    assert len(groups) > 1
    assert [item for group in groups for item in group] == bullets


def test_chart_is_only_built_from_numeric_table_data() -> None:
    table = charts.parse_markdown_table(
        "Intro\n\n| Protocol | Packets |\n| --- | --- |\n| TCP | 120 |\n| UDP | 80 |\n"
    )
    assert table is not None
    assert table.columns == ["Protocol", "Packets"]
    spec = charts.table_to_chart(table, "column")
    assert spec is not None
    assert spec.categories == ["TCP", "UDP"]
    assert spec.series[0].values == [120.0, 80.0]
    assert charts.validate_chart(spec) == []

    text_only = charts.parse_markdown_table("| A | B |\n| --- | --- |\n| one | two |\n")
    assert charts.table_to_chart(text_only) is None


def test_chart_validation_rejects_mismatched_or_misleading_data() -> None:
    spec = ChartSpec.model_construct(
        kind="column",
        categories=["A", "B"],
        series=[ChartSeries(name="Count", values=[1.0])],
    )
    assert any("match" in problem for problem in charts.validate_chart(spec))
    zero = ChartSpec(
        kind="column",
        categories=["A", "B"],
        series=[ChartSeries(name="Count", values=[0.0, 0.0])],
    )
    assert any("zero" in problem for problem in charts.validate_chart(zero))


def test_tables_split_with_repeated_headers_and_widths_add_up() -> None:
    table = TableSpec(
        columns=["Step", "Description"],
        rows=[[str(index), "Detail"] for index in range(20)],
        caption="Steps",
    )
    chunks = tables.split_table(table, 8)
    assert len(chunks) == 3
    assert all(chunk.columns == table.columns for chunk in chunks)
    assert chunks[1].caption.endswith("(continued)")
    widths = tables.column_widths(table, 12.0)
    assert abs(sum(widths) - 12.0) < 0.05


def test_flow_diagram_mirrors_for_right_to_left() -> None:
    spec = DiagramSpec(
        kind="flow",
        nodes=[DiagramNode(id=f"n{index}", label=f"Step {index}") for index in range(4)],
        edges=[DiagramEdge(source="n0", target="n1")],
    )
    left = diagrams.build_diagram(spec, (1, 1, 10, 4), direction="ltr")
    right = diagrams.build_diagram(spec, (1, 1, 10, 4), direction="rtl")
    assert left.nodes[0].x < left.nodes[-1].x
    assert right.nodes[0].x > right.nodes[-1].x
    assert left.overlaps() == []
    assert right.overlaps() == []


def test_hierarchy_diagram_places_levels_and_edges() -> None:
    spec = DiagramSpec(
        kind="hierarchy",
        nodes=[
            DiagramNode(id="root", label="Programme", group="0"),
            DiagramNode(id="a", label="Day 1", group="1"),
            DiagramNode(id="b", label="Day 2", group="1"),
        ],
        edges=[DiagramEdge(source="root", target="a"), DiagramEdge(source="root", target="b")],
    )
    layout = diagrams.build_diagram(spec, (0, 0, 10, 5))
    root = next(node for node in layout.nodes if node.id == "root")
    children = [node for node in layout.nodes if node.id != "root"]
    assert all(child.y > root.y for child in children)
    assert len(layout.edges) == 2


def _compose(
    layout: str,
    body: SlideBody,
    *,
    language: str = "en",
    direction: str = "ltr",
    tokens: ThemeTokens | None = None,
):
    return compose_slide(
        layout_key=layout,
        title="A clear title",
        subtitle="A subtitle",
        body=body,
        notes="Trainer notes",
        language=language,
        direction=direction,
        tokens=tokens or ThemeTokens(),
        slide_width=13.333,
        slide_height=7.5,
        slide_number=2,
        slide_total=10,
        footer_text="Example programme",
    )


def test_composition_builds_title_body_and_footer() -> None:
    composed = _compose("concept", SlideBody(bullets=["One", "Two"]))
    roles = [element.payload.get("role") for element in composed.elements if element.kind == "text"]
    assert "title" in roles
    assert "body" in roles
    assert any(element.kind == "footer" for element in composed.elements)
    body = next(element for element in composed.elements if element.payload.get("role") == "body")
    assert body.payload["paragraphs"] == ["One", "Two"]
    assert body.payload["bullets"] is True


def test_composition_marks_rtl_text_and_alignment() -> None:
    composed = _compose(
        "concept",
        SlideBody(bullets=["التشفير يحمي البيانات"]),
        language="ar",
        direction="rtl",
    )
    body = next(element for element in composed.elements if element.payload.get("role") == "body")
    assert body.payload["direction"] == "rtl"
    assert body.payload["font_family"] == ThemeTokens().arabic_body_font


def test_composition_carries_table_chart_and_diagram_specs() -> None:
    table = TableSpec(columns=["A", "B"], rows=[["1", "2"]])
    chart = ChartSpec(kind="column", categories=["A"], series=[ChartSeries(name="S", values=[1.0])])
    diagram = DiagramSpec(kind="flow", nodes=[DiagramNode(id="a", label="Start")])
    table_slide = _compose("table", SlideBody(table=table))
    chart_slide = _compose("chart", SlideBody(chart=chart))
    diagram_slide = _compose("process_flow", SlideBody(diagram=diagram))
    assert next(e for e in table_slide.elements if e.kind == "table").payload["table"][
        "columns"
    ] == ["A", "B"]
    assert (
        next(e for e in chart_slide.elements if e.kind == "chart").payload["chart"]["kind"]
        == "column"
    )
    assert (
        next(e for e in diagram_slide.elements if e.kind == "diagram").payload["nodes"][0]["label"]
        == "Start"
    )


def test_composition_renders_cards_and_notes() -> None:
    composed = _compose(
        "cards",
        SlideBody(
            cards=[CardSpec(title="One", text="First"), CardSpec(title="Two", text="Second")]
        ),
    )
    shapes = [element for element in composed.elements if element.kind == "shape"]
    assert len(shapes) == 2
    assert all(shape.payload["text"] in {"One", "Two"} for shape in shapes)


def test_image_layout_warns_when_the_asset_is_missing() -> None:
    composed = _compose("image_focus", SlideBody(image=ImageRef(asset_id="a" * 32)))
    assert any("Missing image asset" in warning for warning in composed.warnings)
    image = next(element for element in composed.elements if element.kind == "image")
    assert image.payload["asset_id"] == "a" * 32


def test_overlap_detection_ignores_cards_behind_their_text() -> None:
    composed = _compose(
        "cards",
        SlideBody(cards=[CardSpec(title="One", text="First")]),
    )
    assert detect_overlaps(composed.elements) == []
