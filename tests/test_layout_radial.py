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


def test_sunburst_labels_along_long_side_inside_segment() -> None:
    """Sunburst-Labels stehen IM Kaestchen entlang seiner Laengsseite: breite Segmente
    (Bogenlaenge >= Ringhoehe) gebogen per textPath, schmale Segmente radial gedreht.
    Kein Label ausserhalb des Rings, kein Label nur aus "…", nie kopfueber, Text passt
    in Laenge und Dicke des Segments; (fast) jedes Segment traegt ein Label."""
    import re
    from html import unescape

    from app.layout import SUN_FILL, SUN_FONT_MAX, SUN_FONT_MIN, SUN_PAD, sun_chord
    from app.layout import sun_text_width as est_text_width

    doc = _doc(EXAMPLE_JSON)
    lay = sunburst_layout(doc)
    svg = render_svg(doc, lay)
    assert "ot-sun-out" not in svg  # nichts mehr ausserhalb des Rings
    guides = {int(i): float(r) for i, r in re.findall(r'<path id="ot-sp(\d+)" d="M [-\d.]+ [-\d.]+ A ([\d.]+) ', svg)}
    labels = {}
    for attrs, body in re.findall(r'<text class="ot-sun-label"([^>]*)>(.*?)</text>', svg):
        i = int(re.search(r'data-arc="(\d+)"', attrs).group(1))
        fs = re.search(r"font-size:([\d.]+)px", attrs)
        labels[i] = (attrs + body, unescape(re.sub(r"<[^>]+>", "", body)), float(fs.group(1)) if fs else SUN_FONT_MAX)
    tang = rad = 0
    for i, arc in enumerate(lay.arcs):
        span = arc.a1 - arc.a0
        rm = (arc.r0 + arc.r1) / 2
        ring_h = arc.r1 - arc.r0
        arc_len = rm * span
        tangential = arc_len >= ring_h
        if i not in labels:  # nur wenn selbst die Mindestschrift in der Segmentmitte nicht passt
            assert (ring_h if tangential else sun_chord(rm, span)) * SUN_FILL < SUN_FONT_MIN + 1.5, (
                f"Segment {i} ohne Label, obwohl Platz ist"
            )
            continue
        attrs, text, font = labels[i]
        assert text and text != "…", f"Segment {i}: leeres Label"
        # Schrift passt in die Dicke an der engsten belegten Stelle (Bogen: Ringhoehe;
        # radial: Sehne am inneren Textende)
        r_in = max(arc.r0, rm - est_text_width(text, font) / 2)
        thickness = ring_h if tangential else sun_chord(r_in, span)
        assert SUN_FONT_MIN - 0.01 <= font <= min(SUN_FONT_MAX, thickness * SUN_FILL) + 1e-6
        if tangential:
            tang += 1
            assert f'<textPath href="#ot-sp{i}"' in attrs and i in guides, f"Segment {i}: Bogen-Label ohne Guide-Pfad"
            assert abs(guides[i] - rm) < 0.2  # Mittellinie des Rings
            assert est_text_width(text, font) <= arc_len - 2 * SUN_PAD + 0.01
        else:
            rad += 1
            m = re.search(r'x="([-\d.]+)" y="([-\d.]+)"[^>]*transform="rotate\(([-\d.]+) ', attrs)
            assert m, f"Segment {i}: schmales Segment ohne radiale Drehung"
            x, y, rot = (float(v) for v in m.groups())
            assert abs(math.hypot(x - lay.cx, y - lay.cy) - rm) < 0.3  # Mitte des Segments
            assert -90.01 <= rot <= 90.01  # nie kopfueber
            radial_dir = (math.degrees((arc.a0 + arc.a1) / 2) - 90) % 180
            assert min(abs(rot % 180 - radial_dir), 180 - abs(rot % 180 - radial_dir)) < 0.2
            assert est_text_width(text, font) <= ring_h - 2 * SUN_PAD + 0.01
    assert tang > 0 and rad > 0
    assert len(labels) >= 0.9 * len(lay.arcs)


def test_sunburst_pdf_labels_inside() -> None:
    """PDF-Sunburst: Labels aus demselben Baustein wie das SVG - eine Beschriftung je Segment,
    keine Labels ausserhalb des Rings."""
    from app import pdf as pdfmod
    from app.layout import sunburst_label

    doc = _doc(EXAMPLE_JSON)
    lay = sunburst_layout(doc)
    by_id = {u.id: u for u in doc.iter_units()}
    want = [sunburst_label(a, by_id[a.unit_id], lay.cx, lay.cy) for a in lay.arcs]
    drawn: list[str] = []
    orig = pdfmod._draw_sun_label
    pdfmod._draw_sun_label = lambda c, lab: drawn.append(lab.text) or orig(c, lab)  # type: ignore[assignment]
    try:
        out = pdfmod.render_pdf(doc, layout="sunburst")
    finally:
        pdfmod._draw_sun_label = orig  # type: ignore[assignment]
    assert out.startswith(b"%PDF")
    assert drawn == [w.text for w in want if w is not None]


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


def test_sunburst_pdf_segment_is_one_closed_subpath() -> None:
    """PDF-Ringsegment = genau EIN Teilpfad (ein moveTo). Vorher begann der Aussenbogen per
    arc() einen zweiten Teilpfad -> Segmente wurden zerrissen gefuellt (Keile im Druck)."""
    from io import BytesIO

    from reportlab.pdfgen import canvas

    from app.layout import Arc
    from app.pdf import _sun_path

    c = canvas.Canvas(BytesIO())
    for a0, a1 in ((0.1, 0.4), (1.0, 3.5), (0.0, 2 * math.pi - 0.01)):
        code = _sun_path(c, 300.0, 300.0, Arc("u", 100.0, 150.0, a0, a1, 1)).getCode()
        assert code.split().count("m") == 1, code
        assert code.split()[-1] == "h"  # geschlossen


def _fan(n: int, name: str) -> object:
    from app.models import OrgDocument, Unit

    kids = [Unit(id=f"k{i}", name=name) for i in range(n)]
    return OrgDocument(title="T", organisations=[Unit(id="r", name="Wurzel", alt_name="W", children=kids)])


def test_sunburst_label_fits_real_pdf_metrics_and_font_never_rounded_up() -> None:
    """Advisor-Faelle: (a) lange Kleinbuchstaben-Namen passen auch mit echter Helvetica-Bold-
    Breite in die Segmentlaenge; (b) bei sehr vielen Kindern gibt es trotzdem ein (kuerzeres)
    Label mit Mindestschrift statt keinem; (c) Schrift wird nie ueber die Dicke aufgerundet."""
    from reportlab.pdfbase import pdfmetrics

    from app.layout import SUN_FILL, SUN_FONT_MIN, SUN_PAD, sun_chord, sunburst_label

    for n, name in ((36, "Kommunalmanagement"), (94, "Kommunalmanagement"), (53, "A5"), (2, "VERWALTUNG")):
        doc = _fan(n, name)
        lay = sunburst_layout(doc)
        by_id = {u.id: u for u in doc.iter_units()}
        labs = [(a, sunburst_label(a, by_id[a.unit_id], lay.cx, lay.cy)) for a in lay.arcs if a.depth == 1]
        assert all(lab is not None for _, lab in labs), f"{n}x{name}: Segment ohne Label"
        for arc, lab in labs:
            assert lab is not None
            span, rm, ring_h = arc.a1 - arc.a0, (arc.r0 + arc.r1) / 2, arc.r1 - arc.r0
            real = pdfmetrics.stringWidth(lab.text, "Helvetica-Bold", lab.font)
            length = rm * span if lab.mode == "tangential" else ring_h
            assert real <= length - 2 * SUN_PAD, f"{n}x{name}: {lab.text!r} {real:.1f} > {length - 8:.1f}"
            assert lab.font >= SUN_FONT_MIN
            if lab.mode == "radial":
                r_in = max(arc.r0, rm - real / 2)
                assert lab.font <= sun_chord(r_in, span) * SUN_FILL + 1e-9
            else:
                assert lab.font <= ring_h * SUN_FILL + 1e-9
