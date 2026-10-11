"""spec2diagram: clean diagrams from a small JSON spec, as SVG or as editable PowerPoint shapes."""
import json
from pathlib import Path

from .layout import Box, Connector, Layout, layout
from .render import DEFAULT, Theme, add_to_slide, to_pptx, to_svg
from .spec import KINDS, Spec, SpecError, parse

__version__ = "0.1.0"


def render(spec: dict | str | Path, out: str | Path, theme: Theme = DEFAULT) -> Path:
    """Render a spec (dict, JSON string or path to a .json file) to ``out`` (.svg or .pptx)."""
    if isinstance(spec, Path) or (isinstance(spec, str) and spec.endswith(".json")):
        spec = json.loads(Path(spec).read_text(encoding="utf-8"))
    elif isinstance(spec, str):
        spec = json.loads(spec)
    lay = layout(parse(spec))
    out = Path(out)
    if out.suffix == ".svg":
        out.write_text(to_svg(lay, theme), encoding="utf-8")
    elif out.suffix == ".pptx":
        to_pptx(lay, str(out), theme)
    else:
        raise ValueError(f"unsupported output {out.suffix!r}: use .svg or .pptx")
    return out
