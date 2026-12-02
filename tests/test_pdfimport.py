"""W13 / UC 9: Organigramm aus PDF - Auslesen, Pruefschritt-Regeln, Speichern als JSON/TTL."""

import json
from io import BytesIO
from pathlib import Path

import pytest
from conftest import EXAMPLE_JSON, REPO
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas

from app.parsers import parse_document
from app.pdf import render_pdf
from app.pdfa import make_pdfa3b
from app.pdfimport import PdfImportError, analyse_pdf, build_document, embedded_source
from app.writer import serialize

KOMMUNE = REPO / "examples" / "kommune-beispiel.json"


def _doc(path: Path):
    return parse_document(path.name, path.read_bytes())


def _parent_names(doc):
    pm = doc.parent_map()
    return {u.name: (doc.find(pm[u.id]).name if pm.get(u.id) else "") for u in doc.iter_units()}


def _code_pdf() -> bytes:
    """Fremdes PDF ohne Verbindungslinien, Hierarchie nur ueber Kuerzel (wie in Ministerien)."""
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=landscape(A4))
    c.setFont("Helvetica-Bold", 14)
    c.drawString(30, 560, "Organisationsplan Beispielministerium")
    c.setFont("Helvetica", 9)
    c.drawString(30, 545, "Version 2026-12-01")
    boxes = [
        (330, 480, "Beispielministerium", "Bundesministerium"),
        (120, 380, "Abteilung Z", "Abteilung"),
        (60, 290, "Unterabteilung Z I", "Unterabteilung"),
        (60, 200, "Referat Z I 1", "Referat"),
        (60, 140, "Referat Z I 2", "Referat"),
        (230, 290, "Unterabteilung Z II", "Unterabteilung"),
        (230, 200, "Referat Z II 1", "Referat"),
    ]
    for x, y, name, typ in boxes:
        c.rect(x, y, 150, 40)
        c.setFont("Helvetica-Bold", 10)
        c.drawString(x + 6, y + 26, name)
        c.setFont("Helvetica", 7)
        c.drawString(x + 6, y + 14, typ)
        c.drawString(x + 6, y + 4, "Leitung")
    c.save()
    return buf.getvalue()


def _text_only_pdf() -> bytes:
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.drawString(72, 760, "Nur ein Brief, kein Organigramm.")
    c.save()
    return buf.getvalue()


# --- Eingebettete Quelle ----------------------------------------------------------------------


def test_eingebettete_quelle_wird_exakt_uebernommen() -> None:
    raw_src = KOMMUNE.read_bytes()
    doc = _doc(KOMMUNE)
    pdf = make_pdfa3b(render_pdf(doc), title=doc.title, source_name=KOMMUNE.name, source_bytes=raw_src)
    assert embedded_source(pdf) == (KOMMUNE.name, raw_src)
    v = analyse_pdf(pdf)
    assert v["strategy"] == "eingebettet" and v["embedded_name"] == KOMMUNE.name
    assert len(v["units"]) == doc.unit_count
    assert {u["confidence"] for u in v["units"]} == {"sicher"}


# --- Layout-Analyse ---------------------------------------------------------------------------


def test_layout_eigenes_pdf_ohne_quelle_keine_falsch_sicheren_eltern() -> None:
    """Am gerenderten Beispiel (84 Einheiten, ohne Anhang): fast alles richtig, und alles, was als
    sicher gilt, stimmt (Schutz gegen gestapelte Referate, die sonst 'sicher' am Referat darueber
    hingen)."""
    src = parse_document(EXAMPLE_JSON.name, EXAMPLE_JSON.read_bytes())
    v = analyse_pdf(render_pdf(src))
    assert v["strategy"] == "layout"
    assert v["title"] == src.title and v["version"] == src.version
    erwartet = _parent_names(src)
    key2name = {u["key"]: u["name"] for u in v["units"]}
    richtig = sicher_falsch = 0
    for u in v["units"]:
        got = key2name.get(u["parent"], "")
        if got == erwartet.get(u["name"]):
            richtig += 1
        elif u["confidence"] == "sicher":
            sicher_falsch += 1
    assert len(v["units"]) == src.unit_count
    assert sicher_falsch == 0
    assert richtig >= 75


def test_layout_umbrochener_name_wird_zusammengesetzt() -> None:
    src = parse_document(EXAMPLE_JSON.name, EXAMPLE_JSON.read_bytes())
    names = {u["name"] for u in analyse_pdf(render_pdf(src))["units"]}
    assert "Parlamentarisches Staatssekretariat PStS1" in names


def test_layout_hierarchie_aus_kuerzeln_ist_sicher() -> None:
    v = analyse_pdf(_code_pdf())
    by_name = {u["name"]: u for u in v["units"]}
    key2name = {u["key"]: u["name"] for u in v["units"]}
    assert v["version"] == "2026-12-01"
    for kind, eltern in (
        ("Referat Z I 1", "Unterabteilung Z I"),
        ("Referat Z I 2", "Unterabteilung Z I"),
        ("Unterabteilung Z I", "Abteilung Z"),
        ("Referat Z II 1", "Unterabteilung Z II"),
    ):
        u = by_name[kind]
        assert key2name[u["parent"]] == eltern
        assert u["confidence"] == "sicher"
        assert u["alt_name"] and any("Kürzel" in r for r in u["reasons"])
    # Abteilung Z hat kein Kuerzel-Elternteil und keine Linie: nur nach Lage -> unsicher
    assert by_name["Abteilung Z"]["confidence"] == "unsicher"
    assert by_name["Beispielministerium"]["main"] is True
    assert by_name["Referat Z I 1"]["type"] == "Referat"
    assert by_name["Referat Z I 1"]["positions"] == [{"role": "Leitung"}]


def test_pdf_ohne_kaesten_und_kaputtes_pdf() -> None:
    with pytest.raises(PdfImportError, match="keine Kästen"):
        analyse_pdf(_text_only_pdf())
    with pytest.raises(PdfImportError, match="nicht gelesen"):
        analyse_pdf(b"%PDF-1.7\n kaputt")


# --- Pruefschritt-Regeln (serverseitig) --------------------------------------------------------


def _units() -> list[dict]:
    return [
        {
            "key": "m",
            "name": "Ministerium",
            "type": "Bundesministerium",
            "parent": "",
            "main": True,
            "confidence": "sicher",
            "positions": [{"role": "Leitung"}],
        },
        {
            "key": "a",
            "name": "Abteilung A",
            "type": "Abteilung",
            "alt_name": "A",
            "parent": "m",
            "confidence": "unsicher",
        },
        {
            "key": "r",
            "name": "Referat A 1",
            "type": "Referat",
            "alt_name": "A 1",
            "parent": "a",
            "confidence": "sicher",
        },
    ]


def test_unsichere_einheit_muss_bestaetigt_sein() -> None:
    with pytest.raises(PdfImportError, match="nicht bestätigt: Abteilung A"):
        build_document({"units": _units()})
    units = _units()
    units[1]["confirmed"] = True
    doc = build_document({"title": "T", "units": units})
    assert doc.parent_map() == {"a": "m", "r": "a"}


def test_ausgeschlossene_eltern_und_zyklen_werden_abgelehnt() -> None:
    units = _units()
    units[1]["include"] = False
    with pytest.raises(PdfImportError, match="übergeordnete Einheit fehlt"):
        build_document({"units": units})
    units = _units()
    units[1].update(confirmed=True, parent="r")
    with pytest.raises(PdfImportError, match="Zyklus"):
        build_document({"units": units})
    with pytest.raises(PdfImportError, match="keine Einheit"):
        build_document({"units": []})


@pytest.mark.parametrize("fmt", ["json", "ttl"])
def test_gespeichertes_organigramm_liest_sich_wieder_ein(fmt: str) -> None:
    units = _units()
    units[1]["confirmed"] = True
    doc = build_document({"title": "Beispiel", "version": "2026-12-01", "units": units})
    back = parse_document(f"x.{fmt}", serialize(doc, fmt))
    assert back.title == "Beispiel" and back.version == "2026-12-01"
    assert _parent_names(back) == {"Ministerium": "", "Abteilung A": "Ministerium", "Referat A 1": "Abteilung A"}
    assert back.find("r").alt_name == "A 1"  # type: ignore[union-attr]


@pytest.mark.parametrize("path", [EXAMPLE_JSON, KOMMUNE, Path(__file__).parent / "fixtures" / "w17.ttl"])
@pytest.mark.parametrize("fmt", ["json", "ttl"])
def test_writer_round_trip(path: Path, fmt: str) -> None:
    """Writer -> Parser verliert nichts (Einheiten, Typen, Kuerzel, Eltern, Posten, Angaben D-54)."""

    def sig(d):
        pm = d.parent_map()
        return sorted(
            (
                u.id,
                u.name,
                u.type,
                u.alt_name,
                pm.get(u.id),
                u.carrier,
                u.kgst_code,
                tuple((p.role, p.status, p.deputy, p.remark) for p in u.positions),
            )
            for u in d.iter_units()
        )

    doc = _doc(path)
    assert sig(parse_document(f"x.{fmt}", serialize(doc, fmt))) == sig(doc)


# --- API --------------------------------------------------------------------------------------


def _upload_pdf(client, raw: bytes, name: str = "plan.pdf") -> str:
    resp = client.post("/api/documents", files={"files": (name, raw, "application/pdf")})
    assert resp.status_code == 201, resp.text
    return resp.json()["created"][0]["uuid"]


def test_api_auslesen_bestaetigen_speichern(client) -> None:
    uid = _upload_pdf(client, _code_pdf())
    v = client.post(f"/api/import/pdf/{uid}/analyse").json()
    assert v["strategy"] == "layout"
    resp = client.post(f"/api/import/pdf/{uid}/save", json={"format": "ttl", "units": v["units"]})
    assert resp.status_code == 422 and "nicht bestätigt" in resp.json()["detail"]
    for u in v["units"]:
        u["confirmed"] = True
    resp = client.post(f"/api/import/pdf/{uid}/save", json={"format": "ttl", "title": v["title"], "units": v["units"]})
    assert resp.status_code == 201
    created = resp.json()["created"][0]
    assert created["format"] == "ttl" and created["unit_count"] == 7 and created["status"] == "entwurf"
    assert created["filename"].endswith(".ttl")


def test_api_eingebettet_und_fehlerfaelle(client) -> None:
    raw_src = KOMMUNE.read_bytes()
    doc = _doc(KOMMUNE)
    uid = _upload_pdf(
        client, make_pdfa3b(render_pdf(doc), title=doc.title, source_name=KOMMUNE.name, source_bytes=raw_src)
    )
    assert client.post(f"/api/import/pdf/{uid}/analyse").json()["strategy"] == "eingebettet"
    resp = client.post(f"/api/import/pdf/{uid}/save", json={"embedded": True})
    assert resp.status_code == 201
    saved = resp.json()["created"][0]
    assert client.get(f"/api/documents/{saved['uuid']}/file").content == raw_src

    json_uid = client.post("/api/documents", files={"files": ("k.json", raw_src, "application/json")}).json()[
        "created"
    ][0]["uuid"]
    assert client.post(f"/api/import/pdf/{json_uid}/analyse").status_code == 409
    assert client.post("/api/import/pdf/abcdefabcdef/analyse").status_code == 404
    plain = _upload_pdf(client, _code_pdf())
    assert client.post(f"/api/import/pdf/{plain}/save", json={"embedded": True}).status_code == 422
    brief = _upload_pdf(client, _text_only_pdf())
    resp = client.post(f"/api/import/pdf/{brief}/analyse")
    assert resp.status_code == 422 and "keine Kästen" in resp.json()["detail"]
    assert client.post(f"/api/import/pdf/{plain}/save", json={"format": "xml", "units": []}).status_code == 422
    assert json.loads(client.get("/api/documents").text)["documents"]
