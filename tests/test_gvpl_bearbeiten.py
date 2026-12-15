"""D-90: Geschaeftsverteilungsplan bearbeiten, Server (Oberflaeche folgt in der naechsten Welle).

Vorschau speichert nichts; Speichern legt einen neuen Entwurf an, das Original bleibt. In JSON wird
nur der Block ``gvpl`` ersetzt, in TTL nur die GVPL-Angaben; alles andere bleibt erhalten.
Fehlerhafte Bearbeitungen werden abgelehnt statt still korrigiert. Texte sind fiktiv.
"""

import json
from pathlib import Path
from typing import Any

import pytest
from conftest import make_client
from rdflib import Graph
from rdflib.compare import isomorphic
from test_freigabe import _basic, _client_with_users

from app.gvpl_edit import GvplEditError, apply_raw, parse_edit
from app.parsers import GVPL_MAX_SUBTASKS, GVPL_MAX_TASKS, GVPL_MAX_TEXT, parse_document
from app.writer import serialize

ROOT = Path(__file__).resolve().parent.parent
GVPL = ROOT / "examples" / "gvpl-beispiel.json"
ORGA = ROOT / "examples" / "organigramm-beispiel.json"
MATRIX = ROOT / "examples" / "matrix-beispiel.json"


def _doc(path: Path = GVPL) -> Any:
    return parse_document(path.name, path.read_bytes())


def _edit(tasks: list[dict[str, Any]], **head: Any) -> dict[str, Any]:
    return {"gvpl": {"title": "GVPL neu", "asOf": "2026-12-15", "tasks": tasks, **head}}


NEU = [
    {"id": "a-1", "unit": "org-1-11-1", "description": "Grundsatz neu", "subtasks": [{"description": "Teil eins"}]},
    {"unit": "org-1-11-3", "description": "Ganz neue Aufgabe"},
]


def _upload(client: Any, path: Path = GVPL, name: str | None = None, headers: Any = None) -> str:
    r = client.post(
        "/api/documents",
        files={"files": (name or path.name, path.read_bytes(), "application/octet-stream")},
        headers=headers,
    )
    assert r.status_code == 201, r.text
    return r.json()["created"][0]["uuid"]


# --- Pruefung ---------------------------------------------------------------------------------------


def test_parse_vergibt_fehlende_ids_und_behaelt_vorhandene() -> None:
    gv, notes = parse_edit(_doc(), _edit(NEU))
    assert gv.tasks[0].id == "a-1" and gv.tasks[1].id and gv.tasks[1].id != "a-1"
    assert gv.tasks[0].subtasks[0].id == "a-1.1"
    assert (gv.title, gv.as_of, notes) == ("GVPL neu", "2026-12-15", [])


@pytest.mark.parametrize(
    ("payload", "teil"),
    [
        ({}, "Body muss"),
        ({"gvpl": []}, "Body muss"),
        (_edit("abc"), "„tasks“ muss eine Liste sein"),  # type: ignore[arg-type]
        (_edit([1]), "Aufgabe 1: Objekt erwartet"),
        (_edit([{"unit": "org-1-11-1", "description": "  "}]), "Aufgabe 1: Text fehlt"),
        (_edit([{"unit": "org-1-11-1", "description": 7}]), "Aufgabe 1: Text erwartet"),
        (_edit([{"description": "x"}]), "Aufgabe 1: Einheit fehlt"),
        (_edit([{"unit": "gibt-es-nicht", "description": "x"}]), "gibt es im Organigramm nicht"),
        (
            _edit(
                [
                    {"id": "a", "unit": "org-1-11-1", "description": "x"},
                    {"id": "a", "unit": "org-1-11-1", "description": "y"},
                ]
            ),
            "ID „a“ ist doppelt",
        ),
        (_edit([{"unit": "org-1-11-1", "description": "x", "subtasks": "abc"}]), "„subtasks“ muss eine Liste sein"),
        (
            _edit([{"unit": "org-1-11-1", "description": "x", "subtasks": [{"description": ""}]}]),
            "Teilaufgabe 1.1: Text fehlt",
        ),
        (_edit([{"unit": "org-1-11-1", "description": "x" * (GVPL_MAX_TEXT + 1)}]), "länger als"),
        (_edit([{"unit": "org-1-11-1", "description": "x"}] * (GVPL_MAX_TASKS + 1)), "mehr als"),
        (
            _edit(
                [
                    {
                        "unit": "org-1-11-1",
                        "description": "x",
                        "subtasks": [{"description": "s"}] * (GVPL_MAX_SUBTASKS + 1),
                    }
                ]
            ),
            "mehr als",
        ),
        (_edit([], title=3), "Titel: Text erwartet"),
    ],
)
def test_parse_lehnt_fehler_ab(payload: dict[str, Any], teil: str) -> None:
    with pytest.raises(GvplEditError) as exc:
        parse_edit(_doc(), payload)
    assert teil in exc.value.public


def test_verwaiste_aufgabe_darf_bleiben_aber_nicht_neu_entstehen() -> None:
    data = json.loads(GVPL.read_text(encoding="utf-8"))
    data["gvpl"]["tasks"].append({"id": "alt", "unit": "weg", "description": "Alte Aufgabe"})
    doc = parse_document("g.json", json.dumps(data).encode())
    gv, notes = parse_edit(doc, _edit([{"id": "alt", "unit": "weg", "description": "Alte Aufgabe, umformuliert"}]))
    assert gv.tasks[0].unit == "weg" and any("verwaist" in n for n in notes)
    with pytest.raises(GvplEditError):  # andere ID an derselben fehlenden Einheit: neu, also abgelehnt
        parse_edit(doc, _edit([{"id": "neu", "unit": "weg", "description": "x"}]))


def test_leerer_gvpl_ist_erlaubt() -> None:
    gv, _ = parse_edit(_doc(), _edit([]))
    assert gv.tasks == []


# --- In die Quelldatei schreiben --------------------------------------------------------------------


def test_json_ersetzt_nur_den_gvpl_block() -> None:
    doc = _doc(MATRIX)
    raw = MATRIX.read_bytes()
    unit = next(u.id for u in doc.iter_units() if u.children == [])
    gv, _ = parse_edit(doc, _edit([{"unit": unit, "description": "Neu in der Matrix-Datei"}]))
    new = json.loads(apply_raw("json", raw, gv, doc))
    old = json.loads(raw)
    assert {k: v for k, v in new.items() if k != "gvpl"} == old  # Matrix, Darstellung usw. unveraendert
    again = parse_document("m.json", json.dumps(new).encode())
    assert again.gvpl == gv and again.matrix == doc.matrix


def test_json_legt_gvpl_an_wenn_keiner_da_war() -> None:
    doc = _doc(ORGA)
    gv, _ = parse_edit(doc, _edit([{"unit": "org-1-11-1", "description": "Erste Aufgabe"}]))
    again = parse_document("o.json", apply_raw("json", ORGA.read_bytes(), gv, doc))
    assert again.gvpl == gv and again.unit_count == doc.unit_count


def test_ttl_ersetzt_nur_die_gvpl_angaben() -> None:
    src = _doc()
    ttl = serialize(src, "ttl")
    doc = parse_document("g.ttl", ttl)
    gv, _ = parse_edit(doc, _edit(NEU))
    new_ttl = apply_raw("ttl", ttl, gv, doc)
    again = parse_document("g.ttl", new_ttl)
    assert again.gvpl == gv

    # ohne GVPL sind alter und neuer Graph gleich: nichts anderes wurde angefasst
    def ohne_gvpl(data: bytes) -> Graph:
        d = parse_document("x.ttl", data)
        return Graph().parse(data=serialize(d.model_copy(update={"gvpl": None}), "ttl"), format="turtle")

    assert isomorphic(ohne_gvpl(ttl), ohne_gvpl(new_ttl))
    assert again.unit_count == doc.unit_count and again.position_count == doc.position_count


def test_ttl_zweimal_bearbeiten_hinterlaesst_keine_reste() -> None:
    doc = parse_document("g.ttl", serialize(_doc(), "ttl"))
    first = apply_raw("ttl", serialize(doc, "ttl"), parse_edit(doc, _edit(NEU))[0], doc)
    d1 = parse_document("g.ttl", first)
    second = apply_raw("ttl", first, parse_edit(d1, _edit([]))[0], d1)
    g = Graph().parse(data=second.decode(), format="turtle")
    assert not [s for s, o in g.subject_objects() if str(o).endswith(("#Aufgabe", "#Teilaufgabe"))]
    assert parse_document("g.ttl", second).gvpl.tasks == []  # type: ignore[union-attr]


def test_ttl_doppelte_ids_verweisen_auf_erste_fundstelle() -> None:
    from app.models import OrgDocument, Unit

    root = Unit(
        id="h", name="Haupt", is_main=True, children=[Unit(id="d", name="D-erst"), Unit(id="d", name="D-zweit")]
    )
    ttl = serialize(OrgDocument(title="T", organisations=[root]), "ttl")
    doc = parse_document("d.ttl", ttl)
    gv, _ = parse_edit(doc, _edit([{"unit": "d", "description": "x"}]))
    again = parse_document("d.ttl", apply_raw("ttl", ttl, gv, doc))
    assert again.find(again.gvpl.tasks[0].unit).name == "D-erst"  # type: ignore[union-attr]


# --- API --------------------------------------------------------------------------------------------


def test_vorschau_speichert_nichts(client: Any) -> None:
    uuid = _upload(client)
    before = len(client.get("/api/documents").json()["documents"])
    r = client.post(f"/api/documents/{uuid}/gvpl/vorschau", json=_edit(NEU))
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["tasks"][0]["description"] == "Grundsatz neu" and data["tasks"][0]["unit_name"] == "Referat R1"
    assert data["notes"] == [] and data["as_of"] == "2026-12-15"
    assert len(client.get("/api/documents").json()["documents"]) == before


def test_speichern_legt_neuen_entwurf_an_original_bleibt(client: Any) -> None:
    uuid = _upload(client)
    original = client.get(f"/api/documents/{uuid}/file").content
    r = client.post(f"/api/documents/{uuid}/gvpl", json=_edit(NEU))
    assert r.status_code == 201, r.text
    created = r.json()["created"][0]
    assert created["uuid"] != uuid and created["status"] == "entwurf"
    assert created["filename"] == "gvpl-beispiel-gvpl.json" and created["title"].endswith(
        "(Geschäftsverteilungsplan bearbeitet)"
    )
    assert client.get(f"/api/documents/{uuid}/file").content == original
    tasks = client.get(f"/api/documents/{created['uuid']}/gvpl").json()["tasks"]
    assert [t["description"] for t in tasks] == ["Grundsatz neu", "Ganz neue Aufgabe"]
    # zweites Bearbeiten haengt den Zusatz nicht doppelt an
    r2 = client.post(f"/api/documents/{created['uuid']}/gvpl", json=_edit([]))
    assert r2.json()["created"][0]["filename"] == "gvpl-beispiel-gvpl.json"
    assert r2.json()["created"][0]["title"].count("(Geschäftsverteilungsplan bearbeitet)") == 1


def test_speichern_ttl_dokument(client: Any, tmp_path: Path) -> None:
    ttl = tmp_path / "g.ttl"
    ttl.write_bytes(serialize(_doc(), "ttl"))
    uuid = _upload(client, ttl)
    r = client.post(f"/api/documents/{uuid}/gvpl", json=_edit(NEU))
    assert r.status_code == 201 and r.json()["created"][0]["format"] == "ttl"


def test_fehler_und_formate(client: Any) -> None:
    uuid = _upload(client)
    assert (
        client.post(f"/api/documents/{uuid}/gvpl", json=_edit([{"unit": "weg", "description": "x"}])).status_code == 400
    )
    assert (
        client.post(
            f"/api/documents/{uuid}/gvpl", content=b"kein json", headers={"content-type": "application/json"}
        ).status_code
        == 400
    )
    assert client.post("/api/documents/unbekannt/gvpl", json=_edit([])).status_code == 404
    pdf = client.get(f"/api/documents/{uuid}/pdf", params={"paper": "A4"}).content  # PDF aus der App
    r = client.post("/api/documents", files={"files": ("g.pdf", pdf, "application/pdf")})
    assert r.status_code == 201, r.text
    created = r.json()["created"][0]
    assert created["format"] == "pdf"
    assert client.post(f"/api/documents/{created['uuid']}/gvpl", json=_edit([])).status_code == 409


def test_zu_grosser_body(client: Any) -> None:
    uuid = _upload(client)
    big = b'{"gvpl": {"tasks": [], "title": "' + b"x" * (26 * 1024 * 1024) + b'"}}'
    r = client.post(f"/api/documents/{uuid}/gvpl", content=big, headers={"content-type": "application/json"})
    assert r.status_code == 413


def test_nur_ab_bearbeiter(tmp_path: Path) -> None:
    c = _client_with_users(tmp_path, {"edi": ("pw-e", "editor"), "vie": ("pw-v", "view")})
    editor, viewer = _basic("edi", "pw-e"), _basic("vie", "pw-v")
    uuid = _upload(c, headers=editor)
    for url in (f"/api/documents/{uuid}/gvpl", f"/api/documents/{uuid}/gvpl/vorschau"):
        assert c.post(url, json=_edit([]), headers=viewer).status_code == 403
    assert c.post(f"/api/documents/{uuid}/gvpl", json=_edit([]), headers=editor).status_code == 201
    assert c.get(f"/api/documents/{uuid}/gvpl", headers=viewer).status_code == 200  # lesen bleibt fuer alle


def test_v1_bleibt_lesend(client: Any) -> None:
    uuid = _upload(client)
    assert client.post(f"/api/v1/documents/{uuid}/gvpl", json=_edit([])).status_code in (404, 405)
    assert client.post(f"/api/v1/documents/{uuid}/gvpl/vorschau", json=_edit([])).status_code in (404, 405)


# --- Nacharbeit Advisor W45 -------------------------------------------------------------------------

FREMD_TTL = """
@prefix ox: <https://example.org/vokabular/orgt#> .
@prefix fx: <https://example.org/fremd/> .
@prefix a: <https://example.org/a/> .
@prefix b: <https://example.org/b/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix org: <http://www.w3.org/ns/org#> .
@prefix bo: <https://example.org/bundorgs/> .

fx:organigramm a bo:Organogram ; bo:contains a:h .
a:h a org:Organization ; rdfs:label "Haupt" ; org:hasUnit a:d, b:d .
a:d a org:OrganizationalUnit ; rdfs:label "D-erst" ; org:unitOf a:h .
b:d a org:OrganizationalUnit ; rdfs:label "D-zweit" ; org:unitOf a:h .
fx:plan a ox:Geschaeftsverteilungsplan ; ox:aufgabe fx:t1 .
fx:t1 ox:einheit a:d ; rdfs:label "GEHEIM-ALT-1" ; ox:teilaufgabe [ rdfs:label "GEHEIM-BLANK" ] .
"""


def test_ttl_von_aussen_hinterlaesst_keine_alten_texte() -> None:
    raw = FREMD_TTL.encode()
    doc = parse_document("f.ttl", raw)
    assert [t.description for t in doc.gvpl.tasks] == ["GEHEIM-ALT-1"]  # type: ignore[union-attr]
    gv, _ = parse_edit(doc, _edit([{"unit": "d", "description": "Neu"}]))
    new = apply_raw("ttl", raw, gv, doc)
    assert b"GEHEIM" not in new
    d2 = parse_document("f.ttl", new)
    assert b"GEHEIM" not in apply_raw("ttl", new, parse_edit(d2, _edit([]))[0], d2)


def test_ttl_doppelte_ids_von_aussen_erste_fundstelle() -> None:
    raw = FREMD_TTL.encode()
    doc = parse_document("f.ttl", raw)
    assert sorted(u.id for u in doc.iter_units()) == ["d", "d", "h"]
    gv, _ = parse_edit(doc, _edit([{"unit": "d", "description": "x"}]))
    new = apply_raw("ttl", raw, gv, doc).decode()
    g = Graph().parse(data=new, format="turtle")
    targets = {str(o) for p, o in g.predicate_objects() if str(p).endswith("#einheit")}
    assert targets == {"https://example.org/a/d"}


def test_ttl_behaelt_den_bisherigen_ort() -> None:
    raw = FREMD_TTL.encode()
    doc = parse_document("f.ttl", raw)
    new = apply_raw("ttl", raw, parse_edit(doc, _edit([]))[0], doc).decode()
    g = Graph().parse(data=new, format="turtle")
    plans = [str(s) for s, o in g.subject_objects() if str(o).endswith("#Geschaeftsverteilungsplan")]
    assert plans == ["https://example.org/fremd/plan"]  # fremder Ort bleibt, kein zweiter Plan


def test_doppelte_teilaufgaben_id() -> None:
    payload = _edit(
        [
            {
                "unit": "org-1-11-1",
                "description": "x",
                "subtasks": [{"id": "s", "description": "a"}, {"id": "s", "description": "b"}],
            }
        ]
    )
    with pytest.raises(GvplEditError) as exc:
        parse_edit(_doc(), payload)
    assert "Teilaufgabe 1.2: ID „s“ ist doppelt" in exc.value.public


@pytest.mark.parametrize("bad", ["x" * 201, "a\nb", "a\tb"])
def test_ids_begrenzt(bad: str) -> None:
    with pytest.raises(GvplEditError):
        parse_edit(_doc(), _edit([{"id": bad, "unit": "org-1-11-1", "description": "x"}]))


def test_gesamtgrenze_aufgaben_und_teilaufgaben() -> None:
    from app.gvpl_edit import GVPL_EDIT_MAX_ENTRIES

    per = GVPL_MAX_SUBTASKS
    n = GVPL_EDIT_MAX_ENTRIES // (per + 1) + 1
    tasks = [{"unit": "org-1-11-1", "description": "x", "subtasks": [{"description": "s"}] * per} for _ in range(n)]
    with pytest.raises(GvplEditError) as exc:
        parse_edit(_doc(), _edit(tasks))
    assert "Einträge" in exc.value.public


def test_gespeicherte_datei_ueber_upload_limit_413(tmp_path: Path) -> None:
    c = make_client(tmp_path, max_upload_mb=1)
    ttl = tmp_path / "g.ttl"
    ttl.write_bytes(serialize(_doc(), "ttl"))
    uuid = _upload(c, ttl)
    tasks = [
        {
            "unit": "org-1-11-1",
            "description": "Aufgabe " + "x" * 50,
            "subtasks": [{"description": "Teil " + "y" * 60}] * 100,
        }
        for _ in range(40)
    ]
    r = c.post(f"/api/documents/{uuid}/gvpl", json=_edit(tasks))
    assert r.status_code == 413, r.text[:200]


def test_ohne_anmeldung_und_fremder_origin(tmp_path: Path) -> None:
    c = _client_with_users(tmp_path, {"edi": ("pw-e", "editor")})
    editor = _basic("edi", "pw-e")
    uuid = _upload(c, headers=editor)
    assert c.post(f"/api/documents/{uuid}/gvpl", json=_edit([])).status_code == 401
    bad = {**editor, "Origin": "https://evil.example"}
    assert c.post(f"/api/documents/{uuid}/gvpl", json=_edit([]), headers=bad).status_code == 403


def test_vorschau_meldet_hinweise_des_neuen_stands(client: Any) -> None:
    data = json.loads(GVPL.read_text(encoding="utf-8"))
    data["gvpl"]["tasks"].append({"id": "alt", "unit": "weg", "description": "Alt"})
    raw = json.dumps(data).encode()
    uuid = client.post("/api/documents", files={"files": ("w.json", raw, "application/json")}).json()["created"][0][
        "uuid"
    ]
    r = client.post(
        f"/api/documents/{uuid}/gvpl/vorschau", json=_edit([{"id": "alt", "unit": "weg", "description": "Alt"}])
    )
    assert r.status_code == 200 and any("verwaist" in n for n in r.json()["notes"])


BLANK_TTL = """
@prefix ox: <https://example.org/vokabular/orgt#> .
@prefix ex: <https://example.org/x/> .
@prefix fx: <https://example.org/fremd/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix org: <http://www.w3.org/ns/org#> .
@prefix bo: <https://example.org/bundorgs/> .

ex:organigramm a bo:Organogram ; bo:contains ex:haupt .
ex:haupt a org:Organization ; rdfs:label "Haupt" ; org:hasUnit _:b .
_:b a org:OrganizationalUnit ; rdfs:label "Blank-Einheit" ; org:unitOf ex:haupt .
ex:gvpl a ox:Geschaeftsverteilungsplan ; ox:aufgabe ex:a1 .
ex:a1 ox:einheit _:b ; rdfs:label "alt" ; ox:kennung "a1" ; fx:meta [ rdfs:label "GEHEIM-META" ] .
"""


def _namen(doc: Any) -> list[str]:
    return sorted(u.name for u in doc.iter_units())


def test_bearbeiten_loescht_keine_blank_node_einheit() -> None:
    """Advisor W45 (R1): die Sammlung der GVPL-Knoten folgte orgt:einheit bis in die Einheit."""
    raw = BLANK_TTL.encode()
    doc = parse_document("b.ttl", raw)
    assert _namen(doc) == ["Blank-Einheit", "Haupt"]
    unit = doc.gvpl.tasks[0].unit  # type: ignore[union-attr]
    gv, _ = parse_edit(doc, _edit([{"id": "a1", "unit": unit, "description": "neu"}]))
    new = apply_raw("ttl", raw, gv, doc)
    assert _namen(parse_document("b.ttl", new)) == ["Blank-Einheit", "Haupt"]
    assert b"GEHEIM-META" not in new  # Blank Node unter der Aufgabe ueber ein fremdes Praedikat


def test_bearbeiten_loescht_keine_organisation_hinter_aufgabe() -> None:
    """Advisor W45 (R1, konstruiert): ein Verweis orgt:aufgabe auf eine Organisation."""
    raw = BLANK_TTL.replace(
        "ex:gvpl a ox:Geschaeftsverteilungsplan ; ox:aufgabe ex:a1 .",
        "ex:gvpl a ox:Geschaeftsverteilungsplan ; ox:aufgabe ex:a1, ex:haupt .",
    ).encode()
    doc = parse_document("b.ttl", raw)
    new = apply_raw("ttl", raw, parse_edit(doc, _edit([]))[0], doc)
    assert _namen(parse_document("b.ttl", new)) == ["Blank-Einheit", "Haupt"]


def test_blank_node_einheit_ueber_die_api(client: Any, tmp_path: Path) -> None:
    """Grenze des Modells (Advisor W45, H3): Einheiten als Blank Node bekommen bei jedem Einlesen
    eine neue ID. Eine Bearbeitung mit der ID aus einem frueheren Abruf passt deshalb nicht mehr
    und wird abgelehnt (400); verloren geht dabei nichts."""
    f = tmp_path / "b.ttl"
    f.write_text(BLANK_TTL, encoding="utf-8")
    uuid = _upload(client, f)
    before = client.get(f"/api/documents/{uuid}/file").content
    unit = client.get(f"/api/documents/{uuid}/gvpl").json()["tasks"][0]["unit"]
    r = client.post(f"/api/documents/{uuid}/gvpl", json=_edit([{"id": "a1", "unit": unit, "description": "neu"}]))
    assert r.status_code == 400 and "gibt es im Organigramm nicht" in r.json()["detail"]
    assert client.get(f"/api/documents/{uuid}/file").content == before


ZUSATZTYP_TTL = """
@prefix ox: <https://example.org/vokabular/orgt#> .
@prefix ex: <https://example.org/x/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix org: <http://www.w3.org/ns/org#> .
@prefix bo: <https://example.org/bundorgs/> .

ex:organigramm a bo:Organogram ; bo:contains ex:haupt .
ex:haupt a org:Organization ; rdfs:label "Haupt" ; org:hasUnit ex:r1 .
ex:r1 a org:OrganizationalUnit ; rdfs:label "R1" ; org:unitOf ex:haupt .
ex:gvpl a ox:Geschaeftsverteilungsplan ; ox:aufgabe ex:a1, ex:a2 .
ex:a1 a ox:Aufgabe, skos:Concept ; ox:einheit ex:r1 ; rdfs:label "GEHEIM-A" ; ox:kennung "a1" .
ex:a2 ox:einheit ex:r1 ; rdfs:label "Zwei" ; ox:kennung "a2" ; ox:teilaufgabe ex:s1 .
ex:s1 a skos:Concept ; rdfs:label "GEHEIM-S" .
"""


def test_aufgaben_mit_zusatztyp_werden_entfernt() -> None:
    """Advisor W45 (R1b): Aufgaben und Teilaufgaben mit einem zweiten, fremden Typ (z. B.
    skos:Concept) duerfen keinen alten Text in der Datei hinterlassen."""
    raw = ZUSATZTYP_TTL.encode()
    doc = parse_document("z.ttl", raw)
    gv, _ = parse_edit(doc, _edit([{"id": "a1", "unit": "r1", "description": "Neu"}]))
    new = apply_raw("ttl", raw, gv, doc)
    assert b"GEHEIM" not in new
    assert _namen(parse_document("z.ttl", new)) == ["Haupt", "R1"]
