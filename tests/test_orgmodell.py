"""Organisationsmodell (D-50): Kategorien nach Abschnitt 6.2 und die neuen Hinweise im Bericht."""

import pytest
from conftest import EXAMPLE_JSON, EXAMPLE_TTL

from app.models import OrgDocument, Position, Unit
from app.orgmodell import ist_bund, ist_klassenname, ist_unbekannt, kategorie, kategorien, typ_familie
from app.parsers import parse_document
from app.report import build_report


def _u(uid: str, typ: str, children: list[Unit] | None = None, rollen: tuple[str, ...] = ()) -> Unit:
    return Unit(
        id=uid,
        name=f"Einheit {uid}",
        type=typ,
        positions=[Position(uri=f"https://example.org/p/{uid}/{i}", role=r) for i, r in enumerate(rollen)],
        children=children or [],
    )


def _ref(uid: str) -> Unit:
    return _u(uid, "Referat", rollen=("Referatsleitung",))


def _bund(*children: Unit, root_type: str = "Bundesministerium") -> OrgDocument:
    return OrgDocument(title="Test", organisations=[_u("root", root_type, list(children), ("Leitung",))])


@pytest.mark.parametrize(
    ("typ", "erwartet"),
    [
        ("Referat", "linie"),
        ("Grundsatzreferat", "linie"),
        ("Zentralabteilung", "linie"),
        ("Unterabteilung", "linie"),
        ("Referatsgruppe", "linie"),
        ("Gruppe", "linie"),
        ("Dezernat", "linie"),
        ("Fachbereich", "linie"),
        ("Fachdienst", "linie"),
        ("Sachgebiet", "linie"),
        ("Sozialamt", "linie"),
        ("Stabsstelle", "stab"),
        ("Stabsreferat", "stab"),
        ("Leitungsstab", "stab"),
        ("Staatssekretär", "leitungsfunktion"),
        ("Parlamentarische Staatssekretärin", "leitungsfunktion"),
        ("ParlamentarischeRStaatssekretaerInOrgUnit", "leitungsfunktion"),
        ("StaatssekretaerInOrgUnit", "leitungsfunktion"),
        ("Arbeitsgruppe", "arbeitsgruppe"),
        ("Projektgruppe", "projektgruppe"),
        ("Sonderaufgabe", "sonderaufgabe"),
        ("Beratungsgremium", "gremium"),
        ("Sachverstaendigenrat", "gremium"),
        ("Beauftragte", "beauftragte"),
        ("Gleichstellungsbeauftragte", "beauftragte"),
        ("Personalrat", "mitbestimmung"),
        ("Schwerbehindertenvertretung", "mitbestimmung"),
        ("Bundesministerium", "organisation"),
        ("Ministerbüro", "sonstige"),
        ("Sonstige Organisationseinheit", "sonstige"),
        ("Phantasietyp", "sonstige"),
    ],
)
def test_kategorie(typ: str, erwartet: str) -> None:
    assert kategorie(_u("x", typ)) == erwartet


def test_unbekannt_nur_fuer_nicht_zuordenbare_typen() -> None:
    assert ist_unbekannt(_u("x", "Phantasietyp"))
    assert not ist_unbekannt(_u("x", "Sonstige Organisationseinheit"))
    assert not ist_unbekannt(_u("x", "Organisationseinheit"))
    assert not ist_unbekannt(_u("x", ""))
    assert not ist_unbekannt(_u("x", "Referat"))


def test_typ_familie_fuehrt_gender_und_klassennamen_zusammen() -> None:
    a = typ_familie("Parlamentarische Staatssekretärin")
    assert a == typ_familie("Parlamentarischer Staatssekretär")
    assert a == typ_familie("ParlamentarischeRStaatssekretaerInOrgUnit")
    assert a != typ_familie("Staatssekretär")
    assert ist_klassenname("StaatssekretaerInOrgUnit")
    assert ist_klassenname("ParlamentarischeRStaatssekretaerIn")
    assert not ist_klassenname("Parlamentarische Staatssekretärin")
    assert not ist_klassenname("Referat")


def test_wurzeln_sind_organisation_ausser_ausserhalb_der_linie() -> None:
    doc = OrgDocument(
        organisations=[_u("m", "Bundesministerium"), _u("b", "Beauftragte"), _u("o", "Sonstige Organisationseinheit")]
    )
    kat = kategorien(doc)
    assert kat == {"m": "organisation", "b": "beauftragte", "o": "sonstige"}


def test_ist_bund() -> None:
    assert ist_bund(_bund())
    assert ist_bund(_bund(root_type="Bundeskanzleramt"))
    assert not ist_bund(_bund(root_type="Ministerium"))  # Land: eigene GGO, andere Richtwerte
    assert not ist_bund(_bund(root_type="Stadtverwaltung"))


def test_ggo_abteilung_unter_fuenf_referaten() -> None:
    abt = _u("abt", "Abteilung", [_ref(f"r{i}") for i in range(4)], ("Abteilungsleitung",))
    rep = build_report(_bund(abt))
    f = [x for x in rep.findings if x.kind == "ggo_abteilung"]
    assert len(f) == 1 and f[0].unit_id == "abt" and f[0].severity == "hinweis"
    assert "4 Referat" in f[0].detail


def test_ggo_zaehlt_referate_ueber_unterabteilungen() -> None:
    ua1 = _u("ua1", "Unterabteilung", [_ref(f"a{i}") for i in range(3)], ("Unterabteilungsleitung",))
    ua2 = _u("ua2", "Unterabteilung", [_ref(f"b{i}") for i in range(5)], ("Unterabteilungsleitung",))
    abt = _u("abt", "Abteilung", [ua1, ua2], ("Abteilungsleitung",))
    kinds = {(f.kind, f.unit_id) for f in build_report(_bund(abt)).findings}
    assert ("ggo_abteilung", "abt") not in kinds  # 8 Referate
    assert ("ggo_unterabteilung", "ua1") in kinds
    assert ("ggo_unterabteilung", "ua2") not in kinds


def test_ggo_gilt_nur_im_bund() -> None:
    abt = _u("abt", "Abteilung", [_ref("r1")], ("Abteilungsleitung",))
    kinds = {f.kind for f in build_report(_bund(abt, root_type="Stadtverwaltung")).findings}
    assert "ggo_abteilung" not in kinds


def test_doppelte_leitung_ist_hinweis() -> None:
    ref = _u("r", "Referat", rollen=("Referatsleitung", "Referatsleitung"))
    f = [x for x in build_report(_bund(ref)).findings if x.kind == "doppelte_leitung"]
    assert f and f[0].severity == "hinweis"


def test_referatsgruppe_ist_kein_referat_ohne_leitung() -> None:
    """Regression: 'referat' als Teilstring traf auch die Referatsgruppe."""
    rg = _u("rg", "Referatsgruppe", [_ref(f"r{i}") for i in range(5)])
    rep = build_report(_bund(rg))
    assert not [f for f in rep.findings if f.kind == "referat_ohne_leitung" and f.unit_id == "rg"]
    stabsref = _u("sr", "Stabsreferat")
    rep = build_report(_bund(stabsref))
    assert [f for f in rep.findings if f.kind == "referat_ohne_leitung" and f.unit_id == "sr"]


def test_typ_unbekannt_hinweis() -> None:
    rep = build_report(_bund(_u("x", "Phantasietyp", rollen=("Leitung",))))
    f = [x for x in rep.findings if x.kind == "typ_unbekannt"]
    assert len(f) == 1 and f[0].unit_id == "x" and "Phantasietyp" in f[0].detail


def test_beispiel_json_ohne_falsche_ggo_hinweise_und_mit_kategorien() -> None:
    """Das Beispiel hat die Form der BMDS-Daten: alle Abteilungen erfuellen die Richtwerte."""
    rep = build_report(parse_document(EXAMPLE_JSON.name, EXAMPLE_JSON.read_bytes()))
    kinds = {f.kind for f in rep.findings}
    assert not kinds & {"ggo_abteilung", "ggo_unterabteilung", "typ_unbekannt", "typ_varianten"}
    d = rep.as_dict()
    assert d["by_kategorie"]["linie"] == 66
    assert d["by_kategorie"]["stab"] == 4
    assert d["by_kategorie"]["leitungsfunktion"] == 3
    assert sum(d["by_kategorie"].values()) == d["unit_count"]


def test_beispiel_ttl_meldet_klassennamen_als_typvariante() -> None:
    rep = build_report(parse_document(EXAMPLE_TTL.name, EXAMPLE_TTL.read_bytes()))
    f = [x for x in rep.findings if x.kind == "typ_varianten"]
    assert len(f) == 1
    assert "ParlamentarischeRStaatssekretaerInOrgUnit" in f[0].detail
