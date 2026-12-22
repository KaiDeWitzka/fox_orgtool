"""Anmeldung über den Anmeldedienst der Behörde: OpenID Connect und OAuth 2.0 (D-102).

Ein nachgebildeter Anmeldedienst ersetzt ``anmeldedienst._http`` (keine echte Gegenstelle, keine
Anfrage an Dritte). Er signiert ID-Token mit einem eigenen RSA-Schlüssel.
"""

import base64
import json
import time
import urllib.parse
from pathlib import Path
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app import anmeldedienst as ad
from app import mandanten as mm
from app import protokoll
from app.config import effective_settings
from app.users import hash_password, save_users
from app.web import create_app

HOST_A, HOST_B = "a.example.org", "b.example.org"
ISSUER = "https://idp.example.org/realms/amt"


class FakeIdp:
    def __init__(self) -> None:
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(self.key.public_key()))
        self.jwks = {"keys": [{**jwk, "kid": "k1", "use": "sig", "alg": "RS256"}]}
        self.codes: dict[str, dict] = {}
        self.anfragen: list[tuple[str, str]] = []
        self.claims: dict = {"preferred_username": "erika", "groups": ["orga-admin"]}
        self.token_kopf: dict = {"kid": "k1"}
        self.token_mutation = None  # Funktion(claims) -> claims
        self.userinfo: dict = {"login": "max", "realm_access": {"roles": ["redaktion"]}}
        self.ende: str | None = ISSUER + "/logout"  # end_session_endpoint (RP-Initiated Logout)

    def id_token(self, nonce: str) -> str:
        jetzt = int(time.time())
        claims = {"iss": ISSUER, "aud": "orgtool", "sub": "u-1", "iat": jetzt, "exp": jetzt + 300, "nonce": nonce}
        claims.update(self.claims)
        if self.token_mutation:
            claims = self.token_mutation(claims)
        return jwt.encode(claims, self.key, algorithm="RS256", headers=self.token_kopf)

    def http(self, methode: str, url: str, daten=None, kopf=None):
        self.anfragen.append((methode, url))
        if url == ISSUER + "/.well-known/openid-configuration":
            return {
                "issuer": ISSUER,
                "authorization_endpoint": ISSUER + "/auth",
                "token_endpoint": ISSUER + "/token",
                "jwks_uri": ISSUER + "/certs",
                "userinfo_endpoint": ISSUER + "/userinfo",
                **({"end_session_endpoint": self.ende} if self.ende else {}),
            }
        if url == ISSUER + "/certs":
            return self.jwks
        if url in (ISSUER + "/token", "https://idp.example.org/oauth/token"):
            eintrag = self.codes.pop(daten["code"], None)
            if eintrag is None or daten["redirect_uri"] != eintrag["redirect_uri"]:
                raise ad.DienstFehler("invalid_grant", "token")
            import hashlib

            challenge = base64.urlsafe_b64encode(hashlib.sha256(daten["code_verifier"].encode()).digest())
            assert challenge.rstrip(b"=").decode() == eintrag["code_challenge"]  # PKCE
            assert kopf["Authorization"].startswith("Basic ")  # client_secret_basic
            out = {"access_token": "at-1", "token_type": "Bearer"}
            if eintrag.get("nonce"):
                out["id_token"] = self.id_token(eintrag["nonce"])
            return out
        if url == "https://idp.example.org/oauth/userinfo":
            assert kopf["Authorization"] == "Bearer at-1"
            return self.userinfo
        raise AssertionError(f"unerwartete Anfrage {methode} {url}")

    def anmelden(self, client: TestClient) -> Any:
        """Start aufrufen, 'beim Dienst anmelden', Rueckruf aufrufen. Antwort des Rueckrufs."""
        r = client.get("/api/anmeldung/start", follow_redirects=False)
        assert r.status_code == 303, r.text
        ziel = urllib.parse.urlsplit(r.headers["location"])
        q = dict(urllib.parse.parse_qsl(ziel.query))
        code = f"code-{len(self.codes)}-{time.time()}"
        self.codes[code] = q
        return client.get(f"/api/anmeldung/rueckruf?code={code}&state={q['state']}", follow_redirects=False)


def _basis(tmp_path: Path, **over: object):
    werte: dict[str, object] = {
        "data_dir": str(tmp_path / "data"),
        "auth_enabled": True,
        "auth_user": "admin",
        "auth_pass": "env-geheim",
        "mandanten_modus": "mehrere",
    }
    return effective_settings(**{**werte, **over})


def _admin(basis, kennung: str) -> dict[str, str]:
    v = mm.mandant_verzeichnis(basis.data_dir, kennung)
    salt, digest = hash_password(f"pw-{kennung}")
    users = {"admin": {"salt": salt, "hash": digest, "role": "admin"}}
    salt, digest = hash_password(f"pw-{kennung}-leser")
    users["leser"] = {"salt": salt, "hash": digest, "role": "view"}
    save_users(v, users)
    return {"Authorization": "Basic " + base64.b64encode(f"admin:pw-{kennung}".encode()).decode()}


OIDC = {
    "aktiv": True,
    "art": "oidc",
    "name": "Keycloak",
    "issuer": ISSUER,
    "client_id": "orgtool",
    "client_secret": "geheim-123",
    "rollen": {"admin": ["orga-admin"], "editor": ["redaktion"], "view": ["alle"]},
}


@pytest.fixture()
def idp(monkeypatch):
    fake = FakeIdp()
    monkeypatch.setattr(ad, "_http", fake.http)
    ad.cache_leeren()
    yield fake
    ad.cache_leeren()


@pytest.fixture()
def zwei(tmp_path: Path, idp):
    basis = _basis(tmp_path)
    mm.anlegen(basis, "amt-a", [HOST_A])
    mm.anlegen(basis, "amt-b", [HOST_B])
    mm.dienst_hosts_setzen(basis, "amt-a", ["idp.example.org"])
    auth = {"amt-a": _admin(basis, "amt-a"), "amt-b": _admin(basis, "amt-b")}
    app = create_app(basis)
    with (
        TestClient(app, base_url=f"http://{HOST_A}") as a,
        TestClient(app, base_url=f"http://{HOST_B}") as b,
    ):
        yield basis, app, a, b, auth


def _einrichten(c: TestClient, auth: dict[str, str], **extra) -> None:
    r = c.put("/api/anmeldedienst", json={**OIDC, **extra}, headers=auth)
    assert r.status_code == 200, r.text


# --- Einrichten ----------------------------------------------------------------------------------


def test_einrichten_secret_nie_zurueck_und_bleibt(zwei) -> None:
    _basis, _app, a, _b, auth = zwei
    _einrichten(a, auth["amt-a"])
    r = a.get("/api/anmeldedienst", headers=auth["amt-a"]).json()
    assert r["client_secret"] == {"configured": True}
    assert "geheim-123" not in json.dumps(r)
    assert r["rueckruf_url"] == f"http://{HOST_A}/api/anmeldung/rueckruf"
    assert r["erlaubte_hosts"] == ["idp.example.org"]
    # ohne client_secret speichern: bleibt
    a.put("/api/anmeldedienst", json={"name": "Neu"}, headers=auth["amt-a"])
    assert ad.laden(mm.mandant_verzeichnis(_basis.data_dir, "amt-a"))["client_secret"] == "geheim-123"
    # oeffentlich nur Name und Schalter
    assert a.get("/api/anmeldedienst/oeffentlich").json() == {"aktiv": True, "name": "Neu"}


def test_nur_admins_und_nur_eigener_mandant(zwei) -> None:
    _basis, _app, a, b, auth = zwei
    leser = {"Authorization": "Basic " + base64.b64encode(b"leser:pw-amt-a-leser").decode()}
    assert a.get("/api/anmeldedienst", headers=leser).status_code == 403
    assert a.put("/api/anmeldedienst", json=OIDC, headers=leser).status_code == 403
    assert a.get("/api/anmeldedienst", headers=auth["amt-b"]).status_code == 401
    _einrichten(a, auth["amt-a"])
    assert b.get("/api/anmeldedienst/oeffentlich").json()["aktiv"] is False


@pytest.mark.parametrize(
    "aenderung",
    [
        {"issuer": "http://idp.example.org/realms/amt"},  # kein https
        {"issuer": "https://intern.example.org/realms/amt"},  # nicht freigegeben
        {"issuer": "https://nutzer:pw@idp.example.org/x"},  # Zugangsdaten in der URL
        {"art": "saml"},
        {"rollen": {"admin": [], "editor": [], "view": []}},  # aktiv ohne Gruppe
        {"rollen": {"chef": ["x"]}},
        {"claim_name": "a b"},
        {"client_id": ""},
        {"unbekannt": 1},
        {"aktiv": "ja"},
    ],
)
def test_einrichten_lehnt_ungueltiges_ab(zwei, aenderung) -> None:
    _basis, _app, a, _b, auth = zwei
    assert a.put("/api/anmeldedienst", json={**OIDC, **aenderung}, headers=auth["amt-a"]).status_code == 422


def test_ohne_freigabe_des_betreibers_kein_dienst(zwei) -> None:
    """Mandant B hat keine freigegebene Adresse: der Behoerdenadministrator kann keinen Dienst
    einrichten, der Server stellt keine Anfrage an beliebige Adressen (SSRF)."""
    _basis, _app, _a, b, auth = zwei
    r = b.put("/api/anmeldedienst", json=OIDC, headers=auth["amt-b"])
    assert r.status_code == 422 and "nicht freigegeben" in r.text


def test_modus_einzeln_ohne_freigabe(tmp_path: Path, idp) -> None:
    basis = _basis(tmp_path, mandanten_modus="einzeln")
    env = {"Authorization": "Basic " + base64.b64encode(b"admin:env-geheim").decode()}
    with TestClient(create_app(basis)) as c:
        assert c.put("/api/anmeldedienst", json=OIDC, headers=env).status_code == 200
        assert c.get("/api/anmeldedienst", headers=env).json()["erlaubte_hosts"] is None
        r = idp.anmelden(c)
        assert r.status_code == 303 and r.headers["location"] == "/"


# --- Anmeldung OpenID Connect ----------------------------------------------------------------------


def test_oidc_anmeldung_mit_rolle_aus_gruppen(zwei, idp) -> None:
    basis, _app, a, _b, auth = zwei
    _einrichten(a, auth["amt-a"])
    r = a.get("/api/anmeldung/start", follow_redirects=False)
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(r.headers["location"]).query))
    assert r.headers["location"].startswith(ISSUER + "/auth?")
    assert q["code_challenge_method"] == "S256" and q["nonce"] and q["state"]
    assert q["redirect_uri"] == f"http://{HOST_A}/api/anmeldung/rueckruf"
    idp.codes["c1"] = q
    r = a.get(f"/api/anmeldung/rueckruf?code=c1&state={q['state']}", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/"
    meta = a.get("/api/meta").json()
    assert meta["user"] == "erika" and meta["role"] == "admin"
    eintraege = protokoll.lesen(protokoll.nutzung_dateien(mm.mandant_verzeichnis(basis.data_dir, "amt-a"))[-1])
    assert any(e["aktion"] == "anmeldung" and e.get("quelle") == "oidc" and e["benutzer"] == "erika" for e in eintraege)
    assert "geheim-123" not in json.dumps(eintraege)


def test_hoechste_rolle_gewinnt_und_ohne_gruppe_kein_zugang(zwei, idp) -> None:
    _basis, _app, a, _b, auth = zwei
    _einrichten(a, auth["amt-a"])
    idp.claims = {"preferred_username": "max", "groups": ["alle", "redaktion"]}
    idp.anmelden(a)
    assert a.get("/api/meta").json()["role"] == "editor"
    a.cookies.clear()
    idp.claims = {"preferred_username": "fremd", "groups": ["andere"]}
    r = idp.anmelden(a)
    assert r.headers["location"] == "/login?fehler=rolle"
    assert a.get("/api/meta").status_code == 401


@pytest.mark.parametrize(
    ("mutation", "kopf"),
    [
        (lambda c: {**c, "iss": "https://boese.example.org"}, {"kid": "k1"}),
        (lambda c: {**c, "aud": "anderer-client"}, {"kid": "k1"}),
        (lambda c: {**c, "exp": int(time.time()) - 3600}, {"kid": "k1"}),
        (lambda c: {**c, "nonce": "falsch"}, {"kid": "k1"}),
        (lambda c: {k: v for k, v in c.items() if k != "nonce"}, {"kid": "k1"}),
        (None, {"kid": "unbekannt"}),
    ],
)
def test_ungueltige_id_token_abgelehnt(zwei, idp, mutation, kopf) -> None:
    _basis, _app, a, _b, auth = zwei
    _einrichten(a, auth["amt-a"])
    idp.token_mutation = mutation
    idp.token_kopf = kopf
    r = idp.anmelden(a)
    assert r.headers["location"] == "/login?fehler=token"
    assert a.get("/api/meta").status_code == 401


def test_gefaelschtes_token_mit_hs256_oder_none(zwei, idp) -> None:
    """Klassischer Angriff: Token mit symmetrischem Verfahren (oeffentlicher Schluessel als Secret)
    oder ganz ohne Signatur."""
    _basis, _app, a, _b, auth = zwei
    _einrichten(a, auth["amt-a"])
    jetzt = int(time.time())
    for alg in ("HS256", "none"):
        orig = idp.id_token

        def boese(nonce, alg=alg, orig=orig):
            claims = jwt.decode(orig(nonce), options={"verify_signature": False})
            claims["exp"] = jetzt + 300
            if alg == "none":
                kopf = base64.urlsafe_b64encode(b'{"alg":"none","kid":"k1"}').rstrip(b"=").decode()
                rumpf = base64.urlsafe_b64encode(json.dumps(claims).encode()).rstrip(b"=").decode()
                return f"{kopf}.{rumpf}."
            return jwt.encode(
                claims, "oeffentlich-als-secret-mindestens-32-bytes-lang", algorithm="HS256", headers={"kid": "k1"}
            )

        idp.id_token = boese
        r = idp.anmelden(a)
        assert r.headers["location"] == "/login?fehler=token", alg
        idp.id_token = orig
        a.cookies.clear()


# --- state, Mandant, Cookie --------------------------------------------------------------------


def test_state_nur_einmal_nur_mit_cookie_nur_eigener_mandant(zwei, idp) -> None:
    basis, app, a, b, auth = zwei
    _einrichten(a, auth["amt-a"])
    mm.dienst_hosts_setzen(basis, "amt-b", ["idp.example.org"])
    _einrichten(b, auth["amt-b"])
    # Start bei A, Rueckruf bei B: abgelehnt (state gehoert zu A)
    r = a.get("/api/anmeldung/start", follow_redirects=False)
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(r.headers["location"]).query))
    idp.codes["x"] = q
    b.cookies.set("orgtool_anmeldung", q["state"], domain=HOST_B, path="/api/anmeldung")
    r = b.get(f"/api/anmeldung/rueckruf?code=x&state={q['state']}", follow_redirects=False)
    assert r.headers["location"] == "/login?fehler=state"
    # Rueckruf ohne Cookie (Login-CSRF: fremder Browser): abgelehnt
    r = a.get("/api/anmeldung/start", follow_redirects=False)
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(r.headers["location"]).query))
    idp.codes["y"] = q
    with TestClient(app, base_url=f"http://{HOST_A}") as fremd:
        r = fremd.get(f"/api/anmeldung/rueckruf?code=y&state={q['state']}", follow_redirects=False)
        assert r.headers["location"] == "/login?fehler=state"
    # state ist danach verbraucht
    r = a.get(f"/api/anmeldung/rueckruf?code=y&state={q['state']}", follow_redirects=False)
    assert r.headers["location"] == "/login?fehler=state"


def test_abgelehnt_vom_dienst_und_ausgeschaltet(zwei, idp) -> None:
    _basis, _app, a, _b, auth = zwei
    r = a.get("/api/anmeldung/start", follow_redirects=False)
    assert r.headers["location"] == "/login?fehler=aus"
    _einrichten(a, auth["amt-a"])
    r = a.get("/api/anmeldung/rueckruf?error=access_denied&state=x", follow_redirects=False)
    assert r.headers["location"] == "/login?fehler=abgelehnt"


def test_ausschalten_beendet_sitzungen_ueber_den_dienst(zwei, idp) -> None:
    _basis, _app, a, _b, auth = zwei
    _einrichten(a, auth["amt-a"])
    idp.anmelden(a)
    assert a.get("/api/meta").status_code == 200
    assert a.delete("/api/anmeldedienst", headers=auth["amt-a"]).status_code == 200
    assert a.get("/api/meta").status_code == 401


def test_lokal_nur_admins(zwei, idp) -> None:
    _basis, _app, a, _b, auth = zwei
    _einrichten(a, auth["amt-a"], lokal_nur_admins=True)
    r = a.post("/api/login", json={"username": "leser", "password": "pw-amt-a-leser"})
    assert r.status_code == 403 and r.json()["code"] == "nur_dienst"
    assert a.post("/api/login", json={"username": "admin", "password": "pw-amt-a"}).status_code == 200


def test_discovery_endpunkte_muessen_freigegeben_sein(zwei, idp) -> None:
    """Der Dienst nennt in der Discovery einen anderen Host (nicht freigegeben): keine Anfrage dorthin."""
    _basis, _app, a, _b, auth = zwei
    _einrichten(a, auth["amt-a"])
    orig = idp.http

    def http(methode, url, daten=None, kopf=None):
        doc = orig(methode, url, daten, kopf)
        if url.endswith("/.well-known/openid-configuration"):
            doc = {**doc, "jwks_uri": "https://intern.example.org/certs"}
        return doc

    import app.anmeldedienst as modul

    modul._http = http
    r = a.get("/api/anmeldung/start", follow_redirects=False)
    assert r.headers["location"] == "/login?fehler=dienst"
    assert {urllib.parse.urlsplit(u).hostname for _m, u in idp.anfragen} == {"idp.example.org"}


# --- OAuth 2.0 -----------------------------------------------------------------------------------


def test_oauth2_mit_verschachteltem_gruppenfeld(zwei, idp) -> None:
    _basis, _app, a, _b, auth = zwei
    conf = {
        "aktiv": True,
        "art": "oauth2",
        "name": "Portal",
        "authorize_url": "https://idp.example.org/oauth/authorize",
        "token_url": "https://idp.example.org/oauth/token",
        "userinfo_url": "https://idp.example.org/oauth/userinfo",
        "client_id": "orgtool",
        "client_secret": "s",
        "scopes": "read",
        "claim_name": "login",
        "claim_gruppen": "realm_access.roles",
        "rollen": {"admin": [], "editor": ["redaktion"], "view": []},
    }
    assert a.put("/api/anmeldedienst", json=conf, headers=auth["amt-a"]).status_code == 200
    r = a.get("/api/anmeldung/start", follow_redirects=False)
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(r.headers["location"]).query))
    assert "nonce" not in q and q["code_challenge_method"] == "S256"
    idp.codes["o1"] = {**q, "nonce": ""}
    r = a.get(f"/api/anmeldung/rueckruf?code=o1&state={q['state']}", follow_redirects=False)
    assert r.headers["location"] == "/"
    meta = a.get("/api/meta").json()
    assert meta["user"] == "max" and meta["role"] == "editor"
    idp.userinfo = {"login": "<script>", "realm_access": {"roles": ["redaktion"]}}
    a.cookies.clear()
    assert idp.anmelden(a).headers["location"] == "/login?fehler=name"


def test_http_folgt_keinen_weiterleitungen_und_nur_https() -> None:
    with pytest.raises(ad.DienstFehler):
        ad._http("GET", "http://idp.example.org/x")
    with pytest.raises(ad.DienstFehler):
        ad._http("GET", "file:///etc/passwd")


def test_einrichten_seite_und_login_seite_oeffentlich(zwei) -> None:
    _basis, _app, a, _b, _auth = zwei
    assert a.get("/login").status_code == 200
    assert a.get("/api/anmeldedienst/oeffentlich").status_code == 200
    assert a.get("/api/anmeldedienst").status_code == 401  # Konfiguration nicht oeffentlich


# --- Abmelden beim Anmeldedienst (RP-Initiated Logout, D-110, Restrisiko R6) ---------------------


def _abmelden(c: TestClient) -> dict:
    r = c.post("/api/logout", headers={"Origin": str(c.base_url).rstrip("/")})
    assert r.status_code == 200, r.text
    return r.json()


def test_abmelden_beendet_auch_die_sitzung_beim_dienst(zwei, idp) -> None:
    from app import auth

    _basis, _app, a, _b, auth_kopf = zwei
    _einrichten(a, auth_kopf["amt-a"])
    assert a.get("/api/anmeldedienst", headers=auth_kopf["amt-a"]).json()["abmelde_url"] == f"http://{HOST_A}/login"
    vorher = set(auth._ID_TOKENS)
    assert idp.anmelden(a).status_code == 303
    neu = set(auth._ID_TOKENS) - vorher
    assert len(neu) == 1  # nur serverseitig, nicht im Browser
    assert not any(v.startswith("eyJ") for v in a.cookies.values())
    weiter = _abmelden(a)["weiter"]
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(weiter).query))
    assert weiter.startswith(ISSUER + "/logout?")
    assert q["client_id"] == "orgtool" and q["post_logout_redirect_uri"] == f"http://{HOST_A}/login"
    assert jwt.decode(q["id_token_hint"], options={"verify_signature": False})["sub"] == "u-1"
    assert not neu & set(auth._ID_TOKENS)
    assert a.get("/api/meta").status_code == 401  # Sitzung im Tool beendet


def test_abmelden_ohne_endpunkt_oder_ohne_freigabe_nur_im_tool(zwei, idp) -> None:
    _basis, _app, a, _b, auth_kopf = zwei
    _einrichten(a, auth_kopf["amt-a"])
    idp.ende = None
    assert idp.anmelden(a).status_code == 303
    assert "weiter" not in _abmelden(a)
    ad.cache_leeren()
    idp.ende = "https://abmelden.example.net/logout"  # Host nicht vom Betreiber freigegeben
    assert idp.anmelden(a).status_code == 303
    assert "weiter" not in _abmelden(a)


def test_abmelden_lokal_und_oauth2_ohne_weiterleitung(zwei, idp) -> None:
    from app import auth

    _basis, _app, a, _b, auth_kopf = zwei
    r = a.post(
        "/api/login", json={"username": "leser", "password": "pw-amt-a-leser"}, headers={"Origin": f"http://{HOST_A}"}
    )
    assert r.status_code == 200, r.text
    assert "weiter" not in _abmelden(a)
    _einrichten(
        a,
        auth_kopf["amt-a"],
        art="oauth2",
        issuer="",
        authorize_url="https://idp.example.org/oauth/authorize",
        token_url="https://idp.example.org/oauth/token",
        userinfo_url="https://idp.example.org/oauth/userinfo",
        claim_name="login",
        claim_gruppen="realm_access.roles",
    )
    r = a.get("/api/anmeldung/start", follow_redirects=False)
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(r.headers["location"]).query))
    idp.codes["o2"] = {**q, "nonce": ""}
    vorher = set(auth._ID_TOKENS)
    assert a.get(f"/api/anmeldung/rueckruf?code=o2&state={q['state']}", follow_redirects=False).status_code == 303
    assert set(auth._ID_TOKENS) == vorher
    assert "weiter" not in _abmelden(a)
