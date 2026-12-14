"""W22 (D-66): Export des geprüften Modells als JSON/TTL - v0-Endpunkt, v1 lesend im Vertrag."""

from pathlib import Path

from conftest import MINI_JSON, make_client  # noqa: F401  (make_client für eigene Fixtures)

from app.parsers import parse_document

FIXTURES = Path(__file__).parent / "fixtures"
SUCHE_JSON = FIXTURES / "suche.json"


def _upload(client, path: Path) -> str:
    resp = client.post("/api/documents", files=[("files", (path.name, path.read_bytes(), "application/json"))])
    assert resp.status_code == 201
    docs = client.get("/api/documents").json()["documents"]
    assert len(docs) == 1
    return docs[0]["uuid"]


def test_export_json_roundtrip(client) -> None:
    uuid = _upload(client, MINI_JSON)
    resp = client.get(f"/api/documents/{uuid}/export?format=json")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("application/json")
    assert "attachment" in resp.headers["content-disposition"]
    assert resp.headers["content-disposition"].split("; filename*")[0].endswith('.json"')
    doc = parse_document("export.json", resp.content)  # Round-Trip: Parser muss den Export lesen
    assert doc.unit_count == 3
    assert doc.title == "Mini-Behoerde <Test>"


def test_export_ttl_roundtrip(client) -> None:
    uuid = _upload(client, MINI_JSON)
    resp = client.get(f"/api/documents/{uuid}/export?format=ttl")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/turtle")
    assert resp.headers["content-disposition"].split("; filename*")[0].endswith('.ttl"')
    doc = parse_document("export.ttl", resp.content)
    assert doc.unit_count == 3


def test_export_unbekanntes_format_400(client) -> None:
    uuid = _upload(client, MINI_JSON)
    resp = client.get(f"/api/documents/{uuid}/export?format=xml")
    assert resp.status_code == 400
    assert "json" in resp.json()["detail"] and "ttl" in resp.json()["detail"]


def test_export_pseudo_ohne_klarnamen(client) -> None:
    uuid = _upload(client, SUCHE_JSON)
    plain = client.get(f"/api/documents/{uuid}/export?format=json")
    assert b"Ministerperson" in plain.content
    for fmt in ("json", "ttl"):
        resp = client.get(f"/api/documents/{uuid}/export?format={fmt}&pseudo=1")
        assert resp.status_code == 200
        assert b"Ministerperson" not in resp.content
        assert b"Vertretungsperson" not in resp.content
        assert "pseudonymisiert" in resp.headers["content-disposition"]
        parse_document(f"export.{fmt}", resp.content)  # pseudonymisierter Export bleibt valide


def test_export_fuer_pdf_dokument(client) -> None:
    """PDF-Import-Szenario: auch ein als PDF gespeichertes Dokument exportiert JSON/TTL."""
    import io

    from reportlab.pdfgen import canvas

    pdf_bytes = io.BytesIO()
    c = canvas.Canvas(pdf_bytes)
    c.drawString(100, 700, "Organigramm Test")
    c.save()
    resp = client.post("/api/documents", files=[("files", ("org.pdf", pdf_bytes.getvalue(), "application/pdf"))])
    assert resp.status_code == 201
    uuid = client.get("/api/documents").json()["documents"][0]["uuid"]
    for fmt, media in (("json", "application/json"), ("ttl", "text/turtle")):
        r = client.get(f"/api/documents/{uuid}/export?format={fmt}")
        assert r.status_code == 200
        assert r.headers["content-type"].startswith(media)
        if fmt == "json":
            import json

            assert isinstance(json.loads(r.content), dict)  # leeres Modell ist valides JSON


def test_export_v1_lesend_im_vertrag(client) -> None:
    uuid = _upload(client, MINI_JSON)
    resp = client.get(f"/api/v1/documents/{uuid}/export?format=ttl")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/turtle")
    spec = client.get("/api/v1/openapi.json").json()
    path = "/documents/{uuid}/export"
    assert path in spec["paths"] and "get" in spec["paths"][path]
    assert client.post(f"/api/v1/documents/{uuid}/export?format=json").status_code == 405
    assert client.get(f"/api/v1/documents/{uuid}/export?format=xml").status_code == 400
