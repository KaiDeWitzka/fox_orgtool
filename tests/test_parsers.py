"""Parser-Tests: JSON + TTL des Organigramm-Tools, Paritaet der Beispiele, Fehlerfaelle."""

import json

import pytest
from conftest import EXAMPLE_JSON, EXAMPLE_TTL, MINI_JSON, MINI_TTL

from app.models import OrgDocument
from app.parsers import _natural_key, detect_format, parse_document


def test_children_sorted_by_code_naturally() -> None:
    """Reihenfolge der Untereinheiten: natuerlich nach Code (altName), z. B. R 1 < R 2 < R 10."""
    payload = {
        "document": {"title": "t", "version": "1"},
        "organisations": [
            {
                "id": "root",
                "name": "Root",
                "departments": [
                    {"id": "r10", "name": "Referat Zehn", "altName": "R 10"},
                    {"id": "r2", "name": "Referat Zwei", "altName": "R 2"},
                    {"id": "r1", "name": "Referat Eins", "altName": "R 1"},
                    {"id": "nocode", "name": "Stabsstelle"},
                ],
            }
        ],
    }
    doc = parse_document("t.json", json.dumps(payload).encode())
    root = doc.organisations[0]
    assert [c.id for c in root.children] == ["r1", "r2", "r10", "nocode"]
    assert _natural_key("DS I 2") < _natural_key("DS I 10") < _natural_key("DS II 1")


def test_example_docs_fully_sorted() -> None:
    """JSON und TTL: Kinder jeder Einheit sind nach Code natuerlich sortiert; Hauptwurzel zuerst."""
    for path in (EXAMPLE_JSON, EXAMPLE_TTL):
        doc = parse_document(path.name, path.read_bytes())
        assert doc.organisations[0].is_main

        def check(u: object) -> None:
            keys = [_natural_key(c.alt_name or c.name or c.uri or c.id) for c in u.children]
            assert keys == sorted(keys), f"Kinder von {u.id} nicht sortiert: {keys}"
            for c in u.children:
                check(c)

        for r in doc.organisations:
            check(r)


def test_orientation_inferred_when_missing() -> None:
    """Ohne Orientation im Quellformat (TTL): >=75 % Blatt-Kinder -> 'vertical' (Spalte wie
    im Ziel-PDF), sonst 'horizontal'."""
    import json as _json

    def mk(kid_leaves: int, kid_nonleaf: int) -> bytes:
        kids = [{"id": f"l{i}", "name": f"Referat {i}"} for i in range(kid_leaves)]
        kids += [
            {"id": f"n{i}", "name": f"Abteilung {i}", "departments": [{"id": f"n{i}x", "name": "R"}]}
            for i in range(kid_nonleaf)
        ]
        return _json.dumps(
            {"document": {"title": "t"}, "organisations": [{"id": "r", "name": "Root", "departments": kids}]}
        ).encode()

    doc_v = parse_document("t.json", mk(3, 1))  # 75 % Blaetter -> vertical
    assert doc_v.organisations[0].orientation == "vertical"
    doc_h = parse_document("t.json", mk(1, 2))  # 33 % -> horizontal
    assert doc_h.organisations[0].orientation == "horizontal"
    doc_one = parse_document("t.json", mk(1, 0))  # einzelnes Kind -> bleibt leer
    assert doc_one.organisations[0].orientation == ""


def test_detect_format() -> None:
    assert detect_format("a.json", b'{"x": 1}') == "json"
    assert detect_format("a.ttl", b"@prefix org: <http://www.w3.org/ns/org#> .") == "ttl"
    assert detect_format("a.txt", b'{"x": 1}') == "json"  # .txt mit JSON-Inhalt
    assert detect_format("a.txt", b"@prefix org: <http://www.w3.org/ns/org#> .") == "ttl"  # .txt mit TTL
    assert detect_format("a.rdf", b"@prefix x: <urn:x#> .") == "ttl"
    assert detect_format("a.jsonld", b"{}") == "json"


def test_parse_json_example() -> None:
    doc = parse_document(EXAMPLE_JSON.name, EXAMPLE_JSON.read_bytes())
    assert doc.source_format == "json"
    assert "Beispielbeh" in doc.title
    assert doc.version == "2026-08-15"
    assert doc.unit_count == 84
    assert doc.position_count == 100
    assert len(doc.organisations) == 5
    units = list(doc.iter_units())
    assert all(u.id for u in units)
    assert len(doc.parent_map()) == doc.unit_count - len(doc.organisations)
    positions = [p for u in units for p in u.positions]
    assert sum(p.is_vacant for p in positions) == 2  # zwei N.N.-Markierungen
    assert sum(p.is_deputy for p in positions) > 0


def test_parse_ttl_example() -> None:
    doc = parse_document(EXAMPLE_TTL.name, EXAMPLE_TTL.read_bytes())
    assert doc.source_format == "ttl"
    assert "Beispielbeh" in doc.title
    assert doc.unit_count > 50
    units = list(doc.iter_units())
    assert all(u.name for u in units)

    # kein Zyklus
    def walk(u: object, trail: frozenset[str]) -> None:
        assert u.id not in trail
        for c in u.children:
            walk(c, trail | {u.id})

    for r in doc.organisations:
        walk(r, frozenset())


def test_json_ttl_parity() -> None:
    """Beide Beispiel-Dateien beschreiben denselben Datensatz: TTL-URIs sind Teilmenge der JSON-URIs."""
    j = parse_document(EXAMPLE_JSON.name, EXAMPLE_JSON.read_bytes())
    t = parse_document(EXAMPLE_TTL.name, EXAMPLE_TTL.read_bytes())
    assert j.title == t.title
    ju = {u.uri for u in j.iter_units()}
    tu = {u.uri for u in t.iter_units()}
    jp = {p.uri for u in j.iter_units() for p in u.positions}
    tp = {p.uri for u in t.iter_units() for p in u.positions}
    assert tu <= ju
    assert tp <= jp
    assert len(tu) >= 70  # substanzielle Uebereinstimmung, nicht nur ein paar Knoten


def test_parse_mini_json_edge_cases() -> None:
    doc = parse_document(MINI_JSON.name, MINI_JSON.read_bytes())
    assert doc.unit_count == 3
    dep = doc.find("dep1")
    assert dep is not None
    assert len(dep.positions) == 2
    assert sum(p.is_vacant for p in dep.positions) == 1  # N.N.
    ref = doc.find("ref1")
    assert ref is not None
    assert ref.purpose == "Z1"
    assert ref.positions[0].is_deputy  # Stellvertretung
    assert doc.paper_size == "A3"


def test_parse_mini_ttl_dangling_parent() -> None:
    """org:unitOf auf unbekannte Einheit -> Einheit wird Wurzel (fehlende Elterndaten)."""
    doc = parse_document(MINI_TTL.name, MINI_TTL.read_bytes())
    assert doc.version == "2026-01-01"
    assert doc.unit_count == 4
    orphan = doc.find("organisation-orphan")
    assert orphan is not None
    root_ids = {r.id for r in doc.organisations}
    assert "organisation-orphan" in root_ids  # fehlender Elternteil -> eigene Wurzel
    dep = doc.find("organisation-dep1")
    assert dep is not None
    assert len(dep.positions) == 2
    assert sum(p.is_vacant for p in dep.positions) == 1  # bundorgs:Unbesetzt
    assert doc.find("organisation-ref1").positions[0].is_deputy


def test_parse_errors() -> None:
    with pytest.raises(ValueError, match="leer"):
        parse_document("leer.json", b"   ")
    with pytest.raises(ValueError, match="Ungueltiges JSON"):
        parse_document("kaputt.json", b"{{{ nicht json")
    with pytest.raises(ValueError, match="organisations"):
        parse_document("falsch.json", b'{"foo": 1}')
    with pytest.raises(ValueError, match="TTL"):
        parse_document("kaputt.ttl", b"@prefix org: <http://www.w3.org/ns/org#> .\norg:x a org:Foo ; ???")
    with pytest.raises(ValueError, match="Organogram"):
        parse_document("leer.ttl", b"@prefix org: <http://www.w3.org/ns/org#> .\norg:a org:knows org:b .")


def test_model_helpers() -> None:
    doc = parse_document(MINI_JSON.name, MINI_JSON.read_bytes())
    assert isinstance(doc, OrgDocument)
    assert doc.find("gibts-nicht") is None
    pm = doc.parent_map()
    assert pm == {"dep1": "root", "ref1": "dep1"}
