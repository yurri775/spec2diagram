"""Diagram specifications: parsing and validation.

A spec is a small JSON document. Five kinds are supported:

``flow``     steps left to right, optional extra edges (loops back, branches)
``cycle``    steps on a ring, each one leading to the next
``layers``   a stack, top to bottom (architectures, protocol stacks)
``tree``     a hierarchy, each node naming its parent
``compare``  side-by-side columns of items

Validation errors name the faulty field, so a spec written by a model can be
fixed from the error message alone.
"""
from __future__ import annotations

from dataclasses import dataclass, field

KINDS = ("flow", "cycle", "layers", "tree", "compare")


class SpecError(ValueError):
    pass


@dataclass
class Node:
    id: str
    label: str
    note: str = ""
    parent: str | None = None
    accent: bool = False


@dataclass
class Edge:
    src: str
    dst: str
    label: str = ""


@dataclass
class Column:
    title: str
    items: list[str]
    accent: bool = False


@dataclass
class Spec:
    kind: str
    title: str = ""
    nodes: list[Node] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    columns: list[Column] = field(default_factory=list)


def parse(raw: dict) -> Spec:
    if not isinstance(raw, dict):
        raise SpecError("spec: expected a JSON object")
    kind = raw.get("type")
    if kind not in KINDS:
        raise SpecError(f"type: expected one of {', '.join(KINDS)}, got {kind!r}")
    spec = Spec(kind=kind, title=str(raw.get("title", "")))

    if kind == "compare":
        cols = raw.get("columns")
        if not isinstance(cols, list) or not 2 <= len(cols) <= 4:
            raise SpecError("columns: expected 2 to 4 columns")
        for i, c in enumerate(cols):
            if not isinstance(c, dict) or not c.get("title"):
                raise SpecError(f"columns[{i}].title: required")
            items = c.get("items", [])
            if not isinstance(items, list) or not all(isinstance(x, str) for x in items):
                raise SpecError(f"columns[{i}].items: expected a list of strings")
            spec.columns.append(Column(str(c["title"]), items, bool(c.get("accent"))))
        return spec

    nodes = raw.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        raise SpecError("nodes: expected a non-empty list")
    seen = set()
    for i, n in enumerate(nodes):
        if isinstance(n, str):
            n = {"id": f"n{i}", "label": n}
        if not isinstance(n, dict) or not n.get("label"):
            raise SpecError(f"nodes[{i}].label: required")
        nid = str(n.get("id", f"n{i}"))
        if nid in seen:
            raise SpecError(f"nodes[{i}].id: duplicate id {nid!r}")
        seen.add(nid)
        spec.nodes.append(Node(nid, str(n["label"]), str(n.get("note", "")), n.get("parent"), bool(n.get("accent"))))

    limits = {"flow": 6, "cycle": 6, "layers": 6, "tree": 15}
    if len(spec.nodes) > limits[kind]:
        raise SpecError(f"nodes: {len(spec.nodes)} nodes, at most {limits[kind]} for a {kind} diagram")

    for i, e in enumerate(raw.get("edges", [])):
        if isinstance(e, list):
            e = dict(zip(("from", "to", "label"), e))
        src, dst = e.get("from"), e.get("to")
        for name, ref in (("from", src), ("to", dst)):
            if ref not in seen:
                raise SpecError(f"edges[{i}].{name}: unknown node {ref!r}")
        spec.edges.append(Edge(src, dst, str(e.get("label", ""))))

    if kind == "tree":
        roots = [n for n in spec.nodes if not n.parent]
        if len(roots) != 1:
            raise SpecError(f"nodes: a tree needs exactly one node without parent, found {len(roots)}")
        for i, n in enumerate(spec.nodes):
            if n.parent and n.parent not in seen:
                raise SpecError(f"nodes[{i}].parent: unknown node {n.parent!r}")
    return spec
