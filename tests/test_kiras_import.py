"""D-86: KIRAS-Datei als neues Organigramm mit Geschaeftsverteilungsplan uebernehmen.

Aus den Texten fuer Abteilung und Unterabteilung entsteht die Hierarchie, jede Einheit bekommt eine
neue ID. Der Import legt immer ein neues Dokument an. Texte sind fiktiv.
"""

import datetime as dt
import json
from pathlib import Path
from typing import Any

import pytest

from app.editor import check_content
from app.kiras import KIRAS_MAX_UNITS, is_kiras, kiras_data
from app.parsers import ParseError, parse_document
from app.report import build_report
from app.writer import serialize

ROOT = Path(__file__).resolve().parent.parent
TAG = dt.datetime(2026, 12, 14, 21, 0, tzinfo=dt.UTC)


def _kiras(units: list[Any], **head: Any) -> bytes:
    data = {"name": "Beispielministerium", "abbreviation": "BM", "last_exported": "2026-12-14T210000Z", "units": units}
    return json.dumps({**data, **head}, ensure_ascii=False).encode()


def _unit(name: str, al: str | None = None, ual: str | None = None, tasks: Any = None, **extra: Any) -> dict[str, Any]:
    return {
        "name": name,
        "description": extra.get("description", ""),
        "directorate_general_name": al,
        "directorate_general_description": extra.get("al_desc"),
        "directorate_name": ual,
        "directorate_description": None,
        "tasks": tasks if tasks is not None else [{"description": f"Aufgabe {name}", "subtasks": None}],
    }


def _tree(doc: Any) -> list[tuple[int, str, str]]:
    out: list[tuple[int, str, str]] = []

    def walk(u: Any, depth: int) -> None:
        out.append((depth, u.type, u.name))
        for c in u.children:
            walk(c, depth + 1)

    for r in doc.organisations:
        walk(r, 0)
    return out


def test_hierarchie_aus_den_texten() -> None:
    doc = parse_document(
        "x.kiras.json",
        _kiras(
            [
                _unit("Referat R1", "Abteilung A1", al_desc="Zentrales"),
                _unit("Referat R8", "Abteilung A2", "Unterabteilung U1"),
                _unit("Referat R9", "Abteilung A2", "Unterabteilung U1"),
                _unit("Büro ohne Ebene"),
            ]
        ),
    )
    assert _tree(doc) == [
        (0, "Organisation", "Beispielministerium"),
        (1, "Abteilung", "Abteilung A1"),
        (2, "Referat", "Referat R1"),
        (1, "Abteilung", "Abteilung A2"),
        (2, "Unterabteilung", "Unterabteilung U1"),
        (3, "Referat", "Referat R8"),
        (3, "Referat", "Referat R9"),
        (1, "Referat", "Büro ohne Ebene"),
    ]
    assert doc.find("k-a1").purpose == "Zentrales"  # type: ignore[union-attr]
    assert (doc.title, doc.version, doc.organisations[0].alt_name) == (
        "Beispielministerium",
        "2026-12-14T210000Z",
        "BM",
    )
    assert doc.source_format == "kiras" and "Aus KIRAS übernommen" in doc.note


def test_aufgaben_mit_teilaufgaben_und_null() -> None:
    tasks = [
        {"description": "Grundsatz", "subtasks": [{"description": "Leitlinien"}, {"description": "Planung"}]},
        {"description": "Haushalt", "subtasks": None},
    ]
    doc = parse_document("x.json", _kiras([_unit("Referat R1", "Abteilung A1", tasks=tasks)]))
    gv = doc.gvpl
    assert gv is not None and gv.as_of == "2026-12-14T210000Z"
    assert [(t.description, [s.description for s in t.subtasks]) for t in gv.tasks] == [
        ("Grundsatz", ["Leitlinien", "Planung"]),
        ("Haushalt", []),
    ]
    assert {t.unit for t in gv.tasks} == {doc.find("k-r1").id}  # type: ignore[union-attr]
    assert all(t.id for t in gv.tasks) and doc.gvpl_issues == []


def test_eigene_aufgaben_der_ebene_haengen_an_der_ebene() -> None:
    """So schreibt der Export die Aufgaben einer Abteilung/Unterabteilung mit Untereinheiten."""
    doc = parse_document(
        "x.json",
        _kiras(
            [
                _unit("Abteilung A2", "Abteilung A2"),
                _unit("Unterabteilung U1", "Abteilung A2", "Unterabteilung U1"),
                _unit("Referat R8", "Abteilung A2", "Unterabteilung U1"),
                _unit("Beispielministerium"),
            ]
        ),
    )
    assert [n for _, _, n in _tree(doc)].count("Abteilung A2") == 1
    owner = {t.description: doc.find(t.unit).name for t in doc.gvpl.tasks}  # type: ignore[union-attr]
    assert owner == {
        "Aufgabe Abteilung A2": "Abteilung A2",
        "Aufgabe Unterabteilung U1": "Unterabteilung U1",
        "Aufgabe Referat R8": "Referat R8",
        "Aufgabe Beispielministerium": "Beispielministerium",
    }


def test_rundlauf_orgtool_kiras_orgtool() -> None:
    """Hin und zurueck bleiben alle Einheiten mit Ebenen und Aufgaben erhalten, seit D-94 auch
    die ohne Aufgaben (Leitung, Posten und Beziehungen fehlen erwartungsgemaess). Die Reihenfolge
    ordnet der Import nach Ebenen neu; KIRAS ordnet ueber den Namen zu, deshalb Vergleich je Name."""
    src = parse_document("g.json", (ROOT / "examples/gvpl-beispiel.json").read_bytes())
    back = parse_document("g.kiras.json", serialize(src, "kiras"))
    again, _ = kiras_data(back, TAG)
    first, _ = kiras_data(src, TAG)
    assert len(first["units"]) == len(list(src.iter_units()))
    by_name = lambda d: sorted(d["units"], key=lambda u: u["name"])  # noqa: E731
    assert by_name(again) == by_name(first)


def test_unterschiede_zum_organigramm_bleiben_sichtbar() -> None:
    back = parse_document(
        "g.json", serialize(parse_document("g.json", (ROOT / "examples/gvpl-beispiel.json").read_bytes()), "kiras")
    )
    assert all(not u.positions for u in back.iter_units())
    assert back.relations == [] or all(r.origin == "abgeleitet" for r in back.relations)


@pytest.mark.parametrize(
    "units",
    [
        [{"name": ""}],
        [7],
        [{"name": "R", "tasks": "abc"}],
        [{"name": "R", "tasks": [1]}],
        [{"name": "R", "tasks": [{"description": "x", "subtasks": "abc"}]}],
        [{"name": "R", "tasks": [{"description": "x", "subtasks": [3]}]}],
        [{"name": "R", "tasks": [{"description": "x"}]}, {"name": "R", "tasks": [{"description": "y"}]}],
    ],
)
def test_fehlerhafte_eintraege_werden_gemeldet(units: list[Any]) -> None:
    doc = parse_document("x.json", _kiras(units))
    assert doc.gvpl_issues, units
    kinds = {f.kind for f in build_report(doc).findings}
    assert "gvpl" in kinds


def test_units_keine_liste_ist_parsefehler() -> None:
    with pytest.raises(ParseError) as exc:
        parse_document("x.json", _kiras("abc"))  # type: ignore[arg-type]
    assert "units" in exc.value.public
    assert check_content("x.json", _kiras("abc"))["ok"] is False  # type: ignore[arg-type]


def test_obergrenze_einheiten() -> None:
    doc = parse_document("x.json", _kiras([_unit(f"R{i}", tasks=[]) for i in range(KIRAS_MAX_UNITS + 2)]))
    assert sum(1 for u in doc.iter_units() if u.type == "Referat") == KIRAS_MAX_UNITS
    assert any("mehr als" in i for i in doc.gvpl_issues)


def test_erkennung_trennt_kiras_und_organigramm() -> None:
    assert is_kiras({"units": [], "abbreviation": "X"})
    assert not is_kiras({"units": [], "organisations": [], "abbreviation": "X"})
    assert not is_kiras({"units": []})  # ohne Kopfangaben von KIRAS kein Import
    with pytest.raises(ParseError):
        parse_document("x.json", b'{"units": []}')


def test_upload_legt_neues_json_dokument_an(client) -> None:
    raw = _kiras([_unit("Referat R1", "Abteilung A1"), {"name": "", "tasks": None}])
    r = client.post("/api/documents", files={"files": ("bm.kiras.json", raw, "application/json")})
    assert r.status_code == 201, r.text
    entry = r.json()["created"][0]
    assert entry["format"] == "json" and entry["filename"] == "bm.json"
    assert entry["kiras"]["notes"] == ["Einheit 2 hat keinen Namen und fällt weg"]
    stored = client.get(f"/api/documents/{entry['uuid']}/file")
    data = json.loads(stored.content)
    assert "organisations" in data and data["gvpl"]["tasks"][0]["description"] == "Aufgabe Referat R1"
    assert "Hinweise: Einheit 2 hat keinen Namen" in data["document"]["note"]
    doc = client.get(f"/api/documents/{entry['uuid']}").json()
    assert doc["source_format"] == "json"  # Darstellung anpassen und Editor arbeiten wie gewohnt
    again = client.post("/api/documents", files={"files": ("bm.kiras.json", raw, "application/json")})
    assert again.json()["created"][0]["uuid"] != entry["uuid"]  # immer ein neues Dokument


def test_beschreibung_der_abteilung_aus_spaeterer_einheit() -> None:
    doc = parse_document(
        "x.json", _kiras([_unit("R1", "Abteilung A1"), _unit("R2", "Abteilung A1", al_desc="Zentrales")])
    )
    assert doc.find("k-a1").purpose == "Zentrales"  # type: ignore[union-attr]


# --- Nacharbeit Advisor W41 ---------------------------------------------------------------------


def _rundlauf(doc: Any) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    first = kiras_data(doc, TAG)[0]["units"]
    back = parse_document("x.kiras.json", serialize(doc, "kiras"))
    return first, kiras_data(back, TAG)[0]["units"]


def test_rundlauf_ebene_mit_eigenen_aufgaben_ohne_aufgaben_darunter() -> None:
    from app.models import Gvpl, OrgDocument, Task, Unit

    ref = Unit(id="r", name="Referat Z1", type="Referat")
    ua = Unit(
        id="u",
        name="Unterabteilung Y",
        type="Unterabteilung",
        children=[Unit(id="r2", name="Referat Y1", type="Referat")],
    )
    abt = Unit(id="a", name="Abteilung Z", type="Abteilung", children=[ref, ua])
    root = Unit(id="m", name="Ministerium", type="Bundesministerium", is_main=True, children=[abt])
    doc = OrgDocument(
        title="T",
        organisations=[root],
        gvpl=Gvpl(tasks=[Task(id="1", unit="a", description="AL"), Task(id="2", unit="u", description="UAL")]),
    )
    first, again = _rundlauf(doc)
    assert first == again
    e = {u["name"]: u for u in first}
    assert e["Abteilung Z"]["directorate_general_name"] == "Abteilung Z"
    assert e["Unterabteilung Y"]["directorate_name"] == "Unterabteilung Y"
    assert e["Referat Y1"]["tasks"] is None and e["Referat Y1"]["directorate_name"] == "Unterabteilung Y"


def test_rundlauf_eigene_aufgaben_der_wurzel() -> None:
    """KIRAS-name ist der Name der Hauptorganisation, nicht der Dokumenttitel."""
    from app.models import Gvpl, OrgDocument, Task, Unit

    root = Unit(id="m", name="Ministerium", alt_name="M", type="Bundesministerium", is_main=True)
    doc = OrgDocument(
        title="Organisationsplan 2026",
        organisations=[root],
        gvpl=Gvpl(tasks=[Task(id="1", unit="m", description="Leitung")]),
    )
    data = kiras_data(doc, TAG)[0]
    assert data["name"] == "Ministerium"
    back = parse_document("x.json", serialize(doc, "kiras"))
    assert back.unit_count == 1 and back.gvpl.tasks[0].unit == back.organisations[0].id  # type: ignore[union-attr]


def test_wurzelname_mit_abteilung_bleibt_referat() -> None:
    doc = parse_document("x.json", _kiras([_unit("Beispielministerium", "Abteilung A1")]))
    assert ("Referat", "Beispielministerium") in [(t, n) for _, t, n in _tree(doc)]


def test_abteilungsname_mit_unterabteilung_bleibt_referat() -> None:
    doc = parse_document("x.json", _kiras([_unit("Abteilung A1", "Abteilung A1", "Unterabteilung U1")]))
    assert _tree(doc)[-1] == (3, "Referat", "Abteilung A1")


@pytest.mark.parametrize(
    "field", ["directorate_general_name", "directorate_name", "description", "directorate_general_description", "name"]
)
def test_falscher_typ_in_textfeldern_wird_gemeldet(field: str) -> None:
    u = _unit("R1", "Abteilung A1", "Unterabteilung U1")
    u[field] = {"x": 1} if field != "name" else 7
    doc = parse_document("x.json", _kiras([u]))
    assert any(field in i for i in doc.gvpl_issues), doc.gvpl_issues


def test_falscher_typ_im_kopf_wird_gemeldet() -> None:
    doc = parse_document("x.json", _kiras([_unit("R1")], name=["x"], abbreviation=3))
    assert any("„name“" in i for i in doc.gvpl_issues) and any("„abbreviation“" in i for i in doc.gvpl_issues)


def test_abweichende_beschreibung_derselben_ebene_wird_gemeldet() -> None:
    doc = parse_document("x.json", _kiras([_unit("R1", "A", al_desc="Erste"), _unit("R2", "A", al_desc="Zweite")]))
    assert doc.find("k-a1").purpose == "Erste"  # type: ignore[union-attr]
    assert any("Zweite" in i for i in doc.gvpl_issues)


def test_beschreibung_der_ebenen_einheit_bleibt() -> None:
    doc = parse_document("x.json", _kiras([_unit("A", "A", description="Eigene Beschreibung")]))
    assert doc.find("k-a1").purpose == "Eigene Beschreibung"  # type: ignore[union-attr]


@pytest.mark.parametrize(
    ("upload", "stored"),
    [
        ("../../x.kiras.json", "x.json"),
        ("Übersicht \u2013 ÄÖÜ.kiras.json", "Übersicht \u2013 ÄÖÜ.json"),
        ("x.KIRAS.JSON", "x.json"),
        (".kiras.json", "kiras.json"),
        ("bm", "bm.json"),
    ],
)
def test_dateiname_beim_upload(client, upload: str, stored: str) -> None:
    r = client.post("/api/documents", files={"files": (upload, _kiras([_unit("R1")]), "application/json")})
    assert r.json()["created"][0]["filename"] == stored


def test_notiz_kuerzt_hinweise_und_nennt_gesamtzahl(client) -> None:
    lang = "N" * 300
    units = [{"name": "", "tasks": None} for _ in range(29)] + [
        _unit("R1", lang, al_desc="x"),
        _unit("R2", lang, al_desc="y"),
    ]
    entry = client.post("/api/documents", files={"files": ("v.kiras.json", _kiras(units), "application/json")}).json()[
        "created"
    ][0]
    notes = entry["kiras"]["notes"]
    assert len(notes) == 30 and max(len(n) for n in notes) <= 200
    note = json.loads(client.get(f"/api/documents/{entry['uuid']}/file").content)["document"]["note"]
    assert note.endswith("… (30 insgesamt)")


def test_duplikate_unterscheiden_zusammenfuehren_und_mehrfach() -> None:
    doc = parse_document("x.json", _kiras([_unit("A", "A"), _unit("A", "A"), _unit("R", "A"), _unit("R", "A")]))
    assert any(
        "„A“ steht mehrfach in der Datei und wird mit der gleichnamigen Ebene zusammengeführt" in i
        for i in doc.gvpl_issues
    )
    assert any("„R“ steht mehrfach in der Datei und wird mehrfach übernommen" in i for i in doc.gvpl_issues)


def test_sachgebiet_mit_untereinheiten_ist_eigene_ebene() -> None:
    from app.models import Gvpl, OrgDocument, Task, Unit

    sg = Unit(id="s", name="Sachgebiet S", type="Sachgebiet", children=[Unit(id="t", name="Team T", type="Team")])
    amt = Unit(id="amt", name="Sozialamt", type="Amt", children=[sg])
    root = Unit(id="k", name="Stadtverwaltung", type="Stadtverwaltung", carrier="kommune", is_main=True, children=[amt])
    doc = OrgDocument(title="K", organisations=[root], gvpl=Gvpl(tasks=[Task(id="1", unit="s", description="x")]))
    u = next(x for x in kiras_data(doc, TAG)[0]["units"] if x["name"] == "Sachgebiet S")
    assert (u["directorate_general_name"], u["directorate_name"]) == ("Sozialamt", "Sachgebiet S")


def test_gleichnamige_ebene_ohne_aufgaben_bleibt_einmal() -> None:
    """Advisor W48: Eine Abteilung ohne Aufgaben und ihr gleichnamiges Referat mit Aufgaben
    bekommen keinen Zusatz; sonst haette das Referat in KIRAS einen neuen Namen und die Abteilung
    stuende beim Import als Referat unter sich selbst."""
    from app.models import Gvpl, OrgDocument, Task, Unit

    ref = Unit(id="g1", name="Grundsatz", type="Referat", alt_name="G 1")
    abt = Unit(id="g", name="Grundsatz", type="Abteilung", alt_name="G", children=[ref])
    root = Unit(id="m", name="Ministerium", type="Bundesministerium", is_main=True, children=[abt])
    doc = OrgDocument(title="T", organisations=[root], gvpl=Gvpl(tasks=[Task(id="1", unit="g1", description="x")]))
    data, info = kiras_data(doc, TAG)
    assert [u["name"] for u in data["units"]] == ["Ministerium", "Grundsatz", "Grundsatz"] and info.renamed == []
    back = parse_document("x.kiras.json", serialize(doc, "kiras"))
    assert sorted(u.name for u in back.iter_units()) == ["Grundsatz", "Ministerium"]  # Ebene nicht doppelt
    # bekannte Grenze (D-86): das gleichnamige Referat geht in seiner Abteilung auf, die Aufgabe bleibt
    assert [back.find(t.unit).name for t in back.gvpl.tasks] == ["Grundsatz"]  # type: ignore[union-attr]


def test_wurzel_gleichnamig_mit_einheit_bekommt_keinen_zusatz() -> None:
    """Advisor W48: Heisst die Wurzel wie eine Einheit mit Aufgaben, bleibt die Wurzel ohne Zusatz
    (der Kopf ``name`` traegt ihren Namen); sonst entstuende beim Import eine zweite Wurzel."""
    from app.models import Gvpl, OrgDocument, Task, Unit

    z = Unit(id="z", name="Zentrale", type="Referat")
    root = Unit(id="m", name="Zentrale", alt_name="BM", type="Bundesministerium", is_main=True, children=[z])
    doc = OrgDocument(title="T", organisations=[root], gvpl=Gvpl(tasks=[Task(id="1", unit="z", description="x")]))
    data, _ = kiras_data(doc, TAG)
    assert data["units"][0]["name"] == "Zentrale" and data["units"][0]["tasks"] is None
    back = parse_document("x.kiras.json", serialize(doc, "kiras"))
    assert [u.name for u in back.iter_units()].count("Zentrale (BM)") == 0
