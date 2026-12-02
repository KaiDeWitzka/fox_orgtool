"""UC10 / Welle 14: hochgeladene PDFs werden barrierefrei remediiert (BITV 2.0 / PDF/UA) -
Titel (DocInfo+XMP), /Lang, MarkInfo/Marked, StructTreeRoot, /Tabs /S je Seite; Upload speichert
die remediierte Fassung, /file liefert application/pdf, ungueltige/verschluesselte PDFs werden
mit sanitizierter Meldung abgelehnt."""

from io import BytesIO

import pikepdf
import pytest
from reportlab.pdfgen import canvas

from app.parsers import ParseError, detect_format, parse_document
from app.pdfua import pdf_title, remediate_pdf


def _plain_pdf(text: str = "Beispiel") -> bytes:
    buf = BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(100, 750, text)
    c.showPage()
    c.save()
    return buf.getvalue()


def _encrypted_pdf() -> bytes:
    buf = BytesIO()
    pdf = pikepdf.open(BytesIO(_plain_pdf()))
    pdf.save(buf, encryption=pikepdf.Encryption(user="geheim", owner="geheim", R=6))
    pdf.close()
    return buf.getvalue()


def test_detect_format_pdf() -> None:
    assert detect_format("a.pdf", _plain_pdf()) == "pdf"
    assert detect_format("a.bin", b"%PDF-1.4\n...") == "pdf"
    assert detect_format("a.json", b'{"organisations": []}') == "json"


def test_remediate_pdf_setzt_barrierefrei_meldungen() -> None:
    out, report = remediate_pdf(_plain_pdf(), title="Organigramm X")
    with pikepdf.open(BytesIO(out)) as p:
        assert str(p.Root.Lang) == "de"
        assert bool(p.Root.MarkInfo.Marked) is True
        assert "/StructTreeRoot" in p.Root
        assert all(page.get("/Tabs") == pikepdf.Name("/S") for page in p.pages)
        assert str(p.docinfo.get("/Title")) == "Organigramm X"
        with p.open_metadata() as meta:
            assert str(meta["dc:title"]) == "Organigramm X"
    assert report["marked"] is True
    assert report["struct_tree"] is True
    assert report["tabs"] == report["pages"] == 1


def test_remediate_pdf_uebernimmt_vorhandene_sprache() -> None:
    raw = _plain_pdf()
    with pikepdf.open(BytesIO(raw)) as p:
        p.Root.Lang = pikepdf.String("en")
        buf = BytesIO()
        p.save(buf)
    out, report = remediate_pdf(buf.getvalue(), title="t")
    assert report["lang"] == "en"
    with pikepdf.open(BytesIO(out)) as p:
        assert str(p.Root.Lang) == "en"


def test_remediate_pdf_abgelehnt_bei_verschluesselung() -> None:
    with pytest.raises(ValueError, match="verschluesselt"):
        remediate_pdf(_encrypted_pdf(), title="t")
    with pytest.raises(ValueError, match="gueltige PDF"):
        remediate_pdf(b"das ist kein pdf", title="t")
    with pytest.raises(ValueError):
        pdf_title(b"das ist kein pdf")


def test_parse_pdf_document() -> None:
    doc = parse_document("b.pdf", _plain_pdf())
    assert doc.source_format == "pdf"
    assert doc.title == "b.pdf"  # kein Titel in den Metadaten -> Dateiname
    with pytest.raises(ParseError):
        parse_document("b.pdf", b"kein pdf")


def test_api_upload_pdf_wird_remediiert_und_geliefert(client) -> None:
    files = [("files", ("b.pdf", _plain_pdf(), "application/pdf"))]
    r = client.post("/api/documents", files=files)
    assert r.status_code == 201
    created = r.json()["created"][0]
    assert created["format"] == "pdf"
    assert created["pdfua"]["marked"] is True
    assert created["unit_count"] == 0
    f = client.get(f"/api/documents/{created['uuid']}/file")
    assert f.status_code == 200
    assert f.headers["content-type"].startswith("application/pdf")
    with pikepdf.open(BytesIO(f.content)) as p:  # gespeicherte Datei ist die remediierte Fassung
        assert bool(p.Root.MarkInfo.Marked) is True
        assert "/StructTreeRoot" in p.Root
    docs = client.get("/api/documents").json()["documents"]
    assert docs[0]["format"] == "pdf"


def test_api_upload_ungueltiges_pdf_abgelehnt(client) -> None:
    files = [("files", ("x.pdf", b"kein pdf", "application/pdf"))]
    r = client.post("/api/documents", files=files)
    assert r.status_code == 201
    body = r.json()
    assert body["created"] == []
    assert body["errors"][0]["filename"] == "x.pdf"
    assert "kein pdf" not in body["errors"][0]["error"]  # sanitizierte Meldung, kein Dateiinhalt


def test_api_pseudonymize_pdf_erst_nach_w13(client) -> None:
    files = [("files", ("b.pdf", _plain_pdf(), "application/pdf"))]
    uuid = client.post("/api/documents", files=files).json()["created"][0]["uuid"]
    r = client.post(f"/api/documents/{uuid}/pseudonymize")
    assert r.status_code == 409
