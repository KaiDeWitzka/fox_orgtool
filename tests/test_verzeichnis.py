"""Anmeldung am Verzeichnisdienst der Behörde (AD/LDAP), D-103.

Ein Verzeichnis im Speicher (ldap3 MOCK_SYNC) ersetzt ``verzeichnis._verbindung``; die Prüfung
der Adresse gegen die Freigabe des Betreibers bleibt dabei aktiv.
"""

import base64
from pathlib import Path

import ldap3
import pytest
from fastapi.testclient import TestClient

from app import mandanten as mm
from app import protokoll, verzeichnis
from app.config import effective_settings
from app.users import hash_password, save_users
from app.web import create_app

HOST_A, HOST_B = "a.example.org", "b.example.org"
BASIS = "dc=example,dc=org"
SVC = f"cn=svc,{BASIS}"

LDAP = {
    "aktiv": True,
    "url": "ldaps://ad.example.org:636",
    "bind_dn": SVC,
    "bind_passwort": "svc-pw",
    "basis_dn": BASIS,
    "rollen": {"admin": ["Orga-Admins"], "editor": [f"cn=Redaktion,ou=g,{BASIS}"], "view": ["Alle"]},
}


@pytest.fixture()
def ldap(monkeypatch):
    server = ldap3.Server("mock", get_info=ldap3.NONE)
    c = ldap3.Connection(server, client_strategy=ldap3.MOCK_SYNC)
    c.strategy.add_entry(SVC, {"userPassword": "svc-pw", "objectClass": "person"})
    for cn, name, pw, gruppen in (
        ("Erika", "erika", "pw-erika", [f"cn=Redaktion,ou=g,{BASIS}", f"cn=Alle,ou=g,{BASIS}"]),
        ("Chefin", "chefin", "pw-chefin", [f"CN=orga-admins,OU=g,{BASIS}"]),
        ("Ohne", "ohne", "pw-ohne", [f"cn=Andere,ou=g,{BASIS}"]),
        ("Zwilling1", "zwilling", "pw-z", [f"cn=Alle,ou=g,{BASIS}"]),
        ("Zwilling2", "zwilling", "pw-z", [f"cn=Alle,ou=g,{BASIS}"]),
    ):
        c.strategy.add_entry(
            f"cn={cn},ou=u,{BASIS}",
            {"userPassword": pw, "objectClass": "person", "sAMAccountName": name, "memberOf": gruppen},
        )
    binds: list[str] = []

    def verbindung(conf, user, passwort, erlaubt):
        verzeichnis._ziel(conf["url"], conf["starttls"], erlaubt)  # Freigabe weiter pruefen
        binds.append(user)
        conn = ldap3.Connection(server, user=user, password=passwort, client_strategy=ldap3.MOCK_SYNC)
        return conn if conn.bind() else None

    monkeypatch.setattr(verzeichnis, "_verbindung", verbindung)
    return binds


def _basis(tmp_path: Path, **over: object):
    werte: dict[str, object] = {
        "data_dir": str(tmp_path / "data"),
        "auth_enabled": True,
        "auth_user": "admin",
        "auth_pass": "env-geheim",
        "mandanten_modus": "mehrere",
    }
    return effective_settings(**{**werte, **over})


@pytest.fixture()
def zwei(tmp_path: Path, ldap):
    basis = _basis(tmp_path)
    mm.anlegen(basis, "amt-a", [HOST_A])
    mm.anlegen(basis, "amt-b", [HOST_B])
    mm.dienst_hosts_setzen(basis, "amt-a", ["ad.example.org"])
    auth = {}
    for k in ("amt-a", "amt-b"):
        salt, digest = hash_password(f"pw-{k}")
        save_users(
            mm.mandant_verzeichnis(basis.data_dir, k), {"admin": {"salt": salt, "hash": digest, "role": "admin"}}
        )
        auth[k] = {"Authorization": "Basic " + base64.b64encode(f"admin:pw-{k}".encode()).decode()}
    app = create_app(basis)
    with (
        TestClient(app, base_url=f"http://{HOST_A}") as a,
        TestClient(app, base_url=f"http://{HOST_B}") as b,
    ):
        r = a.put("/api/verzeichnis", json=LDAP, headers=auth["amt-a"])
        assert r.status_code == 200, r.text
        yield basis, a, b, auth


def _login(c: TestClient, name: str, pw: str):
    return c.post("/api/login", json={"username": name, "password": pw})


def test_anmeldung_mit_rolle_aus_gruppen(zwei, ldap) -> None:
    basis, a, _b, _auth = zwei
    r = _login(a, "erika", "pw-erika")
    assert r.status_code == 200 and r.json()["role"] == "editor"  # Redaktion (DN) schlaegt Alle (CN)
    assert a.get("/api/meta").json()["user"] == "erika"
    a.cookies.clear()
    assert _login(a, "chefin", "pw-chefin").json()["role"] == "admin"  # CN, andere Schreibweise
    ldap_e = [
        e
        for e in protokoll.lesen(protokoll.nutzung_dateien(mm.mandant_verzeichnis(basis.data_dir, "amt-a"))[-1])
        if e.get("quelle") == "ldap"
    ]
    assert [e["benutzer"] for e in ldap_e] == ["erika", "chefin"]
    assert "pw-erika" not in str(ldap_e)


def test_falsches_und_leeres_passwort(zwei, ldap) -> None:
    _basis, a, _b, _auth = zwei
    assert _login(a, "erika", "falsch").status_code == 401
    binds_vorher = len(ldap)
    assert _login(a, "erika", "").status_code in (401, 422)
    assert len(ldap) == binds_vorher  # leeres Passwort: kein Bind (sonst anonyme Bindung)


def test_ohne_gruppe_kein_zugang_und_nicht_eindeutig(zwei) -> None:
    _basis, a, _b, _auth = zwei
    assert _login(a, "ohne", "pw-ohne").status_code == 401
    assert _login(a, "zwilling", "pw-z").status_code == 401


def test_filter_injection_wird_maskiert(zwei, ldap) -> None:
    """'*' oder ')(' im Namen darf den Filter nicht erweitern (alle Benutzer treffen)."""
    _basis, a, _b, _auth = zwei
    assert _login(a, "*", "pw-erika").status_code == 401
    assert _login(a, "erika)(sAMAccountName=*", "pw-erika").status_code == 401
    assert all(b == SVC for b in ldap)  # nur das Dienstkonto band, kein Benutzer gefunden


def test_lokales_konto_geht_vor_und_basic_auth_bleibt_lokal(zwei) -> None:
    _basis, a, _b, _auth = zwei
    assert _login(a, "admin", "pw-amt-a").json()["role"] == "admin"
    a.cookies.clear()
    erika = {"Authorization": "Basic " + base64.b64encode(b"erika:pw-erika").decode()}
    assert a.get("/api/meta", headers=erika).status_code == 401


def test_nur_eigener_mandant(zwei) -> None:
    _basis, _a, b, _auth = zwei
    assert _login(b, "erika", "pw-erika").status_code == 401  # B hat kein Verzeichnis


def test_ausschalten_beendet_sitzungen(zwei) -> None:
    _basis, a, _b, auth = zwei
    token = _login(a, "erika", "pw-erika").cookies.get("orgtool_session")
    a.cookies.clear()
    sitzung = {"orgtool_session": token}
    assert a.get("/api/meta", cookies=sitzung).status_code == 200
    assert a.delete("/api/verzeichnis", headers=auth["amt-a"]).status_code == 200
    assert a.get("/api/meta", cookies=sitzung).status_code == 401


def test_konfiguration_passwort_nie_zurueck(zwei) -> None:
    basis, a, _b, auth = zwei
    r = a.get("/api/verzeichnis", headers=auth["amt-a"]).json()
    assert r["bind_passwort"] == {"configured": True} and "svc-pw" not in str(r)
    a.put("/api/verzeichnis", json={"basis_dn": "ou=u," + BASIS}, headers=auth["amt-a"])
    assert verzeichnis.laden(mm.mandant_verzeichnis(basis.data_dir, "amt-a"))["bind_passwort"] == "svc-pw"


@pytest.mark.parametrize(
    "aenderung",
    [
        {"url": "ldap://ad.example.org"},  # unverschluesselt ohne StartTLS
        {"url": "ldaps://intern.example.org"},  # nicht freigegeben
        {"url": "https://ad.example.org"},
        {"filter": "sAMAccountName={name}"},  # ohne Klammern
        {"filter": "(|(sAMAccountName={name})(mail={name}))"},  # zweimal {name}
        {"attr_gruppen": "memberOf)(x"},
        {"rollen": {"admin": [], "editor": [], "view": []}},
    ],
)
def test_konfiguration_lehnt_ungueltiges_ab(zwei, aenderung) -> None:
    _basis, a, _b, auth = zwei
    assert a.put("/api/verzeichnis", json={**LDAP, **aenderung}, headers=auth["amt-a"]).status_code == 422


def test_ldap_mit_starttls_erlaubt(zwei) -> None:
    _basis, a, _b, auth = zwei
    r = a.put(
        "/api/verzeichnis", json={**LDAP, "url": "ldap://ad.example.org", "starttls": True}, headers=auth["amt-a"]
    )
    assert r.status_code == 200


def test_ohne_freigabe_kein_verzeichnis(zwei) -> None:
    _basis, _a, b, auth = zwei
    r = b.put("/api/verzeichnis", json=LDAP, headers=auth["amt-b"])
    assert r.status_code == 422 and "nicht freigegeben" in r.text


def test_nur_admins(zwei) -> None:
    _basis, a, _b, _auth = zwei
    r = _login(a, "erika", "pw-erika")  # editor
    assert r.status_code == 200
    assert a.get("/api/verzeichnis").status_code == 403
