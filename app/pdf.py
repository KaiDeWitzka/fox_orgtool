"""PDF-Export des Organigramms mit reportlab.

Papierformat kommt aus dem Dokument (Default A0 landscape fuer Poster-Druck), umschaltbar
pro Request/CLI (A0/A1/A2/A3/A4, portrait/landscape). Das gewaehlte Layout wird per fit-to-page
auf die verfuegbare Seitenflaeche skaliert (auf A0 auch hoch, auf A4 herunter; nur ~10mm Rand,
nicht skalierte Kopf-/Fusszeile) - moeglichst volle Nutzung der Druckflaeche. Sehr grosse Baeume
werden auf mehrere Seiten (je Wurzel-Subbaum) verteilt. PDF/A folgt in Welle 6.
"""

import math
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime
from io import BytesIO
from itertools import pairwise
from pathlib import Path
from typing import Any

import reportlab
from reportlab.lib.colors import Color, HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.pdfgen.pathobject import PDFPathObject

from . import __version__
from .colors import PALETTE_LIGHT, level_index, root_index_map, type_index
from .darstellung import cross_relations, ink_for, rel_class, rel_curve
from .layout import (
    CELL_LINE,
    CELL_PAD,
    TM_HEAD,
    Arc,
    Box,
    MatrixLayout,
    RadialLayout,
    SunLabel,
    box_lines,
    column_segments,
    fit_text,
    knee_bus_y,
    knee_edges,
    make_layout,
    matrix_layout,
    polar,
    spine_groups,
    spine_start,
    staff_edges,
    sunburst_label,
)
from .models import OrgDocument, Relation, Unit

# PDF/A (W6, D-6) verlangt eingebettete Schriften: gebundelte Vera-TTF statt Standard-14
_FONT_DIR = Path(reportlab.__file__).parent / "fonts"
for _name, _file in {
    "Vera": "Vera.ttf",
    "Vera-Bold": "VeraBd.ttf",
    "Vera-Italic": "VeraIt.ttf",
    "Vera-BoldItalic": "VeraBI.ttf",
}.items():
    pdfmetrics.registerFont(TTFont(_name, str(_FONT_DIR / _file)))

_MM = 72.0 / 25.4
PDF_MARGIN = 10.0  # Seitenrand im PDF in Layout-Einheiten (~10mm) - moeglichst volle Flaeche nutzen


def _fit_scale(width: float, height: float, avail_w: float, avail_h: float) -> float:
    """Reines fit-to-page: fuellt die verfuegbare Seitenflaeche voll aus - skaliert auf A0/A1
    auch HOCH (>1) und auf A4 entsprechend herunter (Vektor-PDF bleibt scharf)."""
    return min(avail_w / max(width, 1.0), avail_h / max(height, 1.0))


PAPER_MM = {"A0": (841, 1189), "A1": (594, 841), "A2": (420, 594), "A3": (297, 420), "A4": (210, 297)}

INK = HexColor("#1b1f24")
CARD = HexColor("#f6f8fa")
LINE = HexColor("#c9d1d9")
MUT = HexColor("#57606a")
EDGE = HexColor("#8b949e")
ACCENT = HexColor("#1d4ed8")
ACCENT_FG = HexColor("#ffffff")
PARENT = HexColor("#eef1f4")


@dataclass(frozen=True)
class _Ink:
    """Druckfarben eines PDF-Aufrufs. Standard = neutral; mit Branding-Profil (D-69) die
    hellen Rollen des Profils, die Hauptorganisation in Akzentfarbe."""

    ink: Color = INK
    card: Color = CARD
    line: Color = LINE
    mut: Color = MUT
    edge: Color = EDGE
    accent: Color = ACCENT
    accent_fg: Color = ACCENT_FG
    parent: Color = PARENT
    palette: tuple[str, ...] = tuple(PALETTE_LIGHT)
    branded: bool = False


_NEUTRAL = _Ink()
_INK: ContextVar[_Ink | None] = ContextVar("fox_orgtool_pdf_ink", default=None)


def _k() -> _Ink:
    return _INK.get() or _NEUTRAL


def _pal(index: int) -> Color:
    pal = _k().palette
    return HexColor(pal[index % len(pal)])


def _ink_from_profile(profile: dict[str, Any]) -> _Ink:
    roles = profile["light"]  # Druck ist immer hell
    return _Ink(
        ink=HexColor(roles["fg"]),
        card=HexColor(roles["surface"]),
        line=HexColor(roles["line"]),
        mut=HexColor(roles["mut"]),
        edge=HexColor(roles["edge"]),
        accent=HexColor(roles["accent"]),
        accent_fg=HexColor(roles["accent_fg"]),
        parent=HexColor(roles["hover"]),
        palette=tuple(profile["palette"]["light"]) or tuple(PALETTE_LIGHT),
        branded=True,
    )


def paper_size(paper: str, orientation: str) -> tuple[float, float]:
    key = paper.upper()
    if key not in PAPER_MM:
        key = "A0"
    w, h = PAPER_MM[key]  # Tabelle enthaelt Hochformat (Breite < Hoehe)
    if orientation.lower().startswith("land"):  # Querformat -> tauschen
        w, h = h, w
    return w * _MM, h * _MM


def render_pdf(
    doc: OrgDocument,
    paper: str = "",
    orientation: str = "",
    scheme: str = "aus",
    layout: str = "tree",
    brand: dict[str, Any] | None = None,
    relations: bool = True,
    watermark: str = "",
) -> bytes:
    """PDF des Organigramms; ``brand`` (gepruefte Profil-Daten) faerbt den Druck (D-69),
    ``relations`` zeichnet Querbeziehungen gestrichelt (D-73), ``watermark`` legt einen Text
    schraeg ueber jede Seite (D-121, etwa "ENTWURF"; leer = keins)."""
    token = _INK.set(_ink_from_profile(brand)) if brand else None
    try:
        return _render_pdf(doc, paper, orientation, scheme, layout, relations, watermark)
    finally:
        if token is not None:
            _INK.reset(token)


def _render_pdf(
    doc: OrgDocument,
    paper: str,
    orientation: str,
    scheme: str,
    layout: str,
    relations: bool = True,
    watermark: str = "",
) -> bytes:
    paper = paper or doc.paper_size
    orientation = orientation or doc.paper_orientation
    pw, ph = paper_size(paper, orientation)
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=(pw, ph), initialFontName="Vera")  # Default-Font einbetten (PDF/A)
    c.setTitle(doc.title or "Organigramm")
    c.setAuthor(doc.creator or "fox_orgtool")
    c.setSubject(f"Organigramm, Version {doc.version or '-'}")
    c.setCreator(f"fox_orgtool v{__version__}")

    if layout == "matrix" and doc.matrix is not None:  # D-75: Matrix immer auf einer Seite
        _draw_matrix_page(c, doc, matrix_layout(doc, with_positions=True), pw, ph, scheme)
        _draw_watermark(c, pw, ph, watermark)
        c.showPage()
        c.save()
        return buf.getvalue()
    pages = _paginate(doc)
    for i, roots in enumerate(pages):
        ids = {u.id for r in roots for u in r.iter_units()}
        rels = [r for r in doc.relations if r.source in ids and r.target in ids]
        sub = OrgDocument(title=doc.title, version=doc.version, organisations=roots, relations=rels)
        lay = make_layout(sub, layout, with_positions=True)  # gewaehltes Layout; Posten inline wie im Ziel-PDF
        cross = cross_relations(sub) if relations else []
        _draw_page(c, doc, sub, lay, pw, ph, page_no=i + 1, page_count=len(pages), scheme=scheme, rels=cross)
        _draw_watermark(c, pw, ph, watermark)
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
    attach = doc.attached_map()
    leaves = [r for r in doc.organisations if not r.children and r.id not in attach]
    if not main:
        return [list(doc.organisations)]
    pages = [[main[0], *leaves], *[[r] for r in main[1:]]]
    for sid, tid in attach.items():  # angebundene Einheit auf die Seite ihres Ziels (D-61)
        unit = next(r for r in doc.organisations if r.id == sid)
        page = next((p for p in pages if any(r.find(tid) is not None for r in p)), pages[0])
        page.append(unit)
    return pages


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
    rels: list[Relation] | None = None,
) -> None:
    header_h = 40.0
    footer_h = 24.0
    avail_w = pw - 2 * PDF_MARGIN * _MM
    avail_h = ph - header_h - footer_h - 2 * PDF_MARGIN * _MM
    scale = _fit_scale(layout.width, layout.height, avail_w, avail_h)
    if isinstance(layout, RadialLayout):
        _draw_radial_page(c, doc, sub, layout, pw, ph, page_no, page_count, scheme, scale, header_h, rels or [])
        return
    if layout.kind == "treemap":
        _draw_treemap_page(c, doc, sub, layout, pw, ph, page_no, page_count, scheme, scale, header_h)
        return
    c.saveState()
    _draw_header(c, doc, sub, pw, ph, page_no, page_count)
    c.translate(PDF_MARGIN * _MM, ph - header_h - PDF_MARGIN * _MM)
    c.scale(scale, scale)

    bus = knee_bus_y(sub, layout)
    for parent_id, child_id in knee_edges(sub, layout):
        # Spine-, Spalten- und Stab-Kanten werden separat gezeichnet
        p, ch = layout.boxes[parent_id], layout.boxes[child_id]
        mid_y = -bus[parent_id]  # gemeinsame Sammelschiene unter dem Elternteil
        c.setStrokeColor(_k().edge)
        c.setLineWidth(1.5 / scale * 0.8)
        c.line(p.cx, -p.bottom, p.cx, mid_y)
        c.line(p.cx, mid_y, ch.cx, mid_y)
        c.line(ch.cx, mid_y, ch.cx, -ch.y)
    for _pid, _sid, x0, x1, sy in staff_edges(layout):
        c.setStrokeColor(_k().edge)
        c.setLineWidth(1.5 / scale * 0.8)
        c.line(x0, -sy, x1, -sy)  # Stab seitlich auf derselben Ebene (D-30)
    for _parent_id, segs in column_segments(sub, layout):
        c.setStrokeColor(_k().edge)
        c.setLineWidth(1.5 / scale * 0.8)
        for x, y0, y1 in segs:  # gerade Mittellinie durch die Luecken der Spalte
            c.line(x, -y0, x, -y1)
    for parent_id, kids, spine_x, side in spine_groups(sub, layout):
        first, last = layout.boxes[kids[0]], layout.boxes[kids[-1]]
        first_cy = -(first.y + first.h / 2)
        last_cy = -(last.y + last.h / 2)
        pts = spine_start(sub, layout, parent_id, spine_x, side)  # Eltern-Kante oder Sammelschiene
        c.setStrokeColor(_k().edge)
        c.setLineWidth(1.5 / scale * 0.8)
        for (ax, ay), (bx, by) in pairwise(pts):
            c.line(ax, -ay, bx, -by)
        top = max(-pts[-1][1], first_cy)  # PDF-y waechst nach oben
        c.line(spine_x, top, spine_x, min(-pts[-1][1], last_cy))
        for k in kids:
            kb = layout.boxes[k]
            c_cy = -(kb.y + kb.h / 2)
            c.line(spine_x, c_cy, kb.x, c_cy)
    _draw_rel_curves(c, layout, rels or [], scale)

    for unit in sub.iter_units():
        box = layout.boxes.get(unit.id)
        if box is None:
            continue
        _draw_box(c, unit, box, sub, scheme)
    c.restoreState()
    _draw_footer(c, pw, ph, page_no, page_count)


def _draw_matrix_page(
    c: canvas.Canvas, doc: OrgDocument, layout: MatrixLayout, pw: float, ph: float, scheme: str
) -> None:
    """Matrix (D-75): Leitung, Raster mit Koepfen und leeren Zellen, Seitenleiste."""
    header_h, footer_h = 40.0, 24.0
    avail_w = pw - 2 * PDF_MARGIN * _MM
    avail_h = ph - header_h - footer_h - 2 * PDF_MARGIN * _MM
    scale = _fit_scale(layout.width, layout.height, avail_w, avail_h)
    c.saveState()
    _draw_header(c, doc, doc, pw, ph, 1, 1)
    c.translate(PDF_MARGIN * _MM, ph - header_h - PDF_MARGIN * _MM)
    c.scale(scale, scale)
    units = {u.id: u for u in doc.iter_units()}
    for rid, cid, box in layout.cells:
        lines, who = layout.cell_text.get((rid, cid), ([], ""))
        c.setFillColor(_k().parent)
        c.setStrokeColor(_k().line)
        c.setLineWidth(1.0)
        if not (lines or who):
            c.setDash([4, 3], 0)
        c.roundRect(box.x, -box.bottom, box.w, box.h, 6, stroke=1, fill=1)
        c.setDash()
        # D-83 (W38): Aufgabe und verantwortliche Person in der Zelle
        y = -box.y - CELL_PAD - 11
        c.setFillColor(_k().ink)
        c.setFont("Vera", 10)
        for ln in lines:
            c.drawString(box.x + CELL_PAD, y, ln)
            y -= CELL_LINE
        if who:
            c.setFillColor(_k().mut)
            c.setFont("Vera-Bold", 9)
            c.drawString(box.x + CELL_PAD, y - (2 if lines else 0), who)
    if doc.matrix is not None and doc.matrix.title:
        c.setFillColor(_k().mut)
        c.setFont("Vera-Bold", 11)
        c.drawString(layout.grid.x + 4, -layout.grid.y - 16, _clip(doc.matrix.title, 40))
    for uid in [*layout.bars, *(i for i, _d in layout.side), *layout.columns, *layout.rows]:
        unit = units.get(uid)
        if unit is not None:
            _draw_box(c, unit, layout.boxes[uid], doc, scheme)
    c.restoreState()


def _draw_treemap_page(
    c: canvas.Canvas,
    doc: OrgDocument,
    sub: OrgDocument,
    layout,
    pw: float,
    ph: float,
    page_no: int,
    page_count: int,
    scheme: str,
    scale: float,
    header_h: float,
) -> None:
    """Treemap (W23/D-19): verschachtelte Rechtecke ohne Kanten; Eltern als Kasten mit
    Titelband, Blaetter als Boxen mit Posten inline (wie der Baum)."""
    c.saveState()
    _draw_header(c, doc, sub, pw, ph, page_no, page_count)
    c.translate(PDF_MARGIN * _MM, ph - header_h - PDF_MARGIN * _MM)
    c.scale(scale, scale)
    parent_fill = _k().parent

    def draw(unit: Unit) -> None:
        box = layout.boxes.get(unit.id)
        if box is None:
            return
        if unit.children:
            # W24: bei Farbschema faerbt sich der Eltern-Kasten dezent mit (wie die Blaetter)
            c.setFillColor(_unit_fill(unit, sub, scheme) if scheme != "aus" else parent_fill)
            c.setStrokeColor(_k().line)
            c.setLineWidth(1.0)
            c.roundRect(box.x, -box.bottom, box.w, box.h, 10, stroke=1, fill=1)
            c.setFillColor(_k().ink)
            c.setFont("Vera-Bold", 11)
            title = fit_text(unit.name or unit.alt_name or unit.id, 11.0, box.w - 24)
            c.drawString(box.x + 12, -box.y - TM_HEAD + 6, _clip(title, 60))
            for ch in unit.children:
                draw(ch)
            return
        _draw_box(c, unit, box, sub, scheme)

    for root in sub.organisations:
        draw(root)
    c.restoreState()
    _draw_footer(c, pw, ph, page_no, page_count)


def _draw_header(
    c: canvas.Canvas, doc: OrgDocument, sub: OrgDocument, pw: float, ph: float, page_no: int, page_count: int
) -> None:
    """Titel/Unterzeile unskaliert mit fester Hoehe (sonst wuerde er bei kleinem Massstab schrumpfen)."""
    c.setFillColor(_k().ink)
    c.setFont("Vera-Bold", 14)
    title = fit_text(doc.title or "Organigramm", 14.0, pw - 2 * PDF_MARGIN * _MM)
    c.drawString(PDF_MARGIN * _MM, ph - 18, _clip(title, 120))
    c.setFillColor(_k().mut)
    c.setFont("Vera", 9)
    sub_label = f"Version {doc.version or '-'} · {sub.unit_count} Einheiten · {sub.position_count} Posten"
    if page_count > 1:
        sub_label += f" · Seite {page_no}/{page_count}"
    c.drawString(PDF_MARGIN * _MM, ph - 31, sub_label)


WATERMARK_MAX = 60  # Zeichen; laengere Texte lehnt die API ab
WATERMARK_GRAY = HexColor("#6e7781")
WATERMARK_ALPHA = 0.22  # halb durchsichtig: der Inhalt darunter bleibt lesbar (PDF/A-3 erlaubt Transparenz)


def _draw_watermark(c: canvas.Canvas, pw: float, ph: float, text: str) -> None:
    """D-121: Text schraeg ueber die Seitendiagonale, als echter Text (durchsuchbar, kein Bild).
    Gezeichnet nach dem Inhalt, damit gefuellte Kaesten ihn nicht verdecken."""
    text = text.strip()
    if not text:
        return
    angle = math.degrees(math.atan2(ph, pw))
    diagonal = math.hypot(pw, ph)
    width_at_1 = max(c.stringWidth(text, "Vera-Bold", 1.0), 1e-6)
    size = min(0.7 * diagonal / width_at_1, ph / 6)  # kurze Texte nicht riesig
    c.saveState()
    c.setFillColor(WATERMARK_GRAY)
    c.setFillAlpha(WATERMARK_ALPHA)
    c.setFont("Vera-Bold", size)
    c.translate(pw / 2, ph / 2)
    c.rotate(angle)
    c.drawCentredString(0, -size * 0.35, text)
    c.restoreState()


def _draw_footer(c: canvas.Canvas, pw: float, ph: float, page_no: int, page_count: int) -> None:
    c.setFillColor(_k().mut)
    c.setFont("Vera", 8)
    stamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    c.drawString(PDF_MARGIN * _MM, 12, f"Erzeugt mit fox_orgtool v{__version__} am {stamp} · Papier {paper_of(pw, ph)}")
    c.drawRightString(pw - PDF_MARGIN * _MM, 12, f"Seite {page_no}/{page_count}")


def paper_of(pw: float, ph: float) -> str:
    for key, (w, h) in PAPER_MM.items():
        for a, b in ((w, h), (h, w)):
            if abs(a * _MM - pw) < 1 and abs(b * _MM - ph) < 1:
                return key
    return "?"


def _clip(s: str, n: int) -> str:
    return s if len(s) <= n else s[: n - 1] + "…"


def _draw_box(c: canvas.Canvas, unit: Unit, box: Box, doc: OrgDocument, scheme: str = "aus") -> None:
    k = _k()
    # Branding (D-69): Hauptorganisation in Akzentfarbe, wenn Schema und Dokument nichts vorgeben
    root = k.branded and scheme == "aus" and not unit.bg_color and _is_root(unit, doc)
    c.setFillColor(k.accent if root else _unit_fill(unit, doc, scheme))  # bgColor des Dokuments gewinnt
    c.setStrokeColor(k.accent if root else k.line)
    c.setLineWidth(1.2)
    c.roundRect(box.x, -box.bottom, box.w, box.h, 8, stroke=1, fill=1)
    lines = box_lines(unit, with_positions=True)  # Name, Typ, Posten (Person, Rolle) inline
    ty = -box.y - 20
    own = _own_ink(unit, scheme)  # Dokumentfarbe: Schrift nach Kontrast (D-73)
    for i, line in enumerate(lines):
        if i == 0:
            c.setFillColor(k.accent_fg if root else own or k.ink)
            c.setFont("Vera-Bold", 13)
        else:
            c.setFillColor(k.accent_fg if root else own or k.mut)
            c.setFont("Vera", 10)
        c.drawCentredString(box.cx, ty, _clip(line, 40))
        ty -= 16


def _own_ink(unit: Unit, scheme: str) -> Color | None:
    if scheme != "aus" or not unit.bg_color:
        return None
    res = ink_for(unit.bg_color)
    return HexColor(res[0]) if res else None


# Strichmuster je Beziehungsart, gleiche Reihenfolge wie die CSS-Klassen im SVG
_REL_DASH: dict[str, tuple[float, ...]] = {
    "betreut": (2, 4),
    "dienstaufsicht": (7, 4),
    "fachaufsicht": (10, 4, 2, 4),
    "rechtsaufsicht": (3, 3),
}


def _draw_rel_curves(c: canvas.Canvas, layout: Any, rels: list[Relation], scale: float) -> None:
    """Querbeziehungen im Baum: gebogene, gestrichelte Linie mit Pfeilspitze (D-73)."""
    for r in rels:
        a, b = layout.boxes.get(r.source), layout.boxes.get(r.target)
        if a is None or b is None:
            continue
        x0, y0, mx, my, x1, y1 = rel_curve(a, b)
        c.setStrokeColor(_k().mut)
        c.setLineWidth(1.5 / scale * 0.8)
        c.setDash(list(_REL_DASH.get(rel_class(r.kind), (7, 4))), 0)
        p = c.beginPath()
        p.moveTo(x0, -y0)
        # quadratische Kurve als kubische (reportlab kennt nur kubische Bezier)
        p.curveTo(
            x0 + 2 / 3 * (mx - x0),
            -(y0 + 2 / 3 * (my - y0)),
            x1 + 2 / 3 * (mx - x1),
            -(y1 + 2 / 3 * (my - y1)),
            x1,
            -y1,
        )
        c.drawPath(p, stroke=1, fill=0)
        c.setDash()
        ang = math.atan2(-(y1 - my), x1 - mx)
        size = 7.0
        head = c.beginPath()
        head.moveTo(x1, -y1)
        head.lineTo(x1 - size * math.cos(ang - 0.4), -y1 - size * math.sin(ang - 0.4))
        head.lineTo(x1 - size * math.cos(ang + 0.4), -y1 - size * math.sin(ang + 0.4))
        head.close()
        c.setFillColor(_k().mut)
        c.drawPath(head, stroke=0, fill=1)


def _is_root(unit: Unit, doc: OrgDocument) -> bool:
    mains = [u for u in doc.organisations if u.is_main]
    return unit in mains if mains else bool(doc.organisations) and unit is doc.organisations[0]


def _unit_fill(unit: Unit, doc: OrgDocument, scheme: str) -> Color:
    """Gewaehltes Schema gewinnt (D-30, Palette hell fuer den Druck); bei 'aus' die
    Dokument-bgColor, sonst Kartenfarbe."""
    if scheme == "aus" and unit.bg_color:
        try:
            return HexColor(unit.bg_color)
        except ValueError:
            pass  # ungueltige bgColor-Angabe im Quelldokument ignorieren
    if scheme == "ebenen":
        return _pal(level_index(unit, doc))
    if scheme == "zweige":
        return _pal(root_index_map(doc).get(unit.id, 0))
    if scheme == "typen":
        return _pal(type_index(unit))
    return _k().card


def _radial_origin(layout: RadialLayout, pw: float, ph: float, scale: float, header_h: float) -> tuple[float, float]:
    """Ursprung fuer Sunburst/Radial: Kreis waagerecht auf der Seite zentriert (statt am
    linken Rand zu kleben), oben unter der Kopfzeile."""
    avail_w = pw - 2 * PDF_MARGIN * _MM
    return PDF_MARGIN * _MM + max(0.0, (avail_w - layout.width * scale) / 2), ph - header_h - PDF_MARGIN * _MM


def _draw_radial_page(
    c: canvas.Canvas,
    doc: OrgDocument,
    sub: OrgDocument,
    layout: RadialLayout,
    pw: float,
    ph: float,
    page_no: int,
    page_count: int,
    scheme: str,
    scale: float,
    header_h: float,
    rels: list[Relation] | None = None,
) -> None:
    """Sunburst (Ringsegmente) und Radial (Knoten/Linien) als Vektor-PDF auf die Seite skaliert."""
    c.saveState()
    _draw_header(c, doc, sub, pw, ph, page_no, page_count)
    c.translate(*_radial_origin(layout, pw, ph, scale, header_h))
    c.scale(scale, scale)
    by_id = {u.id: u for u in sub.iter_units()}
    cx, cy = layout.cx, layout.cy
    if layout.kind == "sunburst":
        for arc in layout.arcs:
            unit = by_id[arc.unit_id]
            p = _sun_path(c, cx, cy, arc)
            c.setFillColor(_unit_fill(unit, sub, scheme))
            c.setStrokeColor(_k().line)
            c.setLineWidth(1.2)
            c.drawPath(p, stroke=1, fill=1)
            # Label IM Segment entlang der Laengsseite - derselbe Baustein wie im SVG (D-23)
            lab = sunburst_label(arc, unit, cx, cy)
            if lab is not None:
                _draw_sun_label(c, lab)
    else:  # radial: Kanten, dann Knoten, Label darunter
        pos = {n.unit_id: n for n in layout.nodes}
        c.setStrokeColor(_k().edge)
        c.setLineWidth(1.5 / scale * 0.8)
        for pa, ch in layout.edges:
            if pa in pos and ch in pos:
                a, b = pos[pa], pos[ch]
                c.line(a.x, -a.y, b.x, -b.y)
        c.setDash(5, 4)  # Anbindungen gestrichelt (D-61, W26)
        for pa, ch in layout.links:
            if pa in pos and ch in pos:
                a, b = pos[pa], pos[ch]
                c.line(a.x, -a.y, b.x, -b.y)
        c.setStrokeColor(_k().mut)
        for r in rels or []:  # Querbeziehungen (D-73), Muster je Art wie im SVG
            if r.source in pos and r.target in pos:
                a, b = pos[r.source], pos[r.target]
                c.setDash(list(_REL_DASH.get(rel_class(r.kind), (7, 4))), 0)
                c.line(a.x, -a.y, b.x, -b.y)
        c.setDash()
        for n in layout.nodes:
            unit = by_id[n.unit_id]
            c.setFillColor(_unit_fill(unit, sub, scheme))
            c.setStrokeColor(_k().line)
            c.setLineWidth(1.2)
            c.circle(n.x, -n.y, n.r, stroke=1, fill=1)
            c.setFillColor(_k().ink)
            if layout.kind == "force" and n.label:  # platzierte Beschriftung wie im SVG (W26)
                c.setFont("Vera", 10)
                draw = {"start": c.drawString, "end": c.drawRightString}.get(n.anchor, c.drawCentredString)
                draw(n.lx, -n.ly, n.label)
                continue
            rlab = fit_text(unit.alt_name or unit.name or unit.id, 10.0, 140.0)
            c.setFont("Vera", 10)
            c.drawCentredString(n.x, -n.y - n.r - 10, _clip(rlab, 30))
    c.restoreState()
    _draw_footer(c, pw, ph, page_no, page_count)


def _sun_path(c: canvas.Canvas, cx: float, cy: float, arc: Arc) -> PDFPathObject:
    """Ringsegment als EIN geschlossener Teilpfad (Innenbogen, Kante, Aussenbogen zurueck).

    reportlab arc(): Winkel gegen den Uhrzeigersinn ab +x (y nach oben); unsere Winkel:
    0 = oben, Uhrzeigersinn, y nach unten -> start = 90 - a0, extent = -(a1-a0). Der
    Aussenbogen nutzt arcTo() - arc() wuerde einen neuen Teilpfad beginnen und das Segment
    beim Fuellen zerreissen."""
    a0d, a1d = math.degrees(arc.a0), math.degrees(arc.a1)
    p = c.beginPath()
    p.arc(cx - arc.r0, -(cy + arc.r0), cx + arc.r0, -(cy - arc.r0), 90 - a0d, -(a1d - a0d))
    p.arcTo(cx - arc.r1, -(cy + arc.r1), cx + arc.r1, -(cy - arc.r1), 90 - a1d, a1d - a0d)
    p.close()
    return p


SUN_PDF_FONT = "Vera-Bold"


def _draw_sun_label(c: canvas.Canvas, lab: SunLabel) -> None:
    """Sunburst-Label ins PDF zeichnen (Koordinaten im Layout-Raum, y nach unten -> -y).

    radial: gerader Text, um den Radius gedreht. tangential: Zeichen einzeln entlang des
    Bogens (reportlab kennt keinen Text-auf-Pfad), linke Seite rueckwaerts -> nie kopfueber.
    Die Grundlinie wird um ~0,35 em verschoben, damit der Text mittig im Ring sitzt."""
    c.setFillColor(_k().ink)
    c.setFont(SUN_PDF_FONT, lab.font)
    base = -0.35 * lab.font
    if lab.mode == "radial":
        c.saveState()
        c.translate(lab.x, -lab.y)
        c.rotate(-lab.rot)
        c.drawCentredString(0, base, lab.text)
        c.restoreState()
        return
    widths = [c.stringWidth(ch, SUN_PDF_FONT, lab.font) for ch in lab.text]
    total = sum(widths)
    am = (lab.a0 + lab.a1) / 2
    sign = -1.0 if lab.flip else 1.0  # flip: Zeichen laufen gegen den Uhrzeigersinn
    ccx, ccy = lab.x - lab.r * math.sin(am), lab.y + lab.r * math.cos(am)  # Kreismittelpunkt
    cur = -total / 2
    for ch, w in zip(lab.text, widths, strict=True):
        a = am + sign * (cur + w / 2) / lab.r
        x, y = polar(ccx, ccy, lab.r, a)
        c.saveState()
        c.translate(x, -y)
        c.rotate(-math.degrees(a + (math.pi if lab.flip else 0.0)))
        c.drawCentredString(0, base, ch)
        c.restoreState()
        cur += w
