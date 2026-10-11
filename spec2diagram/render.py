"""Renderers: the same layout drawn as SVG or as native PowerPoint shapes.

PowerPoint output uses real shapes and connectors with arrowheads, so the
diagram stays editable in the deck (move a box, fix a typo) instead of being a
flat picture.
"""
from __future__ import annotations

from dataclasses import dataclass
from xml.sax.saxutils import escape

from .layout import Box, Connector, Layout


@dataclass(frozen=True)
class Theme:
    background: str = "#F6F5F0"
    card: str = "#FBFAF6"
    border: str = "#C8A24A"
    text: str = "#0E1B3A"
    muted: str = "#5A6274"
    accent_fill: str = "#0E1B3A"
    accent_text: str = "#F6F5F0"
    line: str = "#C8A24A"
    back_line: str = "#A32B2B"
    font: str = "Inter, 'Segoe UI', Arial, sans-serif"
    pptx_font: str = "Arial"


DEFAULT = Theme()


# ---- SVG ------------------------------------------------------------------

def _svg_text(b: Box, t: Theme) -> str:
    color = t.accent_text if b.accent else t.text
    total = len(b.lines) * b.font * 1.25 + (len(b.note_lines) * b.note_font * 1.3 + 6 if b.note_lines else 0)
    y = b.cy - total / 2 + b.font * 0.95
    x, anchor = (b.cx, "middle") if b.align == "center" else (b.x + 22, "start")
    out = []
    for line in b.lines:
        out.append(f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-size="{b.font}" '
                   f'font-weight="{600 if b.bold else 400}" fill="{color}">{escape(line)}</text>')
        y += b.font * 1.25
    y += 6
    for line in b.note_lines:
        out.append(f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-size="{b.note_font}" '
                   f'fill="{t.accent_text if b.accent else t.muted}" opacity="0.85">{escape(line)}</text>')
        y += b.note_font * 1.3
    return "".join(out)


def to_svg(lay: Layout, theme: Theme = DEFAULT) -> str:
    t = theme
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {lay.width} {lay.height}" '
        f'font-family="{escape(t.font)}">',
        '<defs>'
        f'<marker id="arrow" markerUnits="userSpaceOnUse" markerWidth="18" markerHeight="18" refX="16" refY="9" orient="auto">'
        f'<path d="M0,0 L18,9 L0,18 z" fill="{t.line}"/></marker>'
        f'<marker id="arrow-back" markerUnits="userSpaceOnUse" markerWidth="18" markerHeight="18" refX="16" refY="9" orient="auto">'
        f'<path d="M0,0 L18,9 L0,18 z" fill="{t.back_line}"/></marker></defs>',
        f'<rect width="100%" height="100%" fill="{t.background}"/>',
    ]
    if lay.title:
        parts.append(f'<text x="60" y="100" font-size="44" font-weight="600" fill="{t.text}">{escape(lay.title)}</text>')
    for c in lay.connectors:
        color, marker = (t.back_line, "arrow-back") if c.back else (t.line, "arrow")
        pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in c.points)
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="3" marker-end="url(#{marker})"/>')
        if c.label:
            (x1, y1), (x2, y2) = c.points[len(c.points) // 2 - 1], c.points[len(c.points) // 2]
            parts.append(f'<text x="{(x1 + x2) / 2:.1f}" y="{(y1 + y2) / 2 - 12:.1f}" text-anchor="middle" '
                         f'font-size="18" font-style="italic" fill="{color}">{escape(c.label)}</text>')
    for b in lay.boxes:
        fill, stroke = (t.accent_fill, t.accent_fill) if b.accent else (t.card, t.border)
        parts.append(f'<rect x="{b.x:.1f}" y="{b.y:.1f}" width="{b.w:.1f}" height="{b.h:.1f}" rx="14" '
                     f'fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
        parts.append(_svg_text(b, t))
    parts.append("</svg>")
    return "\n".join(parts)


# ---- PowerPoint -----------------------------------------------------------

def _rgb(hex_color: str):
    from pptx.dml.color import RGBColor
    return RGBColor.from_string(hex_color.lstrip("#"))


def _arrowhead(line_shape):
    """python-pptx has no API for arrowheads: add <a:tailEnd type="triangle"/> to the line XML."""
    from pptx.oxml.ns import qn
    ln = line_shape.line._get_or_add_ln()
    for old in ln.findall(qn("a:tailEnd")):
        ln.remove(old)
    tail = ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"})
    ln.append(tail)


def add_to_slide(slide, lay: Layout, left, top, width, theme: Theme = DEFAULT):
    """Draw the layout on an existing python-pptx slide, inside a region of the given width."""
    from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
    from pptx.enum.text import PP_ALIGN
    from pptx.util import Emu, Pt

    k = width / lay.width                        # EMU per layout unit
    E = lambda v: Emu(int(v * k))
    pt = lambda units: Pt(units * k / 12700)     # layout units -> points, at this scale
    t = theme

    for c in lay.connectors:
        color = t.back_line if c.back else t.line
        for (x1, y1), (x2, y2) in zip(c.points, c.points[1:]):
            seg = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, left + E(x1), top + E(y1), left + E(x2), top + E(y2))
            seg.line.color.rgb = _rgb(color)
            seg.line.width = pt(3)
        _arrowhead(seg)
        if c.label:
            (x1, y1), (x2, y2) = c.points[len(c.points) // 2 - 1], c.points[len(c.points) // 2]
            tb = slide.shapes.add_textbox(left + E((x1 + x2) / 2 - 150), top + E((y1 + y2) / 2 - 40), E(300), E(30))
            p = tb.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            r = p.add_run()
            r.text, r.font.size, r.font.italic = c.label, pt(18), True
            r.font.color.rgb = _rgb(color)
            r.font.name = t.pptx_font

    for b in lay.boxes:
        shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left + E(b.x), top + E(b.y), E(b.w), E(b.h))
        shp.adjustments[0] = min(0.2, 14 / min(b.w, b.h))
        shp.fill.solid()
        shp.fill.fore_color.rgb = _rgb(t.accent_fill if b.accent else t.card)
        shp.line.color.rgb = _rgb(t.accent_fill if b.accent else t.border)
        shp.line.width = pt(2)
        shp.shadow.inherit = False
        tf = shp.text_frame
        tf.word_wrap = True
        align = PP_ALIGN.CENTER if b.align == "center" else PP_ALIGN.LEFT
        p = tf.paragraphs[0]
        p.alignment = align
        r = p.add_run()
        r.text, r.font.size, r.font.bold = " ".join(b.lines), pt(b.font), b.bold
        r.font.color.rgb = _rgb(t.accent_text if b.accent else t.text)
        r.font.name = t.pptx_font
        if b.note_lines:
            p2 = tf.add_paragraph()
            p2.alignment = align
            r2 = p2.add_run()
            r2.text, r2.font.size = " ".join(b.note_lines), pt(b.note_font)
            r2.font.color.rgb = _rgb(t.accent_text if b.accent else t.muted)
            r2.font.name = t.pptx_font
    return slide


def to_pptx(lay: Layout, path: str, theme: Theme = DEFAULT) -> None:
    """Write a one-slide 16:9 deck containing the diagram."""
    from pptx import Presentation
    from pptx.util import Emu

    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(12192000), Emu(6858000)
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.background.fill
    bg.solid()
    bg.fore_color.rgb = _rgb(theme.background)
    if lay.title:
        from pptx.util import Pt
        tb = slide.shapes.add_textbox(Emu(457200), Emu(300000), Emu(11277600), Emu(600000))
        r = tb.text_frame.paragraphs[0].add_run()
        r.text, r.font.size, r.font.bold = lay.title, Pt(28), True
        r.font.color.rgb = _rgb(theme.text)
        r.font.name = theme.pptx_font
    add_to_slide(slide, lay, Emu(0), Emu(0), prs.slide_width, theme)
    prs.save(path)
