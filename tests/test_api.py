"""API-Tests: Upload (JSON+TTL, mehrere Dateien, Fehlerfaelle), History, SVG/PDF/File, Delete, Header, Auth, CSRF."""

import base64
from pathlib import Path

from conftest import EXAMPLE_JSON, EXAMPLE_TTL, MINI_JSON, make_client

BERICHT_JSON = Path(__file__).parent / "fixtures" / "bericht.json"

from app import __version__


def test_health_and_meta(client) -> None:
    assert client.get("/api/health").json() == {"status": "ok"}
    meta = client.get("/api/meta").json()
    assert meta["name"] == "fox_orgtool"
    assert meta["version"] == __version__


def test_security_headers_on_index(client) -> None:
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert "frame-ancestors 'none'" in resp.headers["Content-Security-Policy"]
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert resp.headers["Referrer-Policy"] == "no-referrer"
    assert 'lang="de"' in resp.text
    assert 'id="theme-toggle"' in resp.text
    assert 'id="dropzone"' in resp.text


def test_upload_json_and_ttl(client) -> None:
    files = [
        ("files", (EXAMPLE_JSON.name, EXAMPLE_JSON.read_bytes(), "application/json")),
        ("files", (EXAMPLE_TTL.name, EXAMPLE_TTL.read_bytes(), "text/turtle")),
    ]
    resp = client.post("/api/documents", files=files)
    assert resp.status_code == 201
    data = resp.json()
    assert len(data["created"]) == 2
    assert data["errors"] == []
    formats = {c["format"] for c in data["created"]}
    assert formats == {"json", "ttl"}
    assert all(c["unit_count"] > 50 for c in data["created"])

    docs = client.get("/api/documents").json()["documents"]
    assert len(docs) == 2
    uuid = docs[0]["uuid"]

    doc = client.get(f"/api/documents/{uuid}").json()
    assert doc["unit_count"] > 50
    assert "organisations" in doc

    svg = client.get(f"/api/documents/{uuid}/svg")
    assert svg.status_code == 200
    assert svg.headers["content-type"].startswith("image/svg+xml")
    assert svg.text.count('class="ot-node"') == doc["unit_count"]

    svg_ind = client.get(f"/api/documents/{uuid}/svg?layout=indented")
    assert svg_ind.status_code == 200
    assert 'data-kind="indented"' in svg_ind.text
    for kind in ("sunburst", "radial", "treemap", "force"):
        svg_r = client.get(f"/api/documents/{uuid}/svg?layout={kind}")
        assert svg_r.status_code == 200
        assert f'data-kind="{kind}"' in svg_r.text
        assert svg_r.text.count('class="ot-node') == doc["unit_count"]

    assert client.get(f"/api/documents/{uuid}/svg?layout=bogus").status_code == 400
    svg_s = client.get(f"/api/documents/{uuid}/svg?scheme=ebenen")
    assert svg_s.status_code == 200 and 'class="ot-node ot-fill-' in svg_s.text
    svg_t = client.get(f"/api/documents/{uuid}/svg?scheme=typen")
    assert svg_t.status_code == 200 and 'class="ot-node ot-fill-' in svg_t.text
    assert client.get(f"/api/documents/{uuid}/svg?scheme=bogus").status_code == 400
    pdf_s = client.get(f"/api/documents/{uuid}/pdf?scheme=zweige")
    assert pdf_s.status_code == 200 and pdf_s.content.startswith(b"%PDF-")
    assert client.get(f"/api/documents/{uuid}/pdf?scheme=bogus").status_code == 400

    pdf = client.get(f"/api/documents/{uuid}/pdf?paper=A3")
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF-")
    assert client.get(f"/api/documents/{uuid}/pdf?paper=A9").status_code == 400

    orig = client.get(f"/api/documents/{uuid}/file")
    assert orig.status_code == 200

    again = client.get(f"/api/documents/{uuid}")
    assert again.status_code == 200
    deleted = client.delete(f"/api/documents/{uuid}")
    assert deleted.json() == {"deleted": uuid}
    gone = client.get(f"/api/documents/{uuid}")
    assert gone.status_code == 404
    gone2 = client.delete(f"/api/documents/{uuid}")
    assert gone2.status_code == 404


def test_pdf_layout_param(client) -> None:
    """PDF-Export nutzt das gewaehlte Layout (alle vier), unbekanntes Layout -> 400."""
    files = [("files", (MINI_JSON.name, MINI_JSON.read_bytes(), "application/json"))]
    uuid = client.post("/api/documents", files=files).json()["created"][0]["uuid"]
    for kind in ("tree", "indented", "sunburst", "radial", "treemap", "force"):
        r = client.get(f"/api/documents/{uuid}/pdf?layout={kind}&paper=A3&scheme=ebenen")
        assert r.status_code == 200, kind
        assert r.content.startswith(b"%PDF-"), kind
    assert client.get(f"/api/documents/{uuid}/pdf?layout=bogus").status_code == 400


def test_pdf_paper_param_via_api(client) -> None:
    """?paper=&orientation= aendern die MediaBox wirklich (A0 vs A4 portrait)."""
    import re

    files = [("files", (MINI_JSON.name, MINI_JSON.read_bytes(), "application/json"))]
    uuid = client.post("/api/documents", files=files).json()["created"][0]["uuid"]
    r0 = client.get(f"/api/documents/{uuid}/pdf?paper=A0&orientation=landscape")
    assert r0.status_code == 200 and r0.content.startswith(b"%PDF-")
    w, h = (float(x) for x in re.search(rb"MediaBox \[ ([^\]]+) \]", r0.content).group(1).split()[2:])
    assert abs(w - 1189 * 72 / 25.4) < 1 and abs(h - 841 * 72 / 25.4) < 1
    r4 = client.get(f"/api/documents/{uuid}/pdf?paper=A4&orientation=portrait")
    w4, h4 = (float(x) for x in re.search(rb"MediaBox \[ ([^\]]+) \]", r4.content).group(1).split()[2:])
    assert abs(w4 - 210 * 72 / 25.4) < 1 and abs(h4 - 297 * 72 / 25.4) < 1


def test_report_endpoint(client) -> None:
    files = [("files", (BERICHT_JSON.name, BERICHT_JSON.read_bytes(), "application/json"))]
    resp = client.post("/api/documents", files=files)
    uuid = resp.json()["created"][0]["uuid"]
    rep = client.get(f"/api/documents/{uuid}/report")
    assert rep.status_code == 200
    data = rep.json()
    assert data["unit_count"] == 5
    kinds = {f["kind"] for f in data["findings"]}
    assert {"referat_ohne_leitung", "doppelte_leitung", "nn_markierung", "einheit_ohne_posten"} <= kinds
    assert client.get("/api/documents/nein/report").status_code == 404


def test_upload_error_cases(client) -> None:
    files = [
        ("files", ("kaputt.json", b"{{{ kein json", "application/json")),
        ("files", ("leer.ttl", b"   ", "text/turtle")),
        ("files", ("ok.json", MINI_JSON.read_bytes(), "application/json")),
    ]
    resp = client.post("/api/documents", files=files)
    assert resp.status_code == 201
    data = resp.json()
    assert len(data["created"]) == 1
    assert len(data["errors"]) == 2
    assert {e["filename"] for e in data["errors"]} == {"kaputt.json", "leer.ttl"}
    # nur die gueltige Datei landet in der History
    assert len(client.get("/api/documents").json()["documents"]) == 1


def test_upload_too_many_files(client) -> None:
    files = [("files", (f"f{i}.json", MINI_JSON.read_bytes(), "application/json")) for i in range(25)]
    resp = client.post("/api/documents", files=files)
    assert resp.status_code == 413


def test_history_cap_and_expiry(tmp_path) -> None:
    with make_client(tmp_path, max_documents=3, retention_days=90) as c:
        for i in range(5):
            r = c.post("/api/documents", files=[("files", (f"f{i}.json", MINI_JSON.read_bytes(), "application/json"))])
            assert r.status_code == 201
        docs = c.get("/api/documents").json()["documents"]
        assert len(docs) == 3  # Cap: nur die letzten 3 bleiben
        assert all("expires_at" in d and "retention_days" in d and d["max_documents"] == 3 for d in docs)
        # neueste zuerst, aelteste 2 sind raus
        assert all(d["filename"] in {"f2.json", "f3.json", "f4.json"} for d in docs)


def test_retention_autodelete(tmp_path) -> None:
    with make_client(tmp_path, retention_days=0) as c:  # 0 Tage = sofort ablaufend
        r = c.post("/api/documents", files=[("files", ("f.json", MINI_JSON.read_bytes(), "application/json"))])
        assert r.status_code == 201
        assert c.get("/api/documents").json()["documents"] == []  # beim naechsten List-Call geloescht
        assert c.get(f"/api/documents/{r.json()['created'][0]['uuid']}").status_code == 404


def test_auth_required_when_enabled(auth_client) -> None:
    assert auth_client.get("/api/documents").status_code == 401
    assert auth_client.get("/api/health").status_code == 200  # Health bleibt oeffentlich
    good = base64.b64encode(b"admin:ci-secret").decode()
    resp = auth_client.get("/api/documents", headers={"Authorization": f"Basic {good}"})
    assert resp.status_code == 200
    bad = base64.b64encode(b"admin:falsch").decode()
    assert auth_client.get("/api/documents", headers={"Authorization": f"Basic {bad}"}).status_code == 401


def test_csrf_origin_check(auth_client) -> None:
    good = base64.b64encode(b"admin:ci-secret").decode()
    headers = {"Authorization": f"Basic {good}", "Origin": "https://evil.example"}
    resp = auth_client.post(
        "/api/documents",
        files=[("files", (MINI_JSON.name, MINI_JSON.read_bytes(), "application/json"))],
        headers=headers,
    )
    assert resp.status_code == 403
    ok_headers = {"Authorization": f"Basic {good}", "Origin": "http://testserver"}
    resp2 = auth_client.post(
        "/api/documents",
        files=[("files", (MINI_JSON.name, MINI_JSON.read_bytes(), "application/json"))],
        headers=ok_headers,
    )
    assert resp2.status_code == 201
