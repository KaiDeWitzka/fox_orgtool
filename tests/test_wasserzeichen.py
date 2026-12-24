"""D-121 (Kai): Wasserzeichen im PDF-Export. Entwuerfe und Staende in Pruefung bekommen ohne Angabe
"ENTWURF", freigegebene Staende keins; abwaehlbar (leerer Wert) und mit eigenem Text."""

from io import BytesIO

import pikepdf
from pdfminer.high_level import extract_text
from test_aktueller_stand import _freigeben, _upload

from app.parsers import parse_document
from app.pdf import render_pdf


def _pdf(client, uuid: str, query: str = "") -> bytes:
    r = client.get(f"/api/documents/{uuid}/pdf?paper=A4{query}")
    assert r.status_code == 200, r.text
    return r.content


def _text(pdf: bytes) -> str:
    return " ".join(extract_text(BytesIO(pdf)).split())


def test_entwurf_bekommt_automatisch_wasserzeichen(client) -> None:
    uuid = _upload(client)
    assert "ENTWURF" in _text(_pdf(client, uuid))


def test_in_pruefung_bekommt_automatisch_wasserzeichen(client) -> None:
    uuid = _upload(client)
    assert client.post(f"/api/documents/{uuid}/status", json={"status": "in_pruefung"}).status_code == 200
    assert "ENTWURF" in _text(_pdf(client, uuid))


def test_freigegeben_ohne_wasserzeichen(client) -> None:
    uuid = _upload(client)
    _freigeben(client, uuid)
    assert "ENTWURF" not in _text(_pdf(client, uuid))


def test_wasserzeichen_abwaehlbar(client) -> None:
    uuid = _upload(client)
    assert "ENTWURF" not in _text(_pdf(client, uuid, "&wasserzeichen="))


def test_eigener_text_auch_bei_freigegebenen(client) -> None:
    uuid = _upload(client)
    _freigeben(client, uuid)
    text = _text(_pdf(client, uuid, "&wasserzeichen=VS%20-%20NUR%20F%C3%9CR%20DEN%20DIENSTGEBRAUCH"))
    assert "VS - NUR FÜR DEN DIENSTGEBRAUCH" in text


def test_wasserzeichen_zu_lang_oder_mehrzeilig_abgelehnt(client) -> None:
    uuid = _upload(client)
    assert client.get(f"/api/documents/{uuid}/pdf?wasserzeichen={'X' * 61}").status_code == 400
    assert client.get(f"/api/documents/{uuid}/pdf?wasserzeichen=A%0AB").status_code == 400


def test_wasserzeichen_auf_jeder_seite_halb_durchsichtig(client) -> None:
    uuid = _upload(client)
    pdf = _pdf(client, uuid)
    with pikepdf.open(BytesIO(pdf)) as p:
        for page in p.pages:
            states = page.Resources.get("/ExtGState", {})
            alphas = {float(gs.get("/ca", 1)) for gs in states.values()}
            assert any(a < 1 for a in alphas)


def test_render_pdf_ohne_wasserzeichen_unveraendert() -> None:
    doc = parse_document(
        "a.json", b'{"document":{"title":"T"},"organisations":[{"id":"o","name":"Beispielamt","type":"Behoerde"}]}'
    )
    assert "ENTWURF" not in _text(render_pdf(doc, paper="A4"))
    assert "ENTWURF" in _text(render_pdf(doc, paper="A4", watermark="ENTWURF"))
