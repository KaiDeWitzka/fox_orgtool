"""D-118 (W71): eigene Organisation - Ebenen im Assistenten benannt und in der Datei gespeichert."""

import json

import pytest

from app import orgart
from app.colors import level_index, rank_map
from app.editor import check_content
from app.metrics import compute_metrics
from app.orgart import pruefe_ebenen
from app.parsers import parse_document
from app.pseudonym import klartext_namen
from app.report import build_report
from app.wizard import WizardError, build_wizard_document
from app.writer import to_json, to_ttl


def _verein(levels: object = ("Ressort", "Arbeitskreis")) -> bytes:
    def unit(uid: str, typ: str, kinder: list[dict] | None = None, person: str = "") -> dict:
        pos = [{"positionType": "Leitung", "person": {"name": person}}] if person else []
        return {"id": uid, "type": typ, "name": uid, "positions": pos, "departments": kinder or []}

    root = unit(
        "v",
        "Verein",
        [
            unit(
                "r",
                "Ressort",
                [unit("ak", "Arbeitskreis", [unit("k", "Kasse")]), unit("s", "Stabsstelle")],
                "Ressort Person",
            ),
            unit("ak2", "Arbeitskreis", person="Kreis Person"),
        ],
    ) | {"isMainOrganisation": True}
    document: dict = {"title": "Beispielverein"}
    if levels is not None:
        document["levels"] = list(levels) if isinstance(levels, tuple) else levels
    return json.dumps({"document": document, "organisations": [root]}).encode()


def _doc(levels: object = ("Ressort", "Arbeitskreis")):
    return parse_document("verein.json", _verein(levels))


@pytest.mark.parametrize(
    ("raw", "levels", "anzahl_meldungen"),
    [
        (None, [], 0),
        ([], [], 0),
        (["Ressort", "  Arbeits   kreis "], ["Ressort", "Arbeits kreis"], 0),
        ("Ressort", [], 1),
        (["Ressort", "ressort"], ["Ressort"], 1),
        (["", "A"], ["A"], 1),
        (["A", "B", "C", "D", "E"], ["A", "B", "C", "D"], 1),
        (["x" * 61], [], 1),
        (["a\u200bb"], [], 1),
        ([{"name": "A"}], [], 1),
    ],
)
def test_pruefe_ebenen(raw: object, levels: list[str], anzahl_meldungen: int) -> None:
    got, meldungen = pruefe_ebenen(raw)
    assert got == levels and len(meldungen) == anzahl_meldungen


def test_ebenen_der_datei_bestimmen_den_rang_in_jeder_art() -> None:
    doc = _doc()
    erwartet = {"v": 0, "r": 1, "ak": 2, "k": 3, "s": 1, "ak2": 2}  # Kasse: eine unter dem Arbeitskreis
    for art in orgart.ARTEN:
        with orgart.mit_art(art):
            assert rank_map(doc) == erwartet, art
    assert level_index(doc.find("ak2"), doc) == 2  # type: ignore[arg-type]
    # ohne Ebenen in der Datei: Verwaltung gliedert nur nach dem Aufbau
    assert rank_map(_doc(None))["ak2"] == 1


def test_kennzahlen_mit_den_bezeichnungen_der_datei() -> None:
    m = compute_metrics(_doc())
    assert [e["name"] for e in m["pro_ebene"]] == ["Leitung", "Ressort", "Arbeitskreis", "unter Arbeitskreis"]
    assert m["referate"] is None


def test_json_und_ttl_behalten_die_ebenen() -> None:
    doc = _doc()
    aus_json = parse_document("a.json", to_json(doc))
    aus_ttl = parse_document("a.ttl", to_ttl(doc))
    assert aus_json.levels == aus_ttl.levels == ["Ressort", "Arbeitskreis"]
    assert rank_map(aus_ttl)["ak2"] == 2
    assert "levels" not in json.loads(to_json(_doc(None)))["document"]


def test_bericht_und_editor() -> None:
    kinds = {f.kind for f in build_report(_doc()).findings}
    assert "typ_unbekannt" not in {f.kind for f in build_report(_doc()).findings if f.unit_id in ("r", "ak")}
    assert "traeger_unklar" not in kinds
    kaputt = _doc(["Ressort", "Ressort"])
    assert any(f.kind == "ebenen" and "doppelt" in f.detail for f in build_report(kaputt).findings)
    warnungen = check_content("verein.json", _verein(["Ressort", "Ressort"]))["warnings"]
    assert any("doppelt" in w for w in warnungen)


def test_klartext_bis_zur_ersten_ebene_der_datei() -> None:
    namen = klartext_namen(_doc(), "sts")  # Ebene 1 = Ressort
    assert "Ressort Person" in namen and "Kreis Person" not in namen


def _assistent(**extra: object) -> dict:
    payload: dict = {
        "title": "Beispielverein",
        "org": {"name": "Beispielverein", "vorlage": "eigene", "type": "Verein", "legal_form": "e. V."},
        "units": [
            {"key": "r", "name": "Ressort Sport", "type": "Ressort"},
            {"key": "a", "name": "Arbeitskreis Jugend", "type": "Arbeitskreis", "parent": "r"},
        ],
        "levels": ["Ressort", "Arbeitskreis"],
    }
    payload.update(extra)
    return payload


def test_assistent_speichert_die_ebenen() -> None:
    doc = build_wizard_document(_assistent())
    assert doc.levels == ["Ressort", "Arbeitskreis"]
    assert rank_map(doc) == {"org": 0, "r": 1, "a": 2}
    assert json.loads(to_json(doc))["document"]["levels"] == ["Ressort", "Arbeitskreis"]


@pytest.mark.parametrize(
    ("extra", "meldung"),
    [
        ({"levels": []}, "mindestens eine Ebene"),
        ({"levels": ["Ressort", "ressort"]}, "doppelt"),
        ({"levels": ["A", "B", "C", "D", "E"]}, "höchstens 4"),
        ({"org": {"name": "X", "vorlage": "unternehmen"}}, "nur bei der eigenen Organisation"),
    ],
)
def test_assistent_prueft_die_ebenen_streng(extra: dict, meldung: str) -> None:
    with pytest.raises(WizardError, match=meldung):
        build_wizard_document(_assistent(**extra))
