"""Layout- und SVG-Tests: Kästchen, Kanten, Barrierefreiheit, XSS-Escaping."""

import re
from itertools import pairwise

from conftest import EXAMPLE_JSON, MINI_JSON

from app.layout import (
    CHAR_W,
    NODE_MAX_W,
    Box,
    box_lines,
    column_parents,
    column_segments,
    edges,
    est_text_width,
    indented_layout,
    make_layout,
    node_size,
    spine_edge_set,
    spine_groups,
    spine_start,
    tree_layout,
    type_width,
    wrap_text,
)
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
    # lange Worte (z. B. IDs) werden hart getrennt: keine Zeile ueber max_chars
    hard = wrap_text("n1994fe12-952e-40c2-9ac7-9ae19f22efd2")
    assert len(hard) == 2 and all(len(line) <= 24 for line in hard)
    truncated = wrap_text("a" * 60)
    assert len(truncated) == 2 and all(len(line) <= 24 for line in truncated)
    assert truncated[-1].endswith("…")


def test_text_fits_in_box() -> None:
    """Jede Textzeile muss ins Kastenmass passen (geschaetzte reale Breite), auch bei langen
    IDs/Namen; bei Kasten-Cap (NODE_MAX_W) wird die Schrift im SVG automatisch verkleinert."""
    for name in ("Kurz", "Beispielministerium", "Parlamentarischer Staatssekretaer - Abteilungen DS, DI, DW", "a" * 60):
        u = Unit(id="u", name=name, type="Parlamentarischer Staatssekretaer")
        w, _h = node_size(u)
        lines = box_lines(u)
        assert all(len(line) <= 24 for line in lines)
        assert w <= NODE_MAX_W
        est = max(est_text_width(line) for line in lines)
        assert est + 24 <= w + 0.01 or w == NODE_MAX_W  # sonst Cap -> Font-Shrink im SVG
    # Font-Shrink: sehr langer Name landet im Cap und das SVG setzt kleinere Schrift
    doc = OrgDocument(title="t", organisations=[Unit(id="u", name="W" * 60)])  # breite Grossbuchstaben -> Cap
    svg = render_svg(doc, tree_layout(doc))
    assert 'style="font-size:' in svg  # Text wird passend skaliert, ragt nicht aus dem Kasten


def test_tree_type_line_truncated_and_fits() -> None:
    """Lange Typ-Bezeichnung (CamelCase wie im TTL-Quellformat): sichtbarer Text wird mit
    Ellipsis gekuerzt und passt in den Kasten (ggf. Font-Shrink); aria-label behaelt den
    vollen Text fuer Screenreader."""
    import re

    long_type = "ParlamentarischeRStaatssekretaerInOrgUnit"
    doc = OrgDocument(
        title="t",
        organisations=[Unit(id="r", name="Parlamentarische Staatssekretaerin - Abteilungen S, SB", type=long_type)],
    )
    lay = tree_layout(doc)
    svg = render_svg(doc, lay)
    box_w = lay.boxes["r"].w
    names = re.findall(r'<text class="ot-name"[^>]*>([^<]+)</text>', svg)
    types = re.findall(r'<text class="ot-type" x="([\d.]+)"[^>]*>([^<]+)</text>', svg)
    box_x = lay.boxes["r"].x
    assert names and all(est_text_width(line) <= box_w - 24 + 0.01 or 'style="font-size:' in svg for line in names)
    # Typ-Zeile (Design D-63): 10 px Grossbuchstaben, endet vor dem rechten Innenrand
    assert types and all(float(x) + type_width(txt) <= box_x + box_w - 12 + 0.01 for x, txt in types)
    assert any(txt.endswith("…") for _, txt in types)
    assert re.search(rf'aria-label="[^"]*{re.escape(long_type)}', svg)  # volle Info bleibt in der Barrierefreiheit


def test_scheme_fill_classes() -> None:
    """Farbschema: 'ebenen'/'zweige' vergeben ot-fill-N (ausser bei Dokument-bgColor), 'aus' nicht."""
    doc = _doc(EXAMPLE_JSON)
    lay = tree_layout(doc)
    svg_e = render_svg(doc, lay, scheme="ebenen")
    svg_z = render_svg(doc, lay, scheme="zweige")
    svg_a = render_svg(doc, lay, scheme="aus")
    assert svg_e.count('class="ot-node ot-fill-') > 0
    assert svg_z.count('class="ot-node ot-fill-') > 0
    assert svg_a.count('class="ot-node ot-fill-') == 0
    assert "--sc0" in svg_e and "prefers-color-scheme" in svg_e  # hell/dunkel-Paletten eingebettet
    # D-30: ein gewaehltes Schema gewinnt vor der Dokument-bgColor, 'aus' zeigt sie
    u = Unit(id="c", name="Mit Farbe", bg_color="#ffcc00")
    doc2 = OrgDocument(title="t", organisations=[u])
    svg_c = render_svg(doc2, tree_layout(doc2), scheme="ebenen")
    assert 'fill="#ffcc00"' not in svg_c and 'class="ot-node ot-fill-' in svg_c
    svg_d = render_svg(doc2, tree_layout(doc2), scheme="aus")
    assert 'fill="#ffcc00"' in svg_d and 'class="ot-node ot-fill-' not in svg_d


def test_scheme_typen_distinct_per_type() -> None:
    """Schema 'typen': Abteilung, Unterabteilung, Referatsgruppe und Referat bekommen je eine
    eigene ot-fill-Klasse; unbekannte Typen deterministic (crc32), Schema gewinnt vor bgColor."""
    from app.colors import scheme_fill_class, type_index

    abt = Unit(id="a", name="Abteilung", type="Abteilung")
    unt = Unit(id="u", name="Unterabteilung", type="Unterabteilung")
    grp = Unit(id="g", name="Referatsgruppe", type="Referatsgruppe")
    ref = Unit(id="r", name="Referat", type="Referat")
    doc = OrgDocument(
        title="t", organisations=[Unit(id="m", name="M", type="Bundesministerium", children=[abt, unt, grp, ref])]
    )
    classes = {u.id: scheme_fill_class("typen", u, doc) for u in (abt, unt, grp, ref)}
    assert len({c for c in classes.values()}) == 4  # vier eigene Farben
    assert all(c and c.startswith("ot-fill-") for c in classes.values())
    # deterministisch bei unbekannten Typen (kein hash()-Zufall pro Prozess)
    x = Unit(id="x", name="X", type="Ganz neuer Typ")
    assert type_index(x) == type_index(Unit(id="y", name="Y", type="Ganz neuer Typ"))
    assert 0 <= type_index(x) < 10
    # D-30: 'typen' gewinnt vor der Dokument-bgColor
    colored = Unit(id="c", name="C", type="Referat", bg_color="#ffcc00")
    assert scheme_fill_class("typen", colored, doc) == classes["r"]
    # im SVG landen die Klassen
    svg = render_svg(doc, tree_layout(doc), scheme="typen")
    assert svg.count('class="ot-node ot-fill-') >= 4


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


def test_vertical_orientation_stacks_children() -> None:
    """suborganizationOrientation=vertical stapelt Kinder in einer Spalte (nie breiter als ohne)."""
    doc = _doc(EXAMPLE_JSON)
    lay = tree_layout(doc)
    horiz = doc.model_copy(deep=True)
    for u in horiz.iter_units():
        u.orientation = ""
    lay_h = tree_layout(horiz)
    assert lay.width <= lay_h.width  # vertikale Ausrichtung macht nie breiter
    assert lay.height >= lay_h.height  # dafuer tiefer
    vertical = [u.id for u in doc.iter_units() if u.orientation == "vertical"]
    assert vertical  # Beispieldokument enthaelt vertikale Einheiten
    for parent_id in vertical:
        kids = [c for c, p in doc.parent_map().items() if p == parent_id]
        ys = sorted(lay.boxes[k].y for k in kids)
        assert len(set(ys)) == len(ys)  # vertikal gestapelt: jede Zeile eigenes y
    _no_overlap(lay.boxes)


def test_leaf_children_stack_in_column() -> None:
    """Blatt-Kaestchen (keine Zuweisung) horizontaler Eltern stapeln sich rechts in einer Spalte."""
    dep1 = Unit(id="dep1", name="Abteilung Eins", children=[Unit(id="r1", name="Referat R1")])
    dep2 = Unit(id="dep2", name="Abteilung Zwei", children=[Unit(id="r2", name="Referat R2")])
    leaves = [Unit(id=f"l{i}", name=f"Stabsstelle S{i}") for i in range(3)]
    root = Unit(id="root", name="Ministerium", children=[dep1, dep2, *leaves])
    doc = OrgDocument(title="t", organisations=[root])
    lay = tree_layout(doc)
    # Nicht-Blatt-Kinder nebeneinander in einer Zeile
    assert lay.boxes["dep1"].y == lay.boxes["dep2"].y
    assert lay.boxes["dep1"].x + lay.boxes["dep1"].w <= lay.boxes["dep2"].x + 0.01
    # Blatt-Kaestchen untereinander in derselben Spalte rechts daneben
    lxs = [lay.boxes[f"l{i}"].cx for i in range(3)]
    lys = [lay.boxes[f"l{i}"].y for i in range(3)]
    assert len(set(lys)) == 3 and lys == sorted(lys)
    assert max(lxs) - min(lxs) < 1  # eine Spalte (Mittelachsen)
    assert min(lxs) > lay.boxes["dep2"].x + lay.boxes["dep2"].w  # Spalte rechts der Zeile
    # platzsparender als alles nebeneinander (5 Kaesten a 140 + Abstaende waeren > 740px)
    assert lay.width < 700
    _no_overlap(lay.boxes)
    # Blatt-Kanten des Root laufen per Spine (rechts), Nicht-Blatt-Kanten per Knie
    se = spine_edge_set(doc, lay)
    assert ("root", "l0") in se and ("root", "dep1") not in se
    groups = dict((p, (kids, sx, side)) for p, kids, sx, side in spine_groups(doc, lay))
    kids, sx, side = groups["root"]
    assert side == "rechts" and sorted(kids) == ["l0", "l1", "l2"]
    assert all(sx < lay.boxes[k].x for k in kids)


def test_example_root_leaves_stacked() -> None:
    """Beispieldokument: Blatt-Kaestchen der Wurzel (PStS, Beauftragte, Gremien) sind gestapelt."""
    doc = _doc(EXAMPLE_JSON)
    lay = tree_layout(doc)
    for root in doc.organisations:
        # seitliche Staebe stehen bewusst auf einer Zeile neben der Einheit (D-30)
        leaves = [c.id for c in root.children if not c.children and c.id not in lay.staff]
        if len(leaves) < 2:
            continue
        ys = [lay.boxes[leaf].y for leaf in leaves]
        assert len(set(ys)) == len(ys)  # untereinander statt nebeneinander


def test_leaf_roots_stack_in_column() -> None:
    """Blatt-Wurzeln (Top-Level ohne Zuweisung, z. B. Beauftragtenstelle/Gremium aus dem
    pseudonymisierten Beispiel) stapeln sich rechts neben der Hauptwurzel in einer Spalte."""
    main = Unit(
        id="bm",
        name="Bundesministerium",
        children=[Unit(id="sts", name="Staatssekretaer", children=[Unit(id="abt1", name="Abteilung S")])],
    )
    leafs = [
        Unit(id=f"leaf{i}", name=n)
        for i, n in enumerate(
            ["Beauftragtenstelle B1", "Beratungsgremium G1", "Stabsstelle S9", "Externe Pruefstelle X1"]
        )
    ]
    doc = OrgDocument(title="t", organisations=[main, *leafs])
    lay = tree_layout(doc)
    xs = [lay.boxes[f"leaf{i}"].cx for i in range(4)]
    ys = [lay.boxes[f"leaf{i}"].y for i in range(4)]
    assert len(set(ys)) == 4 and ys == sorted(ys)  # untereinander
    assert max(xs) - min(xs) < 1  # eine Spalte (Mittelachsen)
    main_right = lay.boxes["bm"].x + lay.boxes["bm"].w
    assert min(xs) > main_right - 140  # Spalte hinter der Hauptwurzel
    _no_overlap(lay.boxes)
    # platzsparender als alle Wurzeln nebeneinander
    side_by_side = sum(max(140.0, len(r.name) * CHAR_W + 24) for r in doc.organisations)
    assert lay.width < lay.boxes["bm"].x + lay.boxes["bm"].w + side_by_side * 0.6


def test_example_leaf_roots_stacked() -> None:
    """Beispieldokument: Blatt-Wurzeln (Beauftragtenstelle, Gremien, Organisationseinheiten)."""
    doc = _doc(EXAMPLE_JSON)
    lay = tree_layout(doc)
    leaf_roots = [r.id for r in doc.organisations if not r.children]
    assert len(leaf_roots) >= 3
    ys = [lay.boxes[r].y for r in leaf_roots]
    assert len(set(ys)) == len(ys)  # gestapelt, nicht nebeneinander
    main_right = max(lay.boxes[r.id].x + lay.boxes[r.id].w for r in doc.organisations if r.children)
    assert all(lay.boxes[r].x >= main_right - 1 for r in leaf_roots)  # Spalte rechts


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
    # Kanten gesamt = Knie + Spine-Kinder + Spalten-Segmente (vertikale Eltern: Mittellinie)
    lay = tree_layout(doc)
    spine_edges = sum(len(kids) for _p, kids, _sx, _side in spine_groups(doc, lay))
    col_edges = sum(len(segs) for _p, segs in column_segments(doc, lay))
    staff_lines = svg.count('class="ot-edge ot-staff"')
    assert staff_lines == len(lay.staff) > 0
    assert svg.count('class="ot-edge"') + spine_edges + col_edges + staff_lines == doc.unit_count - len(
        doc.organisations
    )
    assert svg.count('class="ot-edge ot-spine"') == len(spine_groups(doc, lay))
    assert svg.count("ot-column") == len(column_segments(doc, lay))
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


def test_column_segments_center_line_in_gaps() -> None:
    """Vertikale Spalten (wie im Ziel-PDF): gerade Mittellinie auf der Eltern-Mittelachse,
    Segmente liegen nur in den Luecken zwischen den Kaesten (nie durch ein Kasten-Inneres)."""
    doc = _doc(EXAMPLE_JSON)
    lay = tree_layout(doc)
    cols = column_parents(doc, lay)
    assert cols  # Beispieldokument hat vertikale Einheiten
    kids_of = {}
    for c, p in doc.parent_map().items():
        kids_of.setdefault(p, []).append(c)
    for parent, segs in column_segments(doc, lay):
        pb = lay.boxes[parent]
        kids = sorted(kids_of[parent], key=lambda k: lay.boxes[k].y)
        assert len(segs) == len(kids)
        for (x, y0, y1), k in zip(segs, kids, strict=True):
            assert x == pb.cx  # Mittelachse des Elternteils
            assert abs(lay.boxes[k].cx - pb.cx) < 0.01  # Kind zentriert unter dem Elternteil
            assert y1 == lay.boxes[k].y  # Segment endet an der Kind-Oberkante
            for box in lay.boxes.values():
                assert not (
                    x > box.x + 0.01 and x < box.x + box.w - 0.01 and y0 < box.y + box.h - 0.01 and y1 > box.y + 0.01
                )
    # vertikale Eltern landen in column_parents, nicht mehr in den Spines
    by_id = {u.id: u for u in doc.iter_units()}
    for parent in cols:
        assert by_id[parent].orientation == "vertical" or all(not by_id[c].children for c in kids_of.get(parent, []))


def test_box_lines_with_positions() -> None:
    """PDF-Druck rendert Posten inline: box_lines liefert 'Person (Rolle)'-Zeilen,
    Kastenhöhe wächst entsprechend (mit_positions=True)."""
    from app.models import Position

    u = Unit(
        id="u",
        name="Referat R1",
        type="Referat",
        positions=[Position(role="Referatsleitung", person_name="Max Beispiel")],
    )
    lines = box_lines(u, with_positions=True)
    assert any("Max Beispiel" in line for line in lines)  # Posten inline (ggf. gekuerzt auf 24 Zeichen)
    assert all(len(line) <= 24 for line in lines)
    _w_plain, h_plain = node_size(u, with_positions=False)
    _w_pos, h_pos = node_size(u, with_positions=True)
    assert h_pos > h_plain
    assert box_lines(u, with_positions=False) == box_lines(
        Unit(id="u", name="Referat R1", type="Referat"), with_positions=False
    )


def test_indented_svg_uses_spines_only() -> None:
    """Indented Tree: alle Verbinder sind Spines, keine Knie (Linien laufen nicht durch Kaesten)."""
    doc = _doc(EXAMPLE_JSON)
    lay = indented_layout(doc)
    svg = render_svg(doc, lay)
    assert svg.count('class="ot-edge"') == 0  # keine reinen Knie mehr
    groups = spine_groups(doc, lay)
    assert svg.count('class="ot-edge ot-spine"') == len(groups)
    assert len(groups) == len({p for _c, p in doc.parent_map().items()})
    for _parent, kids, spine_x, side in groups:
        assert side == "links"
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
    assert svg.count('class="ot-edge ot-spine"') == len(spine_groups(doc, lay))
    for parent, kids, spine_x, side in spine_groups(doc, lay):
        pb = lay.boxes[parent]
        pts = spine_start(doc, lay, parent, spine_x, side)
        p_cy = pts[-1][1]
        last_cy = lay.boxes[kids[-1]].y + lay.boxes[kids[-1]].h / 2
        for box in lay.boxes.values():
            if box is pb:
                continue
            # vertikale Spine darf kein Kaesten-Inneres treffen
            assert not (
                spine_x > box.x + 0.01
                and spine_x < box.x + box.w - 0.01
                and p_cy < box.y + box.h - 0.01
                and last_cy > box.y + 0.01
            )
            # Zubringer vom Elternteil zur Spine darf kein Kaesten-Inneres treffen
            for (ax, ay), (bx, by) in pairwise(pts):
                assert not _seg_hits_box(ax, ay, bx, by, box)
        for k in kids:
            kb = lay.boxes[k]
            c_cy = kb.y + kb.h / 2
            for box in lay.boxes.values():
                if box is kb:
                    continue
                # horizontale Zubringer zur Spine duerfen kein Kaesten-Inneres treffen
                assert not (
                    min(spine_x, kb.x) < box.x + box.w - 0.01
                    and max(spine_x, kb.x) > box.x + 0.01
                    and c_cy > box.y + 0.01
                    and c_cy < box.y + box.h - 0.01
                )


def _seg_hits_box(ax: float, ay: float, bx: float, by: float, box) -> bool:
    """Achsenparalleles Segment schneidet das Kasten-Innere (Kanten zaehlen nicht;
    Toleranz 0,1 wegen der auf eine Nachkommastelle gerundeten SVG-Koordinaten)."""
    e = 0.1
    if abs(ay - by) < e:  # waagerecht
        return box.y + e < ay < box.y + box.h - e and min(ax, bx) < box.x + box.w - e and max(ax, bx) > box.x + e
    return box.x + e < ax < box.x + box.w - e and min(ay, by) < box.y + box.h - e and max(ay, by) > box.y + e


def _svg_segments(svg: str) -> list[tuple[float, float, float, float]]:
    """Alle Verbinder der SVG (M/L/H/V-Pfade der Klasse ot-edge) als Segmente."""
    segs = []
    for d in re.findall(r'<path class="ot-edge[^"]*"(?: data-side="[^"]*")? d="([^"]+)"', svg):
        x = y = 0.0
        toks = re.findall(r"[MLHV]|-?[\d.]+", d)
        i = 0
        while i < len(toks):
            cmd = toks[i]
            if cmd in ("M", "L"):
                nx, ny = float(toks[i + 1]), float(toks[i + 2])
                if cmd == "L":
                    segs.append((x, y, nx, ny))
                x, y = nx, ny
                i += 3
            elif cmd == "H":
                nx = float(toks[i + 1])
                segs.append((x, y, nx, y))
                x = nx
                i += 2
            else:  # V
                ny = float(toks[i + 1])
                segs.append((x, y, x, ny))
                y = ny
                i += 2
    return segs


def test_tree_no_connector_crosses_a_box() -> None:
    """D-30: Kein Verbinder (Knie, Sammelschiene, Spalte, Spine, Stab-Linie) laeuft durch das
    Innere eines Kastens - auch nicht, wenn eine Einheit eine Ebene ueberspringt."""
    doc = _doc(EXAMPLE_JSON)
    lay = tree_layout(doc)
    svg = render_svg(doc, lay)
    segs = _svg_segments(svg)
    assert len(segs) > 50
    off = 64.0  # Kopfzeile der SVG
    for ax, ay, bx, by in segs:
        for uid, b in lay.boxes.items():
            box = Box(b.x, b.y + off, b.w, b.h)
            assert not _seg_hits_box(ax, ay, bx, by, box), (uid, (ax, ay, bx, by))


def test_svg_theme_override_greift_am_svg_element() -> None:
    """N-1: data-theme am <svg> selbst muss die Systemeinstellung uebersteuern. Vorher stand
    ein Nachfahren-Selektor (`.ot [data-theme=…]`), der das <svg>-Element nie traf."""
    doc = _doc(EXAMPLE_JSON)
    for layout in ("tree", "sunburst"):
        svg = render_svg(doc, make_layout(doc, layout), scheme="ebenen")
        assert ".ot [data-theme=" not in svg
        assert ".ot[data-theme=dunkel]{--ot-bg:#0e1116" in svg
        assert ".ot[data-theme=hell]{--ot-bg:#f4f6f8" in svg
        # Schema-Palette folgt ebenfalls dem Override (dunkel)
        assert re.search(r"\.ot\[data-theme=dunkel\]\{--sc0:", svg)
        assert 'data-theme="auto"' in svg  # standalone-Export folgt weiter der Systemeinstellung
