"""Chart engine: real data only.

Charts are built from tables found in the approved content. If the content has no
numeric data, no chart is produced — the engine never invents values to fill a
slide. Data is validated before a chart spec is accepted.
"""

from __future__ import annotations

import math
import re

from app.domain.schemas.presentation import ChartSeries, ChartSpec, TableSpec

NUMERIC = re.compile(r"^-?\d+(?:[.,]\d+)?%?$")


def parse_number(value: str) -> float | None:
    clean = value.strip().replace("\u066b", ".").replace(",", ".")
    percent = clean.endswith("%")
    clean = clean.rstrip("%")
    try:
        number = float(clean)
    except ValueError:
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number / 100 if percent else number


def parse_markdown_table(text: str) -> TableSpec | None:
    """Read the first pipe table in a block of text, if there is one."""
    lines = [line.strip() for line in text.splitlines() if line.strip().startswith("|")]
    if len(lines) < 2:
        return None
    rows = [
        [cell.strip() for cell in line.strip("|").split("|")]
        for line in lines
        if not re.fullmatch(r"\|?[\s:|-]+\|?", line)
    ]
    if len(rows) < 2:
        return None
    header, *body = rows
    width = len(header)
    normalised = [row[:width] + [""] * (width - len(row)) for row in body]
    return TableSpec(columns=header, rows=normalised)


def table_to_chart(table: TableSpec, kind: str = "column") -> ChartSpec | None:
    """Turn a table into a chart when it has a label column and numeric columns."""
    if len(table.rows) < 2 or len(table.columns) < 2:
        return None
    categories = [row[0] for row in table.rows]
    series: list[ChartSeries] = []
    for column_index in range(1, len(table.columns)):
        values: list[float] = []
        for row in table.rows:
            number = parse_number(row[column_index])
            if number is None:
                values = []
                break
            values.append(number)
        if values and len(values) == len(categories):
            series.append(ChartSeries(name=table.columns[column_index], values=values))
    if not series:
        return None
    return ChartSpec(
        kind=kind,  # type: ignore[arg-type]
        title=table.caption or "Data",
        categories=categories,
        series=series,
        show_legend=len(series) > 1,
    )


def validate_chart(spec: ChartSpec) -> list[str]:
    """Return human-readable problems; an empty list means the chart is valid."""
    problems: list[str] = []
    if not spec.categories:
        problems.append("A chart needs at least one category.")
    if not spec.series:
        problems.append("A chart needs at least one data series.")
    for series in spec.series:
        if len(series.values) != len(spec.categories):
            problems.append(f"Series '{series.name}' does not match the category count.")
        if any(math.isnan(value) or math.isinf(value) for value in series.values):
            problems.append(f"Series '{series.name}' contains an invalid number.")
    if spec.kind in {"pie", "doughnut"}:
        if len(spec.series) > 1:
            problems.append("Pie and doughnut charts support one series.")
        if spec.series and sum(spec.series[0].values) <= 0:
            problems.append("Pie chart values must add up to more than zero.")
    if spec.series and all(value == 0 for series in spec.series for value in series.values):
        problems.append("Every chart value is zero; the chart would be misleading.")
    return problems


def chart_data_range(spec: ChartSpec) -> tuple[float, float]:
    values = [value for series in spec.series for value in series.values] or [0.0]
    return min(values), max(values)


def bar_fractions(spec: ChartSpec) -> list[list[float]]:
    """Normalise values to 0..1 for a simple bar preview (PDF fallback)."""
    _, maximum = chart_data_range(spec)
    if maximum <= 0:
        return [[0.0 for _ in series.values] for series in spec.series]
    return [[max(0.0, value) / maximum for value in series.values] for series in spec.series]
