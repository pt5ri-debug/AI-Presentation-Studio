"""Table engine: sizing, splitting and alignment.

Tables are never shrunk below a readable font size. When the rows do not fit the
slide, the engine splits them into continuation tables that repeat the header.
"""

from __future__ import annotations

from app.domain.schemas.presentation import TableSpec

MIN_TABLE_FONT_PT = 11
MAX_TABLE_FONT_PT = 15
ROW_PADDING_IN = 0.16


def row_height_in(font_pt: float, lines: int = 1) -> float:
    return max(0.3, lines * font_pt * 1.25 / 72 + ROW_PADDING_IN)


def max_rows_for_height(height_in: float, font_pt: float = 13) -> int:
    header = row_height_in(font_pt) * 1.1
    return max(1, int((height_in - header) / row_height_in(font_pt)))


def split_table(table: TableSpec, max_rows: int) -> list[TableSpec]:
    """Split a table into chunks that repeat the header row."""
    if max_rows < 1 or len(table.rows) <= max_rows:
        return [table]
    chunks: list[TableSpec] = []
    for start in range(0, len(table.rows), max_rows):
        rows = table.rows[start : start + max_rows]
        caption = table.caption
        if start:
            caption = f"{caption} (continued)" if caption else "Continued"
        chunks.append(
            TableSpec(
                columns=list(table.columns),
                rows=[list(row) for row in rows],
                column_align=list(table.column_align),
                caption=caption,
            )
        )
    return chunks


def column_widths(table: TableSpec, total_width_in: float) -> list[float]:
    """Weight columns by their longest cell, with a floor so no column collapses."""
    weights: list[float] = []
    for index, column in enumerate(table.columns):
        longest = len(column)
        for row in table.rows:
            if index < len(row):
                longest = max(longest, len(row[index]))
        weights.append(max(6, min(longest, 60)))
    total = sum(weights)
    minimum = 0.9
    widths = [max(minimum, total_width_in * weight / total) for weight in weights]
    scale = total_width_in / sum(widths)
    return [round(width * scale, 3) for width in widths]


def cell_alignment(table: TableSpec, column_index: int, direction: str) -> str:
    if column_index < len(table.column_align):
        return table.column_align[column_index]
    return "right" if direction == "rtl" else "left"


def font_size_for_table(table: TableSpec, height_in: float) -> tuple[float, bool]:
    """Pick a readable size; return the size and whether every row fits."""
    rows = len(table.rows)
    size = MAX_TABLE_FONT_PT
    while size >= MIN_TABLE_FONT_PT:
        if rows <= max_rows_for_height(height_in, size):
            return float(size), True
        size -= 1
    return float(MIN_TABLE_FONT_PT), rows <= max_rows_for_height(height_in, MIN_TABLE_FONT_PT)
