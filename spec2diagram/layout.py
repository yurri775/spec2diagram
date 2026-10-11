"""Layout: turn a spec into positioned boxes, connectors and labels.

Everything is computed in an abstract canvas (1600 x 900 units, 16:9), so the
SVG and PowerPoint renderers only draw what they are given. Text is wrapped
with a width estimate, and box sizes follow the text, so nothing overflows.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .spec import Spec

W, H = 1600, 900
MARGIN = 60
TITLE_H = 90
CHAR_W = 0.55  # average glyph width as a share of the font size


@dataclass
class Box:
    id: str
    x: float
    y: float
    w: float
    h: float
    lines: list[str]
    note_lines: list[str] = field(default_factory=list)
    accent: bool = False
    font: float = 26
    note_font: float = 18
    align: str = "center"   # "center" or "left"
    bold: bool = True

    @property
    def cx(self): return self.x + self.w / 2

    @property
    def cy(self): return self.y + self.h / 2

    def border_point(self, tx: float, ty: float) -> tuple[float, float]:
        """Point where the segment from the centre towards (tx, ty) leaves the box."""
        dx, dy = tx - self.cx, ty - self.cy
        if dx == 0 and dy == 0:
            return self.cx, self.cy
        sx = (self.w / 2) / abs(dx) if dx else math.inf
        sy = (self.h / 2) / abs(dy) if dy else math.inf
        s = min(sx, sy)
        return self.cx + dx * s, self.cy + dy * s


@dataclass
class Connector:
    points: list[tuple[float, float]]
    label: str = ""
    back: bool = False   # a loop going backwards, drawn in the accent colour


@dataclass
class Layout:
    title: str
    boxes: list[Box]
    connectors: list[Connector]
    width: int = W
    height: int = H


def wrap(text: str, width: float, font: float) -> list[str]:
    per_line = max(4, int(width / (font * CHAR_W)))
    lines, cur = [], ""
    for word in text.split():
        if cur and len(cur) + 1 + len(word) > per_line:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    return lines + [cur] if cur else lines


def _box(node, x, y, w, font=26, note_font=18, min_h=90, pad=22, align="center") -> Box:
    lines = wrap(node.label, w - 2 * pad, font)
    notes = wrap(node.note, w - 2 * pad, note_font) if node.note else []
    h = max(min_h, 2 * pad + len(lines) * font * 1.25 + (len(notes) * note_font * 1.3 + 6 if notes else 0))
    return Box(node.id, x, y, w, h, lines, notes, node.accent, font, note_font, align)


def _top(spec: Spec) -> float:
    return MARGIN + (TITLE_H if spec.title else 0)


def layout(spec: Spec) -> Layout:
    return {"flow": _flow, "cycle": _cycle, "layers": _layers, "tree": _tree, "compare": _compare}[spec.kind](spec)


def _straight(a: Box, b: Box, label="") -> Connector:
    return Connector([a.border_point(b.cx, b.cy), b.border_point(a.cx, a.cy)], label)


def _flow(spec: Spec) -> Layout:
    n = len(spec.nodes)
    gap = 70
    w = (W - 2 * MARGIN - (n - 1) * gap) / n
    boxes = [_box(nd, MARGIN + i * (w + gap), 0, w) for i, nd in enumerate(spec.nodes)]
    h = max(b.h for b in boxes)
    y = _top(spec) + (H - _top(spec) - MARGIN - h) / 2 - 40
    for b in boxes:
        b.y, b.h = y, h
    order = {b.id: i for i, b in enumerate(boxes)}
    by = {b.id: b for b in boxes}
    conns = [_straight(a, b) for a, b in zip(boxes, boxes[1:])]
    for k, e in enumerate(spec.edges):
        a, b = by[e.src], by[e.dst]
        if order[e.dst] == order[e.src] + 1:
            conns[order[e.src]].label = e.label
            continue
        # non-adjacent edge: route below the row, one lane per edge
        lane = y + h + 70 + k * 60
        back = order[e.dst] < order[e.src]
        conns.append(Connector([(a.cx, a.y + h), (a.cx, lane), (b.cx, lane), (b.cx, b.y + h)], e.label, back))
    return Layout(spec.title, boxes, conns)


def _cycle(spec: Spec) -> Layout:
    n = len(spec.nodes)
    cx, cy = W / 2, (_top(spec) + H - MARGIN) / 2
    r = min(W / 2 - MARGIN - 160, (H - _top(spec) - MARGIN) / 2 - 70)
    boxes = []
    for i, nd in enumerate(spec.nodes):
        ang = -math.pi / 2 + 2 * math.pi * i / n
        b = _box(nd, 0, 0, 300, min_h=80)
        b.x, b.y = cx + r * math.cos(ang) * 1.45 - b.w / 2, cy + r * math.sin(ang) - b.h / 2
        boxes.append(b)
    conns = [_straight(boxes[i], boxes[(i + 1) % n]) for i in range(n)]
    for e in spec.edges:
        i = [b.id for b in boxes].index(e.src)
        conns[i].label = e.label
    return Layout(spec.title, boxes, conns)


def _layers(spec: Spec) -> Layout:
    n = len(spec.nodes)
    top, gap = _top(spec), 18
    h = (H - top - MARGIN - (n - 1) * gap) / n
    boxes = []
    for i, nd in enumerate(spec.nodes):
        b = _box(nd, MARGIN + 120, top + i * (h + gap), W - 2 * MARGIN - 240, min_h=h, align="left")
        b.h = h
        boxes.append(b)
    return Layout(spec.title, boxes, [])


def _tree(spec: Spec) -> Layout:
    """Tidy tree: each node is centred over the leaves of its subtree."""
    kids: dict[str | None, list] = {}
    for nd in spec.nodes:
        kids.setdefault(nd.parent, []).append(nd)
    root = kids[None][0]

    leaves: dict[str, int] = {}
    def count(nd):
        leaves[nd.id] = sum(count(k) for k in kids.get(nd.id, [])) or 1
        return leaves[nd.id]
    count(root)

    depth: dict[str, int] = {}
    def deep(nd, d):
        depth[nd.id] = d
        for k in kids.get(nd.id, []):
            deep(k, d + 1)
    deep(root, 0)
    levels = max(depth.values()) + 1

    top, gap = _top(spec), 30
    slot = (W - 2 * MARGIN) / leaves[root.id]
    w = min(320, slot - gap)
    row_h = (H - top - MARGIN) / levels
    boxes: dict[str, Box] = {}
    def place(nd, x0):
        cx = x0 + leaves[nd.id] * slot / 2
        boxes[nd.id] = _box(nd, cx - w / 2, top + depth[nd.id] * row_h, w,
                            font=24 if w > 220 else 20, min_h=80)
        x = x0
        for k in kids.get(nd.id, []):
            place(k, x)
            x += leaves[k.id] * slot
    place(root, MARGIN)

    conns = []
    for nd in spec.nodes:
        if nd.parent:
            p, c = boxes[nd.parent], boxes[nd.id]
            mid = (p.y + p.h + c.y) / 2
            conns.append(Connector([(p.cx, p.y + p.h), (p.cx, mid), (c.cx, mid), (c.cx, c.y)]))
    return Layout(spec.title, [boxes[n.id] for n in spec.nodes], conns)


def _compare(spec: Spec) -> Layout:
    n = len(spec.columns)
    gap = 40
    w = (W - 2 * MARGIN - (n - 1) * gap) / n
    top = _top(spec)
    boxes = []
    for i, col in enumerate(spec.columns):
        x = MARGIN + i * (w + gap)
        head = Box(f"col{i}", x, top, w, 80, wrap(col.title, w - 44, 28), accent=col.accent, font=28)
        boxes.append(head)
        y = top + 100
        for j, item in enumerate(col.items):
            lines = wrap(item, w - 44, 22)
            b = Box(f"col{i}.{j}", x, y, w, 30 + len(lines) * 22 * 1.3, lines, font=22, align="left", bold=False)
            boxes.append(b)
            y += b.h + 14
    return Layout(spec.title, boxes, [])
