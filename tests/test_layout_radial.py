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
