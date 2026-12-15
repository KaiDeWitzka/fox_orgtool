"""Die Beispiele in docs/09-dateiformate.md sind genau das, was das Tool liest und schreibt (D-95).

Aendert sich ein Export, schlaegt dieser Test an und die Doku wird mitgezogen.
"""

import datetime as dt
import json
import re
from pathlib import Path

from rdflib import Graph
from rdflib.compare import isomorphic

from app.kiras import to_kiras
from app.parsers import parse_document
from app.writer import serialize

DOC = Path(__file__).resolve().parents[1] / "docs" / "09-dateiformate.md"
TAG = dt.datetime(2026, 12, 15, 9, 30, 0, tzinfo=dt.UTC)


def _bloecke(sprache: str) -> list[str]:
    return re.findall(rf"^```{sprache}\n(.*?)^```", DOC.read_text(encoding="utf-8"), flags=re.S | re.M)


def _beispiel():  # type: ignore[no-untyped-def]
    return parse_document("beispiel.json", _bloecke("json")[0].encode("utf-8"))


def test_json_beispiel_wird_gelesen_wie_beschrieben() -> None:
    doc = _beispiel()
    assert [(u.id, u.name, u.type) for u in doc.iter_units()] == [
        ("bm", "Beispielministerium", "Bundesministerium"),
        ("abt-z", "Zentralabteilung", "Abteilung"),
        ("ref-z1", "Personal", "Referat"),
        ("ref-z2", "Haushalt", "Referat"),
    ]
    assert doc.gvpl is not None and [t.unit for t in doc.gvpl.tasks] == ["ref-z1"]
    assert [(r.kind, r.source, r.target) for r in doc.relations if r.origin == "explizit"] == [
        ("betreut", "bm", "abt-z")
    ]
    assert doc.gvpl_issues == []


def test_ttl_beispiel_ist_der_export() -> None:
    """Das TTL in der Doku ist (bis auf Reihenfolge und Schreibweise) der Export des JSON-Beispiels."""
    doku = Graph().parse(data=_bloecke("turtle")[0], format="turtle")
    export = Graph().parse(data=serialize(_beispiel(), "ttl").decode("utf-8"), format="turtle")
    assert isomorphic(doku, export)


def test_kiras_beispiel_ist_der_export() -> None:
    doku = json.loads(_bloecke("json")[1])
    assert doku == json.loads(to_kiras(_beispiel(), TAG))


def test_ttl_beispiel_liest_sich_wie_json() -> None:
    a, b = _beispiel(), parse_document("b.ttl", _bloecke("turtle")[0].encode("utf-8"))
    assert [(u.id, u.name, u.alt_name, u.type, u.purpose) for u in a.iter_units()] == [
        (u.id, u.name, u.alt_name, u.type, u.purpose) for u in b.iter_units()
    ]
    assert a.gvpl == b.gvpl


def test_rundlauf_json_ttl_json_wie_beschrieben() -> None:
    """Abschnitt 7: Einheiten, Posten, Beziehungen und GVPL bleiben; Papier und Notiz fehlen in TTL."""
    a = _beispiel().model_copy(update={"note": "Notiz", "paper_size": "A3"})
    b = parse_document("b.ttl", serialize(a, "ttl"))
    assert [u.model_dump(exclude={"uri", "children", "positions", "layout_style"}) for u in a.iter_units()] == [
        u.model_dump(exclude={"uri", "children", "positions", "layout_style"}) for u in b.iter_units()
    ]
    assert [[(p.role, p.status, p.person_name, p.deputy) for p in u.positions] for u in a.iter_units()] == [
        [(p.role, p.status, p.person_name, p.deputy) for p in u.positions] for u in b.iter_units()
    ]
    assert a.relations == b.relations and a.gvpl == b.gvpl
    assert (b.note, b.paper_size) != ("Notiz", "A3")


def test_ttl_ohne_contains_und_nur_unitof() -> None:
    """Abschnitt 4.4: ohne bundorgs:contains wird die Einheit ohne Eltern Wurzel; org:unitOf genuegt."""
    ttl = """
@prefix org: <http://www.w3.org/ns/org#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
<https://example.org/e/a> a org:OrganizationalUnit ; rdfs:label "A" .
<https://example.org/e/b> a org:OrganizationalUnit ; rdfs:label "B" ; org:unitOf <https://example.org/e/a> .
"""
    doc = parse_document("x.ttl", ttl.encode("utf-8"))
    assert [r.name for r in doc.organisations] == ["A"]
    assert [c.name for c in doc.organisations[0].children] == ["B"]


def test_kiras_beispiel_einlesen_wie_beschrieben() -> None:
    """Abschnitt 5.4: Wurzel, Abteilung, Referate; Aufgaben der gleichnamigen Ebene haengen dort."""
    doc = parse_document("x.kiras.json", _bloecke("json")[1].encode("utf-8"))
    root = doc.organisations[0]
    assert (root.name, root.alt_name) == ("Beispielministerium", "BM")
    abt = root.children[0]
    assert (abt.name, abt.type, abt.id) == ("Zentralabteilung", "Abteilung", "k-a1")
    assert sorted((c.name, c.type) for c in abt.children) == [("Haushalt", "Referat"), ("Personal", "Referat")]


def test_json_beispiel_ist_der_export() -> None:
    """Advisor W49: auch das JSON-Beispiel ist genau der Export (departments, origin, Schluesselnamen)."""
    assert json.loads(serialize(_beispiel(), "json")) == json.loads(_bloecke("json")[0])


def test_verluste_wie_in_abschnitt_7() -> None:
    """Abschnitt 3 und 7: externe Organisationen an Beziehungen bleiben (D-96), IDs mit anderen
    Zeichen aendern sich in TTL."""
    data = json.loads(_bloecke("json")[0])
    data["organisations"][0]["organisations"][0]["id"] = "Abt_Z"
    data["relations"] = [
        {"type": "betreut", "from": "bm", "to": "Abt_Z"},
        {"type": "rechtsaufsicht", "from": "aufsicht", "fromLabel": "Beispielkreis", "to": "bm"},
    ]
    a = parse_document("a.json", json.dumps(data).encode("utf-8"))
    extern = [r for r in a.relations if r.source_label]
    assert [(r.kind, r.source_label) for r in extern] == [("rechtsaufsicht", "Beispielkreis")]
    j = parse_document("j.json", serialize(a, "json"))
    assert [(r.kind, r.source_label) for r in j.relations if r.source_label] == [("rechtsaufsicht", "Beispielkreis")]
    t = parse_document("t.ttl", serialize(a, "ttl"))
    assert sorted((r.kind, r.source, r.target, r.source_label) for r in t.relations if r.origin == "explizit") == [
        ("betreut", "bm", "abt-z", ""),
        ("rechtsaufsicht", "aufsicht", "bm", "Beispielkreis"),
    ]  # externe Beziehung bleibt (D-96), ID Abt_Z wird abt-z und der Verweis zieht mit


def test_kiras_ids_wie_in_5_4() -> None:
    doc = parse_document("x.kiras.json", _bloecke("json")[1].encode("utf-8"))
    abt = doc.organisations[0].children[0]
    assert sorted((c.id, c.name) for c in abt.children) == [("k-r3", "Personal"), ("k-r4", "Haushalt")]
    assert doc.version == "2026-12-15T093000Z" and doc.gvpl is not None and doc.gvpl.as_of == doc.version
