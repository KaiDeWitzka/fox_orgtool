"""UC5 / Welle 6: PDF/A-3b nach D-6 — XMP (pdfaid 3/B), sRGB-OutputIntent, eingebettete
TTF-Fonts, maschinenlesbare Quelldatei als Attachment (AFRelationship), kein Verschluesselung."""

from io import BytesIO

import pikepdf
from conftest import MINI_JSON

from app.parsers import parse_document
from app.pdf import render_pdf
from app.pdfa import make_pdfa3b


def _doc():
    return parse_document(MINI_JSON.name, MINI_JSON.read_bytes())


def _all_fonts(pdf) -> list:
    fonts = []
    for page in pdf.pages:
        res = page.get("/Resources", {})
        for f in (res.get("/Font") or {}).values():
            fonts.append(f)
    return fonts


def test_pdfa3b_structure() -> None:
    raw = MINI_JSON.read_bytes()
    out = make_pdfa3b(
        render_pdf(_doc()), source_name=MINI_JSON.name, source_bytes=raw, title="Mini", version="2026-01-01"
    )
    assert out.startswith(b"%PDF-1.7")
    with pikepdf.open(BytesIO(out)) as p:
        assert not p.is_encrypted
        with p.open_metadata() as meta:
            assert str(meta["pdfaid:part"]) == "3"
            assert str(meta["pdfaid:conformance"]) == "B"
        oi = p.Root.OutputIntents[0]
        assert oi.S == pikepdf.Name.GTS_PDFA1
        assert oi.DestOutputProfile.N == 3  # sRGB-ICC
        assert MINI_JSON.name in p.attachments
        assert p.attachments[MINI_JSON.name].get_file().read_bytes() == raw
        assert p.Root.AF[0].AFRelationship == pikepdf.Name.Source
        # alle Fonts eingebettet (TTF -> FontFile2)
        fonts = _all_fonts(p)
        assert fonts, "keine Fonts im PDF"
        for f in fonts:
            desc = f.get("/FontDescriptor")
            assert desc is not None and ("/FontFile2" in desc or "/FontFile3" in desc), (
                f"Font nicht eingebettet: {f.get('/BaseFont')}"
            )


def test_api_pdf_ist_pdfa3b_mit_quelle(client) -> None:
    files = [("files", (MINI_JSON.name, MINI_JSON.read_bytes(), "application/json"))]
    uuid = client.post("/api/documents", files=files).json()["created"][0]["uuid"]
    r = client.get(f"/api/documents/{uuid}/pdf")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/pdf")
    with pikepdf.open(BytesIO(r.content)) as p:
        with p.open_metadata() as meta:
            assert str(meta["pdfaid:part"]) == "3"
            assert str(meta["pdfaid:conformance"]) == "B"
        assert MINI_JSON.name in p.attachments
        assert p.attachments[MINI_JSON.name].get_file().read_bytes() == MINI_JSON.read_bytes()
