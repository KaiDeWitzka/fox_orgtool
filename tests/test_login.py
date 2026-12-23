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


def test_neue_anmeldung_beendet_alte_session_derselben_kennung(auth_client) -> None:
    """W27/D-71: eine Kennung = eine aktive Sitzung; der neuere Login gewinnt."""
    c = auth_client
    t1 = c.post("/api/login", json={"username": "admin", "password": "ci-secret"}).cookies.get("orgtool_session")
    t2 = c.post("/api/login", json={"username": "admin", "password": "ci-secret"}).cookies.get("orgtool_session")
    assert t1 and t2 and t1 != t2
    assert c.get("/api/meta", cookies={"orgtool_session": t1}).status_code == 401  # alte Session gekickt
    assert c.get("/api/meta", cookies={"orgtool_session": t2}).status_code == 200


def test_andere_kennung_bleibt_von_neuer_anmeldung_unberuehrt(auth_client) -> None:
    """W27/D-71: Sessions anderer Kennungen werden durch einen neuen Login nicht beendet."""
    import base64

    c = auth_client
    good = {"Authorization": "Basic " + base64.b64encode(b"admin:ci-secret").decode()}
    r = c.post("/api/users", json={"name": "editor1", "password": "editor-pass-1", "role": "editor"}, headers=good)
    assert r.status_code in (200, 201)
    t_admin1 = c.post("/api/login", json={"username": "admin", "password": "ci-secret"}).cookies.get("orgtool_session")
    t_editor = c.post("/api/login", json={"username": "editor1", "password": "editor-pass-1"}).cookies.get(
        "orgtool_session"
    )
    t_admin2 = c.post("/api/login", json={"username": "admin", "password": "ci-secret"}).cookies.get("orgtool_session")
    assert c.get("/api/meta", cookies={"orgtool_session": t_admin1}).status_code == 401
    assert c.get("/api/meta", cookies={"orgtool_session": t_editor}).status_code == 200
    assert c.get("/api/meta", cookies={"orgtool_session": t_admin2}).status_code == 200


def test_seiten_mit_no_cache_und_kennung(tmp_path) -> None:
    """W65 (Update-Test 2026-12-23): Ohne Cache-Kopf nahm Firefox nach dem Update die alte Seite aus
    dem Cache und das neue Skript ("$(...) is null", leere Seite). Alle Seiten brauchen no-cache und
    die Kennung, an der die Skripte eine veraltete Seite erkennen."""
    c = make_client(tmp_path, auth_enabled=True, auth_user="admin", auth_pass="ci-secret")
    seiten = {
        "/": c.get("/", headers=_basic("admin", "ci-secret")),
        "/login": c.get("/login"),
        "/einrichten": c.get("/einrichten"),
    }
    for pfad, r in seiten.items():
        assert r.status_code == 200, pfad
        assert r.headers.get("cache-control") == "no-cache", pfad
        assert '<meta name="orgtool-seite"' in r.text, pfad


def test_passwort_mindestens_12_zeichen_ueberall(tmp_path) -> None:
    """D-119: Formular "Benutzer & Rollen" (POST /api/users) verlangt wie der Einmal-Link 12 Zeichen."""
    from app.users import MIN_PASSWORT

    assert MIN_PASSWORT == 12
    with make_client(tmp_path, auth_enabled=True, auth_user="admin", auth_pass="ci-secret") as c:
        c.post("/api/login", json={"username": "admin", "password": "ci-secret"})
        good = {"Origin": "http://testserver"}
        kurz = c.post("/api/users", json={"name": "edi", "password": "elf-zeichen", "role": "editor"}, headers=good)
        assert kurz.status_code == 400 and "12" in kurz.json()["detail"]
        lang = c.post("/api/users", json={"name": "edi", "password": "zwoelf-zeich", "role": "editor"}, headers=good)
        assert lang.status_code == 201


def test_aufrufe_ohne_anmeldung_sperren_niemanden(tmp_path) -> None:
    """D-120: Scanner rufen /.env, /config.json, /api/... ohne Zugangsdaten auf. Das sind keine
    Fehlversuche; vorher sperrten 20 solcher Aufrufe die IP (hinter Traefik: alle Besucher)."""
    with make_client(tmp_path, auth_enabled=True, auth_user="admin", auth_pass="ci-secret") as c:
        for pfad in ["/.env", "/.git/config", "/api/config", "/config.json", "/"] * 10:
            assert c.get(pfad, follow_redirects=False).status_code in (303, 401, 404)
        assert c.post("/api/login", json={"username": "admin", "password": "ci-secret"}).status_code == 200


def test_falsche_basic_zugangsdaten_zaehlen_weiter(tmp_path) -> None:
    """Wer Zugangsdaten mitschickt und sie sind falsch, zaehlt weiter als Fehlversuch (5 je Kennung)."""
    falsch = {"Authorization": "Basic " + base64.b64encode(b"admin:falsch").decode()}
    with make_client(tmp_path, auth_enabled=True, auth_user="admin", auth_pass="ci-secret") as c:
        for _ in range(5):
            assert c.get("/api/documents", headers=falsch).status_code == 401
        assert c.post("/api/login", json={"username": "admin", "password": "ci-secret"}).status_code == 429
