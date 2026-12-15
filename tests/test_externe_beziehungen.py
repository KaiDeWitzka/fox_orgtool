"""Beziehungen zu Organisationen ausserhalb des Dokuments ueberstehen JSON- und TTL-Export (D-96).

Regression (Kai, 2026-12-15, „Ja bitte fixen“): Der JSON-Export liess ``fromLabel``/``toLabel``
weg, der TTL-Export liess solche Beziehungen ganz weg. Beispiel: Rechtsaufsicht durch den Kreis
in ``examples/kommune-beispiel.json``.
"""

import json
from pathlib import Path

from app.models import OrgDocument, Relation
from app.parsers import parse_document
from app.writer import serialize

ROOT = Path(__file__).resolve().parents[1]


def _kommune() -> OrgDocument:
    return parse_document("k.json", (ROOT / "examples/kommune-beispiel.json").read_bytes())


def _extern(doc: OrgDocument) -> list[tuple[str, str, str, str, str]]:
    return sorted(
        (r.kind, r.source, r.target, r.source_label, r.target_label)
        for r in doc.relations
        if r.origin == "explizit" and (r.source_label or r.target_label)
    )


ERWARTET = [("rechtsaufsicht", "kreis", "stadt", "Beispielkreis (Kommunalaufsicht)", "")]


def test_json_export_behaelt_namen_der_externen_organisation() -> None:
    doc = _kommune()
    assert _extern(doc) == ERWARTET
    data = json.loads(serialize(doc, "json"))
    rel = [r for r in data["relations"] if r["from"] == "kreis"]
    assert rel == [
        {
            "type": "rechtsaufsicht",
            "from": "kreis",
            "to": "stadt",
            "origin": "explizit",
            "fromLabel": "Beispielkreis (Kommunalaufsicht)",
        }
    ]
    assert _extern(parse_document("k2.json", serialize(doc, "json"))) == ERWARTET


def test_ttl_export_behaelt_beziehung_zur_externen_organisation() -> None:
    back = parse_document("k.ttl", serialize(_kommune(), "ttl"))
    assert _extern(back) == ERWARTET
    assert back.find("kreis") is None  # bleibt eine Organisation ausserhalb, keine Einheit


def test_externe_organisation_auf_beiden_seiten_und_ohne_namen() -> None:
    """Auch ``to`` extern, und eine externe ID ohne Namen geht nicht verloren."""
    doc = _kommune()
    root = doc.organisations[0].id
    doc.relations.append(Relation(kind="fachaufsicht", source=root, target="land", target_label="Land Beispiel"))
    doc.relations.append(Relation(kind="dienstaufsicht", source="bezirk", target=root))
    for fmt, name in (("json", "x.json"), ("ttl", "x.ttl")):
        back = parse_document(name, serialize(doc, fmt))
        got = {(r.kind, r.source, r.target, r.source_label, r.target_label) for r in back.relations}
        assert ("fachaufsicht", root, "land", "", "Land Beispiel") in got, fmt
        # ohne Namen: JSON bleibt leer, TTL liest die ID als Namen (lokaler Name der Ressource)
        assert ("dienstaufsicht", "bezirk", root, "" if fmt == "json" else "bezirk", "") in got, fmt


def test_externe_id_trifft_keine_einheit_im_ttl() -> None:
    """Ergibt die externe ID denselben TTL-Kurznamen wie eine Einheit (``ABT`` und ``abt``), bleibt
    sie nach dem Einlesen extern: eigene ID, ihr Name, kein Treffer auf die Einheit."""
    doc = _kommune()
    unit = doc.organisations[0].children[0]
    doc.relations = [Relation(kind="rechtsaufsicht", source=unit.id.upper(), source_label="Extern", target=unit.id)]
    back = parse_document("y.ttl", serialize(doc, "ttl"))
    [r] = [r for r in back.relations if r.origin == "explizit"]
    assert (r.source_label, r.target) == ("Extern", unit.id)
    assert back.find(r.source) is None and r.source != unit.id


def test_kurznamen_externer_ids_unabhaengig_von_der_reihenfolge() -> None:
    """Advisor W50: eine schon gueltige externe ID (``land``) behaelt ihren Kurznamen, auch wenn
    eine kollidierende (``Land``) vorher steht; beide bleiben verschieden."""
    doc = _kommune()
    root = doc.organisations[0].id
    doc.relations = [
        Relation(kind="fachaufsicht", source="Land", source_label="Gross", target=root),
        Relation(kind="rechtsaufsicht", source="land", source_label="Klein", target=root),
        Relation(kind="dienstaufsicht", source="Land A", source_label="Mit Leer", target=root),
        Relation(kind="betreut", source="land-a", source_label="Mit Strich", target=root),
    ]
    back = parse_document("z.ttl", serialize(doc, "ttl"))
    got = {r.source_label: r.source for r in back.relations if r.source_label}
    assert got["Klein"] == "land" and got["Mit Strich"] == "land-a"
    assert len(set(got.values())) == 4


def test_gleiche_externe_id_mit_zwei_namen_erster_gewinnt_im_ttl() -> None:
    doc = _kommune()
    root = doc.organisations[0].id
    doc.relations = [
        Relation(kind="fachaufsicht", source="land", source_label="Land A", target=root),
        Relation(kind="rechtsaufsicht", source="land", source_label="Land B", target=root),
    ]
    back = parse_document("z.ttl", serialize(doc, "ttl"))
    assert {r.source_label for r in back.relations if r.source == "land"} == {"Land A"}
    j = parse_document("z.json", serialize(doc, "json"))
    assert {r.source_label for r in j.relations if r.source == "land"} == {"Land A", "Land B"}
