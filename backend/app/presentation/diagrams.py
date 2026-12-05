"""Diagram engine: structured specs to positioned shapes.

Diagrams are generated from data (steps, levels, comparisons), never from
screenshots, so every box and connector stays editable in PowerPoint and can be
re-coloured by a theme. Geometry is computed in inches inside a given box and
mirrored for right-to-left decks.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from app.domain.schemas.presentation import DiagramNode, DiagramSpec
from app.presentation.typography import fit_font_size

MIN_NODE_W = 1.1
MIN_NODE_H = 0.55


@dataclass(frozen=True)
class NodeBox:
    id: str
    label: str
    x: float
    y: float
    w: float
    h: float
    font_size: float = 14.0
    truncated: bool = False


@dataclass(frozen=True)
class EdgeBox:
    source: str
    target: str
    x1: float
    y1: float
    x2: float
    y2: float
    label: str = ""


@dataclass
class DiagramLayout:
    kind: str
    nodes: list[NodeBox] = field(default_factory=list)
    edges: list[EdgeBox] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def overlaps(self) -> list[tuple[str, str]]:
        clashes: list[tuple[str, str]] = []
        for index, first in enumerate(self.nodes):
            for second in self.nodes[index + 1 :]:
                if _intersects(first, second):
                    clashes.append((first.id, second.id))
        return clashes


def _intersects(a: NodeBox, b: NodeBox) -> bool:
    return not (
        a.x + a.w <= b.x + 0.01
        or b.x + b.w <= a.x + 0.01
        or a.y + a.h <= b.y + 0.01
        or b.y + b.h <= a.y + 0.01
    )


def _label_size(label: str, width: float, height: float) -> tuple[float, bool]:
    size, fits = fit_font_size(label, width, height, 14.0, "ltr", minimum_pt=9)
    return size, not fits


def build_diagram(
    spec: DiagramSpec,
    box: tuple[float, float, float, float],
    *,
    direction: str = "ltr",
) -> DiagramLayout:
    """Place diagram nodes and connectors inside ``box`` (inches)."""
    bx, by, bw, bh = box
    if not spec.nodes:
        return DiagramLayout(kind=spec.kind, warnings=["The diagram has no nodes."])

    if spec.kind == "hierarchy":
        layout = _hierarchy(spec, bx, by, bw, bh)
    elif spec.kind == "timeline":
        layout = _timeline(spec, bx, by, bw, bh)
    elif spec.kind == "comparison":
        layout = _comparison(spec, bx, by, bw, bh)
    elif spec.kind == "relationship":
        layout = _relationship(spec, bx, by, bw, bh)
    else:
        layout = _flow(spec, bx, by, bw, bh)

    if direction == "rtl":
        _mirror(layout, bx, bw)

    for clash in layout.overlaps():
        layout.warnings.append(f"Diagram elements overlap: {clash[0]} and {clash[1]}.")
    return layout


def _flow(spec: DiagramSpec, bx: float, by: float, bw: float, bh: float) -> DiagramLayout:
    nodes = spec.nodes
    rows = 1 if len(nodes) <= 4 else 2
    per_row = math.ceil(len(nodes) / rows)
    gap = 0.18
    node_w = max(MIN_NODE_W, (bw - gap * (per_row - 1)) / per_row)
    row_h = bh / rows
    node_h = min(1.15, max(MIN_NODE_H, row_h * 0.5))
    layout = DiagramLayout(kind=spec.kind)
    positions: dict[str, NodeBox] = {}
    for index, node in enumerate(nodes):
        row = index // per_row
        column = index % per_row
        x = bx + column * (node_w + gap)
        y = by + row * row_h + (row_h - node_h) / 2
        size, truncated = _label_size(node.label, node_w - 0.2, node_h - 0.15)
        box = NodeBox(node.id, node.label, x, y, node_w, node_h, size, truncated)
        positions[node.id] = box
        layout.nodes.append(box)
        if truncated:
            layout.warnings.append(f"Diagram label shortened: {node.label}")
    for source, target in _sequential_edges(spec):
        layout.edges.append(_edge(positions[source], positions[target], ""))
    return layout


def _hierarchy(spec: DiagramSpec, bx: float, by: float, bw: float, bh: float) -> DiagramLayout:
    groups: dict[str, list] = {}
    for node in spec.nodes:
        groups.setdefault(node.group or "0", []).append(node)
    levels = sorted(groups, key=lambda key: (len(key), key))
    row_h = bh / max(1, len(levels))
    node_h = min(1.0, max(MIN_NODE_H, row_h * 0.55))
    layout = DiagramLayout(kind=spec.kind)
    positions: dict[str, NodeBox] = {}
    for level_index, level in enumerate(levels):
        members = groups[level]
        gap = 0.2
        node_w = max(MIN_NODE_W, (bw - gap * (len(members) - 1)) / max(1, len(members)))
        y = by + level_index * row_h + (row_h - node_h) / 2
        for column, node in enumerate(members):
            x = bx + column * (node_w + gap)
            size, truncated = _label_size(node.label, node_w - 0.2, node_h - 0.15)
            box = NodeBox(node.id, node.label, x, y, node_w, node_h, size, truncated)
            positions[node.id] = box
            layout.nodes.append(box)
            if truncated:
                layout.warnings.append(f"Diagram label shortened: {node.label}")
    for source, target in _sequential_edges(spec):
        layout.edges.append(_edge(positions[source], positions[target], ""))
    return layout


def _timeline(spec: DiagramSpec, bx: float, by: float, bw: float, bh: float) -> DiagramLayout:
    nodes = spec.nodes
    step = bw / max(1, len(nodes))
    node_w = max(MIN_NODE_W, step * 0.78)
    node_h = max(MIN_NODE_H, bh * 0.28)
    layout = DiagramLayout(kind=spec.kind)
    positions: dict[str, NodeBox] = {}
    for index, node in enumerate(nodes):
        x = bx + index * step + (step - node_w) / 2
        y = by + (0.02 if index % 2 == 0 else bh - node_h - 0.02)
        size, truncated = _label_size(node.label, node_w - 0.2, node_h - 0.15)
        box = NodeBox(node.id, node.label, x, y, node_w, node_h, size, truncated)
        positions[node.id] = box
        layout.nodes.append(box)
    for source, target in _sequential_edges(spec):
        layout.edges.append(_edge(positions[source], positions[target], ""))
    return layout


def _comparison(spec: DiagramSpec, bx: float, by: float, bw: float, bh: float) -> DiagramLayout:
    groups: dict[str, list] = {}
    for node in spec.nodes:
        groups.setdefault(node.group or "left", []).append(node)
    sides = list(groups.values())
    column_w = (bw - 0.3) / max(1, len(sides))
    layout = DiagramLayout(kind=spec.kind)
    positions: dict[str, NodeBox] = {}
    for column, members in enumerate(sides):
        row_h = bh / max(1, len(members))
        node_h = min(1.0, max(MIN_NODE_H, row_h * 0.6))
        for row, node in enumerate(members):
            x = bx + column * (column_w + 0.3)
            y = by + row * row_h + (row_h - node_h) / 2
            size, truncated = _label_size(node.label, column_w - 0.2, node_h - 0.15)
            box = NodeBox(node.id, node.label, x, y, column_w, node_h, size, truncated)
            positions[node.id] = box
            layout.nodes.append(box)
    for source, target in _sequential_edges(spec):
        if source in positions and target in positions:
            layout.edges.append(_edge(positions[source], positions[target], ""))
    return layout


def _relationship(spec: DiagramSpec, bx: float, by: float, bw: float, bh: float) -> DiagramLayout:
    nodes = spec.nodes
    center = nodes[0]
    node_w = min(2.6, max(MIN_NODE_W, bw * 0.32))
    node_h = max(MIN_NODE_H, bh * 0.24)
    layout = DiagramLayout(kind=spec.kind)
    center_box = NodeBox(
        center.id,
        center.label,
        bx + (bw - node_w) / 2,
        by + (bh - node_h) / 2,
        node_w,
        node_h,
        *_label_size(center.label, node_w - 0.2, node_h - 0.15),
    )
    positions = {center.id: center_box}
    layout.nodes.append(center_box)
    others = nodes[1:]
    for index, node in enumerate(others):
        angle = -math.pi / 2 + index * (2 * math.pi / max(1, len(others)))
        cx = bx + bw / 2 + math.cos(angle) * (bw / 2 - node_w / 2 - 0.1)
        cy = by + bh / 2 + math.sin(angle) * (bh / 2 - node_h / 2 - 0.1)
        size, truncated = _label_size(node.label, node_w - 0.2, node_h - 0.15)
        box = NodeBox(
            node.id, node.label, cx - node_w / 2, cy - node_h / 2, node_w, node_h, size, truncated
        )
        positions[node.id] = box
        layout.nodes.append(box)
    for source, target in _sequential_edges(spec):
        layout.edges.append(_edge(positions[source], positions[target], ""))
    return layout


def _sequential_edges(spec: DiagramSpec) -> list[tuple[str, str]]:
    if spec.edges:
        return [(edge.source, edge.target) for edge in spec.edges]
    ids = [node.id for node in spec.nodes]
    return list(zip(ids, ids[1:], strict=False))


def _edge(source: NodeBox, target: NodeBox, label: str) -> EdgeBox:
    return EdgeBox(
        source.id,
        target.id,
        source.x + source.w / 2,
        source.y + source.h / 2,
        target.x + target.w / 2,
        target.y + target.h / 2,
        label,
    )


def _mirror(layout: DiagramLayout, bx: float, bw: float) -> None:
    layout.nodes = [
        NodeBox(
            node.id,
            node.label,
            round(bx + bw - (node.x - bx) - node.w, 3),
            node.y,
            node.w,
            node.h,
            node.font_size,
            node.truncated,
        )
        for node in layout.nodes
    ]
    mirrored = {node.id: node for node in layout.nodes}
    layout.edges = [
        EdgeBox(
            edge.source,
            edge.target,
            mirrored[edge.source].x + mirrored[edge.source].w / 2,
            mirrored[edge.source].y + mirrored[edge.source].h / 2,
            mirrored[edge.target].x + mirrored[edge.target].w / 2,
            mirrored[edge.target].y + mirrored[edge.target].h / 2,
            edge.label,
        )
        for edge in layout.edges
    ]


def flow_from_steps(steps: list[str], direction: str = "ltr") -> DiagramSpec:
    resolved = "rtl" if direction in {"rtl", "ar"} else "ltr"
    return DiagramSpec(
        kind="flow",
        nodes=[
            DiagramNode(id=f"step-{index}", label=step[:120])
            for index, step in enumerate(steps[:8])
        ],
        direction=resolved,  # type: ignore[arg-type]
    )
