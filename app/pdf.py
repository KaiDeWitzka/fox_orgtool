"""PDF-Export des Organigramms mit reportlab.

Papierformat kommt aus dem Dokument (Default A0 landscape fuer Poster-Druck), umschaltbar
pro Request (A0/A1/A2/A3/A4). Die Baum-Ansicht wird auf die Seite skaliert; sehr grosse
Baume werden auf mehrere Seiten (je Wurzel-Subbaum) verteilt. PDF/A folgt in Welle 6.
"""

import contextlib
from datetime import UTC, datetime
from io import BytesIO

from reportlab.lib.colors import HexColor
from reportlab.pdfgen import canvas

from . import __version__
from .layout import (
    MARGIN,
    Box,
    box_lines,
    column_parents,
    column_segments,
    edges,
    spine_edge_set,
    spine_groups,
    tree_layout,
)
from .models import OrgDocument, Unit

_MM = 72.0 / 25.4
PAPER_MM = {"A0": (841, 1189), "A1": (594, 841), "A2": (420, 594), "A3": (297, 420), "A4": (210, 297)}

INK = HexColor("#1b1f24")
CARD = HexColor("#f6f8fa")
LINE = HexColor("#c9d1d9")
MUT = HexColor("#57606a")
EDGE = HexColor("#8b949e")
ACCENT = HexColor("#1d4ed8")


def paper_size(paper: str, orientation: str) -> tuple[float, float]:
    key = paper.upper()
    if key not in PAPER_MM:
        key = "A0"
    w, h = PAPER_MM[key]  # Tabelle enthaelt Hochformat (Breite < Hoehe)
    if orientation.lower().startswith("land"):  # Querformat -> tauschen
        w, h = h, w
    return w * _MM, h * _MM


def render_pdf(doc: OrgDocument, paper: str = "", orientation: str = "", scheme: str = "aus") -> bytes:
    paper = paper or doc.paper_size
    orientation = orientation or doc.paper_orientation
    pw, ph = paper_size(paper, orientation)
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=(pw, ph))
    c.setTitle(doc.title or "Organigramm")
    c.setAuthor(doc.creator or "fox_orgtool")
    c.setSubject(f"Organigramm, Version {doc.version or '-'}")
    c.setCreator(f"fox_orgtool v{__version__}")

    pages = _paginate(doc)
    for i, roots in enumerate(pages):
        sub = OrgDocument(title=doc.title, version=doc.version, organisations=roots)
        layout = tree_layout(sub, with_positions=True)  # Posten inline im Kasten wie im Ziel-PDF
        _draw_page(c, doc, sub, layout, pw, ph, page_no=i + 1, page_count=len(pages), scheme=scheme)
        c.showPage()
    c.save()
    return buf.getvalue()


def _paginate(doc: OrgDocument) -> list[list[Unit]]:
    """Seiten aufteilen: bis 160 Einheiten eine Seite (Blatt-Wurzeln stapeln sich im
    Layout platzsparend); bei grossen Baeumen je Haupt-Wurzel eine Seite, Blatt-Wurzeln
    kommen auf die erste Seite."""
    if len(doc.organisations) <= 1 or doc.unit_count <= 160:
        return [list(doc.organisations)]
    main = [r for r in doc.organisations if r.children]
    leaves = [r for r in doc.organisations if not r.children]
    if not main:
        return [list(doc.organisations)]
    return [[main[0], *leaves], *[[r] for r in main[1:]]]


def _draw_page(
    c: canvas.Canvas,
    doc: OrgDocument,
    sub: OrgDocument,
    layout,
    pw: float,
    ph: float,
    page_no: int,
    page_count: int,
    scheme: str = "aus",
) -> None:
    header_h = 46
    footer_h = 30
    avail_w = pw - 2 * MARGIN * _MM
    avail_h = ph - header_h - footer_h - 2 * MARGIN * _MM
    scale = min(avail_w / max(layout.width, 1), avail_h / max(layout.height, 1), 1.0)
    min_font = 4.2
    base_font = 13.0
    if scale * base_font < min_font:
        scale = min_font / base_font
    c.saveState()
    c.translate(MARGIN * _MM, ph - header_h - MARGIN * _MM)
    c.scale(scale, scale)
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 20)
    c.drawString(0, -18, _clip(doc.title or "Organigramm", 90))
    c.setFillColor(MUT)
    c.setFont("Helvetica", 10)
    sub_label = f"Version {doc.version or '-'} · {sub.unit_count} Einheiten · {sub.position_count} Posten"
    if page_count > 1:
        sub_label += f" · Seite {page_no}/{page_count}"
    c.drawString(0, -32, sub_label)
    c.translate(0, -50)

    spine = spine_edge_set(sub, layout)
    cols = column_parents(sub, layout)
    for parent_id, child_id in edges(sub, layout):
        if (parent_id, child_id) in spine or parent_id in cols:
            continue  # Spine- bzw. Spalten-Kanten werden separat gezeichnet
        p, ch = layout.boxes[parent_id], layout.boxes[child_id]
        mid_y = -(p.bottom + ch.y) / 2
        c.setStrokeColor(EDGE)
        c.setLineWidth(1.5 / scale * 0.8)
        c.line(p.cx, -p.bottom, p.cx, mid_y)
        c.line(p.cx, mid_y, ch.cx, mid_y)
        c.line(ch.cx, mid_y, ch.cx, -ch.y)
    for _parent_id, segs in column_segments(sub, layout):
        c.setStrokeColor(EDGE)
        c.setLineWidth(1.5 / scale * 0.8)
        for x, y0, y1 in segs:  # gerade Mittellinie durch die Luecken der Spalte
            c.line(x, -y0, x, -y1)
    for parent_id, kids, spine_x, side in spine_groups(sub, layout):
        pb = layout.boxes[parent_id]
        p_cy = -(pb.y + pb.h / 2)
        last = layout.boxes[kids[-1]]
        last_cy = -(last.y + last.h / 2)
        start_x = pb.x if side == "links" else pb.x + pb.w
        c.setStrokeColor(EDGE)
        c.setLineWidth(1.5 / scale * 0.8)
        c.line(start_x, p_cy, spine_x, p_cy)
        c.line(spine_x, p_cy, spine_x, last_cy)
        for k in kids:
            kb = layout.boxes[k]
            c_cy = -(kb.y + kb.h / 2)
            c.line(spine_x, c_cy, kb.x, c_cy)

    for unit in sub.iter_units():
        box = layout.boxes.get(unit.id)
        if box is None:
            continue
        _draw_box(c, unit, box, sub, scheme)
    c.restoreState()
    c.setFillColor(MUT)
    c.setFont("Helvetica", 8)
    stamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    c.drawString(MARGIN * _MM, 12, f"Erzeugt mit fox_orgtool v{__version__} am {stamp} · Papier {paper_of(pw, ph)}")
    c.drawRightString(pw - MARGIN * _MM, 12, f"Seite {page_no}/{page_count}")


def paper_of(pw: float, ph: float) -> str:
    for key, (w, h) in PAPER_MM.items():
        for a, b in ((w, h), (h, w)):
            if abs(a * _MM - pw) < 1 and abs(b * _MM - ph) < 1:
                return key
    return "?"


def _clip(s: str, n: int) -> str:
    return s if len(s) <= n else s[: n - 1] + "…"


def _draw_box(c: canvas.Canvas, unit: Unit, box: Box, doc: OrgDocument, scheme: str = "aus") -> None:
    from .colors import PALETTE_LIGHT, depth_map, root_index_map

    fill = CARD
    if unit.bg_color:
        with contextlib.suppress(ValueError):  # ungueltige bgColor-Angabe -> Standardfarbe
            fill = HexColor(unit.bg_color)  # Dokumentfarbe gewinnt
    elif scheme == "ebenen":
        fill = HexColor(PALETTE_LIGHT[depth_map(doc).get(unit.id, 0) % 10])
    elif scheme == "zweige":
        fill = HexColor(PALETTE_LIGHT[root_index_map(doc).get(unit.id, 0) % 10])
    c.setFillColor(fill)
    c.setStrokeColor(LINE)
    c.setLineWidth(1.2)
    c.roundRect(box.x, -box.bottom, box.w, box.h, 8, stroke=1, fill=1)
    lines = box_lines(unit, with_positions=True)  # Name, Typ, Posten (Person, Rolle) inline
    ty = -box.y - 20
    for i, line in enumerate(lines):
        if i == 0:
            c.setFillColor(INK)
            c.setFont("Helvetica-Bold", 13)
        else:
            c.setFillColor(MUT)
            c.setFont("Helvetica", 10)
        c.drawCentredString(box.cx, ty, _clip(line, 40))
        ty -= 16
