"""UC7 / Welle 8: Freigabeprozess (Status-Flow serverseitig erzwungen) + Rollen (admin/editor/view).

Status: entwurf -> in_pruefung -> freigegeben (admin), zurueck auf entwurf nur admin.
Rollen: view = nur GET, editor = + Upload/Pseudonymisieren/Status einreichen,
admin = + Loeschen/Freigeben/User-Verwaltung. User-Store liegt im Daten-Volume (nie Repo).
"""

import base64
from pathlib import Path

from conftest import MINI_JSON

SUCHE_JSON = Path(__file__).parent / "fixtures" / "suche.json"

ROLES = {"view": 1, "editor": 2, "admin": 3}


def _basic(user: str, pw: str) -> dict[str, str]:
    return {"Authorization": "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode()}


def _client_with_users(tmp_path, users: dict[str, tuple[str, str]]):
    """Client mit Auth an und User-Store im Daten-Volume: {name: (pass, role)}."""
    from fastapi.testclient import TestClient

    from app.config import effective_settings
    from app.users import hash_password, save_users
    from app.web import create_app

    store = {}
    for name, (pw, role) in users.items():
        salt, digest = hash_password(pw)
        store[name] = {"salt": salt, "hash": digest, "role": role}
    save_users(str(tmp_path / "data"), store)
    settings = effective_settings(data_dir=str(tmp_path / "data"), auth_enabled=True)
    return TestClient(create_app(settings))


def _upload(client, headers) -> str:
    files = [("files", (SUCHE_JSON.name, SUCHE_JSON.read_bytes(), "application/json"))]
    r = client.post("/api/documents", files=files, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()["created"][0]["uuid"]


def test_status_flow_mit_rollen(tmp_path) -> None:
    c = _client_with_users(tmp_path, {"admin1": ("pw-a", "admin"), "edi": ("pw-e", "editor"), "vie": ("pw-v", "view")})
    admin, editor, viewer = _basic("admin1", "pw-a"), _basic("edi", "pw-e"), _basic("vie", "pw-v")
    uuid = _upload(c, editor)
    # Anfang: entwurf
    assert c.get(f"/api/documents/{uuid}", headers=viewer).json()["status"] == "entwurf"
    docs = c.get("/api/documents", headers=viewer).json()["documents"]
    assert docs[0]["status"] == "entwurf"
    # fachlich ungueltige Transitionen -> 409 (auch fuer admin); ungueltiger Status -> 409
    assert (
        c.post(f"/api/documents/{uuid}/status", json={"status": "freigegeben"}, headers=admin).status_code == 409
    )  # entwurf -> freigegeben verboten
    assert c.post(f"/api/documents/{uuid}/status", json={"status": "kaputt"}, headers=admin).status_code == 409
    # view darf Status nicht aendern -> 403
    assert c.post(f"/api/documents/{uuid}/status", json={"status": "in_pruefung"}, headers=viewer).status_code == 403
    # editor: entwurf -> in_pruefung ok, -> freigegeben verboten (403)
    assert c.post(f"/api/documents/{uuid}/status", json={"status": "in_pruefung"}, headers=editor).status_code == 200
    assert c.post(f"/api/documents/{uuid}/status", json={"status": "freigegeben"}, headers=editor).status_code == 403
    # editor darf in_pruefung -> entwurf nicht (admin-only) -> 403
    assert c.post(f"/api/documents/{uuid}/status", json={"status": "entwurf"}, headers=editor).status_code == 403
    # admin: in_pruefung -> freigegeben ok, -> entwurf ok
    assert c.post(f"/api/documents/{uuid}/status", json={"status": "freigegeben"}, headers=admin).status_code == 200
    assert c.post(f"/api/documents/{uuid}/status", json={"status": "entwurf"}, headers=admin).status_code == 200
    assert c.post("/api/documents/nein/status", json={"status": "in_pruefung"}, headers=admin).status_code == 404
    # v1: Status-Endpunkt existiert seit W10/R7 (v1 nur lesend, D-40) nicht mehr -> 404/405
    # W10/R7 (D-40): v1 ist nur lesend — Status-Endpunkt gibt es in v1 nicht mehr (404/405)
    assert c.post(f"/api/v1/documents/{uuid}/status", json={"status": "in_pruefung"}, headers=viewer).status_code in (
        404,
        405,
    )
    assert c.post(f"/api/v1/documents/{uuid}/status", json={"status": "in_pruefung"}, headers=admin).status_code in (
        404,
        405,
    )


def test_rollen_auf_mutierenden_endpunkten(tmp_path) -> None:
    c = _client_with_users(tmp_path, {"admin1": ("pw-a", "admin"), "edi": ("pw-e", "editor"), "vie": ("pw-v", "view")})
    admin, editor, viewer = _basic("admin1", "pw-a"), _basic("edi", "pw-e"), _basic("vie", "pw-v")
    # view: kein Upload, kein Delete, keine User-Verwaltung
    files = [("files", (MINI_JSON.name, MINI_JSON.read_bytes(), "application/json"))]
    assert c.post("/api/documents", files=files, headers=viewer).status_code == 403
    assert c.get("/api/users", headers=viewer).status_code == 403
    uuid = _upload(c, editor)
    assert c.delete(f"/api/documents/{uuid}", headers=editor).status_code == 403
    assert c.delete(f"/api/documents/{uuid}", headers=admin).status_code == 200
    # editor darf pseudonymisieren, view nicht
    uuid2 = _upload(c, editor)
    assert c.post(f"/api/documents/{uuid2}/pseudonymize", headers=viewer).status_code == 403
    assert c.post(f"/api/documents/{uuid2}/pseudonymize", headers=editor).status_code == 201
    # view darf lesen
    assert c.get(f"/api/documents/{uuid2}", headers=viewer).status_code == 200


def test_users_api_admin_only_und_env_fallback(auth_client, tmp_path) -> None:
    # ohne Store: Env-Fallback, Env-User ist admin
    good = _basic("admin", "ci-secret")
    assert auth_client.get("/api/meta", headers=good).json().get("role") == "admin"
    # ohne Auth: 401 (429 wenn das Rate-Limit aus frueheren Tests im selben Prozess greift)
    assert auth_client.get("/api/users").status_code in (401, 429)
    # erster User im Store schaltet Store-Modus an
    r = auth_client.post(
        "/api/users", json={"name": "admin2", "password": "pw-admin2-lang", "role": "admin"}, headers=good
    )
    assert r.status_code == 201
    users = r.json()["users"]
    assert {"name": "admin2", "role": "admin", "zwei_faktor": False} in users
    assert all("hash" not in u and "salt" not in u for u in users)  # nie Hashes in API-Antworten
    store = (tmp_path / "data" / "users.json").read_text(encoding="utf-8")
    assert "pw-admin2-lang" not in store and "ci-secret" not in store  # kein Klartext im Store
    # D-64: ORGT_AUTH_PASS seedet den Env-Admin dauerhaft in den Store (ueberschreibt altes
    # Zufallspasswort) - nach weiterem User bleibt admin gueltig, unbekannter User nicht
    a2 = _basic("admin2", "pw-admin2-lang")
    assert auth_client.get("/api/meta", headers=a2).json().get("role") == "admin"
    assert auth_client.get("/api/documents", headers=good).status_code == 200
    assert auth_client.get("/api/documents", headers=_basic("ghost", "ci-secret")).status_code == 401
    # Validierung: kurzes Passwort / ungueltige Rolle -> 400
    assert (
        auth_client.post("/api/users", json={"name": "x", "password": "kurz", "role": "editor"}, headers=a2).status_code
        == 400
    )
    assert (
        auth_client.post(
            "/api/users", json={"name": "x", "password": "lang genug genug", "role": "chef"}, headers=a2
        ).status_code
        == 400
    )
    # editor anlegen, anmelden (Rolle editor), wieder loeschen (mit admin2, solange der lebt)
    assert (
        auth_client.post(
            "/api/users", json={"name": "edi", "password": "pw-editor-lang", "role": "editor"}, headers=a2
        ).status_code
        == 201
    )
    edi = _basic("edi", "pw-editor-lang")
    assert auth_client.get("/api/meta", headers=edi).json().get("role") == "editor"
    assert auth_client.delete("/api/users/edi", headers=a2).status_code == 200
    # D-64: admin ist geseeded — admin2 loeschbar (admin bleibt), letzter Admin nicht; unbekannter User 404
    assert auth_client.delete("/api/users/nein", headers=good).status_code == 404
    assert auth_client.delete("/api/users/admin2", headers=a2).status_code == 200
    assert auth_client.delete("/api/users/admin", headers=good).status_code == 409
