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
from .layout import (
    LINE_H,
    SUN_FONT_MAX,
    Arc,
    Layout,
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
    wrap_text,
)
from .models import OrgDocument, Unit

# Theme: Systemeinstellung (prefers-color-scheme), uebersteuerbar per data-theme=hell|dunkel
# direkt am <svg>-Element (zusammengesetzter Selektor .ot[...], kein Nachfahren-Selektor)
_CSS = """
.ot{--ot-bg:#ffffff;--ot-fg:#1b1f24;--ot-card:#f6f8fa;--ot-line:#c9d1d9;--ot-mut:#57606a;--ot-accent:#1d4ed8;--ot-edge:#8b949e;--ot-sel:#b45309;--ot-match:#1a7f37}
@media (prefers-color-scheme: dark){.ot:not([data-theme=hell]){--ot-bg:#0d1117;--ot-fg:#e6edf3;--ot-card:#161b22;--ot-line:#30363d;--ot-mut:#9da7b3;--ot-accent:#8ab4ff;--ot-edge:#6e7681;--ot-sel:#f0b35c;--ot-match:#3fb950}}
.ot[data-theme=hell]{--ot-bg:#ffffff;--ot-fg:#1b1f24;--ot-card:#f6f8fa;--ot-line:#c9d1d9;--ot-mut:#57606a;--ot-accent:#1d4ed8;--ot-edge:#8b949e;--ot-sel:#b45309;--ot-match:#1a7f37}
.ot[data-theme=dunkel]{--ot-bg:#0d1117;--ot-fg:#e6edf3;--ot-card:#161b22;--ot-line:#30363d;--ot-mut:#9da7b3;--ot-accent:#8ab4ff;--ot-edge:#6e7681;--ot-sel:#f0b35c;--ot-match:#3fb950}
.ot{background:var(--ot-bg);color:var(--ot-fg);font:14px/1.4 system-ui,-apple-system,"Segoe UI",sans-serif}
.ot .ot-edge{stroke:var(--ot-edge);stroke-width:1.5;fill:none}
.ot .ot-spine{stroke:var(--ot-edge);stroke-width:1.5;fill:none}
.ot .ot-node{cursor:pointer;outline:none}
.ot .ot-node rect{fill:var(--ot-card);stroke:var(--ot-line);stroke-width:1.2;rx:8}
.ot .ot-node path,.ot .ot-node circle{fill:var(--ot-card);stroke:var(--ot-line);stroke-width:1.2}
.ot .ot-node:hover rect,.ot .ot-node:hover path,.ot .ot-node:hover circle,.ot .ot-node:focus-visible rect,.ot .ot-node:focus-visible path,.ot .ot-node:focus-visible circle{stroke:var(--ot-accent);stroke-width:2}
.ot .ot-node:focus-visible{outline:3px solid var(--ot-accent);outline-offset:2px}
.ot .ot-node.ot-sel rect,.ot .ot-node.ot-sel path,.ot .ot-node.ot-sel circle{stroke:var(--ot-sel);stroke-width:2.5}
.ot .ot-node.ot-match rect,.ot .ot-node.ot-match path,.ot .ot-node.ot-match circle{stroke:var(--ot-match);stroke-width:2.5;stroke-dasharray:5 3}
.ot .ot-node.ot-mark-neu rect,.ot .ot-node.ot-mark-neu path,.ot .ot-node.ot-mark-neu circle{stroke:#16a34a;stroke-width:3}
.ot .ot-node.ot-mark-verschoben rect,.ot .ot-node.ot-mark-verschoben path,.ot .ot-node.ot-mark-verschoben circle{stroke:#a16207;stroke-width:3;stroke-dasharray:6 3}
.ot .ot-node.ot-mark-geaendert rect,.ot .ot-node.ot-mark-geaendert path,.ot .ot-node.ot-mark-geaendert circle{stroke:#2563eb;stroke-width:3}
.ot .ot-sun-label{fill:var(--ot-fg);font-size:11px;font-weight:600;pointer-events:none}
.ot .ot-rad-label{fill:var(--ot-fg);font-size:11px;pointer-events:none}
.ot .ot-name{fill:var(--ot-fg);font-weight:600;font-size:13px}
.ot .ot-type{fill:var(--ot-mut);font-size:11px}
.ot .ot-head{font-size:20px;font-weight:700;fill:var(--ot-fg)}
.ot .ot-sub{font-size:12px;fill:var(--ot-mut)}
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
        f".ot .ot-fill-{i} rect,.ot .ot-fill-{i} path,.ot .ot-fill-{i} circle{{fill:var(--sc{i})}}" for i in range(10)
    )
)
_CSS = _CSS + _SCHEME_CSS


def _text_lines(unit_name: str, alt: str) -> list[str]:
    lines = wrap_text(unit_name or alt)
    return lines


def render_svg(
    doc: OrgDocument,
    layout: "Layout | RadialLayout",
    selected: str | None = None,
    matches: set[str] | None = None,
    scheme: str = "aus",
    marks: dict[str, str] | None = None,
) -> str:
    matches = matches or set()
    marks = marks or {}
    if isinstance(layout, RadialLayout):
        return _render_radial(doc, layout, selected, matches, scheme, marks)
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
    for unit in doc.iter_units():
        box = layout.boxes.get(unit.id)
        if box is None:
            continue
        x = box.x
        y = box.y + offset_y
        name_lines = _text_lines(unit.name, unit.alt_name)
        role_summary = f"{len(unit.positions)} Posten"
        label = f"{unit.name}, {unit.type or 'Einheit'}, {role_summary}"
        cls = _node_cls(unit, selected, matches, scheme_fill_class(scheme, unit, doc), marks)
        fill = _node_fill(unit, scheme)
        parts.append(
            f'<g class="{cls}" data-id="{escape(unit.id)}" tabindex="0" role="button" '
            f'aria-label="{escape(label)}" transform="translate(0,0)">'
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{box.w:.1f}" height="{box.h:.1f}" rx="8"{fill}/>'
        )
        # Text passt in den Kasten: bei Ueberbreite Schriftgroesse des Knotens verkleinern;
        # Typ-Zeile wird wie im Layout-Model gekuerzt (Ellipsis), nie mitten im Wort abgeschnitten
        lines = box_lines(unit, with_positions=False)
        name_count = len(name_lines)
        est = max((est_text_width(line) for line in lines), default=0.0)
        avail = box.w - 20.0
        fs = 13.0 if est <= avail else max(9.0, 13.0 * avail / est)
        fs_style = "" if fs >= 12.99 else f' style="font-size:{fs:.1f}px"'
        fs_type_style = "" if fs >= 12.99 else f' style="font-size:{fs * 11 / 13:.1f}px"'
        ty = y + 22
        for i, line in enumerate(lines):
            if i < name_count:
                parts.append(
                    f'<text class="ot-name" x="{x + box.w / 2:.1f}" y="{ty:.1f}" text-anchor="middle"{fs_style}>{escape(line)}</text>'
                )
            else:
                parts.append(
                    f'<text class="ot-type" x="{x + box.w / 2:.1f}" y="{ty + 2:.1f}" text-anchor="middle"{fs_type_style}>{escape(line)}</text>'
                )
            ty += LINE_H
        parts.append("</g>")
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


def _a11y_label(unit: Unit) -> str:
    return f"{unit.name}, {unit.type or 'Einheit'}, {len(unit.positions)} Posten"


def _render_radial(
    doc: OrgDocument,
    layout: RadialLayout,
    selected: str | None,
    matches: set[str],
    scheme: str = "aus",
    marks: dict[str, str] | None = None,
) -> str:
    marks = marks or {}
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
                f'<g class="{_node_cls(unit, selected, matches, scheme_fill_class(scheme, unit, doc), marks)}" data-id="{escape(unit.id)}" tabindex="0" '
                f'role="button" aria-label="{escape(_a11y_label(unit))}">'
                f'<path d="{d}"{_node_fill(unit, scheme)}/></g>'
            )
            # Beschriftung IM Kaestchen entlang der Laengsseite (D-23): breite Segmente gebogen
            # per textPath (linke Seite rueckwaerts -> nie kopfueber), schmale radial gedreht.
            lab = sunburst_label(arc, unit, layout.cx, layout.cy)
            if lab is None:
                continue
            fs = "" if lab.font >= SUN_FONT_MAX else f' style="font-size:{lab.font:.1f}px"'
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
                parts.append(f'<line class="ot-edge" x1="{a.x:.1f}" y1="{a.y:.1f}" x2="{b.x:.1f}" y2="{b.y:.1f}"/>')
        for n in layout.nodes:
            unit = by_id[n.unit_id]
            label = wrap_text(unit.name or unit.alt_name or unit.type or unit.id)[0]
            lx, ly = polar(layout.cx, layout.cy, math.hypot(n.x - layout.cx, n.y - layout.cy) + n.r + 6, n.am)
            anchor = "start" if math.sin(n.am) >= 0 else "end"
            parts.append(
                f'<g class="{_node_cls(unit, selected, matches, scheme_fill_class(scheme, unit, doc), marks)}" data-id="{escape(unit.id)}" tabindex="0" '
                f'role="button" aria-label="{escape(_a11y_label(unit))}">'
                f'<circle cx="{n.x:.1f}" cy="{n.y:.1f}" r="{n.r:.1f}"{_node_fill(unit, scheme)}/>'
                f'<text class="ot-rad-label" x="{lx:.1f}" y="{ly + 4:.1f}" text-anchor="{anchor}">{escape(label[:20])}</text></g>'
            )
    parts.append("</svg>")
    return "".join(parts)
