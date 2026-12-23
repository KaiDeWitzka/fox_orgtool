"""D-119 (W72): Organisationsart im Assistenten gewaehlt und mit der Datei gespeichert."""

import json

from app import orgart
from app.colors import rank_map
from app.parsers import parse_document
from app.report import build_report
from app.wizard import build_wizard_document
from app.writer import to_json, to_ttl


def _firma(org_art: object = "unternehmen") -> bytes:
    root = {
        "id": "u",
        "type": "Unternehmen",
        "name": "Beispiel GmbH",
        "isMainOrganisation": True,
        "departments": [
            {
                "id": "gb",
                "type": "Geschäftsbereich",
                "name": "GB",
                "departments": [{"id": "t", "type": "Team", "name": "T"}],
            }
        ],
    }
    document: dict = {"title": "Beispiel"}
    if org_art is not None:
        document["orgArt"] = org_art
    return json.dumps({"document": document, "organisations": [root]}).encode()


def test_art_der_datei_gilt_vor_der_voreinstellung() -> None:
    doc = parse_document("f.json", _firma())
    assert doc.org_art == "unternehmen"
    for art in orgart.ARTEN:  # in jedem Mandanten gleich
        with orgart.mit_art(art):
            assert rank_map(doc) == {"u": 0, "gb": 1, "t": 3}, art
    ohne = parse_document("f.json", _firma(None))
    assert rank_map(ohne) == {"u": 0, "gb": 1, "t": 2}  # Voreinstellung Verwaltung: nur der Aufbau


def test_bericht_nach_der_art_der_datei() -> None:
    kinds = {f.kind for f in build_report(parse_document("f.json", _firma())).findings}
    assert "typ_unbekannt" not in kinds and "traeger_unklar" not in kinds
    kinds = {f.kind for f in build_report(parse_document("f.json", _firma(None))).findings}
    assert "typ_unbekannt" in kinds and "traeger_unklar" in kinds
    assert orgart.aktive_art() == "verwaltung"  # der Bericht hinterlaesst keine Art


def test_json_und_ttl_behalten_die_art() -> None:
    doc = parse_document("f.json", _firma())
    assert parse_document("a.json", to_json(doc)).org_art == "unternehmen"
    assert parse_document("a.ttl", to_ttl(doc)).org_art == "unternehmen"
    assert "orgArt" not in json.loads(to_json(parse_document("f.json", _firma(None))))["document"]


def test_unbekannte_art_wird_gemeldet() -> None:
    doc = parse_document("f.json", _firma("partei"))
    assert doc.org_art == ""
    assert any("Organisationsart" in i for i in doc.level_issues)
    assert any(f.kind == "ebenen" and "Organisationsart" in f.detail for f in build_report(doc).findings)


def test_assistent_speichert_die_gewaehlte_art() -> None:
    firma = build_wizard_document(
        {
            "org": {"name": "Beispiel GmbH", "vorlage": "unternehmen"},
            "units": [{"key": "t", "name": "T", "type": "Team"}],
        }
    )
    amt = build_wizard_document(
        {"org": {"name": "Amt", "carrier": "kommune"}, "units": [{"key": "a", "name": "A", "type": "Amt"}]}
    )
    assert (firma.org_art, amt.org_art) == ("unternehmen", "verwaltung")
    assert json.loads(to_json(firma))["document"]["orgArt"] == "unternehmen"
    with orgart.mit_art("bildung"):  # Mandant Bildung: das Unternehmen bleibt ein Unternehmen
        assert rank_map(firma)["t"] == 3
