"""Laufzeit-Einstellungen im Einstellungen-Tab (Vorbild fox_netmap, D-38).

GET /api/settings liefert nur Nicht-Container-Einstellungen (exposed) - nie Secrets
oder Container-Variablen (host, port, data_dir, auth_*, forwarded_allow_ips).
PATCH /api/settings ist admin-only (403 sonst), validiert (422: Typ/Grenzen/Choices,
Container-Felder und unbekannte Keys abgewiesen), aendert den Laufzeit-Zustand
sofort und persistiert in der settings-Tabelle im Daten-Volume (beim naechsten
Start per apply_stored_settings uebernommen). Gespiegelt unter /api/v1 (gleiches
Settings-Objekt wie v0).
"""

import base64
from pathlib import Path

from conftest import MINI_JSON, make_client

APP_FIELDS = {"lang", "theme", "max_upload_mb", "max_files_per_request", "retention_days", "max_documents"}
CONTAINER_FIELDS = {
    "data_dir",
    "host",
    "port",
    "auth_enabled",
    "auth_user",
    "auth_pass",
    "forwarded_allow_ips",
    "mandanten_modus",
}


def _basic(user: str, pw: str) -> dict[str, str]:
    return {"Authorization": "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode()}


def _client_with_users(tmp_path: Path, users: dict[str, tuple[str, str]]):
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


def test_get_settings_exposed_app_fields_only(client) -> None:
    r = client.get("/api/settings")
    assert r.status_code == 200, r.text
    data = r.json()
    assert set(data) >= APP_FIELDS, f"fehlen: {APP_FIELDS - set(data)}"
    assert not (CONTAINER_FIELDS & set(data)), f"Container-Felder in GET: {CONTAINER_FIELDS & set(data)}"
    assert data["retention_days"] == 90 and isinstance(data["max_upload_mb"], int)
    assert data["lang"] == "de" and data["theme"] == "auto"
    # /api/meta nennt die Server-Defaults fuer Theme/Sprache
    meta = client.get("/api/meta").json()
    assert meta["lang"] == "de" and meta["theme"] == "auto"


def test_patch_persistiert_wirkt_sofort_und_ueber_restart(tmp_path) -> None:
    c = make_client(tmp_path)
    r = c.patch("/api/settings", json={"max_upload_mb": 1, "retention_days": 7, "theme": "dunkel", "lang": "en"})
    assert r.status_code == 200, r.text
    assert r.json()["ok"] is True
    got = c.get("/api/settings").json()
    assert got["max_upload_mb"] == 1 and got["retention_days"] == 7
    assert got["theme"] == "dunkel" and got["lang"] == "en"
    # Runtime sofort wirksam: /api/check mit > 1 MB Inhalt -> 413
    big = MINI_JSON.read_bytes() + b" " * (2 * 1024 * 1024)
    r = c.post("/api/check", json={"filename": "gross.json", "content": big.decode("utf-8", "ignore")})
    assert r.status_code == 413, r.text
    # Persistiert: neuer App-Start mit gleichem Daten-Volume uebernimmt die Werte
    c2 = make_client(tmp_path)
    got2 = c2.get("/api/settings").json()
    assert got2["max_upload_mb"] == 1 and got2["retention_days"] == 7 and got2["lang"] == "en"


def test_patch_validierung_und_container_felder_abgewiesen(client) -> None:
    for bad in (
        {"max_upload_mb": 0},
        {"max_upload_mb": "viel"},
        {"retention_days": 99999},
        {"max_documents": 0},
        {"theme": "blau"},
        {"lang": "fr"},
    ):
        r = client.patch("/api/settings", json=bad)
        assert r.status_code == 422, (bad, r.status_code, r.text)
    # Container-Betrieb bleibt Umgebung-only: PATCH weist ab statt zu ignorieren
    for env_only in (
        {"host": "192.0.2.1"},  # TEST-NET-1, keine Bind-Adresse
        {"port": 9999},
        {"auth_enabled": True},
        {"auth_pass": "x"},
        {"data_dir": "data-alt"},
    ):
        r = client.patch("/api/settings", json=env_only)
        assert r.status_code == 422, env_only
    r = client.patch("/api/settings", json={"unbekannt": 1})
    assert r.status_code == 422
    # nichts davon hat den Zustand veraendert
    got = client.get("/api/settings").json()
    assert got["retention_days"] == 90
    assert "host" not in got


def test_settings_patch_nur_admin_und_get_lesend(tmp_path) -> None:
    c = _client_with_users(tmp_path, {"admin1": ("pw-a", "admin"), "edi": ("pw-e", "editor"), "vie": ("pw-v", "view")})
    # ohne Auth und auth_enabled=True: abgewiesen (401; 429 wenn das Rate-Limit aus
    # frueheren Tests im selben Prozess bereits gegriffen hat)
    assert c.get("/api/settings").status_code in (401, 429)
    assert c.patch("/api/settings", json={"retention_days": 5}).status_code in (401, 429)
    # view/editor: GET ok (lesen), PATCH 403
    for name, pw in (("vie", "pw-v"), ("edi", "pw-e")):
        h = _basic(name, pw)
        assert c.get("/api/settings", headers=h).status_code == 200
        r = c.patch("/api/settings", json={"retention_days": 5}, headers=h)
        assert r.status_code == 403, (name, r.status_code)
    # admin: PATCH ok
    r = c.patch("/api/settings", json={"retention_days": 5}, headers=_basic("admin1", "pw-a"))
    assert r.status_code == 200, r.text
    assert c.get("/api/settings", headers=_basic("admin1", "pw-a")).json()["retention_days"] == 5


def test_v1_hat_kein_settings_mehr(client) -> None:
    # W10/R7 (D-40): v1 ist nur lesend — /settings existiert dort nicht mehr (404/405)
    assert client.get("/api/v1/settings").status_code in (404, 405)
    assert client.patch("/api/v1/settings", json={"max_documents": 5}).status_code in (404, 405)
    # v0 bleibt voll funktionsfaehig
    r = client.patch("/api/settings", json={"max_documents": 5})
    assert r.status_code == 200, r.text
    assert client.get("/api/settings").json()["max_documents"] == 5
