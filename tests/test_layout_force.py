"""W24 (D-68): Physik-Layout 'force' (Fruchterman-Reingold, deterministisch) + Drag-Markup."""

from pathlib import Path

from conftest import MINI_JSON

from app.layout import force_layout, make_layout
from app.parsers import parse_document
from app.pdf import render_pdf
from app.svg import render_svg

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "organigramm-beispiel.json"


def _doc(path=MINI_JSON):
    return parse_document(path.name, path.read_bytes())


def test_force_deterministisch_und_vollstaendig() -> None:
    doc = _doc(EXAMPLE)
    l1 = force_layout(doc)
    l2 = force_layout(doc)
    assert l1.kind == "force"
    assert [(n.unit_id, n.x, n.y) for n in l1.nodes] == [(n.unit_id, n.x, n.y) for n in l2.nodes]
    assert {n.unit_id for n in l1.nodes} == {u.id for u in doc.iter_units()}
    parents = {c.id: u.id for u in doc.iter_units() for c in u.children}
    assert set(l1.edges) == {(p, c) for c, p in parents.items()}


def test_force_benachbarte_bleiben_verbunden_svg_und_pdf(client) -> None:
    resp = client.post(
        "/api/documents", files=[("files", (MINI_JSON.name, MINI_JSON.read_bytes(), "application/json"))]
    )
    assert resp.status_code == 201
    uuid = client.get("/api/documents").json()["documents"][0]["uuid"]
    svg = client.get(f"/api/documents/{uuid}/svg?layout=force")
    assert svg.status_code == 200
    assert 'data-kind="force"' in svg.text
    # Drag&Drop-Markup: Kanten tragen data-from/data-to, Knoten sind ot-node
    assert svg.text.count('line class="ot-edge" data-from=') == 2  # root->dep1, dep1->ref1
    assert svg.text.count('role="button"') == 3
    pdf = client.get(f"/api/documents/{uuid}/pdf?layout=force")
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    assert client.get(f"/api/documents/{uuid}/svg?layout=zzz").status_code == 400


def test_force_svg_und_pdf_grosses_beispiel() -> None:
    doc = _doc(EXAMPLE)
    lay = make_layout(doc, "force")
    assert isinstance(lay, type(make_layout(doc, "radial")))
    svg = render_svg(doc, lay)
    assert 'data-kind="force"' in svg
    pdf = render_pdf(doc, layout="force")
    assert pdf[:5] == b"%PDF-"


def test_treemap_farbschema_faerbt_eltern_kasten() -> None:
    """W24-Bugfix: Bei Farbschema blieb der Treemap-Eltern-Kasten grau (CSS-Regel fehlte)."""
    doc = _doc(EXAMPLE)
    lay = make_layout(doc, "treemap")
    css = render_svg(doc, lay, scheme="typen")
    assert ".ot-tm-parent{fill:var(--sc" in css  # Eltern-Kasten faerbt sich mit
    assert 'class="ot-node ot-fill-' in css  # Schema-Klasse auf den Knoten
    plain = render_svg(doc, lay, scheme="aus")
    assert ".ot-tm-parent{fill:var(--sc" in plain  # Regel ist im CSS immer drin


# --- W26 (D-70): Physik-Ansicht ueberarbeitet ------------------------------------------------

import math
import re

from app.layout import FORCE_LABEL_PX, est_text_width
from app.models import OrgDocument, Unit


def _label_box(n):
    w = est_text_width(n.label, FORCE_LABEL_PX)
    x0 = {"start": n.lx, "end": n.lx - w, "middle": n.lx - w / 2}[n.anchor]
    return (x0, n.ly - FORCE_LABEL_PX, x0 + w, n.ly + 3)


def test_force_keine_ueberlappenden_knoten() -> None:
    lay = force_layout(_doc(EXAMPLE))
    nodes = lay.nodes
    for i, a in enumerate(nodes):
        for b in nodes[i + 1 :]:
            assert math.hypot(a.x - b.x, a.y - b.y) >= a.r + b.r + 4, (a.unit_id, b.unit_id)


def test_force_freistehende_einheiten_bleiben_nah() -> None:
    """Vorher drueckte die reine Abstossung freistehende Wurzeln an den Rand der Flaeche."""
    doc = _doc(EXAMPLE)
    lay = force_layout(doc)
    pos = {n.unit_id: n for n in lay.nodes}
    main = (
        next(r for r in doc.organisations if r.is_main)
        if any(r.is_main for r in doc.organisations)
        else doc.organisations[0]
    )
    xs = [n.x for n in lay.nodes if n.unit_id in {u.id for u in main.iter_units()}]
    ys = [n.y for n in lay.nodes if n.unit_id in {u.id for u in main.iter_units()}]
    for r in doc.organisations:
        if r is main:
            continue
        n = pos[r.id]
        assert min(xs) - 150 <= n.x <= max(xs) + 150 and min(ys) - 150 <= n.y <= max(ys) + 150, r.id


def test_force_beschriftungen_ueberlappen_nicht_und_passen_in_die_flaeche() -> None:
    lay = force_layout(_doc(EXAMPLE))
    boxes = [_label_box(n) for n in lay.nodes]
    for i, a in enumerate(boxes):
        assert a[0] >= 0 and a[2] <= lay.width and a[1] >= 0 and a[3] <= lay.height
        for b in boxes[i + 1 :]:
            assert a[2] <= b[0] or a[0] >= b[2] or a[3] <= b[1] or a[1] >= b[3], (a, b)


def test_force_knoten_mit_eigenem_tooltip_und_akzent_fuer_die_wurzel() -> None:
    doc = _doc(EXAMPLE)
    svg = render_svg(doc, force_layout(doc))
    assert len(re.findall(r'<g class="ot-node[^"]*" data-id="[^"]+" data-root="1"', svg)) == 1
    assert "<title>Referat R1 (Referat)</title>" in svg
    assert ".ot .ot-node[data-root] circle{fill:var(--ot-accent)" in svg
    assert 'class="ot-rad-label ot-force-label"' in svg


def test_force_anbindung_gestrichelt() -> None:
    from app.models import Relation

    doc = OrgDocument(
        title="t",
        organisations=[
            Unit(id="r", name="Haus", is_main=True, children=[Unit(id="a", name="Abteilung")]),
            Unit(id="b", name="Beauftragte"),
        ],
        relations=[Relation(kind="angebunden", source="b", target="r")],
    )
    lay = force_layout(doc)
    assert lay.links == [("r", "b")]
    pos = {n.unit_id: n for n in lay.nodes}
    assert math.hypot(pos["r"].x - pos["b"].x, pos["r"].y - pos["b"].y) < 260  # nah am Ziel
    assert 'class="ot-edge ot-attach" data-from="r" data-to="b"' in render_svg(doc, lay)


def _flat(per: int) -> OrgDocument:
    kids = [
        Unit(id=f"a{i}", name=f"A{i}", children=[Unit(id=f"a{i}r{j}", name=f"R{j}") for j in range(per)])
        for i in range(10)
    ]
    return OrgDocument(title="t", organisations=[Unit(id="r", name="R", is_main=True, children=kids)])


def test_force_rechnet_nicht_alle_paare(monkeypatch) -> None:
    """Vorher alle Paare je Schritt (300 Einheiten 4,5 s); jetzt Raster nur in der Naehe.
    Deterministisch gezaehlt statt mit der Uhr (CI mit Coverage ist langsamer)."""
    import app.layout as lay_mod

    seen: list[int] = []
    real = lay_mod._force_sim

    def spy(*args, **kwargs):
        n = real(*args, **kwargs)
        seen.append(n)
        return n

    monkeypatch.setattr(lay_mod, "_force_sim", spy)
    lay = force_layout(_flat(29))
    n = len(lay.nodes)
    assert n == 301
    all_pairs = n * (n - 1) / 2 * lay_mod.FORCE_ITER
    assert seen and seen[0] < 0.35 * all_pairs, seen[0] / all_pairs


def test_force_leeres_dokument() -> None:
    lay = force_layout(OrgDocument(title="leer", organisations=[]))
    assert lay.kind == "force" and lay.nodes == []
