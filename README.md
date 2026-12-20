# spec2diagram

[![tests](https://github.com/yurri775/spec2diagram/actions/workflows/tests.yml/badge.svg)](https://github.com/yurri775/spec2diagram/actions/workflows/tests.yml)

**Clean diagrams from a small JSON spec, as SVG or as editable PowerPoint shapes.**

Language models are good at deciding *what* a diagram should say and bad at drawing it.
Ask one for an image and you get a picture nobody can edit; ask it for coordinates and
you get overlapping boxes. `spec2diagram` splits the job: the model (or you) writes a
short spec, a deterministic layout engine places every box, and the result is drawn as

- **SVG**, for the web and READMEs,
- **native PowerPoint shapes and connectors**, so the diagram stays editable in the deck:
  move a box, fix a typo, change a colour.

Text is wrapped and boxes grow to fit it, so nothing overflows. Validation errors name the
faulty field (`edges[0].to: unknown node 'zz'`), so a spec produced by a model can be fixed
from the error message alone.

## Five kinds

| `flow` | `cycle` |
|---|---|
| ![flow](examples/flow.svg) | ![cycle](examples/cycle.svg) |
| **`tree`** | **`layers`** |
| ![tree](examples/tree.svg) | ![layers](examples/layers.svg) |
| **`compare`** | |
| ![compare](examples/compare.svg) | |

## Quick start

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[pptx,dev]"

python -m spec2diagram examples/flow.json -o flow.svg -o flow.pptx
pytest
```

The package job builds a wheel, installs it in a fresh environment outside
the checkout, and verifies both exports. A successful run provides the wheel,
SVG and PowerPoint example in the `verified-wheel-and-diagrams` CI artifact.

## Spec format

```json
{"type": "flow", "title": "Generate, validate, repair",
 "nodes": [{"id": "gen", "label": "Generate", "note": "model call", "accent": true},
           {"id": "chk", "label": "Validate", "note": "named rule violations"}],
 "edges": [{"from": "chk", "to": "gen", "label": "repair"}]}
```

| Kind | Fields | Notes |
|---|---|---|
| `flow` | `nodes`, optional `edges` | left to right; edges between non-adjacent steps are routed below, backwards ones in red |
| `cycle` | `nodes` | each step leads to the next, the last one back to the first |
| `layers` | `nodes` | a stack, top to bottom; `note` is the description of the layer |
| `tree` | `nodes` with `parent` | exactly one root; each node is centred over its subtree |
| `compare` | `columns`: `title`, `items` | 2 to 4 columns |

Every node accepts `label`, an optional `note` and `accent: true` to highlight it. A node can
also be a plain string. Node counts are capped (6 for flow, cycle and layers, 15 for a tree)
because a diagram that needs more should be two diagrams.

## In Python

```python
from spec2diagram import render, parse, layout, add_to_slide, Theme

render(spec_dict, "diagram.svg")
render("spec.json", "diagram.pptx", theme=Theme(border="#2E6B4F", line="#2E6B4F"))

# draw into an existing deck, inside any region of a slide
add_to_slide(slide, layout(parse(spec_dict)), left, top, width)
```

## How it works

1. `spec.parse` validates the JSON and reports the first faulty field.
2. `layout.layout` places everything on an abstract 1600 x 900 canvas: text is wrapped
   from a glyph-width estimate, boxes are sized from their text, connectors leave each
   box at its border, trees use a tidy layout (each parent centred over its leaves).
3. `render.to_svg` and `render.add_to_slide` only draw what the layout gives them.
   PowerPoint arrowheads are added to the connector XML, since python-pptx has no API for them.

## Background

I first built a diagram engine like this inside an LLM content pipeline, where a model chose
which diagram a lesson needed and wrote its spec, and a deterministic renderer drew it into
the slides. This repository is an independent, generic rewrite.

## License

MIT, see [LICENSE](LICENSE).
