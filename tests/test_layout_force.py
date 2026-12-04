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
