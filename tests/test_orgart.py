"""D-116: Organisationsart je Mandant (Verwaltung, Unternehmen, Bildung, eigene Organisation)."""

import json
from itertools import pairwise
from pathlib import Path

import pytest

from app import orgart
from app.colors import level_index, rank_map, type_rank
from app.metrics import compute_metrics
from app.models import OrgDocument, Unit
from tests.conftest import make_client


def _doc(*kette: tuple[str, str]) -> OrgDocument:
    """Kette von Einheiten (id, Typ), jede unter der vorigen."""
    einheiten = [Unit(id=i, name=i, type=t) for i, t in kette]
    for oben, unten in pairwise(einheiten):
        oben.children.append(unten)
    einheiten[0].is_main = True
    return OrgDocument(organisations=[einheiten[0]])


FIRMA = (("u", "Unternehmen"), ("gb", "Geschäftsbereich"), ("team", "Team"))
VHS = (("vhs", "Volkshochschule"), ("team", "Team"))


def test_ohne_anfrage_gilt_verwaltung_wie_bisher() -> None:
    assert orgart.aktive_art() == "verwaltung"
    # Verwaltung kennt Geschaeftsbereich und Team nicht: Ebene nur aus dem Aufbau
    assert rank_map(_doc(*FIRMA)) == {"u": 0, "gb": 1, "team": 2}


def test_unternehmen_stuft_nach_typ() -> None:
    with orgart.mit_art("unternehmen"):
        assert rank_map(_doc(*FIRMA)) == {"u": 0, "gb": 1, "team": 3}
        doc = _doc(("u", "GmbH"), ("abt", "Personalabteilung"), ("t", "Vertriebsteam"))
        assert rank_map(doc) == {"u": 0, "abt": 2, "t": 3}


def test_bildung_stuft_nach_typ() -> None:
    with orgart.mit_art("bildung"):
        assert rank_map(_doc(*VHS)) == {"vhs": 0, "team": 3}
        doc = _doc(("vhs", "VHS"), ("fb", "Fachbereich"), ("pb", "Programmbereich"))
        assert rank_map(doc) == {"vhs": 0, "fb": 1, "pb": 2}
    assert rank_map(_doc(*VHS)) == {"vhs": 0, "team": 1}  # Verwaltung: nur der Aufbau


def test_eigene_organisation_zaehlt_nur_den_aufbau() -> None:
    # "Referat" waere in der Verwaltung Ebene 4, in der eigenen Organisation die naechste Ebene
    doc = _doc(("v", "Verein"), ("r", "Referat"))
    assert rank_map(doc)["r"] == 4
    with orgart.mit_art("eigene"):
        assert rank_map(doc) == {"v": 0, "r": 1}


@pytest.mark.parametrize("art", ["unternehmen", "bildung"])
def test_stab_steht_auf_der_ebene_seiner_einheit(art: str) -> None:
    oben = "Geschäftsbereich" if art == "unternehmen" else "Fachbereich"
    doc = _doc(("w", "Unternehmen" if art == "unternehmen" else "Schule"), ("b", oben), ("s", "Stabsbereich"))
    with orgart.mit_art(art):
        assert rank_map(doc)["s"] == rank_map(doc)["b"] == 1
        assert level_index(doc.find("s"), doc) == 1  # type: ignore[arg-type]


def test_kommune_bleibt_bei_verwaltung() -> None:
    doc = _doc(("s", "Stadtverwaltung"), ("a", "Jugendamt"))
    doc.organisations[0].carrier = "kommune"
    assert rank_map(doc) == {"s": 0, "a": 2}
    with orgart.mit_art("unternehmen"):  # andere Art: die Kommunen-Tabelle gilt nicht mehr
        assert rank_map(doc) == {"s": 0, "a": 1}


def test_unbekannte_art_zaehlt_als_verwaltung() -> None:
    with orgart.mit_art("partei"):
        assert orgart.aktive_art() == "verwaltung"


def test_type_rank_ohne_profil_unveraendert() -> None:
    assert type_rank(Unit(id="", name="", type="Abteilung")) == 2
    assert type_rank(Unit(id="", name="", type="Team")) is None


def test_kennzahlen_benennen_die_ebenen_der_art() -> None:
    with orgart.mit_art("unternehmen"):
        m = compute_metrics(_doc(*FIRMA))
    assert [e["name"] for e in m["pro_ebene"]] == ["Unternehmensleitung", "Bereich / Ressort", "Team / Gruppe"]
    assert m["abteilungen"] is None and m["referate"] is None  # Bundes-Kennzahlen nur fuer Bund und Land
    with orgart.mit_art("bildung"):
        assert compute_metrics(_doc(*VHS))["pro_ebene"][1]["name"] == "Team"


def _hochladen(client, name: str, kette: tuple[tuple[str, str], ...]) -> str:
    def knoten(i: int) -> dict:
        kid, typ = kette[i]
        k: dict = {"id": kid, "type": typ, "name": kid}
        if i + 1 < len(kette):
            k["departments"] = [knoten(i + 1)]
        return k

    root = knoten(0) | {"isMainOrganisation": True}
    body = json.dumps({"document": {"title": "Beispiel"}, "organisations": [root]})
    files = [("files", (f"{name}.json", body.encode(), "application/json"))]
    return client.post("/api/documents", files=files).json()["created"][0]["uuid"]


def test_einstellung_je_mandant_wirkt_auf_kennzahlen_und_karte(tmp_path: Path) -> None:
    with make_client(tmp_path) as c:
        uuid = _hochladen(c, "firma", FIRMA)
        vorher = c.get(f"/api/documents/{uuid}/metrics").json()["pro_ebene"]
        assert c.get("/api/settings").json()["org_art"] == "verwaltung"
        assert c.patch("/api/settings", json={"org_art": "partei"}).status_code == 422
        assert c.patch("/api/settings", json={"org_art": "unternehmen"}).status_code == 200
        nachher = c.get(f"/api/documents/{uuid}/metrics").json()["pro_ebene"]
        svg = c.get(f"/api/documents/{uuid}/svg?scheme=ebenen").text
    assert [e["ebene"] for e in vorher] == [0, 1, 2]
    assert [e["ebene"] for e in nachher] == [0, 1, 3]
    assert "ot-fill-3" in svg
    assert orgart.aktive_art() == "verwaltung"  # die Anfrage hat die Art nicht hinterlassen


def test_einstellung_bleibt_nach_neustart(tmp_path: Path) -> None:
    with make_client(tmp_path) as c:
        c.patch("/api/settings", json={"org_art": "bildung"})
    with make_client(tmp_path) as c:
        assert c.get("/api/settings").json()["org_art"] == "bildung"
