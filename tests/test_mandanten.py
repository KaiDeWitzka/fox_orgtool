"""Mandantentrennung, Kern (D-99, Konzept docs/10-mandantenfaehigkeit.md, D-98).

Zwei Mandanten im Modus "mehrere" mit Testadressen unter example.org. Geprueft wird vor allem,
dass nichts von Mandant A ueber die Adresse von Mandant B erreichbar ist: ueber jede Route mit
Dokumentkennung (aus der Routenliste ermittelt, neue Endpunkte sind automatisch dabei), ueber
Sitzung, Basic Auth, Host-Varianten und die Kommandozeile.
"""

import base64
import json
import re
import stat
from pathlib import Path

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from starlette.routing import Mount

from app import mandanten as mm
from app.config import effective_settings
from app.users import hash_password, save_users
from app.web import create_app

REPO = Path(__file__).resolve().parents[1]
MINI_JSON = REPO / "tests" / "fixtures" / "mini.json"
HOST_A, HOST_B = "a.example.org", "b.example.org"


def _basis(tmp_path: Path, **over: object):
    werte: dict[str, object] = {
        "data_dir": str(tmp_path / "data"),
        "auth_enabled": True,
        "auth_user": "admin",
        "auth_pass": "env-geheim",
        "mandanten_modus": "mehrere",
    }
    return effective_settings(**{**werte, **over})


def _passwort_setzen(basis, kennung: str, user: str = "admin", role: str = "admin") -> None:
    salt, digest = hash_password(f"pw-{kennung}-{user}")
    verzeichnis = mm.mandant_verzeichnis(basis.data_dir, kennung)
    save_users(verzeichnis, {user: {"salt": salt, "hash": digest, "role": role}})


def _auth(kennung: str, user: str = "admin") -> dict[str, str]:
    token = base64.b64encode(f"{user}:pw-{kennung}-{user}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


@pytest.fixture()
def zwei(tmp_path: Path):
    basis = _basis(tmp_path)
    mm.anlegen(basis, "amt-a", [HOST_A])
    mm.anlegen(basis, "amt-b", [HOST_B])
    _passwort_setzen(basis, "amt-a")
    _passwort_setzen(basis, "amt-b")
    app = create_app(basis)
    with (
        TestClient(app, base_url=f"http://{HOST_A}") as a,
        TestClient(app, base_url=f"http://{HOST_B}") as b,
    ):
        yield basis, app, a, b


def _upload(client: TestClient, kennung: str, title: str) -> str:
    data = json.loads(MINI_JSON.read_text(encoding="utf-8"))
    data["document"]["title"] = title
    body = json.dumps(data).encode()
    r = client.post("/api/documents", files=[("files", ("a.json", body, "application/json"))], headers=_auth(kennung))
    assert r.status_code == 201, r.text
    return r.json()["created"][0]["uuid"]


def _routen_mit_uuid(app) -> list[tuple[str, str]]:
    """(Methode, Pfad) aller Routen mit {uuid}, auch der unter /api/v1 eingehaengten."""
    out: list[tuple[str, str]] = []

    def sammeln(routes, prefix: str) -> None:
        for r in routes:
            if isinstance(r, Mount):
                sammeln(r.routes, prefix + r.path)
            elif hasattr(r, "include_context"):  # FastAPI: per include_router eingebundener Router
                ctx = r.include_context
                sammeln(ctx.included_router.routes, prefix + ctx.prefix)
            elif isinstance(r, APIRoute) and "{uuid}" in r.path:
                out.extend((m, prefix + r.path) for m in sorted(r.methods or ()))

    sammeln(app.routes, "")
    return out


# --- Isolation ueber alle Routen ---------------------------------------------------------------


def test_dokument_von_a_ist_ueber_keine_route_bei_b_erreichbar(zwei) -> None:
    _basis, app, a, b = zwei
    titel = "Geheimamt-A-7f3c"
    uuid_a = _upload(a, "amt-a", titel)
    vorher = a.get(f"/api/documents/{uuid_a}/file", headers=_auth("amt-a")).content
    routen = _routen_mit_uuid(app)
    assert len(routen) >= 15, routen  # sonst prueft der Test nichts
    assert any(p.startswith("/api/v1/") for _, p in routen)
    for methode, pfad in routen:
        url = re.sub(r"\{[a-z_]+\}", uuid_a, pfad)
        r = b.request(methode, url, headers=_auth("amt-b"), json={})
        assert not 200 <= r.status_code < 300, (methode, url, r.status_code)
        assert titel not in r.text, (methode, url)
    # nichts bei A veraendert oder geloescht
    assert a.get(f"/api/documents/{uuid_a}/file", headers=_auth("amt-a")).content == vorher


def test_liste_und_vergleich_bei_b_zeigen_a_nicht(zwei) -> None:
    _basis, _app, a, b = zwei
    uuid_a = _upload(a, "amt-a", "Liste-A")
    uuid_b = _upload(b, "amt-b", "Liste-B")
    liste_b = b.get("/api/documents", headers=_auth("amt-b")).text
    assert uuid_b in liste_b and uuid_a not in liste_b
    r = b.get(f"/api/compare?a={uuid_a}&b={uuid_b}", headers=_auth("amt-b"))
    assert r.status_code == 404
    assert "Liste-A" not in r.text


def test_einstellungen_und_branding_je_mandant(zwei) -> None:
    _basis, _app, a, b = zwei
    assert a.patch("/api/settings", json={"lang": "en"}, headers=_auth("amt-a")).status_code == 200
    assert a.get("/api/settings", headers=_auth("amt-a")).json()["lang"] == "en"
    assert b.get("/api/settings", headers=_auth("amt-b")).json()["lang"] == "de"


# --- Anmeldung ------------------------------------------------------------------------------------


def test_basic_auth_von_a_gilt_nicht_bei_b(zwei) -> None:
    _basis, _app, a, b = zwei
    assert a.get("/api/documents", headers=_auth("amt-a")).status_code == 200
    assert b.get("/api/documents", headers=_auth("amt-a")).status_code == 401


def test_sitzung_von_a_gilt_nicht_bei_b(zwei) -> None:
    _basis, _app, a, b = zwei
    r = a.post("/api/login", json={"username": "admin", "password": "pw-amt-a-admin"})
    token = r.cookies.get("orgtool_session")
    assert token
    a.cookies.clear()
    assert a.get("/api/meta", cookies={"orgtool_session": token}).status_code == 200
    assert b.get("/api/meta", cookies={"orgtool_session": token}).status_code == 401


def test_anmeldung_in_a_beendet_sitzung_gleichen_namens_in_b_nicht(zwei) -> None:
    """W27/D-71 gilt nur im eigenen Mandanten: admin in A beendet nicht admin in B."""
    _basis, _app, a, b = zwei
    t_b = b.post("/api/login", json={"username": "admin", "password": "pw-amt-b-admin"}).cookies.get("orgtool_session")
    a.post("/api/login", json={"username": "admin", "password": "pw-amt-a-admin"})
    b.cookies.clear()
    assert b.get("/api/meta", cookies={"orgtool_session": t_b}).status_code == 200


def test_env_admin_gilt_in_keinem_mandanten(tmp_path: Path) -> None:
    """ORGT_AUTH_PASS ist im Modus "mehrere" kein Generalschluessel - auch nicht ohne Benutzerspeicher."""
    basis = _basis(tmp_path)
    mm.anlegen(basis, "amt-a", [HOST_A])
    (mm.mandant_verzeichnis(basis.data_dir, "amt-a") / "users.json").unlink()
    with TestClient(create_app(basis), base_url=f"http://{HOST_A}") as a:
        env = {"Authorization": "Basic " + base64.b64encode(b"admin:env-geheim").decode()}
        assert a.get("/api/documents", headers=env).status_code == 401
        r = a.post("/api/login", json={"username": "admin", "password": "env-geheim"})
        assert r.status_code == 401


def test_sperre_nach_fehlversuchen_nur_im_eigenen_mandanten(zwei) -> None:
    _basis, _app, a, b = zwei
    for _ in range(6):
        a.post("/api/login", json={"username": "admin", "password": "falsch"})
    assert a.post("/api/login", json={"username": "admin", "password": "pw-amt-a-admin"}).status_code == 429
    assert b.post("/api/login", json={"username": "admin", "password": "pw-amt-b-admin"}).status_code == 200


# --- Adresse -> Mandant ----------------------------------------------------------------------------


def test_unbekannte_adresse_404_health_bleibt(zwei) -> None:
    _basis, app, _a, _b = zwei
    with TestClient(app, base_url="http://fremd.example.org") as x:
        for pfad in ("/", "/login", "/api/meta", "/api/login", "/static/app.js", "/branding.css"):
            assert x.get(pfad).status_code == 404, pfad
        assert x.post("/api/login", json={"username": "admin", "password": "pw-amt-a-admin"}).status_code == 404
        assert x.get("/api/health").status_code == 200
        assert x.get("/api/v1/health").status_code == 200


@pytest.mark.parametrize("host", ["A.EXAMPLE.ORG", "a.example.org:8477", "a.example.org."])
def test_host_varianten_treffen_denselben_mandanten(zwei, host: str) -> None:
    _basis, app, a, _b = zwei
    uuid_a = _upload(a, "amt-a", "Variante")
    with TestClient(app, base_url=f"http://{HOST_A}") as c:
        r = c.get(f"/api/documents/{uuid_a}", headers={**_auth("amt-a"), "host": host})
        assert r.status_code == 200, host


def test_x_forwarded_host_zaehlt_nicht(zwei) -> None:
    _basis, _app, a, b = zwei
    uuid_a = _upload(a, "amt-a", "Weitergeleitet")
    r = b.get(f"/api/documents/{uuid_a}", headers={**_auth("amt-a"), "x-forwarded-host": HOST_A})
    assert r.status_code == 401  # Anfrage bleibt bei B, A-Zugang gilt dort nicht
    r = b.get(f"/api/documents/{uuid_a}", headers={**_auth("amt-b"), "x-forwarded-host": HOST_A})
    assert r.status_code == 404


def test_mehrere_host_header_404(zwei) -> None:
    _basis, app, _a, _b = zwei
    with TestClient(app, base_url=f"http://{HOST_A}") as c:
        r = c.get("/api/meta", headers=[("host", HOST_A), ("host", HOST_B), *_auth("amt-a").items()])
        assert r.status_code == 404


def test_gesperrter_mandant_404_und_wieder_aktiv(zwei) -> None:
    basis, _app, a, _b = zwei
    assert a.get("/api/meta", headers=_auth("amt-a")).status_code == 200
    mm.status_setzen(basis, "amt-a", "gesperrt")
    assert a.get("/api/meta", headers=_auth("amt-a")).status_code == 404
    mm.status_setzen(basis, "amt-a", "aktiv")
    assert a.get("/api/meta", headers=_auth("amt-a")).status_code == 200


def test_neuer_mandant_ohne_neustart(zwei) -> None:
    basis, app, _a, _b = zwei
    mm.anlegen(basis, "amt-c", ["c.example.org"])
    _passwort_setzen(basis, "amt-c")
    with TestClient(app, base_url="http://c.example.org") as c:
        assert c.get("/api/documents", headers=_auth("amt-c")).json()["documents"] == []


@pytest.mark.parametrize(
    ("roh", "erwartet"),
    [
        ("a.example.org", "a.example.org"),
        ("A.Example.ORG:443", "a.example.org"),
        ("a.example.org.", "a.example.org"),
        ("", None),
        (None, None),
        ("a.example.org, b.example.org", None),
        ("[2001:db8::1]:8477", None),
        ("a.example.org:x", None),
        ("a b", None),
        ("../etc", None),
        ("-a.example.org", None),
    ],
)
def test_normalisiere_host(roh, erwartet) -> None:
    assert mm.normalisiere_host(roh) == erwartet


# --- Start, Register, Dateirechte -------------------------------------------------------------------


def test_mehrere_ohne_anmeldung_verweigert_start(tmp_path: Path) -> None:
    with pytest.raises(mm.MandantFehler):
        create_app(_basis(tmp_path, auth_enabled=False))


def test_unbekannter_modus_verweigert_start(tmp_path: Path) -> None:
    with pytest.raises(mm.MandantFehler):
        create_app(_basis(tmp_path, mandanten_modus="viele"))


def test_einzeln_bleibt_wie_bisher(tmp_path: Path) -> None:
    """Modus einzeln: Daten direkt im Datenverzeichnis, jede Adresse, Env-Admin gilt."""
    basis = _basis(tmp_path, mandanten_modus="einzeln")
    with TestClient(create_app(basis), base_url="http://irgendwas.example.org") as c:
        env = {"Authorization": "Basic " + base64.b64encode(b"admin:env-geheim").decode()}
        assert c.get("/api/documents", headers=env).status_code == 200
    assert (Path(basis.data_dir) / "orgtool.db").exists()
    assert not (Path(basis.data_dir) / mm.MANDANTEN_VERZEICHNIS).exists()


def test_register_verwirft_ungueltige_eintraege(tmp_path: Path) -> None:
    basis = _basis(tmp_path)
    Path(basis.data_dir).mkdir(parents=True)
    mm.register_pfad(basis.data_dir).write_text(
        json.dumps(
            {
                "mandanten": {
                    "../boese": {"hosts": ["x.example.org"]},
                    "amt-a": {"hosts": ["a.example.org", "a.example.org:1"], "status": "aktiv"},
                    "amt-b": {"hosts": ["a.example.org"], "status": "aktiv"},  # doppelt: verworfen
                    "amt-c": {"hosts": ["c.example.org"], "status": "kaputt"},
                }
            }
        ),
        encoding="utf-8",
    )
    reg = mm.lade_register(basis.data_dir)
    assert set(reg) == {"amt-a", "amt-b"}
    assert reg["amt-a"]["hosts"] == ["a.example.org"]
    assert reg["amt-b"]["hosts"] == []


def test_dateirechte(zwei) -> None:
    basis, _app, _a, _b = zwei
    assert stat.S_IMODE(mm.register_pfad(basis.data_dir).stat().st_mode) == 0o600
    v = mm.mandant_verzeichnis(basis.data_dir, "amt-a")
    assert stat.S_IMODE(v.stat().st_mode) == 0o700
    assert stat.S_IMODE((v / "einrichtung.json").stat().st_mode) == 0o600
    assert stat.S_IMODE((v / "users.json").stat().st_mode) == 0o600


# --- Kommandozeile -----------------------------------------------------------------------------------


def test_cli_anlegen_liste_sperren(tmp_path: Path, capsys) -> None:
    basis = _basis(tmp_path)
    assert mm.cli(["anlegen", "amt-a", "--host", HOST_A], basis) == 0
    out = capsys.readouterr().out
    assert f"https://{HOST_A}/einrichten#" in out  # Einmal-Link statt Passwortdatei (W54)
    assert not (mm.mandant_verzeichnis(basis.data_dir, "amt-a") / "initial-admin-password.txt").exists()
    assert mm.cli(["sperren", "amt-a"], basis) == 0
    assert mm.cli(["liste"], basis) == 0
    assert capsys.readouterr().out.strip().endswith(f"amt-a\tgesperrt\t{HOST_A}")


@pytest.mark.parametrize(
    "argv",
    [
        ["anlegen", "Amt_A", "--host", "x.example.org"],
        ["anlegen", "../x", "--host", "x.example.org"],
        ["anlegen", "amt-x", "--host", HOST_A],  # Adresse vergeben
        ["anlegen", "amt-a", "--host", "neu.example.org"],  # Kennung vergeben
        ["anlegen", "amt-x", "--host", "x.example.org:8477"],  # Port gehoert nicht ins Register
        ["sperren", "gibts-nicht"],
    ],
)
def test_cli_lehnt_ungueltiges_ab(tmp_path: Path, argv: list[str]) -> None:
    basis = _basis(tmp_path)
    mm.anlegen(basis, "amt-a", [HOST_A])
    assert mm.cli(argv, basis) == 2


def test_cli_uebernehmen_aus_einzeln(tmp_path: Path) -> None:
    einzeln = _basis(tmp_path, mandanten_modus="einzeln")
    env = {"Authorization": "Basic " + base64.b64encode(b"admin:env-geheim").decode()}
    with TestClient(create_app(einzeln)) as c:
        data = json.loads(MINI_JSON.read_text(encoding="utf-8"))
        data["document"]["title"] = "Altbestand"
        r = c.post(
            "/api/documents",
            files=[("files", ("alt.json", json.dumps(data).encode(), "application/json"))],
            headers=env,
        )
        uuid = r.json()["created"][0]["uuid"]
    basis = _basis(tmp_path)
    verschoben = mm.uebernehmen(basis, "amt-alt", [HOST_A])
    assert {"orgtool.db", "uploads", "users.json"} <= set(verschoben)
    assert not (Path(basis.data_dir) / "orgtool.db").exists()
    with TestClient(create_app(basis), base_url=f"http://{HOST_A}") as a:
        # Benutzer kamen mit: der bisherige admin meldet sich im Mandanten an
        r = a.get(f"/api/documents/{uuid}", headers=env)
        assert r.status_code == 200
        assert r.json()["title"] == "Altbestand"


# --- Guard ----------------------------------------------------------------------------------------------


def test_kein_app_weiter_zugriff_auf_settings_oder_datenbank() -> None:
    """Settings und Datenbank kommen nur vom Mandanten der Anfrage (get_settings/get_conn), nie aus
    app.state. Ein app-weites Objekt waere fuer alle Mandanten dasselbe."""
    treffer = []
    for p in sorted((REPO / "app").glob("*.py")):
        text = p.read_text(encoding="utf-8")
        for muster in ("app.state.settings", "app.state.conn", "request.app.state"):
            if muster in text:
                treffer.append(f"{p.name}: {muster}")
    assert not treffer, treffer


def test_meta_nennt_mandanten_nach_anmeldung(zwei) -> None:
    """D-113: angemeldet zeigt die Oberflaeche den eigenen Mandanten unter "Abmelden"."""
    _, _, a, b = zwei
    assert a.get("/api/meta", headers=_auth("amt-a")).json()["mandant"] == "amt-a"
    assert b.get("/api/meta", headers=_auth("amt-b")).json()["mandant"] == "amt-b"
    # ohne Anmeldung verraet /api/meta die Kennung nicht
    assert "mandant" not in a.get("/api/meta").json()


def test_meta_ohne_mandant_im_einzelbetrieb(tmp_path: Path) -> None:
    basis = _basis(tmp_path, mandanten_modus="einzeln")
    with TestClient(create_app(basis)) as c:
        env = {"Authorization": "Basic " + base64.b64encode(b"admin:env-geheim").decode()}
        body = c.get("/api/meta", headers=env).json()
    assert body["role"] == "admin"
    assert "mandant" not in body
