"""UC6 / Welle 7: versionierte REST-API /api/v1 mit stabilem Vertrag.

Eigener OpenAPI-Schema unter /api/v1/openapi.json; v0 (/api/...) bleibt unveraendert
(Rueckwaertskompatibilitaet). Gleiche Handler -> gleiche Antwort-Shapes (Vertrag gepinnt).
"""

import base64
from io import BytesIO
from pathlib import Path

import pikepdf
from conftest import MINI_JSON

SUCHE_JSON = Path(__file__).parent / "fixtures" / "suche.json"

# W10/R7 (D-40): v1 ist NUR LESEND — exakt diese GET-Pfade (kein /settings, /users, /status,
# /pseudonymize, /check, /format; keine POST/PATCH/DELETE). Exakte Menge wird in
# tests/test_nacharbeit_w10.py gegen das OpenAPI-Schema gepinnt.
V1_PATHS = [
    "/health",
    "/meta",
    "/documents",
    "/documents/{uuid}",
    "/documents/{uuid}/svg",
    "/documents/{uuid}/pdf",
    "/documents/{uuid}/file",
    "/documents/{uuid}/report",
    "/documents/{uuid}/metrics",
    "/documents/{uuid}/metrics.csv",
    "/documents/{uuid}/search",
    "/documents/{uuid}/reachability",
    "/documents/{uuid}/gvpl",  # D-87
    "/compare",
]


def _upload(client, base="/api", path=SUCHE_JSON) -> str:  # W10/R7: Upload nur noch ueber v0
    files = [("files", (path.name, path.read_bytes(), "application/json"))]
    r = client.post(f"{base}/documents", files=files)
    assert r.status_code == 201, r.text
    return r.json()["created"][0]["uuid"]


def test_v1_openapi_schema(client) -> None:
    r = client.get("/api/v1/openapi.json")
    assert r.status_code == 200
    paths = r.json()["paths"]
    for p in V1_PATHS:
        assert p in paths, f"fehlt im v1-Schema: {p}"
    assert "200" in paths["/health"]["get"]["responses"]


def test_v1_contract_roundtrip(client) -> None:
    uuid = _upload(client)
    assert client.get("/api/v1/health").json() == {"status": "ok"}
    meta = client.get("/api/v1/meta").json()
    assert meta["name"] == "fox_orgtool" and meta["version"]
    docs = client.get("/api/v1/documents").json()["documents"]
    assert docs and {"uuid", "title", "version", "format", "filename", "unit_count", "position_count"} <= set(docs[0])
    assert client.get(f"/api/v1/documents/{uuid}").json()["organisations"]
    for ep in ["report", "metrics", "search?q=presse", "reachability?unit=ref1", "svg", "file"]:
        r = client.get(f"/api/v1/documents/{uuid}/{ep}")
        assert r.status_code == 200, ep
    rep = client.get(f"/api/v1/documents/{uuid}/report").json()
    assert {"findings", "metrics", "finding_count", "unit_count"} <= set(rep)
    m = client.get(f"/api/v1/documents/{uuid}/metrics").json()
    assert {
        "unit_count",
        "position_count",
        "tiefe",
        "breite",
        "pro_ebene",
        "vakanz_quote",
        "referate_pro_abteilung",
    } <= set(m)
    csv = client.get(f"/api/v1/documents/{uuid}/metrics.csv")
    assert csv.status_code == 200 and "Kennzahl;Wert" in csv.text
    pdf = client.get(f"/api/v1/documents/{uuid}/pdf")
    assert pdf.status_code == 200
    with pikepdf.open(BytesIO(pdf.content)) as p, p.open_metadata() as md:
        assert str(md["pdfaid:part"]) == "3"  # PDF/A bleibt im v1-Vertrag
    other = _upload(client)
    cmp = client.get("/api/v1/compare", params={"a": uuid, "b": other})
    assert cmp.status_code == 200 and "changes" in cmp.json()
    # W10/R7 + D-64: in v1 sind nur die explizit freigegebenen Schreibpfade offen
    # (POST /documents, POST .../pseudonymize); DELETE bleibt 404/405
    assert client.delete(f"/api/v1/documents/{other}").status_code in (404, 405)
    assert client.post(f"/api/v1/documents/{uuid}/pseudonymize").status_code == 201  # D-64: in v1 freigegeben
    assert client.post(f"/api/documents/{uuid}/pseudonymize").status_code == 201  # v0 bleibt voll
    assert client.delete(f"/api/documents/{other}").status_code == 200
    assert client.get("/api/v1/documents/nein").status_code == 404
    assert client.get("/api/v1/nein").status_code == 404


def test_v0_bleibt_erhalten_und_v1_health_oeffentlich(auth_client) -> None:
    # v0 unveraendert verfuegbar
    assert auth_client.get("/api/health").status_code == 200  # oeffentlich
    assert auth_client.get("/api/documents").status_code == 401
    # v1 braucht Auth (Middleware deckt das Mount ab), Health bleibt oeffentlich
    assert auth_client.get("/api/v1/health").status_code == 200
    assert auth_client.get("/api/v1/documents").status_code == 401
    good = base64.b64encode(b"admin:ci-secret").decode()
    assert auth_client.get("/api/v1/documents", headers={"Authorization": f"Basic {good}"}).status_code == 200
    # CSRF-Origin-Check greift auch unter /api/v1
    bad_origin = {"Authorization": f"Basic {good}", "Origin": "https://evil.example"}
    r = auth_client.post(
        "/api/v1/documents",
        files=[("files", (MINI_JSON.name, MINI_JSON.read_bytes(), "application/json"))],
        headers=bad_origin,
    )
    assert r.status_code == 403
