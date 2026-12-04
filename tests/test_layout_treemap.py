"""W23 (D-19): Treemap-Layout — Geometrie (Kinder innen, Fläche ∝ Blattzahl) + API/SVG/PDF."""

from pathlib import Path

from conftest import MINI_JSON

from app.layout import _leaf_count, make_layout, treemap_layout
from app.parsers import parse_document
from app.pdf import render_pdf
from app.svg import render_svg

FIXTURES = Path(__file__).parent / "fixtures"


def _doc() -> object:
    return parse_document(MINI_JSON.name, MINI_JSON.read_bytes())


def test_treemap_kind_und_alle_einheiten_mit_box() -> None:
    doc = _doc()
    lay = make_layout(doc, "treemap")
    assert lay.kind == "treemap"
    assert set(lay.boxes) == {u.id for u in doc.iter_units()}


def test_treemap_kinder_liegen_innen_und_flaeche_proportional_blattzahl() -> None:
    doc = _doc()
    lay = treemap_layout(doc)
    for unit in doc.iter_units():
        box = lay.boxes[unit.id]
        for c in unit.children:
            cb = lay.boxes[c.id]
            assert cb.x >= box.x and cb.y >= box.y
            assert cb.x + cb.w <= box.x + box.w + 1e-6
            assert cb.y + cb.h <= box.y + box.h + 1e-6
    root = lay.boxes["root"]
    dep = lay.boxes["dep1"]
    assert root.w * root.h >= dep.w * dep.h


def test_treemap_flaeche_proportional_zu_blattzahl() -> None:
    """Zwei Blaetter vs. eine Einheit mit zwei Blaettern -> Flaechenverhaeltnis 1:2."""
    import json

    raw = json.dumps(
        {
            "document": {"title": "TM", "version": "1"},
            "organisations": [
                {
                    "id": "root",
                    "isMainOrganisation": True,
                    "type": "Bundesministerium",
                    "name": "Root",
                    "departments": [
                        {"id": "a", "type": "Referat", "name": "A", "departments": [], "organisations": []},
                        {
                            "id": "b",
                            "type": "Abteilung",
                            "name": "B",
                            "departments": [],
                            "organisations": [
                                {"id": "b1", "type": "Referat", "name": "B1", "departments": [], "organisations": []},
                                {"id": "b2", "type": "Referat", "name": "B2", "departments": [], "organisations": []},
                            ],
                        },
                    ],
                    "organisations": [],
                }
            ],
        }
    ).encode()
    doc = parse_document("tm.json", raw)
    lay = treemap_layout(doc)
    a = lay.boxes["a"]
    b = lay.boxes["b"]
    # b hat 2 Blaetter, a nur 1 -> b doppelt so gross (Innenflaeche von root, Band/Padding konstant)
    assert abs(b.w * b.h - 2 * a.w * a.h) <= 0.05 * (b.w * b.h)
    for cid in ("b1", "b2"):
        cb = lay.boxes[cid]
        assert cb.x >= b.x and cb.y >= b.y
        assert cb.x + cb.w <= b.x + b.w + 1e-6 and cb.y + cb.h <= b.y + b.h + 1e-6


def test_treemap_squarify_quadratisch() -> None:
    """Gleiche Gewichte -> moeglichst quadratische Kacheln (Seitenverhaeltnis nahe 1)."""
    from app.layout import _squarify

    rects = _squarify([(f"u{i}", 1.0) for i in range(4)], 0.0, 0.0, 200.0, 200.0)
    assert len(rects) == 4
    for b in rects.values():
        ratio = max(b.w, b.h) / max(min(b.w, b.h), 1e-9)
        assert ratio <= 2.0  # 4 gleiche Kaesten in 200x200 -> je 100x100


def test_treemap_svg_und_pdf_ueber_api(client) -> None:
    resp = client.post(
        "/api/documents", files=[("files", (MINI_JSON.name, MINI_JSON.read_bytes(), "application/json"))]
    )
    assert resp.status_code == 201
    uuid = client.get("/api/documents").json()["documents"][0]["uuid"]
    svg = client.get(f"/api/documents/{uuid}/svg?layout=treemap")
    assert svg.status_code == 200
    assert 'data-kind="treemap"' in svg.text
    assert svg.text.count('role="button"') == 3  # alle Einheiten interaktiv
    assert "ot-tm-parent" in svg.text  # Eltern-Kasten als Hintergrund
    pdf = client.get(f"/api/documents/{uuid}/pdf?layout=treemap")
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    assert client.get(f"/api/documents/{uuid}/svg?layout=quatsch").status_code == 400


def test_treemap_grosses_beispiel_rendert(client) -> None:
    big = FIXTURES.parent.parent / "examples" / "organigramm-beispiel.json"
    doc = parse_document(big.name, big.read_bytes())
    lay = treemap_layout(doc)
    assert len(lay.boxes) == doc.unit_count
    svg = render_svg(doc, lay)
    assert 'data-kind="treemap"' in svg
    pdf = render_pdf(doc, layout="treemap")
    assert pdf[:5] == b"%PDF-"
    assert _leaf_count(doc.organisations[0]) > 1
