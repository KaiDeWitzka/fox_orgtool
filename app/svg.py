"""SVG-Rendering des Organigramms.

Die SVG enthaelt eigene CSS-Variablen (Klassen .ot-*), sodass sie sowohl inline in der
Web-UI (Theme ueber data-theme auf <html>) als auch als standalone Export-Datei
(ueber prefers-color-scheme bzw. data-theme auf dem <svg>-Element) hell/dunkel rendert.
Jede Einheit ist eine fokussierbare <g role="button" tabindex="0"> (WCAG 2.1: Tastatur
bedienbar, aria-label beschreibt Einheit und Posten).
"""

import math
from xml.sax.saxutils import escape

from . import __version__
from .colors import PALETTE_DARK, PALETTE_LIGHT, scheme_fill_class
from .darstellung import cross_relations, ink_for, normalize_color, rel_class, rel_curve, rel_label
from .layout import (
    CELL_LINE,
    CELL_PAD,
    LINE_H,
    SUN_FONT_MAX,
    Arc,
    Box,
    Layout,
    MatrixLayout,
    PolarNode,
    RadialLayout,
    box_lines,
    column_segments,
    est_text_width,
    fit_text,
    knee_bus_y,
    knee_edges,
    polar,
    spine_groups,
    spine_start,
    staff_edges,
    sunburst_label,
    type_width,
    wrap_text,
)
from .models import OrgDocument, Relation, Unit

# Theme: Systemeinstellung (prefers-color-scheme), uebersteuerbar per data-theme=hell|dunkel
# direkt am <svg>-Element (zusammengesetzter Selektor .ot[...], kein Nachfahren-Selektor)
_CSS = """
.ot{--ot-bg:#f4f6f8;--ot-fg:#14181f;--ot-card:#ffffff;--ot-line:#e3e6eb;--ot-mut:#5b6472;--ot-accent:#1f5fd1;--ot-on-acc:#ffffff;--ot-chip:#eef1f4;--ot-edge:#848e9c;--ot-ring:#d5e3fb;--ot-match:#1a7f37}
@media (prefers-color-scheme: dark){.ot:not([data-theme=hell]){--ot-bg:#0e1116;--ot-fg:#e6e9ee;--ot-card:#161a21;--ot-line:#2a313c;--ot-mut:#9aa3b2;--ot-accent:#8db4ff;--ot-on-acc:#0b1220;--ot-chip:#1d222b;--ot-edge:#5d6778;--ot-ring:#1b2740;--ot-match:#3fb950}}
.ot[data-theme=hell]{--ot-bg:#f4f6f8;--ot-fg:#14181f;--ot-card:#ffffff;--ot-line:#e3e6eb;--ot-mut:#5b6472;--ot-accent:#1f5fd1;--ot-on-acc:#ffffff;--ot-chip:#eef1f4;--ot-edge:#848e9c;--ot-ring:#d5e3fb;--ot-match:#1a7f37}
.ot[data-theme=dunkel]{--ot-bg:#0e1116;--ot-fg:#e6e9ee;--ot-card:#161a21;--ot-line:#2a313c;--ot-mut:#9aa3b2;--ot-accent:#8db4ff;--ot-on-acc:#0b1220;--ot-chip:#1d222b;--ot-edge:#5d6778;--ot-ring:#1b2740;--ot-match:#3fb950}
.ot{background:var(--ot-bg);color:var(--ot-fg);font:14px/1.4 Inter,system-ui,-apple-system,"Segoe UI",sans-serif}
.ot .ot-edge{stroke:var(--ot-edge);stroke-width:1.5;fill:none}
.ot .ot-spine{stroke:var(--ot-edge);stroke-width:1.5;fill:none}
.ot .ot-node{cursor:pointer;outline:none}
.ot .ot-node .ot-card{fill:var(--ot-card);stroke:var(--ot-line);stroke-width:1;filter:url(#ot-shadow)}
.ot .ot-node .ot-chip,.ot .ot-node .ot-dot{fill:var(--ot-chip)}
.ot .ot-node path,.ot .ot-node circle{fill:var(--ot-card);stroke:var(--ot-line);stroke-width:1.2}
.ot .ot-node[data-root] .ot-card{fill:var(--ot-accent);stroke:var(--ot-accent)}
.ot .ot-node[data-root] .ot-name,.ot .ot-node[data-root] .ot-type{fill:var(--ot-on-acc)}
.ot .ot-node[data-root] circle{fill:var(--ot-accent);stroke:var(--ot-accent)}
.ot .ot-attach{stroke-dasharray:5 4}
.ot .ot-rel{stroke:var(--ot-mut);stroke-width:1.5;fill:none;stroke-dasharray:7 4}
.ot .ot-rel-betreut{stroke-dasharray:2 4;stroke-linecap:round}
.ot .ot-rel-fachaufsicht{stroke-dasharray:10 4 2 4}
.ot .ot-rel-rechtsaufsicht{stroke-dasharray:3 3}
.ot .ot-rel-head{fill:var(--ot-mut)}
.ot .ot-legend{fill:var(--ot-mut);font-size:11px}
.ot .ot-cell{fill:var(--ot-chip);stroke:var(--ot-line);stroke-width:1;stroke-dasharray:4 3}
.ot .ot-grid-label{fill:var(--ot-mut);font-size:11px;font-weight:600}
.ot .ot-cellg{cursor:pointer;outline:none}
.ot .ot-cellg.ot-filled .ot-cell{fill:var(--ot-card);stroke-dasharray:none}
.ot .ot-cell-text{fill:var(--ot-fg);font-size:12px}
.ot .ot-cell-who{fill:var(--ot-mut);font-size:11px;font-weight:600}
.ot .ot-cellg:hover .ot-cell,.ot .ot-cellg:focus-visible .ot-cell{stroke:var(--ot-accent);stroke-width:2}
.ot .ot-cellg:focus-visible .ot-cell{stroke-width:3}
.ot .ot-cellg.ot-sel .ot-cell{stroke:var(--ot-accent);stroke-width:2;stroke-dasharray:none}
.ot .ot-force-label{font-size:11px;paint-order:stroke;stroke:var(--ot-bg);stroke-width:3px;stroke-linejoin:round}
.ot.ot-hood .ot-node:not(.ot-near){opacity:.5}
.ot.ot-hood .ot-edge:not(.ot-near){opacity:.35}
.ot.ot-hood .ot-edge.ot-near{stroke:var(--ot-accent);stroke-width:2}
@media (prefers-reduced-motion: no-preference){.ot .ot-node,.ot .ot-edge{transition:opacity 150ms ease-out}}
.ot .ot-node:hover .ot-card,.ot .ot-node:hover path,.ot .ot-node:hover circle,.ot .ot-node:focus-visible .ot-card,.ot .ot-node:focus-visible path,.ot .ot-node:focus-visible circle{stroke:var(--ot-accent);stroke-width:1.5}
.ot .ot-node:focus-visible{outline:3px solid var(--ot-accent);outline-offset:2px}
.ot .ot-node.ot-sel .ot-card,.ot .ot-node.ot-sel path,.ot .ot-node.ot-sel circle{stroke:var(--ot-accent);stroke-width:2;filter:url(#ot-ring)}
.ot .ot-node.ot-match .ot-card,.ot .ot-node.ot-match path,.ot .ot-node.ot-match circle{stroke:var(--ot-match);stroke-width:2.5;stroke-dasharray:5 3}
.ot .ot-node.ot-mark-neu .ot-card,.ot .ot-node.ot-mark-neu path,.ot .ot-node.ot-mark-neu circle{stroke:#16a34a;stroke-width:3}
.ot .ot-node.ot-mark-verschoben .ot-card,.ot .ot-node.ot-mark-verschoben path,.ot .ot-node.ot-mark-verschoben circle{stroke:#a16207;stroke-width:3;stroke-dasharray:6 3}
.ot .ot-node.ot-mark-geaendert .ot-card,.ot .ot-node.ot-mark-geaendert path,.ot .ot-node.ot-mark-geaendert circle{stroke:#2563eb;stroke-width:3}
.ot .ot-tm-parent{fill:var(--ot-chip);stroke:var(--ot-line);stroke-width:1}
.ot .ot-tm-title{fill:var(--ot-fg);font-size:11px;font-weight:700}
.ot .ot-sun-label{fill:var(--ot-fg);font-size:11px;font-weight:600;pointer-events:none}
.ot .ot-rad-label{fill:var(--ot-fg);font-size:11px;pointer-events:none}
.ot .ot-name{fill:var(--ot-fg);font-weight:600;font-size:13px}
.ot .ot-type{fill:var(--ot-mut);font-size:10px;font-weight:600;letter-spacing:0.06em}
.ot .ot-ring-c{flood-color:var(--ot-ring)}
.ot .ot-code{fill:var(--ot-fg);font-size:11px;font-weight:700}
.ot .ot-head{font-size:20px;font-weight:700;fill:var(--ot-fg)}
.ot .ot-sub{font-size:12px;fill:var(--ot-mut)}
@media (prefers-reduced-motion: no-preference){.ot .ot-node .ot-card{transition:stroke 150ms ease-out}}
"""

# Farbschemata (hell/dunkel als CSS-Variablen, damit der Kontrast zum Text in beiden Themes stimmt)
_SCHEME_CSS = (
    ".ot{"
    + "".join(f"--sc{i}:{c};" for i, c in enumerate(PALETTE_LIGHT))
    + "}"
    + "@media (prefers-color-scheme: dark){.ot:not([data-theme=hell]){"
    + "".join(f"--sc{i}:{c};" for i, c in enumerate(PALETTE_DARK))
    + "}}"
    + ".ot[data-theme=dunkel]{"
    + "".join(f"--sc{i}:{c};" for i, c in enumerate(PALETTE_DARK))
    + "}"
    + "".join(
        f".ot .ot-fill-{i} .ot-chip,.ot .ot-fill-{i} .ot-dot,.ot .ot-fill-{i} path,.ot .ot-fill-{i} circle{{fill:var(--sc{i})}}"
        for i in range(10)
    )
    # W24: Treemap-Eltern-Kasten dezem mitfaerben (nur 25 %, Text bleibt lesbar)
    + "".join(f".ot .ot-fill-{i} .ot-tm-parent{{fill:var(--sc{i});fill-opacity:.25}}" for i in range(10))
)
_CSS = _CSS + _SCHEME_CSS


def _text_lines(unit_name: str, alt: str) -> list[str]:
    lines = wrap_text(unit_name or alt)
    return lines


def render_svg(
    doc: OrgDocument,
    layout: Layout | RadialLayout,
    selected: str | None = None,
    matches: set[str] | None = None,
    scheme: str = "aus",
    marks: dict[str, str] | None = None,
    brand_css: str = "",
    relations: bool = True,
) -> str:
    """SVG der Karte. ``brand_css`` (aus branding.map_css, nur geprueftes Profil) faerbt den
    Export im Branding-Profil (D-69); leer = neutral. ``relations`` zeichnet Querbeziehungen
    (betreut, Aufsichten) gestrichelt (D-73)."""
    rels = cross_relations(doc) if relations else []
    svg = _render(doc, layout, selected, matches or set(), scheme, marks or {}, rels)
    if brand_css:
        svg = svg.replace("</style>", brand_css + "</style>", 1)
    return svg


def _render(
    doc: OrgDocument,
    layout: Layout | RadialLayout,
    selected: str | None,
    matches: set[str],
    scheme: str,
    marks: dict[str, str],
    rels: list[Relation] | None = None,
) -> str:
    rels = rels or []
    if isinstance(layout, RadialLayout):
        return _render_radial(doc, layout, selected, matches, scheme, marks, rels)
    if layout.kind == "treemap":
        return _render_treemap(doc, layout, selected, matches, scheme, marks)
    if isinstance(layout, MatrixLayout):
        return _render_matrix(doc, layout, selected, matches, scheme, marks)
    parts: list[str] = []
    w = max(layout.width, 320)
    h = max(layout.height + 88, 220)
    parts.append(
        f'<svg class="ot" data-theme="auto" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} {h:.0f}" '
        f'role="img" aria-labelledby="ot-title ot-desc" data-kind="{layout.kind}">'
    )
    parts.append(f'<title id="ot-title">{escape(doc.title or "Organigramm")}</title>')
    parts.append(
        f'<desc id="ot-desc">Organigramm {escape(doc.title or "")}'
        f", Version {escape(doc.version or '-')}, {doc.unit_count} Einheiten, {doc.position_count} Posten.</desc>"
    )
    parts.append(f"<style>{_CSS}</style>")
    parts.append(_DEFS)
    head_y = 0.0
    head_title = fit_text(doc.title or "Organigramm", 20.0, w - 48)
    head_sub = fit_text(
        f"Version {doc.version or '-'} · {doc.unit_count} Einheiten · {doc.position_count} Posten · fox_orgtool v{__version__}",
        12.0,
        w - 48,
    )
    parts.append(
        f'<text class="ot-head" x="{24}" y="{head_y + 26}">{escape(head_title)}</text>'
        f'<text class="ot-sub" x="24" y="{head_y + 46}">{escape(head_sub)}</text>'
    )
    offset_y = 64.0
    bus = knee_bus_y(doc, layout)
    for parent_id, child_id in knee_edges(doc, layout):
        # Spine-, Spalten- und Stab-Kanten werden separat gezeichnet
        p = layout.boxes[parent_id]
        c = layout.boxes[child_id]
        mid_y = bus[parent_id] + offset_y  # gemeinsame Sammelschiene unter dem Elternteil
        parts.append(
            f'<path class="ot-edge" d="M {p.cx:.1f} {p.bottom + offset_y:.1f} V {mid_y:.1f} '
            f'H {c.cx:.1f} V {c.y + offset_y:.1f}"/>'
        )
    for _pid, _sid, x0, x1, sy in staff_edges(layout):
        # Stab seitlich auf derselben Ebene (D-30)
        parts.append(f'<path class="ot-edge ot-staff" d="M {x0:.1f} {sy + offset_y:.1f} H {x1:.1f}"/>')
    for _parent_id, segs in column_segments(doc, layout):
        # gerade Mittellinie durch die Luecken der Spalte (wie im Ziel-PDF)
        d = " ".join(f"M {x:.1f} {y0 + offset_y:.1f} V {y1 + offset_y:.1f}" for x, y0, y1 in segs)
        parts.append(f'<path class="ot-edge ot-column" d="{d}"/>')
    for parent_id, kids, spine_x, side in spine_groups(doc, layout):
        first, last = layout.boxes[kids[0]], layout.boxes[kids[-1]]
        first_cy = first.y + offset_y + first.h / 2
        last_cy = last.y + offset_y + last.h / 2
        pts = spine_start(doc, layout, parent_id, spine_x, side)  # Eltern-Kante oder Sammelschiene
        # Spine deckt alle Blaetter ab, auch solche ueber der Sammelschiene (hoehere Ebene)
        d = "M " + " L ".join(f"{px:.1f} {py + offset_y:.1f}" for px, py in pts)
        d += f" V {first_cy:.1f} V {last_cy:.1f}"
        for k in kids:
            kb = layout.boxes[k]
            c_cy = kb.y + offset_y + kb.h / 2
            d += f" M {spine_x:.1f} {c_cy:.1f} H {kb.x:.1f}"
        parts.append(f'<path class="ot-edge ot-spine" data-side="{side}" d="{d}"/>')
    drawn = _rel_paths(rels, layout, offset_y, {u.id: u for u in doc.iter_units()})
    parts.extend(p for p, _r in drawn)
    parts.append(_rel_legend([r for _p, r in drawn], w))
    root_ids = _root_ids(doc)
    for unit in doc.iter_units():
        box = layout.boxes.get(unit.id)
        if box is None:
            continue
        fill = _node_fill(unit, scheme)
        cls = _node_cls(unit, selected, matches, scheme_fill_class(scheme, unit, doc), marks)
        # Hauptorganisation in Akzentfarbe (Design D-63), nicht bei eigener Dokumentfarbe
        root_attr = ' data-root="1"' if unit.id in root_ids and not fill else ""
        label = f"{unit.name}, {unit.type or 'Einheit'}, {len(unit.positions)} Posten"
        parts.append(
            f'<g class="{cls}" data-id="{escape(unit.id)}"{root_attr}{_ink_style(unit, scheme)} tabindex="0" '
            f'role="button" aria-label="{escape(label)}" transform="translate(0,0)">'
        )
        parts.append(_card(unit, box.x, box.y + offset_y, box.w, box.h, fill, scheme != "aus"))
        parts.append("</g>")
    parts.append("</svg>")
    return "".join(parts)


# Karten-Stil (Design D-63): Schatten fuer alle Karten, weicher Ring fuer die Auswahl.
# Beides als Filter, damit die Geometrie aus dem Layout unveraendert bleibt.
_DEFS = (
    "<defs>"
    '<filter id="ot-shadow" x="-10%" y="-10%" width="120%" height="140%">'
    '<feDropShadow dx="0" dy="1" stdDeviation="1" flood-color="#0f172a" flood-opacity="0.08"/></filter>'
    '<filter id="ot-ring" x="-10%" y="-20%" width="120%" height="140%">'
    '<feMorphology in="SourceAlpha" operator="dilate" radius="3" result="d"/>'
    '<feFlood class="ot-ring-c" flood-color="#d5e3fb"/><feComposite in2="d" operator="in" result="r"/>'
    '<feMerge><feMergeNode in="r"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
    '<marker id="ot-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
    'orient="auto-start-reverse"><path class="ot-rel-head" d="M 0 0 L 10 5 L 0 10 z"/></marker>'
    "</defs>"
)

PAD_X = 12.0
HEAD_H = 12.0  # Kopfzeile (Kuerzel + Typ), 10/11 px
HEAD_GAP = 5.0


def _force_node(
    unit: Unit,
    n: PolarNode,
    doc: OrgDocument,
    selected: str | None,
    matches: set[str],
    scheme: str,
    marks: dict[str, str],
    is_root: bool,
) -> str:
    """Knoten der Physik-Ansicht (W26, D-70): Kreis, platzierte Beschriftung und ein eigener
    Tooltip (vorher zeigte das Ueberfahren den Dokumenttitel)."""
    fill = _node_fill(unit, scheme)
    cls = _node_cls(unit, selected, matches, scheme_fill_class(scheme, unit, doc), marks)
    root_attr = ' data-root="1"' if is_root and not fill else ""
    tip = unit.name or unit.alt_name or unit.id
    if unit.type and unit.type != tip:
        tip += f" ({unit.type})"
    return (
        f'<g class="{cls}" data-id="{escape(unit.id)}"{root_attr}{_card_style(unit, scheme)} tabindex="0" role="button" '
        f'aria-label="{escape(_a11y_label(unit))}"><title>{escape(tip)}</title>'
        f'<circle cx="{n.x:.1f}" cy="{n.y:.1f}" r="{n.r:.1f}"{fill}/>'
        f'<text class="ot-rad-label ot-force-label" x="{n.lx:.1f}" y="{n.ly:.1f}" '
        f'text-anchor="{n.anchor}">{escape(n.label)}</text></g>'
    )


def _root_ids(doc: OrgDocument) -> set[str]:
    """Hauptorganisation(en): is_main, sonst die erste Wurzel."""
    mains = {u.id for u in doc.organisations if u.is_main}
    if mains:
        return mains
    return {doc.organisations[0].id} if doc.organisations else set()


def _fit_type(text: str, max_w: float) -> str:
    if type_width(text) <= max_w:
        return text
    out = text
    while out and type_width(out + "…") > max_w:
        out = out[:-1]
    return out + "…" if out else ""


def _card(unit: Unit, x: float, y: float, w: float, h: float, fill: str, scheme_on: bool = False) -> str:
    """Einheit als Karte: Kopfzeile mit Kuerzel-Chip und Typ (klein, Grossbuchstaben),
    darunter der Name. Gleiche Zeilenzahl wie box_lines, damit das Layout passt."""
    out = [f'<rect class="ot-card" x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="12"{fill}/>']
    lines = box_lines(unit, with_positions=False)
    label = unit.name or unit.alt_name or unit.type or unit.id
    name_lines = lines[:-1] if (unit.type and unit.type != label and len(lines) > 1) else lines
    type_text = lines[-1] if len(name_lines) < len(lines) else ""
    code = unit.alt_name if unit.alt_name and unit.alt_name != label else ""
    has_head = bool(type_text)
    block_h = (HEAD_H + HEAD_GAP if has_head else 0.0) + LINE_H * len(name_lines)
    top = y + max(8.0, (h - block_h) / 2)
    tx = x + PAD_X
    avail = w - 2 * PAD_X
    if has_head:
        hx = tx
        if code:
            code_txt = fit_text(code, 11.0, avail * 0.5)
            cw = est_text_width(code_txt, 11.0) + 12.0
            out.append(f'<rect class="ot-chip" x="{hx:.1f}" y="{top - 1:.1f}" width="{cw:.1f}" height="15" rx="6"/>')
            out.append(f'<text class="ot-code" x="{hx + 6:.1f}" y="{top + 10:.1f}">{escape(code_txt)}</text>')
            hx += cw + 6.0
        elif scheme_on:
            # ohne Kuerzel zeigt ein Punkt die Schemafarbe (Farbe nie allein: Typ steht daneben)
            out.append(f'<rect class="ot-dot" x="{hx:.1f}" y="{top + 2:.1f}" width="8" height="8" rx="4"/>')
            hx += 14.0
        typ = _fit_type(unit.type, x + w - PAD_X - hx)
        if typ:
            out.append(f'<text class="ot-type" x="{hx:.1f}" y="{top + 10:.1f}">{escape(typ.upper())}</text>')
        ny = top + HEAD_H + HEAD_GAP + 11.0
    else:
        ny = top + 12.0
    est = max((est_text_width(line) for line in name_lines), default=0.0)
    fs = 13.0 if est <= avail else max(9.0, 13.0 * avail / est)
    fs_style = "" if fs >= 12.99 else f' style="font-size:{fs:.1f}px"'
    for line in name_lines:
        out.append(f'<text class="ot-name" x="{tx:.1f}" y="{ny:.1f}"{fs_style}>{escape(line)}</text>')
        ny += LINE_H
    return "".join(out)


_TIMES = " \u00d7 "  # Malzeichen fuer "Zeile x Spalte"


def _render_matrix(
    doc: OrgDocument,
    layout: MatrixLayout,
    selected: str | None,
    matches: set[str],
    scheme: str,
    marks: dict[str, str],
) -> str:
    """Matrix (D-75): Leitung als Balken, darunter ein Raster als ARIA-Tabelle (Spaltenkoepfe,
    Zeilenkoepfe, leere Zellen), uebrige Einheiten des Owners seitlich. Koepfe und Balken sind
    Karten wie im Baum (klickbar, Tastatur, Detailansicht)."""
    m = doc.matrix
    units = {u.id: u for u in doc.iter_units()}
    root_ids = _root_ids(doc)
    w = max(layout.width, 320)
    h = max(layout.height + 64, 220)
    offset_y = 64.0
    title = m.title if m and m.title else "Matrix"
    parts = [
        f'<svg class="ot" data-theme="auto" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} {h:.0f}" '
        f'role="group" aria-labelledby="ot-title ot-desc" data-kind="matrix">',
        f'<title id="ot-title">{escape(doc.title or "Organigramm")}</title>',
        f'<desc id="ot-desc">Matrix {escape(title)}: {len(layout.rows)} Zeilen, {len(layout.columns)} Spalten. '
        f"Organigramm {escape(doc.title or '')}, Version {escape(doc.version or '-')}.</desc>",
        f"<style>{_CSS}</style>",
        _DEFS,
    ]
    head_title = fit_text(doc.title or "Organigramm", 20.0, w - 48)
    head_sub = fit_text(
        f"Matrix {title} · {len(layout.rows)}{_TIMES}{len(layout.columns)} · Version {doc.version or '-'} · fox_orgtool v{__version__}",
        12.0,
        w - 48,
    )
    parts.append(
        f'<text class="ot-head" x="24" y="26">{escape(head_title)}</text>'
        f'<text class="ot-sub" x="24" y="46">{escape(head_sub)}</text>'
    )

    def card(uid: str) -> str:
        unit = units[uid]
        box = layout.boxes[uid]
        fill = _node_fill(unit, scheme)
        cls = _node_cls(unit, selected, matches, scheme_fill_class(scheme, unit, doc), marks)
        root_attr = ' data-root="1"' if uid in root_ids and not fill else ""
        return (
            f'<g class="{cls}" data-id="{escape(uid)}"{root_attr}{_ink_style(unit, scheme)} tabindex="0" '
            f'role="button" aria-label="{escape(_a11y_label(unit))}">'
            + _card(unit, box.x, box.y + offset_y, box.w, box.h, fill, scheme != "aus")
            + "</g>"
        )

    for uid in layout.bars:
        parts.append(card(uid))
    for uid, _depth in layout.side:
        parts.append(card(uid))
    g = layout.grid
    corner = escape(fit_text(title, 11.0, 200.0))
    parts.append(f'<g role="table" aria-label="{escape(title)}">')
    parts.append(
        f'<g role="row"><g role="columnheader"><text class="ot-grid-label" x="{g.x + 4:.1f}" '
        f'y="{g.y + offset_y + 16:.1f}">{corner}</text></g>'
    )
    for cid in layout.columns:
        parts.append(f'<g role="columnheader">{card(cid)}</g>')
    parts.append("</g>")
    by_row: dict[str, list[tuple[str, Box]]] = {}
    cells = {(c.row, c.column): c for c in m.cells} if m is not None else {}
    for rid, cid, box in layout.cells:
        by_row.setdefault(rid, []).append((cid, box))
    for rid in layout.rows:
        parts.append(f'<g role="row"><g role="rowheader">{card(rid)}</g>')
        for cid, box in by_row.get(rid, []):
            label = f"{units[rid].name}{_TIMES}{units[cid].name}"
            lines, who = layout.cell_text.get((rid, cid), ([], ""))
            cell = cells.get((rid, cid))
            # D-83 (W38): Aufgabe und verantwortliche Person; Zelle ist fokussier- und klickbar
            if cell is not None and (cell.label or cell.responsible):
                label += f": {cell.label or '-'}" + (
                    f", verantwortlich: {cell.responsible}" if cell.responsible else ""
                )
            cls = (
                "ot-cellg"
                + (" ot-filled" if lines or who else "")
                + (" ot-sel" if selected == f"cell:{rid}|{cid}" else "")
            )
            y0 = box.y + offset_y
            text = "".join(
                f'<text class="ot-cell-text" x="{box.x + CELL_PAD:.1f}" y="{y0 + CELL_PAD + 11 + i * CELL_LINE:.1f}">{escape(ln)}</text>'
                for i, ln in enumerate(lines)
            )
            if who:
                text += (
                    f'<text class="ot-cell-who" x="{box.x + CELL_PAD:.1f}" '
                    f'y="{y0 + CELL_PAD + 11 + len(lines) * CELL_LINE + (2 if lines else 0):.1f}">{escape(who)}</text>'
                )
            parts.append(
                f'<g role="cell" class="{cls}" tabindex="0" aria-label="{escape(label)}" data-row="{escape(rid)}" '
                f'data-col="{escape(cid)}"><rect class="ot-cell" x="{box.x:.1f}" y="{y0:.1f}" width="{box.w:.1f}" '
                f'height="{box.h:.1f}" rx="8"><title>{escape(label)}</title></rect>'
                f'<g aria-hidden="true">{text}</g></g>'
            )
        parts.append("</g>")
    parts.append("</g></svg>")
    return "".join(parts)


def _render_treemap(
    doc: OrgDocument,
    layout: Layout,
    selected: str | None,
    matches: set[str],
    scheme: str,
    marks: dict[str, str],
) -> str:
    """Treemap (W23/D-19): verschachtelte Kacheln, Eltern als Hintergrund-Kasten mit
    Titelband, Blaetter als Karten — gleiche a11y wie der Baum (g role=button)."""
    parts: list[str] = []
    w = max(layout.width, 320)
    h = max(layout.height + 88, 220)
    parts.append(
        f'<svg class="ot" data-theme="auto" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} {h:.0f}" '
        f'role="img" aria-labelledby="ot-title ot-desc" data-kind="treemap">'
    )
    parts.append(f'<title id="ot-title">{escape(doc.title or "Organigramm")}</title>')
    parts.append(
        f'<desc id="ot-desc">Organigramm {escape(doc.title or "")}'
        f", Version {escape(doc.version or '-')}, {doc.unit_count} Einheiten, {doc.position_count} Posten.</desc>"
    )
    parts.append(f"<style>{_CSS}</style>")
    parts.append(_DEFS)
    head_title = fit_text(doc.title or "Organigramm", 20.0, w - 48)
    head_sub = fit_text(
        f"Version {doc.version or '-'} · {doc.unit_count} Einheiten · {doc.position_count} Posten · fox_orgtool v{__version__}",
        12.0,
        w - 48,
    )
    parts.append(
        f'<text class="ot-head" x="{24}" y="{26}">{escape(head_title)}</text>'
        f'<text class="ot-sub" x="{24}" y="{46}">{escape(head_sub)}</text>'
    )
    offset_y = 64.0
    root_ids = _root_ids(doc)

    def draw(unit: Unit) -> None:
        box = layout.boxes.get(unit.id)
        if box is None:
            return
        fill = _node_fill(unit, scheme)
        cls = _node_cls(unit, selected, matches, scheme_fill_class(scheme, unit, doc), marks)
        label = f"{unit.name}, {unit.type or 'Einheit'}, {len(unit.positions)} Posten"
        parts.append(
            f'<g class="{cls}" data-id="{escape(unit.id)}" tabindex="0" role="button" aria-label="{escape(label)}">'
        )
        if unit.children:
            # Eltern-Kasten als Hintergrund mit Titelband; Kinder liegen darueber (kommen spaeter in parts)
            parts.append(
                f'<rect class="ot-tm-parent" x="{box.x:.1f}" y="{box.y + offset_y:.1f}" '
                f'width="{box.w:.1f}" height="{box.h:.1f}" rx="10"/>'
            )
            title = fit_text(unit.name or unit.alt_name or unit.id, 11.0, box.w - 2 * PAD_X)
            parts.append(
                f'<text class="ot-tm-title" x="{box.x + PAD_X:.1f}" y="{box.y + offset_y + 15:.1f}">{escape(title)}</text>'
            )
            parts.append("</g>")
            for c in unit.children:
                draw(c)
            return
        root_attr = ' data-root="1"' if unit.id in root_ids and not fill else ""
        if root_attr:
            parts[-1] = parts[-1].replace(">", f"{root_attr}>", 1)
        ink = _ink_style(unit, scheme)
        if ink:
            parts[-1] = parts[-1].replace(">", f"{ink}>", 1)
        parts.append(_card(unit, box.x, box.y + offset_y, box.w, box.h, fill, scheme != "aus"))
        parts.append("</g>")

    for root in doc.organisations:
        draw(root)
    parts.append("</svg>")
    return "".join(parts)


def re_valid_color(value: str) -> bool:
    return (
        bool(value)
        and value.startswith("#")
        and len(value) in (4, 7, 9)
        and all(c in "0123456789abcdefABCDEF#" for c in value)
    )


# --- Radiale Layouts (Sunburst / Radial) ------------------------------------------------------


def _arc_path(cx: float, cy: float, arc: Arc) -> str:
    x00, y00 = polar(cx, cy, arc.r0, arc.a0)
    x01, y01 = polar(cx, cy, arc.r0, arc.a1)
    x11, y11 = polar(cx, cy, arc.r1, arc.a1)
    x10, y10 = polar(cx, cy, arc.r1, arc.a0)
    large = 1 if (arc.a1 - arc.a0) > math.pi else 0
    return (
        f"M {x00:.1f} {y00:.1f} A {arc.r0:.1f} {arc.r0:.1f} 0 {large} 1 {x01:.1f} {y01:.1f} "
        f"L {x11:.1f} {y11:.1f} A {arc.r1:.1f} {arc.r1:.1f} 0 {large} 0 {x10:.1f} {y10:.1f} Z"
    )


def _guide_path(cx: float, cy: float, r: float, a0: float, a1: float, flip: bool, pid: str) -> str:
    """Hilfspfad entlang des Segmentbogens fuer textPath-Labels (gebogene Beschriftung).
    Bei flip (linke Seite, 90<Winkel<270) laeuft der Pfad rueckwaerts, damit der Text nicht
    kopfueber steht. Vollkreis wird in zwei Halbboegen zerlegt (Start==Ziel zeichnet nichts)."""
    if flip:
        a0, a1 = a1, a0
    sweep = 0 if flip else 1
    span = abs(a1 - a0)
    large = 1 if span > math.pi else 0
    x0, y0 = polar(cx, cy, r, a0)
    x1, y1 = polar(cx, cy, r, a1)
    d = f"M {x0:.1f} {y0:.1f} A {r:.1f} {r:.1f} 0 {large} {sweep} {x1:.1f} {y1:.1f}"
    if span >= 2 * math.pi - 1e-9:
        xm, ym = polar(cx, cy, r, a0 + math.pi)
        d = f"M {x0:.1f} {y0:.1f} A {r:.1f} {r:.1f} 0 1 {sweep} {xm:.1f} {ym:.1f} A {r:.1f} {r:.1f} 0 1 {sweep} {x1:.1f} {y1:.1f}"
    return f'<path id="{pid}" d="{d}" fill="none" stroke="none"/>'


def _node_cls(
    unit: Unit,
    selected: str | None,
    matches: set[str],
    fill_cls: str | None = None,
    marks: dict[str, str] | None = None,
) -> str:
    cls = "ot-node"
    if unit.id == selected:
        cls += " ot-sel"
    if unit.id in matches:
        cls += " ot-match"
    if fill_cls:
        cls += f" {fill_cls}"
    mk = (marks or {}).get(unit.id)
    if mk:
        cls += f" ot-mark-{mk}"  # Versionsvergleich: neu/verschoben/geaendert
    return cls


def _node_fill(unit: Unit, scheme: str = "aus") -> str:
    """Dokumentfarbe als fill-Attribut - nur ohne Farbschema (D-30: Schema gewinnt)."""
    if scheme != "aus" or not unit.bg_color or not re_valid_color(unit.bg_color):
        return ""
    return f' fill="{escape(unit.bg_color)}"'


def _ink(unit: Unit, scheme: str = "aus") -> str:
    """Schriftfarbe zur Dokumentfarbe (D-73): dunkel oder weiss, je nachdem, was mehr Kontrast
    bringt. Vorher blieb die Schrift im Dunkelmodus hell, auch auf hellen Kaestchen."""
    if not _node_fill(unit, scheme):
        return ""
    res = ink_for(unit.bg_color)
    return res[0] if res else ""


def _ink_style(unit: Unit, scheme: str = "aus") -> str:
    ink = _ink(unit, scheme)
    if not ink:
        return ""
    chip = "rgba(255,255,255,.55)" if ink == "#14181f" else "rgba(0,0,0,.28)"
    # --ot-card: das fill-Attribut allein verliert gegen die Karten-CSS (Regel schlaegt
    # Praesentationsattribut), deshalb kam die Dokumentfarbe im Browser nie an.
    card = normalize_color(unit.bg_color)
    return f' style="--ot-card:{card};--ot-fg:{ink};--ot-mut:{ink};--ot-chip:{chip}"'


def _card_style(unit: Unit, scheme: str = "aus") -> str:
    """Nur die Kartenfarbe (Kreis/Segment; die Beschriftung liegt dort ausserhalb der Farbe)."""
    if not _ink(unit, scheme):
        return ""
    return f' style="--ot-card:{normalize_color(unit.bg_color)}"'


def _rel_title(r: Relation, by_id: dict[str, Unit]) -> str:
    def name(uid: str) -> str:
        u = by_id.get(uid)
        return (u.name or u.alt_name or uid) if u else uid

    extra = " (abgeleitet)" if r.origin == "abgeleitet" else ""
    return f"{name(r.source)}: {rel_label(r.kind)} → {name(r.target)}{extra}"


def _rel_paths(
    rels: list[Relation], layout: Layout, offset_y: float, by_id: dict[str, Unit]
) -> list[tuple[str, Relation]]:
    """Querbeziehungen im Baum als gebogene, gestrichelte Linie mit Pfeil (Rand zu Rand)."""
    out: list[tuple[str, Relation]] = []
    for r in rels:
        a, b = layout.boxes.get(r.source), layout.boxes.get(r.target)
        if a is None or b is None:
            continue
        x0, y0, mx, my, x1, y1 = rel_curve(a, b, offset_y)
        out.append(
            (
                f'<path class="ot-rel ot-rel-{rel_class(r.kind)}" data-from="{escape(r.source)}" '
                f'data-to="{escape(r.target)}" marker-end="url(#ot-arrow)" '
                f'd="M {x0:.1f} {y0:.1f} Q {mx:.1f} {my:.1f} {x1:.1f} {y1:.1f}"><title>{escape(_rel_title(r, by_id))}</title></path>',
                r,
            )
        )
    return out


def _rel_legend(rels: list[Relation], width: float) -> str:
    """Legende rechts oben: je gezeichneter Art ein Linienmuster mit Namen (Farbe nie allein)."""
    kinds: list[str] = []
    for r in rels:
        c = rel_class(r.kind)
        if c not in kinds:
            kinds.append(c)
    if not kinds:
        return ""
    labels = {rel_class(r.kind): rel_label(r.kind) for r in rels}
    items: list[str] = []
    x = 24.0
    y = 58.0  # unter der Kopfzeile, links (rechts liegt in der App der Hinweis "Karte geht weiter")
    for c in kinds:
        text = labels[c] if c != "sonstige" else "weitere Beziehung"
        items.append(f'<line class="ot-rel ot-rel-{c}" x1="{x:.1f}" y1="{y:.1f}" x2="{x + 24:.1f}" y2="{y:.1f}"/>')
        items.append(f'<text class="ot-legend" x="{x + 30:.1f}" y="{y + 4:.1f}">{escape(text)}</text>')
        x += 30.0 + est_text_width(text, 11.0) + 16.0
        if x > width - 120:
            break
    return f'<g class="ot-rel-legend" aria-hidden="true">{"".join(items)}</g>'


def _a11y_label(unit: Unit) -> str:
    return f"{unit.name}, {unit.type or 'Einheit'}, {len(unit.positions)} Posten"


def _render_radial(
    doc: OrgDocument,
    layout: RadialLayout,
    selected: str | None,
    matches: set[str],
    scheme: str = "aus",
    marks: dict[str, str] | None = None,
    rels: list[Relation] | None = None,
) -> str:
    marks = marks or {}
    rels = rels or []
    parts: list[str] = []
    w = max(layout.width, 320)
    h = max(layout.height, 220)
    parts.append(
        f'<svg class="ot" data-theme="auto" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} {h:.0f}" '
        f'role="img" aria-labelledby="ot-title ot-desc" data-kind="{layout.kind}">'
    )
    parts.append(f'<title id="ot-title">{escape(doc.title or "Organigramm")}</title>')
    parts.append(
        f'<desc id="ot-desc">Organigramm {escape(doc.title or "")}'
        f", Version {escape(doc.version or '-')}, {doc.unit_count} Einheiten, {doc.position_count} Posten.</desc>"
    )
    parts.append(f"<style>{_CSS}</style>")
    head_title = fit_text(doc.title or "Organigramm", 20.0, w - 48)
    head_sub = fit_text(
        f"Version {doc.version or '-'} · {doc.unit_count} Einheiten · {doc.position_count} Posten · fox_orgtool v{__version__}",
        12.0,
        w - 48,
    )
    parts.append(
        f'<text class="ot-head" x="{24}" y="{26}">{escape(head_title)}</text>'
        f'<text class="ot-sub" x="24" y="{46}">{escape(head_sub)}</text>'
    )
    by_id = {u.id: u for u in doc.iter_units()}
    if layout.kind == "sunburst":
        guides: list[str] = []
        for i, arc in enumerate(layout.arcs):
            unit = by_id[arc.unit_id]
            d = _arc_path(layout.cx, layout.cy, arc)
            parts.append(
                f'<g class="{_node_cls(unit, selected, matches, scheme_fill_class(scheme, unit, doc), marks)}" data-id="{escape(unit.id)}"{_card_style(unit, scheme)} tabindex="0" '
                f'role="button" aria-label="{escape(_a11y_label(unit))}">'
                f'<path d="{d}"{_node_fill(unit, scheme)}/></g>'
            )
            # Beschriftung IM Kaestchen entlang der Laengsseite (D-23): breite Segmente gebogen
            # per textPath (linke Seite rueckwaerts -> nie kopfueber), schmale radial gedreht.
            lab = sunburst_label(arc, unit, layout.cx, layout.cy)
            if lab is None:
                continue
            fs_css = "" if lab.font >= SUN_FONT_MAX else f"font-size:{lab.font:.1f}px;"
            ink = _ink(unit, scheme)
            fs_css += f"fill:{ink}" if ink else ""
            fs = f' style="{fs_css}"' if fs_css else ""
            if lab.mode == "tangential":
                pid = f"ot-sp{i}"
                guides.append(_guide_path(layout.cx, layout.cy, lab.r, lab.a0, lab.a1, lab.flip, pid))
                parts.append(
                    f'<text class="ot-sun-label" data-arc="{i}"{fs} dominant-baseline="central">'
                    f'<textPath href="#{pid}" startOffset="50%" text-anchor="middle">{escape(lab.text)}</textPath></text>'
                )
            else:
                parts.append(
                    f'<text class="ot-sun-label" data-arc="{i}"{fs} x="{lab.x:.1f}" y="{lab.y:.1f}" '
                    f'text-anchor="middle" dominant-baseline="central" '
                    f'transform="rotate({lab.rot:.1f} {lab.x:.1f} {lab.y:.1f})">{escape(lab.text)}</text>'
                )
        if guides:
            parts.append(f"<defs>{''.join(guides)}</defs>")
    else:  # radial: Kanten zuerst, dann Knoten
        pos = {n.unit_id: n for n in layout.nodes}
        for p, c in layout.edges:
            if p in pos and c in pos:
                a, b = pos[p], pos[c]
                # data-from/to fuer Drag&Drop (W24): Kanten folgen dem Knoten
                parts.append(
                    f'<line class="ot-edge" data-from="{escape(p)}" data-to="{escape(c)}" '
                    f'x1="{a.x:.1f}" y1="{a.y:.1f}" x2="{b.x:.1f}" y2="{b.y:.1f}"/>'
                )
        for p, c in layout.links:  # Anbindung ohne Unterstellung, gestrichelt (D-61, W26)
            if p in pos and c in pos:
                a, b = pos[p], pos[c]
                parts.append(
                    f'<line class="ot-edge ot-attach" data-from="{escape(p)}" data-to="{escape(c)}" '
                    f'x1="{a.x:.1f}" y1="{a.y:.1f}" x2="{b.x:.1f}" y2="{b.y:.1f}"/>'
                )
        drawn: list[Relation] = []
        for r in rels:  # Querbeziehungen (D-73): data-from/to, damit sie beim Ziehen folgen
            if r.source in pos and r.target in pos:
                a, b = pos[r.source], pos[r.target]
                parts.append(
                    f'<line class="ot-rel ot-rel-{rel_class(r.kind)}" data-from="{escape(r.source)}" '
                    f'data-to="{escape(r.target)}" x1="{a.x:.1f}" y1="{a.y:.1f}" x2="{b.x:.1f}" y2="{b.y:.1f}">'
                    f"<title>{escape(_rel_title(r, by_id))}</title></line>"
                )
                drawn.append(r)
        parts.append(_rel_legend(drawn, w))
        root_ids = _root_ids(doc) if layout.kind == "force" else set()
        for n in layout.nodes:
            unit = by_id[n.unit_id]
            if layout.kind == "force":
                parts.append(_force_node(unit, n, doc, selected, matches, scheme, marks, n.unit_id in root_ids))
                continue
            label = wrap_text(unit.name or unit.alt_name or unit.type or unit.id)[0]
            lx, ly = polar(layout.cx, layout.cy, math.hypot(n.x - layout.cx, n.y - layout.cy) + n.r + 6, n.am)
            anchor = "start" if math.sin(n.am) >= 0 else "end"
            parts.append(
                f'<g class="{_node_cls(unit, selected, matches, scheme_fill_class(scheme, unit, doc), marks)}" data-id="{escape(unit.id)}"{_card_style(unit, scheme)} tabindex="0" '
                f'role="button" aria-label="{escape(_a11y_label(unit))}">'
                f'<circle cx="{n.x:.1f}" cy="{n.y:.1f}" r="{n.r:.1f}"{_node_fill(unit, scheme)}/>'
                f'<text class="ot-rad-label" x="{lx:.1f}" y="{ly + 4:.1f}" text-anchor="{anchor}">{escape(label[:20])}</text></g>'
            )
    parts.append("</svg>")
    return "".join(parts)
