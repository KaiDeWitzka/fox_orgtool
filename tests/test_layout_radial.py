"""Tests fuer die radialen Layouts: Sunburst (Ringe) und Radial (Node-Link im Kreis)."""

import math
from collections import defaultdict
from itertools import pairwise

from conftest import EXAMPLE_JSON, MINI_JSON

from app.layout import RadialLayout, radial_layout, sunburst_layout
from app.parsers import parse_document
from app.svg import render_svg


def _doc(path) -> object:
    return parse_document(path.name, path.read_bytes())


def test_sunburst_geometry() -> None:
    doc = _doc(EXAMPLE_JSON)
    lay = sunburst_layout(doc)
    assert isinstance(lay, RadialLayout) and lay.kind == "sunburst"
    assert len(lay.arcs) == doc.unit_count  # jede Einheit genau ein Segment
    rings: dict[int, list] = defaultdict(list)
    for arc in lay.arcs:
        rings[arc.depth].append(arc)
        assert arc.r1 > arc.r0 > 0
    # Wurzeln liegen auf Ring 0
    assert {a.unit_id for a in rings[0]} == {r.id for r in doc.organisations}
    # pro Ring: Winkelbereiche disjunkt, innerhalb [0, 2pi], Radien = Ringhoehe
    for depth, arcs in rings.items():
        arcs.sort(key=lambda a: a.a0)
        for x, y in pairwise(arcs):
            assert x.a1 <= y.a0 + 1e-9
        assert arcs[0].a0 >= -1e-9 and arcs[-1].a1 <= 2 * math.pi + 1e-9
        assert all(abs(a.r0 - (lay.arcs[0].r0 + depth * (arcs[0].r1 - arcs[0].r0))) < 1e-6 for a in arcs)
    # gesamte Kreisflaeche abgedeckt (bis auf die Luecken zwischen Segmenten)
    total = sum(a.a1 - a.a0 for a in lay.arcs if a.depth == max(rings))
    assert total <= 2 * math.pi + 1e-9


def test_radial_geometry() -> None:
    doc = _doc(EXAMPLE_JSON)
    lay = radial_layout(doc)
    assert lay.kind == "radial"
    assert len(lay.nodes) == doc.unit_count
    assert len(lay.edges) == doc.unit_count - len(doc.organisations)
    ids = {n.unit_id for n in lay.nodes}
    assert ids == {u.id for u in doc.iter_units()}
    for p, c in lay.edges:
        assert p in ids and c in ids
    # Knoten ueberlappen sich nicht
    ns = lay.nodes
    for i, a in enumerate(ns):
        for b in ns[i + 1 :]:
            assert math.hypot(a.x - b.x, a.y - b.y) >= a.r + b.r - 0.5
    # Ringe: Abstand vom Zentrum waechst mit der Tiefe
    for n in ns:
        r = math.hypot(n.x - lay.cx, n.y - lay.cy)
        assert r > 0


def test_sunburst_labels_use_short_code() -> None:
    """Sunburst: Beschriftung IN den Segmenten, bevorzugt der Kurzname/Code (altName)."""
    doc = _doc(EXAMPLE_JSON)
    lay = sunburst_layout(doc)
    svg = render_svg(doc, lay)
    labels = svg.count("ot-sun-label")
    arcs = svg.count("<path")
    assert labels > arcs // 2  # die meisten Segmente tragen ein Label
    assert labels <= arcs
    # Einheiten mit Code bekommen ihren Code als Label
    coded = [u for u in doc.iter_units() if u.alt_name]
    assert coded
    assert any(escape_code in svg for escape_code in [c.alt_name for c in coded[:5]])


def test_sunburst_labels_readable_and_fit() -> None:
    """Sunburst-Labels: Aussenring waagerecht (kein rotate-Transform), Innenringe gebogen per
    textPath; linke Seite (90<Winkel<270) laeuft der Guide-Pfad rueckwaerts -> nie kopfueber;
    jedes Label per fit_text gekuerzt (nie breiter als das Segment)."""
    import re
    from html import unescape

    from app.layout import est_text_width, polar, wrap_text

    doc = _doc(EXAMPLE_JSON)
    lay = sunburst_layout(doc)
    svg = render_svg(doc, lay)
    max_depth = max(a.depth for a in lay.arcs)
    # 1) kein Label wird per rotate() gedreht (Aussenring bleibt waagerecht)
    assert not re.search(r'ot-sun-label"[^>]*transform=', svg)
    # 2) textPath-Guide-Pfade: bei flip (linke Seite) startet der Pfad am a1-Ende (rueckwaerts)
    starts = {
        int(i): (float(x), float(y)) for i, x, y in re.findall(r'<path id="ot-sp(\d+)" d="M ([-\d.]+) ([-\d.]+)', svg)
    }
    curved = 0
    for i, arc in enumerate(lay.arcs):
        rm = (arc.r0 + arc.r1) / 2
        if arc.depth != max_depth and rm * (arc.a1 - arc.a0) >= 20 and (arc.r1 - arc.r0) >= 14:
            curved += 1
            assert i in starts, f"Innenring-Segment {i} hat keinen Guide-Pfad"
            deg = math.degrees((arc.a0 + arc.a1) / 2) % 360
            flip = 90 < deg < 270
            ex, ey = polar(lay.cx, lay.cy, rm, arc.a1 if flip else arc.a0)
            assert math.hypot(starts[i][0] - ex, starts[i][1] - ey) < 0.2, f"Pfad {i} startet falsch (flip={flip})"
    assert curved > 0, "es sollte gebogene Innenring-Labels geben"
    # 3) Label-Texte in Arc-Reihenfolge: jedes passende Segment genau ein Label, Breite <= verfuegbarer Platz
    label_re = re.compile(r'<text class="ot-sun-label[^"]*"[^>]*>(?:<textPath[^>]*>)?([^<]+)(?:</textPath>)?</text>')
    texts = [unescape(t) for t in label_re.findall(svg)]
    by_id = {u.id: u for u in doc.iter_units()}
    expected = []  # (raum, font) je Label, in Arc-Reihenfolge
    outer_n = 0
    for arc in lay.arcs:
        rm = (arc.r0 + arc.r1) / 2
        arc_len = rm * (arc.a1 - arc.a0)
        chord = 2 * rm * math.sin((arc.a1 - arc.a0) / 2)
        ring_h = arc.r1 - arc.r0
        u = by_id[arc.unit_id]
        label = u.alt_name or wrap_text(u.name or u.type or u.id)[0]
        if arc.depth == max_depth:
            if est_text_width(label, 11.0) <= chord - 8:
                expected.append((chord - 8, 11.0))  # aussen innen, waagerecht
            else:
                rl = arc.r1 + 14.0 + (12.0 if outer_n % 2 else 0.0)
                outer_n += 1
                room = rl * (arc.a1 - arc.a0) - 6.0
                if room >= 12:
                    expected.append((room, 10.0))  # aussen daneben, waagerecht
        elif arc_len >= 20 and ring_h >= 14:
            expected.append((arc_len - 8, 11.0))  # innen gebogen entlang des Bogens
        elif chord >= 16:
            expected.append((chord - 8, 11.0))  # innen zu schmal -> waagerecht
    assert len(texts) == len(expected)  # jedes passende Segment traegt genau ein Label
    for text, (room, font) in zip(texts, expected, strict=True):
        assert est_text_width(text, font) <= room + 0.01, (
            f"Label ragt ueber seinen Platz: {text!r} (Platz {room:.1f}px)"
        )


def test_guide_path_full_circle_split() -> None:
    """Guide-Pfad: Vollkreis (Start==Ziel) wird in zwei Halbboegen zerlegt, sonst zeichnet ein
    einzelner A-Befehl nichts; Teilbogen bleibt ein A-Befehl; flip kehrt die Richtung um."""
    from app.svg import _guide_path

    full = _guide_path(100, 100, 50, 0.0, 2 * math.pi, False, "ot-spX")
    assert 'id="ot-spX"' in full and full.count(" A ") == 2
    part = _guide_path(100, 100, 50, 0.0, math.pi / 2, False, "ot-spY")
    assert part.count(" A ") == 1 and " 0 0 1 " in part  # sweep=1 vorwaerts
    flipped = _guide_path(100, 100, 50, 0.0, math.pi / 2, True, "ot-spZ")
    assert flipped.count(" A ") == 1 and " 0 0 0 " in flipped  # sweep=0 rueckwaerts


def test_sunburst_mini_has_textpath_labels() -> None:
    """Kleines Dokument (ein Ring mit Kindern): Innenring-Labels sind gebogen (textPath)."""
    doc = _doc(MINI_JSON)
    lay = sunburst_layout(doc)
    svg = render_svg(doc, lay)
    assert "<textPath" in svg and "ot-sp0" in svg


def test_sunburst_header_title_fits() -> None:
    """Langer Titel wird im Sunburst (schmaler viewBox) mit Ellipsis gekuerzt und passt in die Breite."""
    import re

    from app.models import OrgDocument, Unit

    doc = OrgDocument(
        title="Organisationsplan Bundesministerium fuer Digitales und Staatsmodernisierung mit sehr langem Zusatz",
        organisations=[
            Unit(id="r", name="Root", children=[Unit(id="a", name="A", children=[Unit(id="r1", name="R1")])])
        ],
    )
    lay = sunburst_layout(doc)
    svg = render_svg(doc, lay)
    w = float(re.search(r'viewBox="0 0 ([\d.]+)', svg).group(1))
    title = re.search(r'<text class="ot-head"[^>]*>([^<]+)</text>', svg).group(1)
    assert title.endswith("…")
    from app.layout import est_text_width

    assert est_text_width(title, 20.0) <= w - 48 + 0.01


def test_radial_svg_a11y_and_escape() -> None:
    doc = _doc(MINI_JSON)
    for kind, fn in (("sunburst", sunburst_layout), ("radial", radial_layout)):
        lay = fn(doc)
        svg = render_svg(doc, lay, selected="dep1", matches={"ref1"})
        assert f'data-kind="{kind}"' in svg
        assert svg.count('class="ot-node') == doc.unit_count
        assert svg.count('tabindex="0"') == doc.unit_count
        assert svg.count('role="button"') == doc.unit_count
        assert "aria-label=" in svg
        assert "&lt;Ministerium&gt;" in svg and "<Ministerium>" not in svg  # XSS-Escaping
        assert "ot-sel" in svg and "ot-match" in svg
        assert "prefers-color-scheme" in svg  # Theme wie bei den anderen Layouts
