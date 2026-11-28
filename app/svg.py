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
from .layout import (
    LINE_H,
    Arc,
    Layout,
    RadialLayout,
    column_parents,
    column_segments,
    edges,
    polar,
    spine_edge_set,
    spine_groups,
    wrap_text,
)
from .models import OrgDocument, Unit

_CSS = """
.ot{--ot-bg:#ffffff;--ot-fg:#1b1f24;--ot-card:#f6f8fa;--ot-line:#c9d1d9;--ot-mut:#57606a;--ot-accent:#1d4ed8;--ot-edge:#8b949e;--ot-sel:#b45309;--ot-match:#1a7f37}
@media (prefers-color-scheme: dark){.ot:not([data-theme=hell]){--ot-bg:#0d1117;--ot-fg:#e6edf3;--ot-card:#161b22;--ot-line:#30363d;--ot-mut:#9da7b3;--ot-accent:#8ab4ff;--ot-edge:#6e7681;--ot-sel:#f0b35c;--ot-match:#3fb950}}
.ot [data-theme=hell]{--ot-bg:#ffffff;--ot-fg:#1b1f24;--ot-card:#f6f8fa;--ot-line:#c9d1d9;--ot-mut:#57606a;--ot-accent:#1d4ed8;--ot-edge:#8b949e;--ot-sel:#b45309;--ot-match:#1a7f37}
.ot [data-theme=dunkel]{--ot-bg:#0d1117;--ot-fg:#e6edf3;--ot-card:#161b22;--ot-line:#30363d;--ot-mut:#9da7b3;--ot-accent:#8ab4ff;--ot-edge:#6e7681;--ot-sel:#f0b35c;--ot-match:#3fb950}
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
.ot .ot-sun-label{fill:var(--ot-fg);font-size:11px;font-weight:600;pointer-events:none}
.ot .ot-rad-label{fill:var(--ot-fg);font-size:11px;pointer-events:none}
.ot .ot-name{fill:var(--ot-fg);font-weight:600;font-size:13px}
.ot .ot-type{fill:var(--ot-mut);font-size:11px}
.ot .ot-head{font-size:20px;font-weight:700;fill:var(--ot-fg)}
.ot .ot-sub{font-size:12px;fill:var(--ot-mut)}
"""


def _text_lines(unit_name: str, alt: str) -> list[str]:
    lines = wrap_text(unit_name or alt)
    return lines


def render_svg(
    doc: OrgDocument, layout: "Layout | RadialLayout", selected: str | None = None, matches: set[str] | None = None
) -> str:
    matches = matches or set()
    if isinstance(layout, RadialLayout):
        return _render_radial(doc, layout, selected, matches)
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
    parts.append(
        f'<text class="ot-head" x="{24}" y="{head_y + 26}">{escape(doc.title or "Organigramm")}</text>'
        f'<text class="ot-sub" x="24" y="{head_y + 46}">Version {escape(doc.version or "-")} · '
        f"{doc.unit_count} Einheiten · {doc.position_count} Posten · fox_orgtool v{__version__}</text>"
    )
    offset_y = 64.0
    spine = spine_edge_set(doc, layout)
    cols = column_parents(doc, layout)
    for parent_id, child_id in edges(doc, layout):
        if (parent_id, child_id) in spine or parent_id in cols:
            continue  # Spine- bzw. Spalten-Kanten werden separat gezeichnet
        p = layout.boxes[parent_id]
        c = layout.boxes[child_id]
        mid_y = (p.bottom + offset_y + c.y + offset_y) / 2  # Knie auf halber Strecke
        parts.append(
            f'<path class="ot-edge" d="M {p.cx:.1f} {p.bottom + offset_y:.1f} V {mid_y:.1f} '
            f'H {c.cx:.1f} V {c.y + offset_y:.1f}"/>'
        )
    for _parent_id, segs in column_segments(doc, layout):
        # gerade Mittellinie durch die Luecken der Spalte (wie im Ziel-PDF)
        d = " ".join(f"M {x:.1f} {y0 + offset_y:.1f} V {y1 + offset_y:.1f}" for x, y0, y1 in segs)
        parts.append(f'<path class="ot-edge ot-column" d="{d}"/>')
    for parent_id, kids, spine_x, side in spine_groups(doc, layout):
        pb = layout.boxes[parent_id]
        p_cy = pb.y + offset_y + pb.h / 2
        last = layout.boxes[kids[-1]]
        last_cy = last.y + offset_y + last.h / 2
        start_x = pb.x if side == "links" else pb.x + pb.w  # Eltern-Kante links/rechts
        d = f"M {start_x:.1f} {p_cy:.1f} H {spine_x:.1f} V {last_cy:.1f}"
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
        cls = "ot-node"
        if unit.id == selected:
            cls += " ot-sel"
        if unit.id in matches:
            cls += " ot-match"
        fill = f' fill="{escape(unit.bg_color)}"' if unit.bg_color and re_valid_color(unit.bg_color) else ""
        parts.append(
            f'<g class="{cls}" data-id="{escape(unit.id)}" tabindex="0" role="button" '
            f'aria-label="{escape(label)}" transform="translate(0,0)">'
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{box.w:.1f}" height="{box.h:.1f}" rx="8"{fill}/>'
        )
        ty = y + 22
        for line in name_lines:
            parts.append(
                f'<text class="ot-name" x="{x + box.w / 2:.1f}" y="{ty:.1f}" text-anchor="middle">{escape(line)}</text>'
            )
            ty += LINE_H
        if unit.type:
            parts.append(
                f'<text class="ot-type" x="{x + box.w / 2:.1f}" y="{ty + 2:.1f}" text-anchor="middle">{escape(unit.type)}</text>'
            )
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


def _node_cls(unit: Unit, selected: str | None, matches: set[str]) -> str:
    cls = "ot-node"
    if unit.id == selected:
        cls += " ot-sel"
    if unit.id in matches:
        cls += " ot-match"
    return cls


def _node_fill(unit: Unit) -> str:
    return f' fill="{escape(unit.bg_color)}"' if unit.bg_color and re_valid_color(unit.bg_color) else ""


def _a11y_label(unit: Unit) -> str:
    return f"{unit.name}, {unit.type or 'Einheit'}, {len(unit.positions)} Posten"


def _render_radial(doc: OrgDocument, layout: RadialLayout, selected: str | None, matches: set[str]) -> str:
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
    parts.append(
        f'<text class="ot-head" x="{24}" y="{26}">{escape(doc.title or "Organigramm")}</text>'
        f'<text class="ot-sub" x="24" y="{46}">Version {escape(doc.version or "-")} · '
        f"{doc.unit_count} Einheiten · {doc.position_count} Posten · fox_orgtool v{__version__}</text>"
    )
    by_id = {u.id: u for u in doc.iter_units()}
    if layout.kind == "sunburst":
        for arc in layout.arcs:
            unit = by_id[arc.unit_id]
            d = _arc_path(layout.cx, layout.cy, arc)
            parts.append(
                f'<g class="{_node_cls(unit, selected, matches)}" data-id="{escape(unit.id)}" tabindex="0" '
                f'role="button" aria-label="{escape(_a11y_label(unit))}">'
                f'<path d="{d}"{_node_fill(unit)}/></g>'
            )
            label = wrap_text(unit.name or unit.alt_name or unit.type or unit.id)[0]
            am = (arc.a0 + arc.a1) / 2
            rm = (arc.r0 + arc.r1) / 2
            arc_len = rm * (arc.a1 - arc.a0)
            if arc_len > len(label) * 6.2 + 10 and (arc.r1 - arc.r0) > 16:
                lx, ly = polar(layout.cx, layout.cy, rm, am)
                deg = math.degrees(am) % 360
                flip = 90 < deg < 270  # linke Seite auf den Kopf stellen -> lesbar
                rot = deg + 90 + (180 if flip else 0)
                parts.append(
                    f'<text class="ot-sun-label" x="{lx:.1f}" y="{ly:.1f}" text-anchor="middle" '
                    f'transform="rotate({rot:.1f} {lx:.1f} {ly:.1f})">{escape(label)}</text>'
                )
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
                f'<g class="{_node_cls(unit, selected, matches)}" data-id="{escape(unit.id)}" tabindex="0" '
                f'role="button" aria-label="{escape(_a11y_label(unit))}">'
                f'<circle cx="{n.x:.1f}" cy="{n.y:.1f}" r="{n.r:.1f}"{_node_fill(unit)}/>'
                f'<text class="ot-rad-label" x="{lx:.1f}" y="{ly + 4:.1f}" text-anchor="{anchor}">{escape(label[:20])}</text></g>'
            )
    parts.append("</svg>")
    return "".join(parts)
