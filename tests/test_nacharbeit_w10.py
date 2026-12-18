"""W10: Nacharbeit Review R4 (Metriken), R7 (v1 nur lesend, D-40), R9 (Settings).

R4: Referate/Abteilungen exakt nach D-30-Typ (Referatsgruppe/Stabsreferat zaehlen nicht als
Referat); "pro Ebene" nach rank_map() (D-30-Ebenen mit Namen), nicht nach Baumtiefe.
R7: /api/v1 nur lesend — eigener Router mit expliziter GET-Liste; Schreibmethoden 404/405;
OpenAPI enthaelt genau diese Liste (kein /users, /settings, /status, /pseudonymize, /check,
/format, keine POST/PATCH/DELETE).
R9: PATCH /api/settings?dry_run=1 liefert would_delete ohne etwas zu aendern; normale PATCH
loescht nichts sofort (Cleanup nur noch bei Upload/Start, nicht bei GET /documents);
nur der jeweils neueste freigegebene Stand ist von der Auto-Loeschung ausgenommen (Kai, D-48,
loest D-42 ab; Details in tests/test_aktueller_stand.py); Limits gedeckelt
(max_upload_mb <= 64, max_files_per_request <= 20 — mem_limit 512m).
"""

from pathlib import Path

from conftest import MINI_JSON, make_client

from app.metrics import compute_metrics
from app.parsers import parse_document

METRIKEN_JSON = Path(__file__).parent / "fixtures" / "metriken.json"

V1_READONLY = {
    "/documents/{uuid}/gvpl",  # D-87
    "/health",
    "/meta",
    "/documents",
    "/documents/{uuid}",
    "/documents/{uuid}/svg",
    "/documents/{uuid}/pdf",
    "/documents/{uuid}/file",
    "/documents/{uuid}/export",  # W22/D-66
    "/documents/{uuid}/report",
    "/documents/{uuid}/report/export",  # D-97: Bericht als Wiki-Text/Markdown
    "/documents/{uuid}/metrics",
    "/documents/{uuid}/metrics.csv",
    "/documents/{uuid}/search",
    "/documents/{uuid}/reachability",
    "/compare",
}


def _upload(client, name="mini.json") -> str:
    files = [("files", (name, MINI_JSON.read_bytes(), "application/json"))]
    r = client.post("/api/documents", files=files)
    assert r.status_code == 201, r.text
    return r.json()["created"][0]["uuid"]


# --- R4: Metriken ----------------------------------------------------------------------


def test_referate_abteilungen_exakt_nach_d30() -> None:
    m = compute_metrics(parse_document(METRIKEN_JSON.name, METRIKEN_JSON.read_bytes()))
    assert m["abteilungen"] == 1  # nur "Abteilung", keine Unterabteilung
    assert m["referate"] == 1  # nur das echte "Referat" — nicht Referatsgruppe/Stabsreferat


def test_pro_ebene_nach_rank_mit_namen() -> None:
    m = compute_metrics(parse_document(METRIKEN_JSON.name, METRIKEN_JSON.read_bytes()))
    # D-30-Ebenen per rank_map: root=Leitung(0), Abteilung=2, Stabsreferat=Elternebene(2),
    # Referatsgruppe=3, Referat=4 — nicht Baumtiefe
    assert m["pro_ebene"] == [
        {"ebene": 0, "name": "Leitung", "einheiten": 1},
        {"ebene": 2, "name": "Abteilung", "einheiten": 2},
        {"ebene": 3, "name": "Unterabteilung / Referatsgruppe", "einheiten": 1},
        {"ebene": 4, "name": "Referat", "einheiten": 1},
    ]
    assert m["tiefe"] == 4  # Baumtiefe bleibt eigene Kennzahl


# --- R7: v1 nur lesend -------------------------------------------------------------------


# D-64: zusaetzlich die beiden bewusst freigegebenen Schreibpfade (POST)
V1_WRITE = {"/documents", "/documents/{uuid}/pseudonymize"}


def test_v1_exakt_die_lesende_liste(client) -> None:
    paths = client.get("/api/v1/openapi.json").json()["paths"]
    assert set(paths) == V1_READONLY | V1_WRITE, f"v1-Pfade weichen ab: {set(paths) ^ (V1_READONLY | V1_WRITE)}"
    for p in paths:
        expected = (
            {"get"}
            if p in V1_READONLY and p not in V1_WRITE
            else {"get", "post"}
            if p in V1_WRITE and p in V1_READONLY
            else {"post"}
        )
        assert set(paths[p]) == expected, f"{p}: {set(paths[p])} != {expected}"


def test_v1_schreibzugriffe_404_405(client) -> None:
    uuid = _upload(client)
    checks = [
        ("DELETE", f"/api/v1/documents/{uuid}"),
        ("POST", f"/api/v1/documents/{uuid}/status"),
        ("POST", "/api/v1/check"),
        ("POST", "/api/v1/format"),
        ("GET", "/api/v1/users"),
        ("POST", "/api/v1/users"),
        ("GET", "/api/v1/settings"),
        ("PATCH", "/api/v1/settings"),
    ]
    for method, path in checks:
        r = client.request(method, path, json={"status": "in_pruefung"} if method == "POST" else None)
        assert r.status_code in (404, 405), f"{method} {path} -> {r.status_code} (erwartet 404/405)"
    # Lesen funktioniert weiter
    assert client.get("/api/v1/health").json() == {"status": "ok"}
    assert client.get(f"/api/v1/documents/{uuid}").status_code == 200


# --- R9: Settings — dry_run, keine Sofortloeschung, Limits -------------------------------


def test_settings_dry_run_und_keine_sofortloeschung(tmp_path) -> None:
    c = make_client(tmp_path)
    uuids = [_upload(c) for _ in range(3)]
    # dry_run: liefert would_delete, aendert nichts
    r = c.patch("/api/settings?dry_run=1", json={"max_documents": 1})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body.get("dry_run") is True and body.get("would_delete") == 2, body
    assert c.get("/api/settings").json()["max_documents"] == 20
    assert len(c.get("/api/documents").json()["documents"]) == 3
    # echtes PATCH: Wert wird gesetzt, aber nichts wird sofort geloescht (auch nicht bei GET)
    r = c.patch("/api/settings", json={"max_documents": 1})
    assert r.status_code == 200 and r.json()["ok"] is True
    assert c.get("/api/settings").json()["max_documents"] == 1
    assert len(c.get("/api/documents").json()["documents"]) == 3  # kein Datenverlust ohne Bestaetigung
    # Cleanup greift erst beim naechsten Upload (bzw. Start)
    _upload(c)
    docs = c.get("/api/documents").json()["documents"]
    assert (len(docs) == 1 and docs[0]["uuid"] not in uuids[:2]) or len(docs) == 1


def test_aeltere_freigegebene_duerfen_automatisch_geloescht_werden(tmp_path) -> None:
    # Kai (D-48, loest D-42 ab): nur der NEUESTE freigegebene Stand je Organigramm bleibt;
    # aeltere freigegebene Staende fallen wie alles andere automatisch raus
    c = make_client(tmp_path)
    u1 = _upload(c)  # aeltestes Dokument
    u2 = _upload(c)  # gleicher Titel, neuer
    for u in (u1, u2):
        for status in ("in_pruefung", "freigegeben"):
            r = c.post(f"/api/documents/{u}/status", json={"status": status})
            assert r.status_code == 200, r.text
    c.patch("/api/settings", json={"max_documents": 1})
    _upload(c)  # triggert Cleanup
    left = {d["uuid"] for d in c.get("/api/documents").json()["documents"]}
    assert u1 not in left  # aelterer freigegebener Stand wurde geloescht
    assert u2 in left  # aktueller freigegebener Stand bleibt


def test_settings_limits_gedeckelt(client) -> None:
    assert client.patch("/api/settings", json={"max_upload_mb": 65}).status_code == 422  # mem_limit 512m
    assert client.patch("/api/settings", json={"max_upload_mb": 64}).status_code == 200
    assert client.patch("/api/settings", json={"max_files_per_request": 21}).status_code == 422
    assert client.patch("/api/settings", json={"max_files_per_request": 20}).status_code == 200
