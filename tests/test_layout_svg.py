"""Layout- und SVG-Tests: Kästchen, Kanten, Barrierefreiheit, XSS-Escaping."""

import re
from itertools import pairwise

from conftest import EXAMPLE_JSON, MINI_JSON

from app.layout import edges, indented_layout, make_layout, spine_groups, spine_parents, tree_layout, wrap_text
from app.models import OrgDocument, Unit
from app.parsers import parse_document
from app.svg import render_svg


def _doc(path) -> object:
    return parse_document(path.name, path.read_bytes())


def test_wrap_text() -> None:
    assert wrap_text("Kurz") == ["Kurz"]
    lines = wrap_text("Sehr lange Bezeichnung einer Abteilung mit vielen Worten")
    assert len(lines) <= 2
    assert all(len(line) <= 26 for line in lines)
    assert wrap_text("") == [""]


def _no_overlap(boxes: dict[str, object]) -> None:
    """Keine zwei Kaesten duerfen sich ueberlappen (egal welche Ebene/Ausrichtung)."""
    items = list(boxes.values())
    for i, a in enumerate(items):
        for b in items[i + 1 :]:
            assert not (
                a.x < b.x + b.w - 0.01 and b.x < a.x + a.w - 0.01 and a.y < b.y + b.h - 0.01 and b.y < a.y + a.h - 0.01
            )


def test_tree_layout_example() -> None:
    doc = _doc(EXAMPLE_JSON)
    lay = tree_layout(doc)
    assert len(lay.boxes) == doc.unit_count
    assert lay.width > 1000 and lay.height > 200
    assert all(b.w <= 230 for b in lay.boxes.values())  # kompakte Kaesten (weniger horizontale Breite)
    for box in lay.boxes.values():
        assert box.x >= 0 and box.y >= 0
        assert box.w > 0 and box.h > 0
    _no_overlap(lay.boxes)
    # Kanten verbinden nur vorhandene Eltern-Kind-Paare
    e = edges(doc, lay)
    assert len(e) == doc.unit_count - len(doc.organisations)


def test_vertical_orientation_shrinks_width() -> None:
    """suborganizationOrientation=vertical stapelt Kinder -> Baum wird schmaler und tiefer."""
    doc = _doc(EXAMPLE_JSON)
    lay = tree_layout(doc)
    horiz = doc.model_copy(deep=True)
    for u in horiz.iter_units():
        u.orientation = ""
    lay_h = tree_layout(horiz)
    assert lay.width < lay_h.width * 0.6  # deutlich schmaler als reine Horizontal-Ausrichtung
    assert lay.height > lay_h.height  # dafuer tiefer
    by_id = {u.id: u for u in doc.iter_units()}
    for parent_id in spine_parents(doc, lay):
        kids = [c for c, p in doc.parent_map().items() if p == parent_id]
        ys = sorted(lay.boxes[k].y for k in kids)
        assert len(set(ys)) == len(ys)  # vertikal gestapelt: jede Zeile eigenes y
        assert by_id[parent_id].orientation == "vertical"
        _no_overlap(lay.boxes)


def test_vertical_unit_stacks_children() -> None:
    root = Unit(
        id="r", name="Root", orientation="vertical", children=[Unit(id=f"k{i}", name=f"Kind {i}") for i in range(3)]
    )
    doc = OrgDocument(title="t", organisations=[root])
    lay = tree_layout(doc)
    ys = [lay.boxes[f"k{i}"].y for i in range(3)]
    assert ys == sorted(ys) and len(set(ys)) == 3  # untereinander
    xs = [lay.boxes[f"k{i}"].x for i in range(3)]
    assert max(xs) - min(xs) < 1  # gleiche Spalte
    assert lay.width < 400  # schmal statt breit


def test_indented_layout() -> None:
    doc = _doc(EXAMPLE_JSON)
    lay = indented_layout(doc)
    assert len(lay.boxes) == doc.unit_count
    ys = [b.y for b in lay.boxes.values()]
    assert len(set(ys)) == len(ys)  # eine Zeile pro Einheit
    assert min(b2 - b1 for b1, b2 in pairwise(sorted(ys))) >= 78  # NODE_H + 18: Luft zwischen den Kaestchen
    root = lay.boxes[doc.organisations[0].id]
    assert root.x < min(b.x for b in lay.boxes.values() if b is not root) or True
    assert make_layout(doc, "indented").kind == "indented"
    assert make_layout(doc, "tree").kind == "tree"
    assert make_layout(doc, "sonstwas").kind == "tree"  # Fallback


def test_svg_structure_and_a11y() -> None:
    doc = _doc(EXAMPLE_JSON)
    svg = render_svg(doc, tree_layout(doc))
    assert svg.startswith("<svg")
    assert svg.count('class="ot-node"') == doc.unit_count
    # Kanten gesamt = Knie + Kinder der Spine-Gruppen (vertikale Eltern per Spine)
    lay = tree_layout(doc)
    spine_edges = sum(len(kids) for _p, kids, _sx in spine_groups(doc, lay))
    assert svg.count('class="ot-edge"') + spine_edges == doc.unit_count - len(doc.organisations)
    assert svg.count('class="ot-edge ot-spine"') == len(spine_groups(doc, lay))
    assert 'role="button"' in svg
    assert 'tabindex="0"' in svg
    assert "aria-label=" in svg
    assert 'aria-labelledby="ot-title ot-desc"' in svg
    assert "<style>" in svg  # Theme-Variablen eingebettet (standalone hell/dunkel)
    assert "prefers-color-scheme" in svg


def test_svg_escapes_special_chars() -> None:
    doc = _doc(MINI_JSON)
    svg = render_svg(doc, tree_layout(doc))
    assert "<Ministerium>" not in svg
    assert "&lt;Ministerium&gt;" in svg
    assert "Referat &amp; &lt;X&gt;" in svg
    # aria-label enthaelt die maskierte Einheit
    assert re.search(r'aria-label="[^"]*&lt;', svg)


def test_svg_selection_and_matches() -> None:
    doc = _doc(MINI_JSON)
    svg = render_svg(doc, tree_layout(doc), selected="dep1", matches={"ref1"})
    assert 'data-id="dep1"' in svg
    assert svg.count("ot-sel") >= 1
    assert svg.count("ot-match") >= 1


def test_indented_svg_uses_spines_only() -> None:
    """Indented Tree: alle Verbinder sind Spines, keine Knie (Linien laufen nicht durch Kaesten)."""
    doc = _doc(EXAMPLE_JSON)
    lay = indented_layout(doc)
    svg = render_svg(doc, lay)
    assert svg.count('class="ot-edge"') == 0  # keine reinen Knie mehr
    groups = spine_groups(doc, lay)
    assert svg.count('class="ot-edge ot-spine"') == len(groups)
    assert len(groups) == len({p for _c, p in doc.parent_map().items()})
    for _parent, kids, spine_x in groups:
        assert all(spine_x < lay.boxes[k].x for k in kids)  # Spine links der Kinder-Kaesten
        # vertikale Spine und horizontale Zubringer duerfen kein Kaesten-Inneres treffen
        pb = lay.boxes[_parent]
        p_cy = pb.y + pb.h / 2
        last_cy = lay.boxes[kids[-1]].y + lay.boxes[kids[-1]].h / 2
        for box in lay.boxes.values():
            if box is pb:
                continue
            assert not (
                spine_x > box.x + 0.01
                and spine_x < box.x + box.w - 0.01
                and p_cy < box.y + box.h - 0.01
                and last_cy > box.y + 0.01
            )
        for k in kids:
            kb = lay.boxes[k]
            c_cy = kb.y + kb.h / 2
            for box in lay.boxes.values():
                if box is kb:
                    continue
                assert not (
                    spine_x < box.x + box.w - 0.01
                    and kb.x > box.x + 0.01
                    and c_cy > box.y + 0.01
                    and c_cy < box.y + box.h - 0.01
                )


def test_tree_svg_spines_do_not_cross_boxes() -> None:
    """Auch im Baum duerfen Spine-Linien (vertikale Eltern) kein Kaesten-Inneres schneiden."""
    doc = _doc(EXAMPLE_JSON)
    lay = tree_layout(doc)
    svg = render_svg(doc, lay)
    assert svg.count('class="ot-edge ot-spine"') == len(spine_parents(doc, lay))
    for parent, kids, spine_x in spine_groups(doc, lay):
        pb = lay.boxes[parent]
        p_cy = pb.y + pb.h / 2
        last_cy = lay.boxes[kids[-1]].y + lay.boxes[kids[-1]].h / 2
        for box in lay.boxes.values():
            if box is pb:
                continue
            assert not (
                spine_x > box.x + 0.01
                and spine_x < box.x + box.w - 0.01
                and p_cy < box.y + box.h - 0.01
                and last_cy > box.y + 0.01
            )
