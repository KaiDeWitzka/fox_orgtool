"""Zwei-Faktor-Anmeldung (TOTP, RFC 6238) für lokale Konten (D-104)."""

import base64
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import anmeldedienst, auth, totp
from app import mandanten as mm
from app.config import effective_settings
from app.users import hash_password, load_users, save_users
from app.web import create_app

# RFC 6238 Anhang B: Schluessel "12345678901234567890" (SHA-1), 8 Stellen -> hier die letzten 6
RFC_GEHEIMNIS = base64.b32encode(b"12345678901234567890").decode()


@pytest.mark.parametrize(
    ("zeit", "erwartet"),
    [(59, "287082"), (1111111109, "081804"), (1111111111, "050471"), (1234567890, "005924"), (2000000000, "279037")],
)
def test_rfc6238_testvektoren(zeit: int, erwartet: str) -> None:
    assert totp.code(RFC_GEHEIMNIS, zeit // 30) == erwartet


def test_fenster_einmaligkeit_und_format() -> None:
    g = totp.neues_geheimnis()
    jetzt = 1_800_000_000.0
    schritt = int(jetzt // 30)
    assert totp.pruefen(g, totp.code(g, schritt), 0, jetzt) == schritt
    assert totp.pruefen(g, totp.code(g, schritt - 1), 0, jetzt) == schritt - 1  # Uhr etwas nach
    assert totp.pruefen(g, totp.code(g, schritt + 1), 0, jetzt) == schritt + 1  # Uhr etwas vor
    assert totp.pruefen(g, totp.code(g, schritt - 2), 0, jetzt) is None  # zu alt
    assert totp.pruefen(g, totp.code(g, schritt), schritt, jetzt) is None  # schon benutzt
    assert totp.pruefen(g, totp.code(g, schritt - 1), schritt, jetzt) is None  # aelter als benutzt
    c = totp.code(g, schritt)
    assert totp.pruefen(g, f"{c[:3]} {c[3:]}", 0, jetzt) == schritt  # Leerzeichen erlaubt
    for falsch in ("", "12345", "1234567", "abcdef"):
        assert totp.pruefen(g, falsch, 0, jetzt) is None


def test_uri_und_geheimnis() -> None:
    g = totp.neues_geheimnis()
    assert len(base64.b32decode(g + "=" * (-len(g) % 8))) == 20
    u = totp.uri(g, "erika", "fox_orgtool a.example.org")
    assert u.startswith("otpauth://totp/fox_orgtool%20a.example.org:erika?")
    assert f"secret={g}" in u and "digits=6" in u and "period=30" in u


# --- Ablauf ueber die API -------------------------------------------------------------------------


def _auth(name: str, pw: str) -> dict[str, str]:
    return {"Authorization": "Basic " + base64.b64encode(f"{name}:{pw}".encode()).decode()}


class _Uhr:
    """Steuerbare Uhr fuer app.totp: jeder Aufruf von weiter() ist ein neuer Zeitschritt."""

    def __init__(self) -> None:
        self.jetzt = 1_800_000_000.0

    def time(self) -> float:
        return self.jetzt

    def weiter(self) -> None:
        self.jetzt += 30


@pytest.fixture()
def uhr(monkeypatch) -> _Uhr:
    u = _Uhr()
    monkeypatch.setattr(totp, "time", u)
    return u


@pytest.fixture()
def client(tmp_path: Path, uhr):
    basis = effective_settings(data_dir=str(tmp_path / "data"), auth_enabled=True, auth_pass="")
    Path(basis.data_dir).mkdir(parents=True)
    users = {}
    for name, rolle in (("admin", "admin"), ("leser", "view")):
        salt, digest = hash_password(f"pw-{name}")
        users[name] = {"salt": salt, "hash": digest, "role": rolle}
    save_users(basis.data_dir, users)
    with TestClient(create_app(basis)) as c:
        yield c, basis, uhr


def _anmelden(c: TestClient, name: str, code: str = ""):
    return c.post("/api/login", json={"username": name, "password": f"pw-{name}", "code": code})


def _jetzt_code(g: str, uhr: _Uhr) -> str:
    return totp.code(g, int(uhr.jetzt // 30))


def _falsch(g: str, uhr: _Uhr) -> str:
    return "000000" if _jetzt_code(g, uhr) != "000000" else "111111"


def _einrichten(c: TestClient, name: str, uhr: _Uhr) -> str:
    """Zwei-Faktor fuer name einrichten; gibt das Geheimnis zurueck."""
    assert _anmelden(c, name).status_code == 200
    assert c.get("/api/zwei-faktor").json() == {"moeglich": True, "aktiv": False}
    r = c.post("/api/zwei-faktor/start")
    assert r.status_code == 200
    g = r.json()["geheimnis"].replace(" ", "")
    assert r.json()["uri"].startswith("otpauth://totp/")
    assert c.post("/api/zwei-faktor/bestaetigen", json={"code": _falsch(g, uhr)}).status_code == 422
    r = c.post("/api/zwei-faktor/bestaetigen", json={"code": _jetzt_code(g, uhr)})
    assert r.status_code == 200
    c.post("/api/logout")
    c.cookies.clear()
    uhr.weiter()
    return g


def test_anmeldung_braucht_code(client) -> None:
    c, _basis, uhr = client
    g = _einrichten(c, "admin", uhr)
    r = _anmelden(c, "admin")
    assert r.status_code == 401 and r.json()["code"] == "zweiter_faktor"
    assert c.get("/api/meta").status_code == 401
    r = _anmelden(c, "admin", _falsch(g, uhr))
    assert r.status_code == 401 and r.json()["code"] == "zweiter_faktor_falsch"
    code = _jetzt_code(g, uhr)
    assert _anmelden(c, "admin", code).status_code == 200
    c.cookies.clear()
    # derselbe Code ein zweites Mal: abgelehnt (Wiedereinspielen)
    assert _anmelden(c, "admin", code).json()["code"] == "zweiter_faktor_falsch"


def test_falsche_codes_zaehlen_als_fehlversuch(client) -> None:
    c, _basis, uhr = client
    g = _einrichten(c, "admin", uhr)
    for _ in range(6):
        _anmelden(c, "admin", _falsch(g, uhr))
    assert _anmelden(c, "admin", _jetzt_code(g, uhr)).status_code == 429


def test_basic_auth_gesperrt_fuer_konten_mit_zwei_faktor(client) -> None:
    c, _basis, uhr = client
    assert c.get("/api/meta", headers=_auth("admin", "pw-admin")).status_code == 200
    _einrichten(c, "admin", uhr)
    assert c.get("/api/meta", headers=_auth("admin", "pw-admin")).status_code == 401
    assert c.get("/api/meta", headers=_auth("leser", "pw-leser")).status_code == 200


def test_abschalten_nur_mit_code(client) -> None:
    c, basis, uhr = client
    g = _einrichten(c, "leser", uhr)
    assert _anmelden(c, "leser", _jetzt_code(g, uhr)).status_code == 200
    uhr.weiter()
    assert c.post("/api/zwei-faktor/aus", json={"code": _falsch(g, uhr)}).status_code == 422
    r = c.post("/api/zwei-faktor/aus", json={"code": _jetzt_code(g, uhr)})
    assert r.status_code == 200
    assert "totp" not in load_users(basis.data_dir)["leser"]


def test_admin_setzt_zurueck_und_geheimnis_nie_nach_aussen(client) -> None:
    c, _basis, uhr = client
    _einrichten(c, "leser", uhr)
    admin = _auth("admin", "pw-admin")
    liste = c.get("/api/users", headers=admin)
    assert {u["name"]: u["zwei_faktor"] for u in liste.json()["users"]} == {"admin": False, "leser": True}
    assert "totp" not in liste.text
    assert c.delete("/api/users/leser/zwei-faktor", headers=_auth("leser", "pw-leser")).status_code in (401, 403)
    assert c.delete("/api/users/leser/zwei-faktor", headers=admin).status_code == 200
    assert _anmelden(c, "leser").status_code == 200


def test_passwortaenderung_behaelt_zwei_faktor(client) -> None:
    c, basis, uhr = client
    _einrichten(c, "leser", uhr)
    r = c.post(
        "/api/users",
        json={"name": "leser", "password": "neues-passwort", "role": "editor"},
        headers=_auth("admin", "pw-admin"),
    )
    assert r.status_code == 201
    assert load_users(basis.data_dir)["leser"].get("totp")


def test_nur_lokale_konten(client) -> None:
    """Eine Sitzung aus dem Anmeldedienst mit gleichem Namen darf nicht das lokale Konto einrichten."""
    c, basis, _uhr = client
    anmeldedienst.speichern(basis.data_dir, {**anmeldedienst.STANDARD, "aktiv": True})
    token = auth.create_session("leser", "standard", "view", "dienst")
    c.cookies.set("orgtool_session", token)
    assert c.get("/api/zwei-faktor").json() == {"moeglich": False, "aktiv": False}
    assert c.post("/api/zwei-faktor/start").status_code == 409


def test_neustart_mit_env_passwort_behaelt_zwei_faktor(tmp_path: Path) -> None:
    """ensure_default_user schreibt den Env-Admin bei jedem Start neu; Zwei-Faktor darf dabei nicht
    verloren gehen (sonst waere er nach jedem Neustart still abgeschaltet)."""
    basis = effective_settings(data_dir=str(tmp_path / "data"), auth_enabled=True, auth_pass="env-geheim")
    with TestClient(create_app(basis)):
        pass
    users = load_users(basis.data_dir)
    users["admin"] = {**users["admin"], "totp": totp.neues_geheimnis(), "totp_schritt": "5"}
    save_users(basis.data_dir, users)
    with TestClient(create_app(basis)):
        pass
    assert load_users(basis.data_dir)["admin"].get("totp")


def test_einmal_link_setzt_zwei_faktor_zurueck(tmp_path: Path) -> None:
    basis = effective_settings(
        data_dir=str(tmp_path / "data"), auth_enabled=True, auth_pass="env-geheim", mandanten_modus="mehrere"
    )
    mm.anlegen(basis, "amt-a", ["a.example.org"])
    v = mm.mandant_verzeichnis(basis.data_dir, "amt-a")
    users = load_users(v)
    salt, digest = hash_password("altes-passwort")
    users["admin"] = {
        **users["admin"],
        "salt": salt,
        "hash": digest,
        "totp": totp.neues_geheimnis(),
        "totp_schritt": "1",
    }
    save_users(v, users)
    link = mm.einladen(basis, "amt-a", "admin")  # Geraet verloren: Betreiber stellt neuen Link aus
    assert mm.einrichtung_einloesen(v, link.split("#", 1)[1], "ein-neues-passwort") == "admin"
    assert "totp" not in load_users(v)["admin"]
