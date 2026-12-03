"""Login-Pflicht (D-64, wie fox_netmap): Session-Cookie ueber /login, Basic Auth fuer API-Clients.

Seite ohne Session -> 303 nach /login; API ohne Session/Basic -> 401; POST /api/login setzt
HttpOnly-Cookie; Logout loescht die Session; erster Start ohne User-Store legt admin an
(ORGT_AUTH_PASS oder initial-admin-password.txt, 0600)."""

import base64
import os
from pathlib import Path

from conftest import make_client


def _basic(user: str, pw: str) -> dict[str, str]:
    return {"Authorization": "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode()}


def test_seite_ohne_session_redirect_zu_login(tmp_path) -> None:
    c = make_client(tmp_path, auth_enabled=True, auth_user="admin", auth_pass="ci-secret")
    r = c.get("/", follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"] == "/login"
    assert c.get("/login").status_code == 200


def test_api_ohne_anmeldung_401(tmp_path) -> None:
    c = make_client(tmp_path, auth_enabled=True, auth_user="admin", auth_pass="ci-secret")
    assert c.get("/api/documents").status_code == 401
    assert c.get("/api/v1/documents").status_code == 401
    assert c.get("/api/health").status_code == 200  # Health bleibt oeffentlich


def test_login_setzt_session_cookie_und_api_akzeptiert_sie(tmp_path) -> None:
    c = make_client(tmp_path, auth_enabled=True, auth_user="admin", auth_pass="ci-secret")
    bad = c.post("/api/login", json={"username": "admin", "password": "falsch"})
    assert bad.status_code == 401
    r = c.post("/api/login", json={"username": "admin", "password": "ci-secret"})
    assert r.status_code == 200
    cookie = r.headers["set-cookie"]
    assert "orgtool_session=" in cookie and "HttpOnly" in cookie
    assert c.get("/", follow_redirects=False).status_code == 200  # Session im Cookie
    assert c.get("/api/documents").status_code == 200


def test_basic_auth_bleibt_fuer_api_clients(tmp_path) -> None:
    c = make_client(tmp_path, auth_enabled=True, auth_user="admin", auth_pass="ci-secret")
    assert c.get("/api/documents", headers=_basic("admin", "ci-secret")).status_code == 200
    assert c.get("/api/documents", headers=_basic("admin", "falsch")).status_code == 401


def test_logout_macht_session_ungueltig(tmp_path) -> None:
    c = make_client(tmp_path, auth_enabled=True, auth_user="admin", auth_pass="ci-secret")
    c.post("/api/login", json={"username": "admin", "password": "ci-secret"})
    assert c.get("/api/documents").status_code == 200
    c.post("/api/logout")
    assert c.get("/api/documents").status_code == 401
    assert c.get("/", follow_redirects=False).status_code == 303


def test_erster_start_legt_admin_mit_zufallspasswort_datei_an(tmp_path) -> None:
    c = make_client(tmp_path, auth_enabled=True, auth_user="admin", auth_pass="")  # kein Env-Passwort
    p = Path(tmp_path) / "data" / "initial-admin-password.txt"
    assert p.exists()
    assert (os.stat(p).st_mode & 0o777) == 0o600
    content = p.read_text(encoding="utf-8")
    assert "Passwort: " in content
    pw = content.split("Passwort: ", 1)[1].strip()
    r = c.post("/api/login", json={"username": "admin", "password": pw})
    assert r.status_code == 200  # Zufallspasswort aus der Datei funktioniert


def test_v1_schreibend_post_documents_mit_basic_editor(tmp_path) -> None:
    """D-64: POST /api/v1/documents ist im v1-Vertrag (Rolle editor noetig)."""
    c = make_client(tmp_path, auth_enabled=True, auth_user="admin", auth_pass="ci-secret")
    from conftest import MINI_JSON

    files = [("files", (MINI_JSON.name, MINI_JSON.read_bytes(), "application/json"))]
    r = c.post("/api/v1/documents", files=files, headers=_basic("admin", "ci-secret"))
    assert r.status_code == 201, r.text
    # ohne Anmeldung -> 401
    c2 = make_client(tmp_path, auth_enabled=True, auth_user="admin", auth_pass="ci-secret")
    assert c2.post("/api/v1/documents", files=files).status_code == 401


def test_env_pass_ueberschreibt_bestehenden_store(tmp_path) -> None:
    """D-64-Nacharbeit: ORGT_AUTH_PASS aktualisiert den Admin auch gegen einen vorhandenen
    Store vom ersten Start (sonst greift die Env-Aenderung nicht, Kai-Meldung nach 1.0.0)."""
    # erster Start ohne Env-Passwort -> Zufallspasswort im Store
    c = make_client(tmp_path, auth_enabled=True, auth_user="admin", auth_pass="")
    assert c.post("/api/login", json={"username": "admin", "password": "ci-secret"}).status_code == 401
    # Neustart mit ORGT_AUTH_PASS: Passwort zieht jetzt trotz vorhandenem Store
    c2 = make_client(tmp_path, auth_enabled=True, auth_user="admin", auth_pass="ci-secret")
    assert c2.post("/api/login", json={"username": "admin", "password": "ci-secret"}).status_code == 200
    assert not (Path(tmp_path) / "data" / "initial-admin-password.txt").exists()
