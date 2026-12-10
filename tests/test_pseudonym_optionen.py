"""Pseudonymisieren einstellbar (D-74): Vorlage fuer das Pseudonym und Klartext fuer Leitungsposten.

Fragen aus dem Test einer Kollegin: "Person 55" soll "pseudonymisiert" heissen koennen, und
Personen ab Abteilungsleiterebene sollen im Klartext bleiben koennen. Welche Ebene, entscheidet
das Haus; Default bleibt "alle pseudonymisieren".
"""

import json
from typing import Any

import pytest
from rdflib import Graph
from rdflib.namespace import ORG

from app.parsers import parse_document
from app.pseudonym import (
    DEFAULT_VORLAGE,
    check_vorlage,
    klartext_namen,
    options_for,
    pseudonymize_document,
    pseudonymize_raw,
    render_pseudo,
)
from app.writer import serialize


def _pos(role: str, name: str, **extra: str) -> dict[str, Any]:
    return {"positionType": role, "person": {"name": name}, **extra}


def _data() -> dict[str, Any]:
    return {
        "document": {"title": "Pseudo", "version": "2026-12-10"},
        "organisations": [
            {
                "id": "m",
                "type": "Bundesministerium",
                "name": "Bundesministerium für Beispiele",
                "isMainOrganisation": True,
                "positions": [
                    _pos("Bundesminister:in", "Mia Minister"),
                    _pos("Persönliche:r Referent:in", "Pia Referentin"),
                ],
                "organisations": [
                    {
                        "id": "st",
                        "type": "Stabsstelle",
                        "name": "Stab Leitung",
                        "positions": [_pos("Leitung", "Stefan Stab")],
                    },
                    {
                        "id": "s",
                        "type": "Staatssekretär",
                        "name": "Staatssekretär",
                        "positions": [_pos("Staatssekretär:in", "Sven Sekretaer")],
                        "organisations": [
                            {
                                "id": "a",
                                "type": "Abteilung",
                                "name": "Abteilung A",
                                "positions": [
                                    _pos("Abteilungsleitung", "Anna Abteilung", deputy="Udo Unter"),
                                    _pos("Ständige:r Vertreter:in", "Vera Vertreterin"),
                                    _pos("Sekretariat", "Sabine Sekretariat"),
                                ],
                                "contact": {"email": "anna.abteilung@example.org"},
                                "organisations": [
                                    {
                                        "id": "u",
                                        "type": "Unterabteilung",
                                        "name": "Unterabteilung A1",
                                        "positions": [_pos("Unterabteilungsleitung", "Udo Unter")],
                                        "organisations": [
                                            {
                                                "id": "r",
                                                "type": "Referat",
                                                "name": "Referat A11",
                                                "positions": [
                                                    _pos(
                                                        "Referatsleitung",
                                                        "Rita Referat",
                                                        remark="vertreten durch Anna Abteilung",
                                                    )
                                                ],
                                            }
                                        ],
                                    }
                                ],
                            }
                        ],
                    },
                ],
            }
        ],
    }


def _doc() -> Any:
    return parse_document("p.json", json.dumps(_data()).encode())


def _people(doc: Any) -> dict[str, str]:
    """Rolle (+ Einheit) -> angezeigter Name."""
    return {f"{u.id}:{p.role}": p.person_name for u in doc.iter_units() for p in u.positions}


# --- Vorlage ------------------------------------------------------------------------------------


def test_standard_bleibt_person_n() -> None:
    mapping: dict[str, str] = {}
    out = pseudonymize_document(_doc(), mapping)
    assert all(n.startswith("Person ") for n in _people(out).values())
    assert DEFAULT_VORLAGE == "Person {n}"


def test_vorlage_mit_nummer() -> None:
    """Regression: das Pseudonym war fest "Person N"."""
    mapping: dict[str, str] = {}
    doc = _doc()
    out = pseudonymize_document(doc, mapping, options_for(doc, "pseudonymisiert {n}"))
    names = set(_people(out).values())
    assert all(n.startswith("pseudonymisiert ") for n in names)
    assert len(names) == 9  # Udo Unter (Vertretung + eigener Posten) ist eine Person
    assert set(mapping.values()) == {f"Person {i}" for i in range(1, 10)}  # Mapping bleibt kanonisch


def test_vorlage_ohne_nummer_und_ttl_bleibt_getrennt() -> None:
    doc = _doc()
    mapping: dict[str, str] = {}
    opts = options_for(doc, "pseudonymisiert")
    out = pseudonymize_document(doc, mapping, opts)
    assert set(_people(out).values()) == {"pseudonymisiert"}
    ttl = serialize(doc, "ttl")
    pttl = pseudonymize_raw("p.ttl", ttl, mapping, opts)
    assert b"Anna Abteilung" not in pttl and b"anna-abteilung" not in pttl
    g = Graph()
    g.parse(data=pttl.decode(), format="turtle")
    holders = set(g.objects(None, ORG.heldBy))
    assert len(holders) == 9  # Personen-URIs bleiben nummeriert, nichts faellt zusammen


def test_vorlage_im_json_rohformat() -> None:
    mapping: dict[str, str] = {}
    doc = _doc()
    opts = options_for(doc, "Pseudonym {n}")
    pseudonymize_document(doc, mapping, opts)
    raw = pseudonymize_raw("p.json", json.dumps(_data()).encode(), mapping, opts)
    text = raw.decode()
    assert "Anna Abteilung" not in text and "anna.abteilung@" not in text
    assert f'"{render_pseudo(mapping["Anna Abteilung"], "Pseudonym {n}")}"' in text
    assert "pseudonym-" in text  # E-Mail-Slug folgt der Vorlage


@pytest.mark.parametrize(
    ("value", "ok"),
    [
        ("Person {n}", True),
        ("pseudonymisiert", True),
        ("NN-{n}", True),
        ("", False),
        ("   ", False),
        ("{n}", False),
        ("{n} {n}", False),
        ("Person {x}", False),
        ("<b>{n}</b>", False),
        ("x" * 41, False),
        (5, False),
    ],
)
def test_vorlage_pruefen(value: object, ok: bool) -> None:
    assert (check_vorlage(value) is None) is ok


def test_render_unbekannte_form_bleibt() -> None:
    assert render_pseudo("Person 3", "P-{n}") == "P-3"
    assert render_pseudo("Altform", "P-{n}") == "Altform"
    assert render_pseudo("Person 3", "<kaputt>") == "Person 3"


# --- Klartext ab Ebene --------------------------------------------------------------------------


def test_keine_ebene_ist_standard() -> None:
    assert klartext_namen(_doc(), "keine") == frozenset()
    assert klartext_namen(_doc(), "unbekannt") == frozenset()


@pytest.mark.parametrize(
    ("ebene", "erwartet"),
    [
        ("leitung", {"Mia Minister"}),
        ("sts", {"Mia Minister", "Sven Sekretaer"}),
        ("abteilung", {"Mia Minister", "Sven Sekretaer", "Anna Abteilung", "Udo Unter", "Vera Vertreterin"}),
        ("unterabteilung", {"Mia Minister", "Sven Sekretaer", "Anna Abteilung", "Udo Unter", "Vera Vertreterin"}),
    ],
)
def test_klartext_nur_leitungsposten(ebene: str, erwartet: set[str]) -> None:
    """Regression: vorher wurden immer alle Personen pseudonymisiert. Persoenliche Referentin,
    Sekretariat und Stabsleitung bleiben auch bei hoher Ebene pseudonymisiert."""
    assert klartext_namen(_doc(), ebene) == erwartet


def test_klartext_im_dokument_und_in_texten() -> None:
    doc = _doc()
    mapping: dict[str, str] = {}
    out = pseudonymize_document(doc, mapping, options_for(doc, DEFAULT_VORLAGE, "abteilung"))
    people = _people(out)
    assert people["a:Abteilungsleitung"] == "Anna Abteilung"
    assert people["a:Ständige:r Vertreter:in"] == "Vera Vertreterin"
    assert people["u:Unterabteilungsleitung"] == "Udo Unter"  # als Vertretung der AL im Klartext
    for key in ("m:Persönliche:r Referent:in", "a:Sekretariat", "st:Leitung", "r:Referatsleitung"):
        assert people[key].startswith("Person "), key
    a = next(u for u in out.iter_units() if u.id == "a")
    assert a.positions[0].deputy == "Udo Unter"
    assert a.contact["email"] == "anna.abteilung@example.org"
    r = next(u for u in out.iter_units() if u.id == "r")
    assert r.positions[0].remark == "vertreten durch Anna Abteilung"
    assert "Anna Abteilung" in mapping  # Nummer bleibt reserviert, falls die Einstellung wechselt


def test_klartext_in_json_und_ttl_quelle() -> None:
    doc = _doc()
    mapping: dict[str, str] = {}
    opts = options_for(doc, DEFAULT_VORLAGE, "abteilung")
    pseudonymize_document(doc, mapping, opts)
    pj = pseudonymize_raw("p.json", json.dumps(_data()).encode(), mapping, opts).decode()
    assert "Anna Abteilung" in pj and "Rita Referat" not in pj and "Pia Referentin" not in pj
    pt = pseudonymize_raw("p.ttl", serialize(doc, "ttl"), mapping, opts).decode()
    assert "Anna Abteilung" in pt and "Rita Referat" not in pt and "Pia Referentin" not in pt


def test_kommune_amtsleitung() -> None:
    data = {
        "document": {"title": "Stadt"},
        "organisations": [
            {
                "id": "v",
                "type": "Stadtverwaltung",
                "name": "Stadtverwaltung Beispielstadt",
                "carrier": "kommune",
                "isMainOrganisation": True,
                "positions": [_pos("Oberbürgermeisterin", "Olga Ob")],
                "organisations": [
                    {
                        "id": "d",
                        "type": "Dezernat",
                        "name": "Dezernat I",
                        "positions": [_pos("Beigeordnete", "Bea Beigeordnete")],
                        "organisations": [
                            {
                                "id": "am",
                                "type": "Amt",
                                "name": "Ordnungsamt",
                                "positions": [_pos("Amtsleitung", "Arno Amt")],
                                "organisations": [
                                    {
                                        "id": "sg",
                                        "type": "Sachgebiet",
                                        "name": "Sachgebiet 1",
                                        "positions": [_pos("Sachgebietsleitung", "Sara Sachgebiet")],
                                    }
                                ],
                            }
                        ],
                    }
                ],
            }
        ],
    }
    doc = parse_document("k.json", json.dumps(data).encode())
    assert klartext_namen(doc, "abteilung") == {"Olga Ob", "Bea Beigeordnete", "Arno Amt"}


# --- Einstellungen und API ----------------------------------------------------------------------


def _upload(client: Any) -> str:
    files = [("files", ("p.json", json.dumps(_data()).encode(), "application/json"))]
    r = client.post("/api/documents", files=files)
    assert r.status_code == 201, r.text
    return r.json()["created"][0]["uuid"]


def test_einstellungen_pruefen(client: Any) -> None:
    s = client.get("/api/settings").json()
    assert s["pseudonym_vorlage"] == "Person {n}" and s["pseudonym_klartext_bis"] == "keine"
    assert client.patch("/api/settings", json={"pseudonym_vorlage": "<script>{n}"}).status_code == 422
    assert client.patch("/api/settings", json={"pseudonym_klartext_bis": "alle"}).status_code == 422
    r = client.patch(
        "/api/settings", json={"pseudonym_vorlage": "pseudonymisiert {n}", "pseudonym_klartext_bis": "abteilung"}
    )
    assert r.status_code == 200, r.text


def test_api_exporte_folgen_den_einstellungen(client: Any) -> None:
    uuid = _upload(client)
    first = client.get(f"/api/documents/{uuid}/export?format=json&pseudo=1").text
    assert "Anna Abteilung" not in first and "Person " in first
    client.patch(
        "/api/settings", json={"pseudonym_vorlage": "pseudonymisiert {n}", "pseudonym_klartext_bis": "abteilung"}
    )
    second = client.get(f"/api/documents/{uuid}/export?format=json&pseudo=1").text
    assert "Anna Abteilung" in second and "Rita Referat" not in second and "pseudonymisiert " in second
    svg = client.get(f"/api/documents/{uuid}/svg?pseudo=1").text
    assert "Rita Referat" not in svg and "Pia Referentin" not in svg
    created = client.post(f"/api/documents/{uuid}/pseudonymize").json()["created"][0]
    src = client.get(f"/api/documents/{created['uuid']}/file").text
    assert "Anna Abteilung" in src and "Rita Referat" not in src and "pseudonymisiert " in src
    # Nummern bleiben bei geaenderter Einstellung gleich (Mapping je Dokument)
    client.patch("/api/settings", json={"pseudonym_vorlage": "Person {n}", "pseudonym_klartext_bis": "keine"})
    third = client.get(f"/api/documents/{uuid}/export?format=json&pseudo=1").text
    assert third == first
