"""D-117: Organisationsart in Bericht, Assistent, Beispielen und Meta (W70)."""

import json
from pathlib import Path

import pytest

from app import orgart
from app.colors import rank_map, type_rank
from app.models import Unit
from app.orgmodell import kategorie
from app.parsers import parse_document
from app.report import build_report
from app.wizard import ART_VORLAGEN, WizardError, build_wizard_document, vorlagen
from tests.conftest import make_client

REPO = Path(__file__).resolve().parents[1]
BEISPIEL = {"unternehmen": "unternehmen-beispiel.json", "bildung": "vhs-beispiel.json"}


def _beispiel(art: str):
    name = BEISPIEL[art]
    return parse_document(name, (REPO / "examples" / name).read_bytes())


def _codes(doc) -> set[str]:
    return {f.kind for f in build_report(doc).findings}


def test_kategorie_kennt_die_typen_der_art() -> None:
    team, firma, sonst = (Unit(id="", name="", type=t) for t in ("Team", "Unternehmen", "Kantine"))
    assert kategorie(team) == "sonstige"  # Verwaltung kennt "Team" nicht
    with orgart.mit_art("unternehmen"):
        assert (kategorie(team), kategorie(firma), kategorie(sonst)) == ("linie", "organisation", "sonstige")
    with orgart.mit_art("eigene"):
        assert kategorie(sonst) == "linie"  # eigene Organisation: jede Bezeichnung ist eine Ebene
        assert kategorie(Unit(id="", name="", type="Stabsstelle")) == "stab"


@pytest.mark.parametrize("art", ["unternehmen", "bildung"])
def test_bericht_ohne_traeger_und_unbekannte_typen(art: str) -> None:
    doc = _beispiel(art)
    assert "traeger_unklar" in _codes(doc) and "typ_unbekannt" in _codes(doc)  # als Verwaltung gelesen
    with orgart.mit_art(art):
        codes = _codes(doc)
    assert "traeger_unklar" not in codes and "typ_unbekannt" not in codes


def test_beispiele_stehen_auf_den_ebenen_ihrer_art() -> None:
    with orgart.mit_art("unternehmen"):
        r = rank_map(_beispiel("unternehmen"))
    assert (r["firma"], r["technik"], r["entwicklung"], r["web"], r["recht"]) == (0, 1, 2, 3, 0)
    with orgart.mit_art("bildung"):
        r = rank_map(_beispiel("bildung"))
    assert (r["vhs"], r["sprachen"], r["daf"], r["service"]) == (0, 1, 2, 3)


@pytest.mark.parametrize("art", sorted(a for a, v in ART_VORLAGEN.items() if not v.get("frei")))
def test_vorlage_passt_zur_ebenen_tabelle(art: str) -> None:
    """Jeder Typ der Vorlage hat in der Art eine Ebene, und die Ebenen steigen von oben nach unten."""
    vorlage = ART_VORLAGEN[art]
    ebenen = []
    for lv in vorlage["levels"]:
        ranks = {type_rank(Unit(id="", name="", type=t), art) for t in lv["types"]}
        assert len(ranks) == 1 and None not in ranks, (lv["id"], ranks)
        ebenen.append(ranks.pop())
    assert ebenen == sorted(ebenen) and len(set(ebenen)) == len(ebenen)
    assert all(type_rank(Unit(id="", name="", type=t), art) == 0 for t in vorlage["root_types"])
    assert art in vorlagen()["templates"]


def _art_payload(**org: object) -> dict:
    return {
        "title": "Beispiel",
        "org": {"name": "Beispiel GmbH", "vorlage": "unternehmen", **org},
        "units": [
            {"key": "b", "name": "Bereich Technik", "type": "Bereich", "positions": [{"role": "Bereichsleitung"}]},
            {"key": "a", "name": "Entwicklung", "type": "Abteilung", "parent": "b"},
            {"key": "t", "name": "Team Web", "type": "Team", "parent": "a"},
        ],
    }


def test_assistent_baut_unternehmen_ohne_traeger() -> None:
    doc = build_wizard_document(_art_payload(legal_form="GmbH"))
    root = doc.organisations[0]
    assert (root.carrier, root.type, root.legal_form) == ("", "Unternehmen", "GmbH")
    with orgart.mit_art("unternehmen"):
        assert rank_map(doc) == {"org": 0, "b": 1, "a": 2, "t": 3}


@pytest.mark.parametrize(
    ("org", "meldung"),
    [
        ({"carrier": "bund"}, "Träger gibt es nur in der Verwaltung"),
        ({"authority_level": "oberste"}, "Behördenstufe gibt es nur in der Verwaltung"),
        ({"ags": "12345678"}, "Gemeindeschlüssel gibt es nur in der Verwaltung"),
        ({"vorlage": "partei"}, "Vorlage muss Unternehmen, Bildung oder eigene Organisation sein"),
    ],
)
def test_assistent_lehnt_angaben_der_verwaltung_ab(org: dict, meldung: str) -> None:
    with pytest.raises(WizardError, match=meldung):
        build_wizard_document(_art_payload(**org))


def test_assistent_verwaltung_braucht_weiter_den_traeger() -> None:
    payload = _art_payload()
    payload["org"].pop("vorlage")
    with pytest.raises(WizardError, match="Träger fehlt"):
        build_wizard_document(payload)


def test_meta_und_beispiele_ueber_die_api(tmp_path: Path) -> None:
    with make_client(tmp_path) as c:
        meta = c.get("/api/meta").json()
        assert meta["org_art"] == "verwaltung"
        assert set(meta["examples"].split(",")) == {"bund", "kommune", "unternehmen", "vhs"}
        c.patch("/api/settings", json={"org_art": "bildung"})
        assert c.get("/api/meta").json()["org_art"] == "bildung"
        r = c.post("/api/examples/vhs")
        assert r.status_code == 201
        uuid = r.json()["created"][0]["uuid"]
        codes = {f["code"] for f in c.get(f"/api/documents/{uuid}/report").json()["findings"]}
        assert "typ_unbekannt" not in codes and "traeger_unklar" not in codes
        assert c.post("/api/examples/unternehmen").status_code == 201


def test_beispiele_im_image() -> None:
    dockerfile = (REPO / "Dockerfile").read_text(encoding="utf-8")
    ignore = (REPO / ".dockerignore").read_text(encoding="utf-8")
    for name in BEISPIEL.values():
        assert f"examples/{name}" in dockerfile and f"!examples/{name}" in ignore
        json.loads((REPO / "examples" / name).read_text(encoding="utf-8"))
