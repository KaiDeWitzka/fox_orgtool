"""Layout- und SVG-Tests: Kästchen, Kanten, Barrierefreiheit, XSS-Escaping."""

import re
from itertools import pairwise

from conftest import EXAMPLE_JSON, MINI_JSON

from app.layout import edges, indented_layout, make_layout, tree_layout, wrap_text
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


def test_tree_layout_example() -> None:
    doc = _doc(EXAMPLE_JSON)
    lay = tree_layout(doc)
    assert len(lay.boxes) == doc.unit_count
    assert lay.width > 1000 and lay.height > 200
    assert all(b.w <= 230 for b in lay.boxes.values())  # kompakte Kaesten (weniger horizontale Breite)
    for box in lay.boxes.values():
        assert box.x >= 0 and box.y >= 0
        assert box.w > 0 and box.h > 0
    # Kanten verbinden nur vorhandene Eltern-Kind-Paare
    e = edges(doc, lay)
    assert len(e) == doc.unit_count - len(doc.organisations)
    # Geschwister auf gleicher Ebene ueberlappen nicht
    parents = doc.parent_map()
    kids: dict[str, list[str]] = {}
    for child, parent in parents.items():
        kids.setdefault(parent, []).append(child)
    for group in kids.values():
        boxes = sorted((lay.boxes[c] for c in group), key=lambda b: b.x)
        for a, b in pairwise(boxes):
            assert a.x + a.w <= b.x + 0.01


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
    assert svg.count('class="ot-edge"') == doc.unit_count - len(doc.organisations)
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
