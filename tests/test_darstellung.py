"""Darstellung anpassen (D-73): Reihenfolge und Farbe je Kaestchen, Querbeziehungen in der Karte.

Fragen aus dem Test einer Kollegin: Abteilungen im Baum umsortieren, Farbe pro Kaestchen setzen,
Querbeziehungen (betreut, Aufsichten) sichtbar machen. Gespeichert wird als neue Version.
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest
from test_freigabe import _basic, _client_with_users

from app import darstellung
from app.darstellung import DarstellungError, apply_raw, check_color, cross_relations, ink_for, parse_changes
from app.layout import make_layout
from app.parsers import parse_document
from app.pdf import render_pdf
from app.svg import render_svg
from app.writer import serialize


def _data(**extra: Any) -> dict[str, Any]:
    return {
        "document": {"title": "Darstellung", "version": "2026-12-10"},
        "organisations": [
            {
                "id": "m",
                "type": "Bundesministerium",
                "name": "Bundesministerium für Beispiele",
                "isMainOrganisation": True,
                "contact": {"email": "poststelle@example.org"},
                "organisations": [
                    {"id": "dw", "type": "Abteilung", "name": "Abteilung DW", "altName": "DW"},
                    {"id": "s", "type": "Abteilung", "name": "Abteilung S", "altName": "S"},
                    {"id": "z", "type": "Abteilung", "name": "Abteilung Z", "altName": "Z"},
                ],
            }
        ],
        **extra,
    }


def _doc(data: dict[str, Any] | None = None, name: str = "d.json") -> Any:
    return parse_document(name, json.dumps(data or _data()).encode())


def _kids(doc: Any) -> list[str]:
    return [c.id for c in doc.organisations[0].children]


# --- Reihenfolge ------------------------------------------------------------------------------


def test_natuerliche_reihenfolge_ohne_angabe() -> None:
    assert _kids(_doc()) == ["dw", "s", "z"]


def test_layout_order_ueberstimmt_kuerzel_sortierung() -> None:
    """Regression: vorher galt immer die Kuerzel-Sortierung, S liess sich nicht vor DW stellen."""
    data = _data()
    kids = data["organisations"][0]["organisations"]
    kids[0]["layout"] = {"order": 3}
    kids[1]["layout"] = {"order": 1}
    kids[2]["layout"] = {"order": 2}
    assert _kids(_doc(data)) == ["s", "z", "dw"]


def test_einheiten_ohne_order_kommen_danach() -> None:
    data = _data()
    data["organisations"][0]["organisations"][2]["layout"] = {"order": "1"}
    assert _kids(_doc(data)) == ["z", "dw", "s"]


@pytest.mark.parametrize("value", [True, "x", 1.5, {"a": 1}, "9999999"])
def test_ungueltige_order_wird_ignoriert(value: object) -> None:
    data = _data()
    data["organisations"][0]["organisations"][2]["layout"] = {"order": value}
    assert _kids(_doc(data)) == ["dw", "s", "z"]


def test_changes_pruefen_permutation() -> None:
    doc = _doc()
    ch = parse_changes(doc, {"order": {"m": ["s", "dw", "z"]}})
    assert ch.positions() == {"s": 1, "dw": 2, "z": 3}
    for bad in (
        {"order": {"m": ["s", "dw"]}},  # unvollstaendig
        {"order": {"m": ["s", "s", "dw", "z"]}},  # doppelt
        {"order": {"x": []}},  # unbekannte Eltern-Einheit
        {"order": {"m": "s,dw,z"}},
        {"order": []},
        "kaputt",
    ):
        with pytest.raises(DarstellungError):
            parse_changes(doc, bad)


def test_oberste_ebene_umsortieren() -> None:
    data = _data()
    data["organisations"] += [
        {"id": "b", "type": "Gremium", "name": "Beirat B"},
        {"id": "a", "type": "Gremium", "name": "Beirat A"},
    ]
    doc = _doc(data)
    assert [u.id for u in doc.organisations] == ["m", "a", "b"]
    ch = parse_changes(doc, {"order": {"": ["m", "b", "a"]}})
    new = parse_document("d.json", apply_raw("json", json.dumps(data).encode(), ch, doc))
    assert [u.id for u in new.organisations] == ["m", "b", "a"]


def test_nicht_eindeutige_id_wird_abgelehnt() -> None:
    data = _data()
    data["organisations"][0]["organisations"][2]["id"] = "s"
    doc = _doc(data)
    with pytest.raises(DarstellungError, match="nicht eindeutig"):
        parse_changes(doc, {"colors": {"s": "#ffffff"}})


# --- Farbe ------------------------------------------------------------------------------------


def test_farbe_normalisieren_und_schrift_waehlen() -> None:
    assert darstellung.normalize_color("#ABC") == "#aabbcc"
    assert darstellung.normalize_color("#11223344") == "#112233"
    assert darstellung.normalize_color("rot") is None
    assert ink_for("#ffffff") == ("#14181f", pytest.approx(17.6, abs=0.5))
    assert ink_for("#1f3a5f")[0] == "#ffffff"
    assert check_color("#fff")["ok"] is True


def test_farbe_mit_zu_wenig_kontrast_wird_abgelehnt() -> None:
    # Mittelgrau: weder dunkle noch weisse Schrift erreicht 4,5:1
    assert check_color("#7a7a7a")["ok"] is False
    with pytest.raises(DarstellungError, match=r"4\.5:1"):
        parse_changes(_doc(), {"colors": {"s": "#7a7a7a"}})
    with pytest.raises(DarstellungError):
        parse_changes(_doc(), {"colors": {"s": "rot"}})
    with pytest.raises(DarstellungError):
        parse_changes(_doc(), {"colors": {"x": "#ffffff"}})


def test_json_quelle_behaelt_alle_anderen_angaben() -> None:
    data = _data()
    data["organisations"][0]["organisations"][1]["layout"] = {"style": "default", "bgColor": "#000000"}
    raw = json.dumps(data).encode()
    doc = _doc(data)
    ch = parse_changes(doc, {"order": {"m": ["s", "dw", "z"]}, "colors": {"s": "#dbeafe", "z": "#ffeedd", "dw": ""}})
    out = json.loads(apply_raw("json", raw, ch, doc))
    root = out["organisations"][0]
    assert root["contact"] == {"email": "poststelle@example.org"}
    by_id = {c["id"]: c for c in root["organisations"]}
    assert by_id["s"]["layout"] == {"style": "default", "bgColor": "#dbeafe", "order": 1}
    assert by_id["dw"]["layout"] == {"order": 2}
    new = parse_document("d.json", json.dumps(out).encode())
    assert _kids(new) == ["s", "dw", "z"]
    assert {u.id: u.bg_color for u in new.iter_units()}["s"] == "#dbeafe"


def test_ttl_reihenfolge_und_farbe_roundtrip() -> None:
    doc = _doc()
    ttl = serialize(doc, "ttl")
    tdoc = parse_document("d.ttl", ttl)
    assert [c.alt_name for c in tdoc.organisations[0].children] == ["DW", "S", "Z"]
    by_alt = {c.alt_name: c.id for c in tdoc.organisations[0].children}
    ch = parse_changes(
        tdoc,
        {
            "order": {tdoc.organisations[0].id: [by_alt["Z"], by_alt["DW"], by_alt["S"]]},
            "colors": {by_alt["S"]: "#fde68a"},
        },
    )
    new = parse_document("d.ttl", apply_raw("ttl", ttl, ch, tdoc))
    kids = new.organisations[0].children
    assert [c.alt_name for c in kids] == ["Z", "DW", "S"]
    assert {c.alt_name: c.bg_color for c in kids}["S"] == "#fde68a"
    # zweite Aenderung ersetzt die alte Angabe statt eine zweite anzuhaengen
    ch2 = parse_changes(new, {"colors": {by_alt["S"]: ""}})
    again = parse_document("d.ttl", apply_raw("ttl", apply_raw("ttl", ttl, ch, tdoc), ch2, new))
    assert {c.alt_name: c.bg_color for c in again.organisations[0].children}["S"] == ""
    assert [c.alt_name for c in again.organisations[0].children] == ["Z", "DW", "S"]


def test_writer_exportiert_farbe_und_reihenfolge() -> None:
    data = _data()
    data["organisations"][0]["organisations"][2]["layout"] = {"order": 1, "bgColor": "#dbeafe"}
    doc = _doc(data)
    out = json.loads(serialize(doc, "json"))
    z = next(c for c in out["organisations"][0]["organisations"] if c["id"] == "z")
    assert z["layout"] == {"bgColor": "#dbeafe", "order": 1}
    back = parse_document("d.ttl", serialize(doc, "ttl"))
    first = back.organisations[0].children[0]
    assert (first.alt_name, first.bg_color, first.sort_order) == ("Z", "#dbeafe", 1)


def test_svg_schrift_passt_zur_dokumentfarbe() -> None:
    """Regression: auf eigener Farbe blieb die Schrift var(--ot-fg) - im Dunkelmodus hell auf hell."""
    data = _data()
    kids = data["organisations"][0]["organisations"]
    kids[0]["layout"] = {"bgColor": "#fff7d6"}
    kids[1]["layout"] = {"bgColor": "#1f3a5f"}
    doc = _doc(data)
    svg = render_svg(doc, make_layout(doc, "tree"), scheme="aus")
    assert 'data-id="dw" style="--ot-card:#fff7d6;--ot-fg:#14181f;' in svg
    assert 'data-id="s" style="--ot-card:#1f3a5f;--ot-fg:#ffffff;' in svg
    # mit Farbschema gilt das Schema, keine eigene Schrift
    assert "--ot-fg:#ffffff" not in render_svg(doc, make_layout(doc, "tree"), scheme="ebenen")


@pytest.mark.parametrize("layout", ["force", "radial", "sunburst", "treemap"])
def test_dokumentfarbe_kommt_gegen_die_karten_css_an(layout: str) -> None:
    """Regression: CSS fill:var(--ot-card) schlug das fill-Attribut, die Farbe war im Browser weg."""
    data = _data()
    data["organisations"][0]["organisations"][1]["layout"] = {"bgColor": "#1f3a5f"}
    doc = _doc(data)
    svg = render_svg(doc, make_layout(doc, layout))
    assert re.search(r'<g [^>]*data-id="s"[^>]*style="--ot-card:#1f3a5f', svg)


def test_pdf_mit_dokumentfarben() -> None:
    data = _data()
    data["organisations"][0]["organisations"][1]["layout"] = {"bgColor": "#1f3a5f"}
    assert render_pdf(_doc(data)).startswith(b"%PDF")


# --- Querbeziehungen ----------------------------------------------------------------------------


REL_DATA = _data(
    relations=[
        {"type": "dienstaufsicht", "from": "s", "to": "z"},
        {"type": "fachaufsicht", "from": "dw", "to": "z"},
        {"type": "dienstaufsicht", "from": "s", "to": "z"},  # doppelt
        {"type": "rechtsaufsicht", "from": "m", "to": "extern-1"},  # Ziel nicht im Dokument
    ]
)


def test_querbeziehungen_auswahl() -> None:
    rels = cross_relations(_doc(REL_DATA))
    assert [(r.kind, r.source, r.target) for r in rels] == [("dienstaufsicht", "s", "z"), ("fachaufsicht", "dw", "z")]


def test_querbeziehungen_im_baum_gestrichelt_mit_legende() -> None:
    """Regression: vorher wurden Beziehungen ausser "angebunden" nur im Detailbereich gezeigt."""
    doc = _doc(REL_DATA)
    svg = render_svg(doc, make_layout(doc, "tree"))
    assert svg.count('class="ot-rel ot-rel-dienstaufsicht"') == 2  # Linie + Legende
    assert 'marker-end="url(#ot-arrow)"' in svg
    assert "Abteilung S: Dienstaufsicht → Abteilung Z" in svg
    assert ">Fachaufsicht</text>" in svg
    off = render_svg(doc, make_layout(doc, "tree"), relations=False)
    assert "ot-rel ot-rel" not in off


@pytest.mark.parametrize("layout", ["force", "radial", "indented"])
def test_querbeziehungen_in_weiteren_ansichten(layout: str) -> None:
    doc = _doc(REL_DATA)
    svg = render_svg(doc, make_layout(doc, layout))
    assert 'data-from="s" data-to="z"' in svg
    assert "ot-rel-dienstaufsicht" in svg


def test_ohne_querbeziehungen_keine_legende() -> None:
    doc = _doc()
    assert "ot-rel-legend" not in render_svg(doc, make_layout(doc, "tree"))


@pytest.mark.parametrize("layout", ["tree", "force"])
def test_pdf_mit_querbeziehungen(layout: str) -> None:
    doc = _doc(REL_DATA)
    with_rels = render_pdf(doc, layout=layout)
    without = render_pdf(doc, layout=layout, relations=False)
    assert with_rels.startswith(b"%PDF") and without.startswith(b"%PDF")
    assert len(with_rels) != len(without)


# --- API ----------------------------------------------------------------------------------------


def _upload(client: Any, data: dict[str, Any], name: str = "d.json", headers: Any = None) -> str:
    files = [("files", (name, json.dumps(data).encode(), "application/json"))]
    r = client.post("/api/documents", files=files, headers=headers or {})
    assert r.status_code == 201, r.text
    return r.json()["created"][0]["uuid"]


def test_api_vorschau_speichert_nichts(client: Any) -> None:
    uuid = _upload(client, _data())
    before = client.get("/api/documents").json()["documents"]
    body = {"changes": {"order": {"m": ["z", "s", "dw"]}, "colors": {"s": "#dbeafe"}}, "layout": "tree"}
    r = client.post(f"/api/documents/{uuid}/darstellung/vorschau", json=body)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("image/svg+xml")
    assert 'fill="#dbeafe"' in r.text
    assert r.text.index('data-id="z"') < r.text.index('data-id="dw"')
    assert client.get("/api/documents").json()["documents"] == before


def test_api_speichern_als_neue_version(client: Any) -> None:
    uuid = _upload(client, _data())
    body = {"changes": {"order": {"m": ["s", "dw", "z"]}, "colors": {"s": "#dbeafe"}}}
    r = client.post(f"/api/documents/{uuid}/darstellung", json=body)
    assert r.status_code == 201, r.text
    new = r.json()["created"][0]
    assert new["uuid"] != uuid and new["status"] == "entwurf"
    assert new["title"].endswith("(Darstellung angepasst)")
    doc = client.get(f"/api/documents/{new['uuid']}").json()
    root = doc["document"]["organisations"][0] if "document" in doc else doc["organisations"][0]
    assert [c["id"] for c in root["children"]] == ["s", "dw", "z"]
    assert root["children"][0]["bg_color"] == "#dbeafe"
    # Original unveraendert
    orig = client.get(f"/api/documents/{uuid}").json()
    oroot = orig["document"]["organisations"][0] if "document" in orig else orig["organisations"][0]
    assert [c["id"] for c in oroot["children"]] == ["dw", "s", "z"]
    # zweite Runde haengt den Zusatz nicht doppelt an
    r2 = client.post(f"/api/documents/{new['uuid']}/darstellung", json={"changes": {"colors": {"s": ""}}})
    assert r2.status_code == 201
    assert r2.json()["created"][0]["title"].count("(Darstellung angepasst)") == 1


def test_api_fehler(client: Any) -> None:
    uuid = _upload(client, _data())
    url = f"/api/documents/{uuid}/darstellung"
    assert client.post(url, json={"changes": {}}).status_code == 400
    r = client.post(url, json={"changes": {"colors": {"s": "#7a7a7a"}}})
    assert r.status_code == 400 and "WCAG" in r.json()["detail"]
    assert client.post(url, content=b"kein json", headers={"content-type": "application/json"}).status_code == 400
    assert client.post(f"{url}/vorschau", json={"changes": {}, "layout": "x"}).status_code == 400
    assert client.post("/api/documents/unbekannt/darstellung", json={"changes": {}}).status_code == 404


def test_api_svg_ohne_querbeziehungen(client: Any) -> None:
    uuid = _upload(client, REL_DATA)
    assert "ot-rel-dienstaufsicht" in client.get(f"/api/documents/{uuid}/svg").text
    assert "ot-rel-dienstaufsicht" not in client.get(f"/api/documents/{uuid}/svg?rels=0").text
    assert client.get(f"/api/documents/{uuid}/pdf?rels=0").status_code == 200


def test_api_nur_ab_editor(tmp_path: Path) -> None:
    c = _client_with_users(tmp_path, {"edi": ("pw-e", "editor"), "vie": ("pw-v", "view")})
    editor, viewer = _basic("edi", "pw-e"), _basic("vie", "pw-v")
    uuid = _upload(c, _data(), headers=editor)
    body = {"changes": {"colors": {"s": "#dbeafe"}}}
    assert c.post(f"/api/documents/{uuid}/darstellung", json=body, headers=viewer).status_code == 403
    assert c.post(f"/api/documents/{uuid}/darstellung/vorschau", json=body, headers=viewer).status_code == 403
    assert c.post(f"/api/documents/{uuid}/darstellung", json=body, headers=editor).status_code == 201
