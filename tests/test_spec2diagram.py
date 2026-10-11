import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from spec2diagram import SpecError, layout, parse, render, to_svg

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@pytest.mark.parametrize("name", ["flow", "cycle", "layers", "tree", "compare"])
def test_examples_render_to_valid_svg_inside_the_canvas(name):
    lay = layout(parse(json.loads((EXAMPLES / f"{name}.json").read_text())))
    ET.fromstring(to_svg(lay))                       # well-formed XML
    for b in lay.boxes:
        assert 0 <= b.x and b.x + b.w <= lay.width and 0 <= b.y and b.y + b.h <= lay.height, b.id


@pytest.mark.parametrize("name", ["flow", "layers", "tree", "compare"])
def test_boxes_do_not_overlap(name):
    lay = layout(parse(json.loads((EXAMPLES / f"{name}.json").read_text())))
    bs = lay.boxes
    for i, a in enumerate(bs):
        for b in bs[i + 1:]:
            apart = a.x + a.w <= b.x or b.x + b.w <= a.x or a.y + a.h <= b.y or b.y + b.h <= a.y
            assert apart, (a.id, b.id)


def test_connectors_start_and_end_on_box_borders():
    lay = layout(parse({"type": "flow", "nodes": ["A", "B", "C"]}))
    a, b = lay.boxes[0], lay.boxes[1]
    (x1, y1), (x2, y2) = lay.connectors[0].points
    assert x1 == pytest.approx(a.x + a.w) and x2 == pytest.approx(b.x)


def test_tree_children_are_centred_under_their_parent():
    lay = layout(parse({"type": "tree", "nodes": [
        {"id": "r", "label": "root"}, {"id": "a", "label": "a", "parent": "r"},
        {"id": "a1", "label": "a1", "parent": "a"}, {"id": "b", "label": "b", "parent": "r"}]}))
    box = {b.id: b for b in lay.boxes}
    assert box["a1"].cx == pytest.approx(box["a"].cx)


def test_long_labels_wrap_and_grow_the_box():
    short = layout(parse({"type": "flow", "nodes": ["Short", "B"]})).boxes[0]
    long_ = layout(parse({"type": "flow", "nodes": ["A much longer label that cannot fit on one line at all", "B"]})).boxes[0]
    assert len(long_.lines) > 1 and long_.h >= short.h


@pytest.mark.parametrize("raw, where", [
    ({"type": "pie"}, "type"),
    ({"type": "flow", "nodes": []}, "nodes"),
    ({"type": "flow", "nodes": ["a", "b"], "edges": [{"from": "n0", "to": "zz"}]}, "edges[0].to"),
    ({"type": "tree", "nodes": [{"id": "a", "label": "a"}, {"id": "b", "label": "b"}]}, "exactly one node"),
    ({"type": "compare", "columns": [{"title": "only one"}]}, "columns"),
])
def test_errors_name_the_faulty_field(raw, where):
    with pytest.raises(SpecError, match=where.replace("[", r"\[").replace("]", r"\]")):
        parse(raw)


def test_pptx_contains_native_shapes_with_arrowheads(tmp_path):
    from pptx import Presentation
    out = render(EXAMPLES / "flow.json", tmp_path / "flow.pptx")
    slide = Presentation(out).slides[0]
    xml = slide.shapes._spTree.xml
    assert sum(1 for s in slide.shapes if s.shape_type == 1) == 4      # 4 auto shapes (boxes)
    assert "tailEnd" in xml and 'type="triangle"' in xml
