"""D-85: Export des Geschaeftsverteilungsplans im Format von KIRAS (BMUV-Datenlabor).

Abteilung und Unterabteilung berechnet der Export aus der Hierarchie; im Tool stehen sie nur im
Organigramm (D-84). Texte sind fiktiv.
"""

import datetime as dt
import json
import re
from pathlib import Path
from typing import Any

import pytest
from fastapi import HTTPException
from test_wizard import _durchlauf_bund

from app.api import SAVE_FORMATS, _wizard_build
from app.kiras import kiras_data, to_kiras
from app.models import Gvpl, OrgDocument, Task, Unit
from app.parsers import parse_document

ROOT = Path(__file__).resolve().parent.parent
TAG = dt.datetime(2026, 12, 14, 21, 5, 33, tzinfo=dt.UTC)


def _beispiel() -> OrgDocument:
    return parse_document("gvpl-beispiel.json", (ROOT / "examples/gvpl-beispiel.json").read_bytes())


def _unit(data: dict[str, Any], name: str) -> dict[str, Any]:
    return next(u for u in data["units"] if u["name"] == name)


def _mit_aufgaben(data: dict[str, Any]) -> list[str]:
    """Namen der Einheiten mit Aufgaben (die uebrigen stehen mit ``tasks: null`` darin, D-94)."""
    return [u["name"] for u in data["units"] if u["tasks"] is not None]


def test_kopf_und_alle_einheiten() -> None:
    doc = _beispiel()
    data, info = kiras_data(doc, TAG)
    assert data["last_exported"] == "2026-12-14T210533Z"
    assert data["name"] == "Beispielministerium" and data["abbreviation"] == "BM"  # Behoerde, nicht der Titel
    alle = [u.name for u in doc.iter_units()]
    assert [u["name"] for u in data["units"]] == alle  # alle Einheiten, Reihenfolge des Organigramms
    assert _mit_aufgaben(data) == ["Referat R1", "Referat R2", "Referat R8", "Referat R9"]
    assert all(u["tasks"] is None for u in data["units"] if u["name"] not in _mit_aufgaben(data))
    assert (info.units, info.tasks, info.orphans) == (len(alle), 4, 0)


def test_abteilung_und_unterabteilung_aus_der_hierarchie() -> None:
    data, _ = kiras_data(_beispiel(), TAG)
    r1 = _unit(data, "Referat R1")  # direkt unter Abteilung A1, keine Unterabteilung
    assert (r1["directorate_general_name"], r1["directorate_name"]) == ("Abteilung A1", None)
    r8 = _unit(data, "Referat R8")  # Abteilung A2 > Unterabteilung U1 > Referat R8
    assert (r8["directorate_general_name"], r8["directorate_name"]) == ("Abteilung A2", "Unterabteilung U1")


def test_umbenennung_erscheint_im_naechsten_export() -> None:
    doc = _beispiel()
    a2 = doc.find("org-1-12")
    assert a2 is not None
    a2.name = "Abteilung Digitales"
    data, _ = kiras_data(doc, TAG)
    assert _unit(data, "Referat R8")["directorate_general_name"] == "Abteilung Digitales"


def test_aufgaben_und_teilaufgaben_ohne_ids() -> None:
    data, _ = kiras_data(_beispiel(), TAG)
    r1 = _unit(data, "Referat R1")
    assert r1["tasks"][0] == {
        "description": "Grundsatzangelegenheiten der Abteilung",
        "subtasks": [{"description": "Strategische Planung"}, {"description": "Koordinierung von Kabinettvorlagen"}],
    }


def test_aufgabe_ohne_teilaufgaben_hat_null() -> None:
    """KIRAS liest eine Aufgabe mit leerer Teilaufgaben-Liste gar nicht; null nimmt den Aufgabentext."""
    data, _ = kiras_data(_beispiel(), TAG)
    assert _unit(data, "Referat R9")["tasks"] == [{"description": "Informationssicherheit", "subtasks": None}]


def _mini(*units: Unit, tasks: list[Task]) -> OrgDocument:
    root = Unit(id="m", name="Ministerium", type="Bundesministerium", alt_name="M", is_main=True, children=list(units))
    return OrgDocument(title="T", organisations=[root], gvpl=Gvpl(tasks=tasks))


def test_stab_zaehlt_nicht_als_abteilung() -> None:
    stab = Unit(id="s", name="Stab A", type="Stabsstelle")
    abt = Unit(id="a", name="Abteilung A", type="Abteilung", purpose="Zweck A", children=[stab])
    doc = _mini(
        abt, tasks=[Task(id="1", unit="s", description="Presse"), Task(id="2", unit="a", description="Leitung")]
    )
    data, _ = kiras_data(doc, TAG)
    assert _unit(data, "Stab A")["directorate_general_name"] == "Abteilung A"
    a = _unit(data, "Abteilung A")
    assert (a["directorate_general_name"], a["directorate_general_description"]) == ("Abteilung A", "Zweck A")


def test_leitung_ohne_abteilung() -> None:
    doc = _mini(tasks=[Task(id="1", unit="m", description="Leitung des Hauses")])
    u = kiras_data(doc, TAG)[0]["units"][0]
    assert (u["name"], u["directorate_general_name"], u["directorate_name"]) == ("Ministerium", None, None)


def test_gleiche_namen_werden_eindeutig() -> None:
    a = Unit(id="a", name="Grundsatz", type="Referat", alt_name="A 1")
    b = Unit(id="b", name="Grundsatz", type="Referat", alt_name="B 1")
    c = Unit(id="c", name="Grundsatz", type="Referat", alt_name="A 1")
    tasks = [Task(id=x, unit=x, description=x) for x in "abc"]
    data, info = kiras_data(_mini(a, b, c, tasks=tasks), TAG)
    names = _mit_aufgaben(data)
    assert names == ["Grundsatz (a)", "Grundsatz (B 1)", "Grundsatz (c)"]
    assert len(info.renamed) == 3


def test_verwaiste_aufgaben_fehlen_und_werden_gezaehlt() -> None:
    doc = _mini(tasks=[Task(id="1", unit="weg", description="alt"), Task(id="2", unit="m", description="neu")])
    data, info = kiras_data(doc, TAG)
    assert [t["description"] for u in data["units"] for t in u["tasks"] or []] == ["neu"]
    assert info.orphans == 1


def test_ohne_gvpl_alle_einheiten_mit_null() -> None:
    """Regression (Kai, 2026-12-15): ohne Geschaeftsverteilungsplan war ``units`` leer, die Datei
    enthielt nur den Kopf. Jetzt stehen alle Einheiten mit Ebenen darin, ``tasks`` ist null (eine
    leere Liste braeche bei KIRAS die Aehnlichkeitsrechnung)."""
    doc = parse_document("x.json", (ROOT / "examples/organigramm-beispiel.json").read_bytes())
    data = json.loads(to_kiras(doc, TAG))
    assert data["name"] and data["last_exported"] == "2026-12-14T210533Z"
    assert [u["name"] for u in data["units"]] == [u.name or u.id for u in doc.iter_units()]
    assert len(data["units"]) > 1 and all(u["tasks"] is None for u in data["units"])
    assert any(u["directorate_general_name"] for u in data["units"])  # Ebenen sind berechnet


def test_format_passt_zu_kiras() -> None:
    """Felder und Typen wie in ``kiras_api/models.py`` (GVPL, Unit, Task, Subtask)."""
    data = json.loads(to_kiras(_beispiel(), TAG))
    assert set(data) == {"name", "abbreviation", "last_exported", "units"}
    for u in data["units"]:
        assert set(u) == {
            "name",
            "description",
            "directorate_general_name",
            "directorate_general_description",
            "directorate_name",
            "directorate_description",
            "tasks",
        }
        assert isinstance(u["name"], str) and isinstance(u["description"], str)
        assert u["tasks"] is None or len(u["tasks"]) > 0  # nie [] (D-94)
        for t in u["tasks"] or []:
            assert set(t) == {"description", "subtasks"} and isinstance(t["description"], str)
            assert t["subtasks"] is None or all(set(s) == {"description"} for s in t["subtasks"])


def test_api_export_kiras(client) -> None:
    raw = (ROOT / "examples/gvpl-beispiel.json").read_bytes()
    uuid = client.post("/api/documents", files={"files": ("gvpl-beispiel.json", raw, "application/json")}).json()[
        "created"
    ][0]["uuid"]
    r = client.get(f"/api/documents/{uuid}/export?format=kiras")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/json")
    assert r.headers["content-disposition"].split("; filename*")[0].endswith('.kiras.json"')
    assert len([u for u in r.json()["units"] if u["tasks"]]) == 4
    assert client.get(f"/api/documents/{uuid}/export?format=xml").status_code == 400


def test_kiras_ist_kein_speicherformat() -> None:
    """Assistent und PDF-Import speichern weiter nur JSON oder TTL: KIRAS verliert Posten,
    Beziehungen und Layout und ist deshalb nur Exportformat. Gueltiger Durchlauf, damit der
    Abbruch am Format liegt und nicht an fehlenden Angaben."""
    assert SAVE_FORMATS == ("json", "ttl")
    _wizard_build(_durchlauf_bund(), "json")  # derselbe Durchlauf geht mit JSON durch
    with pytest.raises(HTTPException) as exc:
        _wizard_build(_durchlauf_bund(), "kiras")
    assert exc.value.status_code == 422 and "json oder ttl" in str(exc.value.detail)


def test_pdf_import_speichert_kein_kiras() -> None:
    src = (ROOT / "app/api.py").read_text(encoding="utf-8")
    assert src.count("not in SAVE_FORMATS") == 2  # Assistent und PDF-Import nutzen dieselbe Grenze


def test_export_kiras_pseudonymisiert(client) -> None:
    data = json.loads((ROOT / "examples/gvpl-beispiel.json").read_text(encoding="utf-8"))
    data["organisations"][0]["positions"][0]["person"] = {"name": "Erika Muster"}
    data["gvpl"]["tasks"][0]["description"] = "Zuarbeit für Erika Muster"
    raw = json.dumps(data, ensure_ascii=False).encode()
    uuid = client.post("/api/documents", files={"files": ("g.json", raw, "application/json")}).json()["created"][0][
        "uuid"
    ]
    plain = client.get(f"/api/documents/{uuid}/export?format=kiras")
    assert "Erika Muster" in plain.text
    r = client.get(f"/api/documents/{uuid}/export?format=kiras&pseudo=1")
    assert r.status_code == 200 and "-pseudonymisiert-" in r.headers["content-disposition"]
    assert "Erika Muster" not in r.text and len([u for u in r.json()["units"] if u["tasks"]]) == 4


def test_kuerzel_ohne_schraegstrich() -> None:
    root = Unit(id="m", name="Amt für A/B", type="Behörde", is_main=True)
    doc = OrgDocument(title="T", organisations=[root], gvpl=Gvpl(tasks=[Task(id="1", unit="m", description="x")]))
    assert kiras_data(doc, TAG)[0]["abbreviation"] == "Amt für A-B"


def _kommune(*children: Unit) -> OrgDocument:
    root = Unit(
        id="k", name="Stadtverwaltung", type="Stadtverwaltung", carrier="kommune", is_main=True, children=list(children)
    )
    ids = [u.id for c in children for u in c.iter_units()]
    return OrgDocument(
        title="K", organisations=[root], gvpl=Gvpl(tasks=[Task(id=i, unit=i, description=i) for i in ids])
    )


def _ebenen(doc: OrgDocument) -> dict[str, tuple[str | None, str | None]]:
    return {u["name"]: (u["directorate_general_name"], u["directorate_name"]) for u in kiras_data(doc, TAG)[0]["units"]}


def test_kommune_sachgebiet_nennt_seine_abteilung() -> None:
    s = Unit(id="s", name="Sachgebiet S", type="Sachgebiet")
    k = Unit(id="ka", name="Abteilung K", type="Abteilung", children=[s])
    amt = Unit(
        id="amt", name="Sozialamt", type="Amt", children=[k, Unit(id="s2", name="Sachgebiet T", type="Sachgebiet")]
    )
    fd_s = Unit(id="fs", name="Sachgebiet F", type="Sachgebiet")
    fb = Unit(
        id="fb",
        name="Fachbereich 5",
        type="Fachbereich",
        children=[Unit(id="fd", name="Fachdienst D", type="Fachdienst", children=[fd_s])],
    )
    e = _ebenen(_kommune(amt, fb))
    assert e["Sachgebiet S"] == ("Sozialamt", "Abteilung K")
    assert e["Sachgebiet T"] == ("Sozialamt", None)  # direkt unter dem Amt, nennt sich nicht selbst
    assert e["Abteilung K"] == ("Sozialamt", "Abteilung K")  # Gliederungsebene mit eigenen Aufgaben
    assert e["Sachgebiet F"] == ("Fachbereich 5", "Fachdienst D")


def test_unbekannte_typen_sind_keine_ebene() -> None:
    buero = Unit(id="b", name="Büro PStS", type="Büro")
    pst = Unit(id="p", name="PStS", type="Parlamentarische Staatssekretärin", children=[buero])
    pg = Unit(id="pg", name="Projektgruppe X", type="Projektgruppe", children=[Unit(id="r0", name="Referat ohne Typ")])
    sts = Unit(id="st", name="StS", type="Staatssekretär", children=[pg])
    abt = Unit(id="a", name="Abteilung A", type="Abteilung", children=[Unit(id="r", name="Referat ohne Typ A")])
    e = _ebenen(_mini(pst, sts, abt, tasks=[Task(id=i, unit=i, description=i) for i in ("b", "pg", "r0", "r")]))
    assert e["Büro PStS"] == (None, None)
    assert e["Projektgruppe X"] == (None, None)
    assert e["Referat ohne Typ"] == (None, None)
    assert e["Referat ohne Typ A"] == ("Abteilung A", None)


def test_unterabteilung_mit_eigenen_aufgaben_nennt_sich_selbst() -> None:
    ref = Unit(id="r", name="Referat R", type="Referat")
    ua = Unit(id="ua", name="Unterabteilung U", type="Unterabteilung", children=[ref])
    abt = Unit(id="a", name="Abteilung A", type="Abteilung", children=[ua])
    e = _ebenen(_mini(abt, tasks=[Task(id="1", unit="ua", description="x"), Task(id="2", unit="r", description="y")]))
    assert e["Unterabteilung U"] == ("Abteilung A", "Unterabteilung U")
    assert e["Referat R"] == ("Abteilung A", "Unterabteilung U")


def test_namen_eindeutig_advisor_beispiele() -> None:
    for units in (
        (
            Unit(id="a", name="Grundsatz", alt_name="B 1"),
            Unit(id="b", name="Grundsatz", alt_name="C 1"),
            Unit(id="c", name="Grundsatz (B 1)"),
        ),
        (Unit(id="x", name="G"), Unit(id="y", name="G"), Unit(id="z", name="G (x)")),
    ):
        names = _mit_aufgaben(
            kiras_data(_mini(*units, tasks=[Task(id=u.id, unit=u.id, description="t") for u in units]), TAG)[0]
        )
        assert len(set(names)) == 3


def test_zusatzname_kollidiert_nicht_mit_echtem_namen() -> None:
    a = Unit(id="a", name="Grundsatz", type="Referat", alt_name="A 1")
    b = Unit(id="b", name="Grundsatz", type="Referat", alt_name="B 1")
    echt = Unit(id="e", name="Grundsatz (B 1)", type="Referat")
    tasks = [Task(id=x, unit=x, description=x) for x in "abe"]
    names = _mit_aufgaben(kiras_data(_mini(a, b, echt, tasks=tasks), TAG)[0])
    assert len(set(names)) == 3 and "Grundsatz (B 1)" in names


def test_id_zusatz_kollidiert_nicht_mit_spaeterem_echten_namen() -> None:
    a = Unit(id="a", name="Grundsatz", type="Referat", alt_name="X")
    b = Unit(id="b", name="Grundsatz", type="Referat", alt_name="X")
    echt = Unit(id="e", name="Grundsatz (a)", type="Referat")
    tasks = [Task(id=x, unit=x, description=x) for x in "abe"]
    names = _mit_aufgaben(kiras_data(_mini(a, b, echt, tasks=tasks), TAG)[0])
    assert len(set(names)) == 3 and names[2] == "Grundsatz (a)"


def test_kuerzel_zusatz_und_id_zusatz_kollidieren_nicht() -> None:
    """Advisor W40: Kuerzel der einen Einheit gleich der ID der anderen."""
    a = Unit(id="a", name="G", alt_name="y")
    b = Unit(id="y", name="G")
    names = _mit_aufgaben(kiras_data(_mini(a, b, tasks=[Task(id=x, unit=x, description="t") for x in "ay"]), TAG)[0])
    assert names == ["G (y)", "G (y-2)"]


def test_zeitstempel_utc_ohne_doppelpunkt() -> None:
    """D-86 (Kai, 2026-12-14): Zeitstempel statt Datum, damit KIRAS einen zweiten Export am selben
    Tag nicht aus dem Zwischenspeicher bedient; ohne ":" wegen des Dateinamens bei KIRAS."""
    berlin = dt.timezone(dt.timedelta(hours=1))
    stamp = kiras_data(_beispiel(), dt.datetime(2026, 12, 14, 22, 5, 33, tzinfo=berlin))[0]["last_exported"]
    assert stamp == "2026-12-14T210533Z" and ":" not in stamp
    now = kiras_data(_beispiel())[0]["last_exported"]
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{6}Z", now)
