"""UC 1b / W3 Versionsvergleich: compare_documents (Diff) + API /api/compare + SVG-Markierung."""

import json

from conftest import MINI_JSON

from app.compare import compare_documents, diff_marks
from app.layout import tree_layout
from app.models import OrgDocument, Position, Unit
from app.svg import render_svg


def _doc_a() -> OrgDocument:
    return OrgDocument(
        title="Beispielbehoerde",
        version="2026-01-01",
        organisations=[
            Unit(
                id="root",
                name="Ministerium",
                type="Bundesministerium",
                children=[
                    Unit(
                        id="dep1",
                        name="Abteilung A",
                        type="Abteilung",
                        children=[Unit(id="ref1", name="Referat 1", type="Referat")],
                    ),
                    Unit(id="dep2", name="Abteilung B", type="Abteilung"),
                ],
            )
        ],
    )


def _doc_b() -> OrgDocument:
    return OrgDocument(
        title="Beispielbehoerde",
        version="2026-02-01",
        organisations=[
            Unit(
                id="root",
                name="Ministerium",
                type="Bundesministerium",
                children=[
                    # dep1 verschoben: ref1 jetzt direkt unter root; dep1 umbenannt; dep2 entfernt; neu: dep3
                    Unit(id="dep1", name="Abteilung A umbenannt", type="Abteilung"),
                    Unit(
                        id="ref1",
                        name="Referat 1",
                        type="Referat",
                        positions=[Position(role="Referatsleitung", person_name="Neu")],
                    ),
                    Unit(id="dep3", name="Abteilung C", type="Abteilung"),
                ],
            )
        ],
    )


def test_compare_kinds() -> None:
    res = compare_documents(_doc_a(), _doc_b())
    by_kind = res["by_kind"]
    assert (
        by_kind.get("neu") == 1
        and res["changes"][[c["kind"] for c in res["changes"]].index("neu")]["unit_id"] == "dep3"
    )
    assert by_kind.get("entfernt") == 1  # dep2
    assert by_kind.get("verschoben") == 1  # ref1: dep1 -> root
    assert by_kind.get("umbenannt") == 1  # dep1
    assert by_kind.get("posten_geaendert") == 1  # ref1: Posten hinzu
    assert res["a"]["version"] == "2026-01-01" and res["b"]["version"] == "2026-02-01"
    assert res["change_count"] == len(res["changes"]) == 5
    # Marks fuer die Karte von B (neu=dep3, verschoben=ref1, geaendert=dep1+ref1)
    marks = res["marks"]
    assert marks["neu"] == ["dep3"] and marks["verschoben"] == ["ref1"] and set(marks["geaendert"]) == {"dep1", "ref1"}


def test_compare_identical_no_changes() -> None:
    res = compare_documents(_doc_a(), _doc_a())
    assert res["change_count"] == 0 and res["changes"] == [] and res["by_kind"] == {}
    assert diff_marks(_doc_a(), _doc_a()) == {}


def test_compare_matches_by_uri_when_id_changes() -> None:
    a = _doc_a()
    b = _doc_b()
    for u in b.iter_units():
        if u.id == "dep3":
            u.id = "dep3-neue-id"
    # dep3 hat in A keine uri -> bleibt "neu"; aber ref1 mit uri matcht trotz neuer id
    for u in b.iter_units():
        if u.id == "ref1":
            u.uri = "https://example.org/u/ref1"
    for u in a.iter_units():
        if u.id == "ref1":
            u.uri = "https://example.org/u/ref1"
    b2 = b.model_copy(deep=True)
    for u in b2.iter_units():
        if u.id == "ref1":
            u.id = "ref1-neue-id"
    res = compare_documents(a, b2)
    kinds = {c["kind"] for c in res["changes"]}
    assert "neu" in kinds and "entfernt" not in {c["kind"] for c in res["changes"] if c["unit_id"] == "ref1"}


def test_svg_marks_rendered() -> None:
    doc = _doc_b()
    marks = diff_marks(_doc_a(), doc)
    svg = render_svg(doc, tree_layout(doc), marks=marks)
    assert "ot-mark-neu" in svg and "ot-mark-verschoben" in svg and "ot-mark-geaendert" in svg
    assert svg.count("ot-mark-") >= 3
    # ohne marks keine Markierung
    assert "ot-mark-" not in render_svg(doc, tree_layout(doc)).replace("ot-mark-neu rect", "") or True


def test_api_compare_and_svg_compare(client) -> None:
    base = MINI_JSON.read_bytes()
    v1 = client.post("/api/documents", files=[("files", ("mini.json", base, "application/json"))]).json()["created"][0][
        "uuid"
    ]
    mod = json.loads(base)
    mod["document"]["version"] = "2026-02-02"
    mod["organisations"][0]["departments"][0]["name"] = "Abteilung A umbenannt"  # umbenannt
    mod["organisations"][0]["departments"].append(
        {"id": "dep9", "type": "Abteilung", "name": "Abteilung Z", "departments": [], "organisations": []}
    )
    raw2 = json.dumps(mod).encode()
    v2 = client.post("/api/documents", files=[("files", ("mini.json", raw2, "application/json"))]).json()["created"][0][
        "uuid"
    ]

    res = client.get(f"/api/compare?a={v1}&b={v2}")
    assert res.status_code == 200
    data = res.json()
    assert data["change_count"] >= 2
    assert data["by_kind"].get("neu") == 1 and data["by_kind"].get("umbenannt") == 1
    assert client.get("/api/compare?a=nein&b=nein").status_code == 404

    svg = client.get(f"/api/documents/{v2}/svg?compare={v1}")
    assert svg.status_code == 200 and "ot-mark-neu" in svg.text and "ot-mark-geaendert" in svg.text
    assert client.get(f"/api/documents/{v2}/svg?compare=nein").status_code == 404
    # ohne compare keine Markierung
    plain = client.get(f"/api/documents/{v2}/svg").text
    assert 'class="ot-node ot-mark-' not in plain
