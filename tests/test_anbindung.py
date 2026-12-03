"""Anbindung freistehender Einheiten (D-61): Beziehung "angebunden" ohne Unterstellung.

Eine freistehende Einheit (Wurzel ohne Untereinheiten, z. B. Parlamentarische Staatssekretaere,
ein Gremium) wird im Baum seitlich neben ihrem Ziel gezeichnet und mit einer Linie verbunden.
Im Datenmodell bleibt sie Wurzel: Bericht, Kennzahlen und Ebenen aendern sich nicht.
"""

import json
from typing import Any

from app.layout import make_layout, staff_edges, tree_layout
from app.metrics import compute_metrics
from app.models import OrgDocument
from app.parsers import parse_document
from app.pdf import _paginate, render_pdf
from app.report import build_report
from app.svg import render_svg
from app.writer import serialize


def _data(relations: list[dict[str, str]], extra_roots: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {
        "document": {"title": "Anbindung"},
        "organisations": [
            {
                "id": "m",
                "type": "Bundesministerium",
                "name": "Bundesministerium für Beispiele",
                "isMainOrganisation": True,
                "organisations": [
                    {
                        "id": "s",
                        "type": "Staatssekretär",
                        "name": "Staatssekretär",
                        "organisations": [{"id": "a", "type": "Abteilung", "name": "Abteilung A", "altName": "A"}],
                    },
                    {"id": "st", "type": "Stabsstelle", "name": "Stab Planung"},
                ],
            },
            {"id": "p1", "type": "Parlamentarischer Staatssekretär", "name": "PStS Beispiel"},
            {"id": "p2", "type": "Parlamentarische Staatssekretärin", "name": "PStS Muster"},
            {"id": "g", "type": "Beratungsgremium", "name": "Gremium Beispiel"},
            *(extra_roots or []),
        ],
        "relations": relations,
    }


def _doc(relations: list[dict[str, str]], extra_roots: list[dict[str, Any]] | None = None) -> OrgDocument:
    return parse_document("a.json", json.dumps(_data(relations, extra_roots)).encode())


ANGEBUNDEN = [
    {"type": "angebunden", "from": "p1", "to": "m"},
    {"type": "angebunden", "from": "p2", "to": "m"},
    {"type": "angebunden", "from": "g", "to": "s"},
]


def test_anbindung_seitlich_neben_dem_ziel() -> None:
    doc = _doc(ANGEBUNDEN)
    assert doc.attached_map() == {"p1": "m", "p2": "m", "g": "s"}
    lay = tree_layout(doc)
    m, p1, p2, st = (lay.boxes[k] for k in ("m", "p1", "p2", "st"))
    assert p1.y == p2.y == m.y == st.y  # gleiche Zeile wie das Ziel
    assert m.x + m.w < p1.x < st.x  # rechts direkt daneben, Stab weiter aussen
    assert p2.x + p2.w < m.x  # links daneben
    assert lay.boxes["g"].y == lay.boxes["s"].y
    edges = {(pid, sid) for pid, sid, *_ in staff_edges(lay)}
    assert {("m", "p1"), ("m", "p2"), ("s", "g"), ("m", "st")} <= edges
    svg = render_svg(doc, make_layout(doc, "tree"))
    assert svg.count("ot-staff") >= 4


def test_keine_unterstellung_im_datenmodell() -> None:
    plain, attached = _doc([]), _doc(ANGEBUNDEN)
    assert sorted(r.id for r in attached.organisations) == ["g", "m", "p1", "p2"]  # alle bleiben Wurzeln
    assert attached.parent_map() == plain.parent_map()
    assert compute_metrics(attached) == compute_metrics(plain)
    kinds = [f.kind for f in build_report(attached).findings]
    assert "relation_art" not in kinds and "anbindung_nicht_gezeichnet" not in kinds
    # ohne Anbindung bleiben die freistehenden Einheiten in der Spalte rechts
    lay = tree_layout(plain)
    assert lay.boxes["p1"].x > lay.boxes["st"].x and "p1" not in lay.staff


def test_ungueltige_anbindungen_werden_nicht_gezeichnet_und_gemeldet() -> None:
    extra = [{"id": "k", "type": "Behörde", "name": "Behörde mit Kind", "organisations": [{"id": "k1", "name": "K1"}]}]
    rel = [
        {"type": "angebunden", "from": "a", "to": "m"},  # keine Wurzel (steht in der Linie)
        {"type": "angebunden", "from": "k", "to": "m"},  # Wurzel mit Untereinheiten
        {"type": "angebunden", "from": "m", "to": "p1"},  # Hauptorganisation
        {"type": "angebunden", "from": "p1", "to": "p2"},  # Kette: p2 haengt selbst an m
        {"type": "angebunden", "from": "p2", "to": "m"},
        {"type": "angebunden", "from": "g", "to": "g"},  # sich selbst
    ]
    doc = _doc(rel, extra)
    assert doc.attached_map() == {"p2": "m"}
    hints = sorted(f.unit_id for f in build_report(doc).findings if f.kind == "anbindung_nicht_gezeichnet")
    assert hints == ["a", "g", "k", "m", "p1"]
    assert tree_layout(doc).staff.get("p1") is None


def test_json_und_ttl_round_trip() -> None:
    doc = _doc(ANGEBUNDEN)
    for fmt in ("json", "ttl"):
        back = parse_document(f"x.{fmt}", serialize(doc, fmt))
        names = {u.id: u.name for u in back.iter_units()}
        got = sorted((names[s], names[t]) for s, t in back.attached_map().items())
        assert got == [
            ("Gremium Beispiel", "Staatssekretär"),
            ("PStS Beispiel", "Bundesministerium für Beispiele"),
            ("PStS Muster", "Bundesministerium für Beispiele"),
        ]


def test_pdf_haelt_anbindung_auf_der_seite_des_ziels() -> None:
    # grosser Baum: je Haupt-Wurzel eine Seite; die angebundene Einheit gehoert zur zweiten
    big = [{"id": f"r{i}", "type": "Referat", "name": f"Referat {i}"} for i in range(170)]
    data = _data(
        [{"type": "angebunden", "from": "p1", "to": "z"}],
        [{"id": "z", "type": "Bundesbehörde", "name": "Behörde Zwei", "organisations": big}],
    )
    doc = parse_document("b.json", json.dumps(data).encode())
    pages = _paginate(doc)
    page_of = {u.id: i for i, roots in enumerate(pages) for r in roots for u in r.iter_units()}
    assert page_of["p1"] == page_of["z"] == 1
    assert page_of["p2"] == page_of["g"] == 0
    assert render_pdf(doc).startswith(b"%PDF")


def _import_units() -> list[dict[str, Any]]:
    """Bestaetigter Vorschlag aus dem Pruefschritt (W13) mit Spalte "Angebunden an"."""
    base = {"confidence": "sicher", "reasons": [], "positions": [], "alt_name": ""}
    return [
        {**base, "key": "m", "name": "Ministerium", "type": "Bundesministerium", "parent": "", "main": True},
        {**base, "key": "a", "name": "Abteilung A", "type": "Abteilung", "parent": "m", "main": False},
        {**base, "key": "p", "name": "PStS Beispiel", "type": "Parlamentarischer Staatssekretär", "parent": ""},
        {**base, "key": "g", "name": "Gremium Beispiel", "type": "Beratungsgremium", "parent": "", "attached": ""},
    ]


def test_pruefschritt_speichert_anbindung() -> None:
    import pytest

    from app.pdfimport import build_document

    units = _import_units()
    units[2]["attached"] = "m"
    doc = build_document({"title": "T", "units": units})
    assert [(r.kind, r.source, r.target) for r in doc.relations] == [("angebunden", "p", "m")]
    assert doc.attached_map() == {"p": "m"}
    for fmt in ("json", "ttl"):
        back = parse_document(f"x.{fmt}", serialize(doc, fmt))
        assert {back.find(s).name: back.find(t).name for s, t in back.attached_map().items()} == {
            "PStS Beispiel": "Ministerium"
        }
    bad = _import_units()
    bad[1]["attached"] = "m"  # hat eine uebergeordnete Einheit
    with pytest.raises(ValueError, match="ohne übergeordnete"):
        build_document({"units": bad})
    bad = _import_units()
    bad[3]["attached"] = "fehlt"
    with pytest.raises(ValueError, match="Ziel fehlt"):
        build_document({"units": bad})
    bad = _import_units()
    bad[0]["attached"] = "p"  # Hauptorganisation
    with pytest.raises(ValueError, match="ohne übergeordnete"):
        build_document({"units": bad})


def test_api_speichern_mit_anbindung(client) -> None:
    from test_pdfimport import _code_pdf, _upload_pdf

    uid = _upload_pdf(client, _code_pdf())
    units = _import_units()
    units[2]["attached"] = "m"
    units[3]["attached"] = "m"
    resp = client.post(f"/api/import/pdf/{uid}/save", json={"format": "json", "title": "T", "units": units})
    assert resp.status_code == 201, resp.text
    new = resp.json()["created"][0]["uuid"]
    raw = client.get(f"/api/documents/{new}/file").content
    rel = json.loads(raw)["relations"]
    assert sorted((r["type"], r["to"]) for r in rel) == [("angebunden", "m"), ("angebunden", "m")]
    assert client.get(f"/api/documents/{new}/svg").text.count("ot-staff") == 2
