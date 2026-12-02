"""W17 / D-54: Traeger, Ebenen je Traeger, Relationen, Positionsfelder, TTL hasUnit/unitOf."""

import json
from pathlib import Path

from conftest import EXAMPLE_JSON, REPO

from app.colors import RANK_ABTEILUNG, RANK_REFERAT, RANK_UNTERABTEILUNG, rank_map, type_rank
from app.metrics import compute_metrics, metrics_csv
from app.models import OrgDocument, Position, Unit
from app.orgmodell import ist_bund, norm_behoerdenstufe, norm_traeger, traeger_von
from app.parsers import parse_document
from app.pseudonym import pseudonymize_document, pseudonymize_raw
from app.report import build_report

KOMMUNE_JSON = REPO / "examples" / "kommune-beispiel.json"
W17_TTL = Path(__file__).parent / "fixtures" / "w17.ttl"


def _doc(path: Path) -> OrgDocument:
    return parse_document(path.name, path.read_bytes())


def _kinds(doc: OrgDocument) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for f in build_report(doc).findings:
        out.setdefault(f.kind, []).append(f.unit_id)
    return out


# --- Normierung --------------------------------------------------------------------------------


def test_norm_traeger() -> None:
    assert norm_traeger("Bund") == "bund"
    assert norm_traeger("Land") == "land"
    assert norm_traeger("Freistaat") == "land"
    assert norm_traeger("Kommune") == "kommune"
    assert norm_traeger("Landkreis") == "kommune"  # nicht "land"
    assert norm_traeger("Stadt") == "kommune"
    assert norm_traeger("Anstalt des öffentlichen Rechts") == "mittelbar"
    assert norm_traeger("Mittelbar") == "mittelbar"
    assert norm_traeger("Galaxis") == ""
    assert norm_traeger("") == ""


def test_norm_behoerdenstufe() -> None:
    assert norm_behoerdenstufe("Oberste Behörde") == "oberste"
    assert norm_behoerdenstufe("Bundesoberbehörde") == "obere"
    assert norm_behoerdenstufe("Oberbehörde") == "obere"
    assert norm_behoerdenstufe("Mittelbehörde") == "mittlere"
    assert norm_behoerdenstufe("Bezirksregierung") == "mittlere"
    assert norm_behoerdenstufe("untere") == "untere"
    assert norm_behoerdenstufe("irgendwas") == ""


def test_status_norm_und_bemerkung() -> None:
    assert Position(status="N.N.").status_norm == "unbesetzt"
    assert Position(status="Ist Ansprechperson bis auf Weiteres").status_norm == "vertreten"
    assert Position(status="VertretenDurchAnsprechperson").status_norm == "vertreten"
    assert Position(status="besetzt").status_norm == "besetzt"
    assert Position(status="").status_norm == ""
    assert Position(status="Stellvertretung").status_is_remark
    assert not Position(status="N.N.").status_is_remark


def test_statustext_als_bemerkung_beim_parsen() -> None:
    doc = _doc(EXAMPLE_JSON)
    stv = [p for u in doc.iter_units() for p in u.positions if p.status == "Stellvertretung"]
    assert stv and all(p.remark == "Stellvertretung" for p in stv)
    assert all(p.status == "Stellvertretung" for p in stv)  # Quelle bleibt unveraendert
    assert len(_kinds(doc)["status_als_bemerkung"]) == 3  # 2x Stellvertretung, 1x Vorsitzender


# --- Kommune -----------------------------------------------------------------------------------


def test_kommune_beispiel_felder() -> None:
    doc = _doc(KOMMUNE_JSON)
    stadt = doc.find("stadt")
    assert stadt is not None
    assert (stadt.carrier, stadt.authority_level, stadt.ags) == ("Kommune", "untere", "01234567")
    assert traeger_von(doc) == "kommune"
    assert not ist_bund(doc)
    a51 = doc.find("a51")
    assert a51 is not None and a51.kgst_code == "51"
    sg = doc.find("a10-2")
    assert sg is not None and sg.positions[0].deputy == "Amtsleitung Hauptamt"
    assert sg.positions[0].status_norm == "vertreten"


def test_kommune_abteilung_steht_unter_dem_amt() -> None:
    """Regression: in der Kommune landete eine Abteilung auf der Ebene einer Bundesabteilung
    (gleiche Zeile und Farbe wie das Amt darueber)."""
    doc = _doc(KOMMUNE_JSON)
    ranks = rank_map(doc)
    assert ranks["a51"] == RANK_ABTEILUNG  # Amt
    assert ranks["a51-1"] == RANK_UNTERABTEILUNG  # Abteilung: eine Ebene unter dem Amt
    assert ranks["a51-1"] > ranks["a51"]
    assert ranks["a10-1"] == ranks["a51-1"]  # Sachgebiet = Abteilung = unterste Ebene


def test_bund_bleibt_bei_d30() -> None:
    abt = Unit(id="a", name="Abteilung", type="Abteilung")
    assert type_rank(abt) == RANK_ABTEILUNG
    assert type_rank(abt, "bund") == RANK_ABTEILUNG
    assert type_rank(abt, "land") == RANK_ABTEILUNG
    assert type_rank(abt, "kommune") == RANK_UNTERABTEILUNG
    assert type_rank(Unit(id="r", name="R", type="Referat"), "bund") == RANK_REFERAT


def test_ebenen_label_der_quelle_gewinnt() -> None:
    u = Unit(id="x", name="Bereich Bauen", type="Bereich", level_label="Fachbereich")
    assert type_rank(u, "kommune") == RANK_ABTEILUNG
    assert type_rank(Unit(id="y", name="X", type="Bereich", level_label="Referat")) == RANK_REFERAT


def test_kommune_kennzahlen() -> None:
    m = compute_metrics(_doc(KOMMUNE_JSON))
    namen = {row["ebene"]: row["name"] for row in m["pro_ebene"]}
    assert namen[0] == "Verwaltungsspitze"
    assert namen[2] == "Amt / Fachbereich"
    assert m["abteilungen"] is None and m["referate"] is None and m["referate_pro_abteilung"] is None
    csv = metrics_csv(m)
    assert "Einheiten vom Typ Abteilung;-" in csv and "Einheiten vom Typ Referat;-" in csv
    # Bund unveraendert
    assert compute_metrics(_doc(EXAMPLE_JSON))["abteilungen"] == 6


def test_kommune_ohne_ggo_und_mit_externer_aufsicht() -> None:
    doc = _doc(KOMMUNE_JSON)
    kinds = _kinds(doc)
    assert not set(kinds) & {"ggo_abteilung", "ggo_unterabteilung", "relation_unbekannt", "traeger_unklar"}
    assert not set(kinds) & {"typ_unbekannt", "angabe_unbekannt"}
    rel = doc.relations[0]
    assert (rel.kind, rel.source, rel.target, rel.source_label) == (
        "rechtsaufsicht",
        "kreis",
        "stadt",
        "Beispielkreis (Kommunalaufsicht)",
    )


# --- TTL: hasUnit/unitOf, Zyklen, Relationen ---------------------------------------------------


def test_ttl_has_unit_ohne_unit_of_haengt_unter_dem_elternteil() -> None:
    """Regression: org:hasUnit wurde ignoriert; die Einheit stand als eigene Wurzel."""
    doc = _doc(W17_TTL)
    assert doc.parent_map()["abt-a"] == "root"
    assert "abt-a" not in {r.id for r in doc.organisations}


def test_ttl_widerspruch_unit_of_gewinnt() -> None:
    doc = _doc(W17_TTL)
    assert doc.parent_map()["ref-1"] == "abt-a"
    assert _kinds(doc)["ttl_widerspruch"] == ["ref-1"]


def test_ttl_zyklus_verliert_keine_einheiten() -> None:
    """Regression: zwei Einheiten mit gegenseitigem org:unitOf hingen nur aneinander und
    fehlten im Dokument (weder Wurzel noch Kind einer Wurzel)."""
    doc = _doc(W17_TTL)
    ids = {u.id for u in doc.iter_units()}
    assert {"ref-x", "ref-y"} <= ids
    assert len(_kinds(doc)["zyklus"]) == 1


def test_ttl_felder_und_relationen() -> None:
    doc = _doc(W17_TTL)
    root = doc.find("root")
    assert root is not None and root.carrier == "Bund" and root.authority_level == "Oberste Behörde"
    assert ist_bund(doc)
    post = doc.find("abt-a").positions[0]  # type: ignore[union-attr]
    assert (post.deputy, post.remark, post.status_norm) == (
        "Unterabteilungsleitung A1",
        "bis auf Weiteres",
        "vertreten",
    )
    fach = [r for r in doc.relations if r.kind == "fachaufsicht"]
    assert fach and fach[0].target_label == "Nachgeordnetes Bundesamt"
    kinds = _kinds(doc)
    assert "relation_unbekannt" not in kinds  # Aufsicht nach aussen ist erlaubt
    betreut = sorted((r.target, r.origin) for r in doc.relations if r.kind == "betreut")
    assert betreut == [("abt-a", "abgeleitet"), ("abt-b", "abgeleitet")]
    assert kinds["betreut_abgeleitet"] == ["pst", "pst"]


# --- JSON-Relationen und weitere Pruefungen ----------------------------------------------------


def _json(extra: dict, units: list[dict]) -> OrgDocument:
    data = {
        "document": {"title": "T"},
        "organisations": [
            {
                "id": "root",
                "type": "Bundesministerium",
                "name": "BM",
                "isMainOrganisation": True,
                "organisations": units,
            }
        ],
        **extra,
    }
    return parse_document("t.json", json.dumps(data).encode())


def test_explizite_betreuung_hat_vorrang_vor_der_abgeleiteten() -> None:
    units = [
        {"id": "p", "type": "Parlamentarischer Staatssekretär", "name": "PStS (Abteilung Z)"},
        {"id": "z", "type": "Abteilung", "name": "Abteilung Z", "altName": "Z"},
    ]
    doc = _json({"relationen": [{"art": "betreut", "von": "p", "zu": "z"}]}, units)
    assert [(r.source, r.target, r.origin) for r in doc.relations] == [("p", "z", "explizit")]
    assert "betreut_abgeleitet" not in _kinds(doc)


def test_relation_ins_leere_und_unbekannte_art() -> None:
    units = [{"id": "a", "type": "Abteilung", "name": "Abteilung A"}]
    doc = _json(
        {
            "relations": [
                {"type": "betreut", "from": "a", "to": "gibts-nicht"},
                {"type": "fachaufsicht", "from": "a", "to": "auch-nicht"},  # extern ohne Label
                {"type": "kooperiert", "from": "root", "to": "a"},
            ]
        },
        units,
    )
    kinds = _kinds(doc)
    assert kinds["relation_unbekannt"] == ["a", "a"]
    assert kinds["relation_art"] == ["root"]


def test_doppelte_id_angaben_und_kuerzel() -> None:
    units = [
        {"id": "x", "type": "Abteilung", "name": "Abteilung X", "altName": "X"},
        {"id": "x", "type": "Referat", "name": "Referat X 2", "altName": "X 1"},
    ]
    doc = _json({}, units)
    doc.organisations[0].carrier = "Galaxis"
    doc.organisations[0].ags = "123"
    kinds = _kinds(doc)
    assert kinds["doppelte_id"] == ["x"]
    assert kinds["kuerzel_abweichung"] == ["x"]
    assert kinds["angabe_unbekannt"] == ["root", "root"]


def test_traeger_unklar_nur_ohne_angabe_und_ohne_bund() -> None:
    doc = parse_document(
        "t.json",
        json.dumps({"organisations": [{"id": "r", "type": "Behörde", "name": "Amt für Beispiele"}]}).encode(),
    )
    assert _kinds(doc)["traeger_unklar"] == ["r"]
    assert "traeger_unklar" not in _kinds(_doc(EXAMPLE_JSON))  # Bund an der Wurzel erkannt


def test_land_traeger_schaltet_ggo_ab() -> None:
    units = [{"id": "a", "type": "Abteilung", "name": "Abteilung A"}]
    doc = _json({}, units)
    assert "ggo_abteilung" in _kinds(doc)
    doc.organisations[0].carrier = "Land"
    assert "ggo_abteilung" not in _kinds(doc)
    doc.organisations[0].carrier = "Bund"
    doc.organisations[0].authority_level = "Bundesoberbehörde"  # GGO gilt nur fuer Ministerien
    assert "ggo_abteilung" not in _kinds(doc)


def test_person_in_mehreren_referaten() -> None:
    def ref(i: str) -> dict:
        return {
            "id": i,
            "type": "Referat",
            "name": f"Referat {i}",
            "positions": [{"positionType": "Referatsleitung", "person": {"name": "Erika Beispiel"}}],
        }

    doc = _json({}, [ref("r1"), ref("r2")])
    assert _kinds(doc)["person_mehrfach"] == ["r1"]


# --- Datenschutz: Vertretung nennt Personen ----------------------------------------------------


def test_vertretung_wird_pseudonymisiert() -> None:
    """DSGVO: das neue Feld `deputy` kann einen Klarnamen enthalten und darf weder im
    pseudonymisierten Dokument noch in der pseudonymisierten Quelldatei stehen bleiben."""
    units = [
        {
            "id": "r1",
            "type": "Referat",
            "name": "Referat 1",
            "positions": [
                {
                    "positionType": "Referatsleitung",
                    "person": {"name": "Erika Beispiel"},
                    "deputy": "Max Mustermann",
                    "remark": "vertreten durch Max Mustermann",
                }
            ],
        }
    ]
    data = {"organisations": [{"id": "root", "type": "Bundesministerium", "name": "BM", "organisations": units}]}
    raw = json.dumps(data).encode()
    doc = parse_document("t.json", raw)
    mapping: dict[str, str] = {}
    pdoc = pseudonymize_document(doc, mapping)
    p = pdoc.find("r1").positions[0]  # type: ignore[union-attr]
    assert "Mustermann" not in p.deputy and p.deputy.startswith("Person ")
    assert "Mustermann" not in p.remark
    praw = pseudonymize_raw("t.json", raw, mapping).decode()
    assert "Mustermann" not in praw and "Erika Beispiel" not in praw


def test_versionsvergleich_meldet_wechsel_der_vertretung() -> None:
    from app.compare import compare_documents

    def doc(deputy: str) -> OrgDocument:
        units = [
            {
                "id": "r1",
                "type": "Referat",
                "name": "Referat 1",
                "positions": [{"positionType": "Leitung", "deputy": deputy}],
            }
        ]
        return _json({}, units)

    res = compare_documents(doc("Referat 2"), doc("Referat 3"))
    ch = [c for c in res["changes"] if c["unit_id"] == "r1"]
    assert ch and ch[0]["kind"] == "posten_geaendert" and "Vertretung: Referat 3" in ch[0]["detail"]


def test_suche_findet_vertretung() -> None:
    from app.search import search_document

    res = search_document(_doc(KOMMUNE_JSON), "Amtsleitung Hauptamt")
    hits = {h["unit_id"]: h["matches"] for h in res["hits"]}  # type: ignore[index, union-attr]
    assert "deputy" in hits["a10-2"]
