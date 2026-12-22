"""Anmeldung über den Anmeldedienst der Behörde: OpenID Connect und OAuth 2.0 (D-102, Konzept
docs/10-mandantenfaehigkeit.md, Abschnitt 8).

Je Mandant eine Konfiguration ``anmeldedienst.json`` (0600) im Verzeichnis des Mandanten. Der
Behördenadministrator pflegt sie; im Modus ``mehrere`` nur mit Adressen, die der Betreiber für
diesen Mandanten freigegeben hat (``mandant anmeldedienst-hosts``). Sonst könnte ein
Behördenadministrator den Server Anfragen an beliebige, auch interne Adressen stellen lassen.

Ablauf (Authorization Code Flow mit PKCE):

1. ``/anmeldung/start``: ``state``, ``nonce`` und PKCE-Schlüssel erzeugen, serverseitig mit der
   Kennung des Mandanten ablegen (10 Minuten), ``state`` zusätzlich als Cookie an den Browser binden,
   zum Anmeldedienst weiterleiten.
2. ``/anmeldung/rueckruf``: ``state`` aus Parameter, Cookie und Ablage vergleichen (gleicher
   Mandant), Code gegen Token tauschen. OpenID Connect: ID-Token mit dem Schlüssel aus ``jwks_uri``
   prüfen (Signatur, ``iss``, ``aud``, ``exp``, ``nonce``; nur asymmetrische Verfahren).
   OAuth 2.0: Benutzerdaten vom Benutzerinfo-Endpunkt.
3. Benutzername und Gruppen aus den konfigurierten Feldern, Gruppen auf Rollen abbilden (höchste
   Rolle gewinnt). Ohne passende Gruppe kein Zugang.

Anfragen gehen nur an den Anmeldedienst der Behörde selbst und nur, wenn der Mandant ihn
eingerichtet hat (keine Anfragen an Dritte). Tests ersetzen ``_http``.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import jwt

from .logsetup import get_logger

log = get_logger("anmeldedienst")

DATEI = "anmeldedienst.json"
ARTEN = ("oidc", "oauth2", "saml")
ROLLEN = ("view", "editor", "admin")  # aufsteigend
ALGORITHMEN = ["RS256", "RS384", "RS512", "PS256", "PS384", "PS512", "ES256", "ES384", "ES512"]
FELD_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")  # Claim-Namen, Punkt fuer verschachtelte Felder
SCOPE_RE = re.compile(r"^[\x21\x23-\x5b\x5d-\x7e]+( [\x21\x23-\x5b\x5d-\x7e]+)*$")  # RFC 6749 3.3
NAME_RE = re.compile(r"^[A-Za-z0-9_.@-]{2,64}$")  # Benutzername aus dem Anmeldedienst
STATE_TTL = 600
MAX_STATES = 1000
HTTP_TIMEOUT = 10
MAX_ANTWORT = 1024 * 1024

STANDARD: dict[str, Any] = {
    "aktiv": False,
    "art": "oidc",
    "name": "",
    "issuer": "",
    "authorize_url": "",
    "token_url": "",
    "userinfo_url": "",
    "client_id": "",
    "client_secret": "",
    "client_auth": "basic",
    "scopes": "openid profile email",
    "claim_name": "preferred_username",
    "claim_gruppen": "groups",
    "rollen": {"admin": [], "editor": [], "view": []},
    "lokal_nur_admins": False,
    # SAML 2.0 (D-103, app/saml.py)
    "saml_sso_url": "",
    "saml_idp_entity_id": "",
    "saml_zertifikat": "",
    "saml_sp_entity_id": "",
}


class DienstFehler(ValueError):
    """Fehler bei Konfiguration oder Anmeldung; ``code`` geht an die Login-Seite, nie Details."""

    def __init__(self, meldung: str, code: str = "dienst") -> None:
        super().__init__(meldung)
        self.code = code


# --- Konfiguration ------------------------------------------------------------------------------


def pfad(data_dir: str | Path) -> Path:
    return Path(data_dir) / DATEI


def laden(data_dir: str | Path) -> dict[str, Any]:
    try:
        roh = json.loads(pfad(data_dir).read_text(encoding="utf-8"))
    except FileNotFoundError, ValueError:
        return dict(STANDARD)
    return {**STANDARD, **(roh if isinstance(roh, dict) else {})}


def speichern(data_dir: str | Path, conf: dict[str, Any]) -> None:
    p = pfad(data_dir)
    tmp = p.with_name(p.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(conf, fh, ensure_ascii=False, indent=1, sort_keys=True)
    tmp.replace(p)
    p.chmod(0o600)


def oeffentlich(conf: dict[str, Any]) -> dict[str, Any]:
    """Was die Oberflaeche sehen darf: nie das Client-Secret."""
    out = {k: v for k, v in conf.items() if k != "client_secret"}
    out["client_secret"] = {"configured": bool(conf.get("client_secret"))}
    return out


def _https_host(url: str, feld: str, erlaubt: list[str] | None) -> str:
    teile = urllib.parse.urlsplit(url)
    if teile.scheme != "https" or not teile.hostname or teile.username or teile.password or teile.fragment:
        raise DienstFehler(f"{feld}: nur https-Adressen ohne Zugangsdaten und Fragment")
    host = teile.hostname.lower()
    if erlaubt is not None and host not in erlaubt:
        raise DienstFehler(f"{feld}: Adresse {host} ist fuer diesen Mandanten nicht freigegeben (Betreiber)")
    return host


def _pruefe_felder(conf: dict[str, Any]) -> None:
    for k in ("aktiv", "lokal_nur_admins"):
        if not isinstance(conf[k], bool):
            raise DienstFehler(f"{k}: true oder false")
    texte = ("name", "issuer", "authorize_url", "token_url", "userinfo_url", "client_id", "client_secret", "scopes")
    for k in (*texte, "saml_sso_url", "saml_idp_entity_id", "saml_sp_entity_id"):
        if not isinstance(conf[k], str) or len(conf[k]) > 500:
            raise DienstFehler(f"{k}: Text bis 500 Zeichen")
    if not isinstance(conf["saml_zertifikat"], str) or len(conf["saml_zertifikat"]) > 20000:
        raise DienstFehler("saml_zertifikat: PEM-Text")
    if conf["saml_zertifikat"]:
        from cryptography import x509

        try:
            x509.load_pem_x509_certificate(conf["saml_zertifikat"].encode())
        except ValueError as exc:
            raise DienstFehler("saml_zertifikat: kein gueltiges PEM-Zertifikat") from exc
    if conf["art"] not in ARTEN:
        raise DienstFehler(f"art: einer von {ARTEN}")
    if conf["client_auth"] not in ("basic", "post"):
        raise DienstFehler("client_auth: basic oder post")
    for k in ("claim_name", "claim_gruppen"):
        if not isinstance(conf[k], str) or not FELD_RE.fullmatch(conf[k]):
            raise DienstFehler(f"{k}: Feldname (A-Z a-z 0-9 _ . : -)")
    if conf["scopes"] and not SCOPE_RE.fullmatch(conf["scopes"]):
        raise DienstFehler("scopes: durch Leerzeichen getrennt")


def _pruefe_rollen(rollen: Any) -> dict[str, list[str]]:
    if not isinstance(rollen, dict) or set(rollen) - set(ROLLEN):
        raise DienstFehler(f"rollen: Objekt mit {ROLLEN}")
    out: dict[str, list[str]] = {}
    for r in ROLLEN:
        gruppen = rollen.get(r, [])
        if not isinstance(gruppen, list) or len(gruppen) > 100:
            raise DienstFehler(f"rollen.{r}: Liste bis 100 Gruppen")
        if any(not isinstance(g, str) or not g.strip() or len(g) > 200 for g in gruppen):
            raise DienstFehler(f"rollen.{r}: Gruppennamen bis 200 Zeichen")
        out[r] = [g.strip() for g in gruppen]
    return out


def pruefen(neu: dict[str, Any], alt: dict[str, Any], erlaubt: list[str] | None) -> dict[str, Any]:
    """Eingabe des Administrators pruefen und mit der bisherigen Konfiguration zusammenfuehren.

    ``client_secret``: fehlt oder None = unveraendert, "" = loeschen. ``erlaubt``: Hosts, die der
    Betreiber freigegeben hat (Modus mehrere), None = keine Einschraenkung (Modus einzeln)."""
    if not isinstance(neu, dict):
        raise DienstFehler("JSON-Objekt erwartet")
    unbekannt = set(neu) - set(STANDARD)
    if unbekannt:
        raise DienstFehler(f"unbekannte Felder: {sorted(unbekannt)}")
    conf = {**alt, **{k: v for k, v in neu.items() if k != "client_secret"}}
    if "client_secret" in neu and neu["client_secret"] is not None:
        conf["client_secret"] = neu["client_secret"]
    _pruefe_felder(conf)
    conf["rollen"] = _pruefe_rollen(conf["rollen"])
    if conf["aktiv"]:
        if not any(conf["rollen"][r] for r in ROLLEN):
            raise DienstFehler("mindestens eine Gruppe einer Rolle zuordnen")
        felder = {
            "oidc": ["client_id", "issuer"],
            "oauth2": ["client_id", "authorize_url", "token_url", "userinfo_url"],
            "saml": ["saml_sso_url", "saml_idp_entity_id", "saml_zertifikat"],
        }[conf["art"]]
        for k in felder:
            if not conf[k]:
                raise DienstFehler(f"{k} fehlt")
    for k in ("issuer", "authorize_url", "token_url", "userinfo_url", "saml_sso_url"):
        if conf[k]:
            _https_host(conf[k], k, erlaubt)
    return conf


# --- HTTP (in Tests ersetzt) ---------------------------------------------------------------------


def _http(methode: str, url: str, daten: dict[str, str] | None = None, kopf: dict[str, str] | None = None) -> Any:
    """JSON-Anfrage an den Anmeldedienst. Folgt keinen Weiterleitungen (sonst liesse sich die
    Freigabe der Hosts umgehen), begrenzt Zeit und Groesse."""

    class _KeinRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args: Any, **kwargs: Any) -> None:
            return None

    if not url.startswith("https://"):
        raise DienstFehler("nur https")
    body = urllib.parse.urlencode(daten).encode() if daten is not None else None
    kopf_alle = {"Accept": "application/json", **(kopf or {})}
    req = urllib.request.Request(url, data=body, method=methode, headers=kopf_alle)  # noqa: S310 - https geprueft
    if body is not None:
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
    opener = urllib.request.build_opener(_KeinRedirect)
    try:
        with opener.open(req, timeout=HTTP_TIMEOUT) as resp:
            roh = resp.read(MAX_ANTWORT + 1)
    except (urllib.error.URLError, OSError) as exc:
        raise DienstFehler(f"Anmeldedienst nicht erreichbar: {type(exc).__name__}") from exc
    if len(roh) > MAX_ANTWORT:
        raise DienstFehler("Antwort des Anmeldedienstes zu gross")
    try:
        return json.loads(roh)
    except ValueError as exc:
        raise DienstFehler("Antwort des Anmeldedienstes ist kein JSON") from exc


# --- Discovery (OpenID Connect) -------------------------------------------------------------------

_cache: dict[str, tuple[float, dict[str, Any]]] = {}
_cache_lock = threading.Lock()
CACHE_TTL = 3600


def _discovery(conf: dict[str, Any], erlaubt: list[str] | None) -> dict[str, Any]:
    issuer = conf["issuer"].rstrip("/")
    with _cache_lock:
        eintrag = _cache.get(issuer)
    if eintrag and eintrag[0] > time.time():
        doc = eintrag[1]
    else:
        doc = _http("GET", issuer + "/.well-known/openid-configuration")
        if not isinstance(doc, dict) or str(doc.get("issuer", "")).rstrip("/") != issuer:
            raise DienstFehler("Discovery: issuer stimmt nicht")
        for k in ("authorization_endpoint", "token_endpoint", "jwks_uri"):
            if not isinstance(doc.get(k), str):
                raise DienstFehler(f"Discovery: {k} fehlt")
        _https_host(doc["jwks_uri"], "jwks_uri", erlaubt)
        jwks = _http("GET", doc["jwks_uri"])
        if not isinstance(jwks, dict) or not isinstance(jwks.get("keys"), list):
            raise DienstFehler("JWKS ungueltig")
        doc = {**doc, "_jwks": jwks}
        with _cache_lock:
            _cache[issuer] = (time.time() + CACHE_TTL, doc)
    # bei jedem Aufruf gegen die Freigabe dieses Mandanten pruefen: der Zwischenspeicher gilt fuer
    # alle Mandanten mit demselben Aussteller, die Freigaben nicht
    for k in ("authorization_endpoint", "token_endpoint", "jwks_uri", "userinfo_endpoint"):
        if isinstance(doc.get(k), str):
            _https_host(doc[k], k, erlaubt)
    return doc


def cache_leeren() -> None:
    with _cache_lock:
        _cache.clear()


# --- Ablauf ---------------------------------------------------------------------------------------

_states: dict[str, dict[str, Any]] = {}
_states_lock = threading.Lock()


def _b64(daten: bytes) -> str:
    return base64.urlsafe_b64encode(daten).rstrip(b"=").decode()


def start(conf: dict[str, Any], kennung: str, rueckruf: str, erlaubt: list[str] | None) -> tuple[str, str]:
    """(Weiterleitungsadresse, state). Legt state, nonce und PKCE-Schluessel serverseitig ab."""
    if not conf.get("aktiv"):
        raise DienstFehler("kein Anmeldedienst eingerichtet", "aus")
    if conf["art"] == "saml":
        return _start_saml(conf, kennung, rueckruf, erlaubt)
    if conf["art"] == "oidc":
        authorize = _discovery(conf, erlaubt)["authorization_endpoint"]
    else:
        authorize = conf["authorize_url"]
        _https_host(authorize, "authorize_url", erlaubt)
    state, nonce, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(32), secrets.token_urlsafe(48)
    jetzt = time.time()
    with _states_lock:
        for s in [s for s, v in _states.items() if v["bis"] <= jetzt]:
            del _states[s]
        if len(_states) >= MAX_STATES:
            raise DienstFehler("zu viele offene Anmeldungen, bitte spaeter erneut", "voll")
        _states[state] = {
            "mandant": kennung,
            "nonce": nonce,
            "verifier": verifier,
            "rueckruf": rueckruf,
            "bis": jetzt + STATE_TTL,
        }
    params = {
        "response_type": "code",
        "client_id": conf["client_id"],
        "redirect_uri": rueckruf,
        "scope": conf["scopes"],
        "state": state,
        "code_challenge": _b64(hashlib.sha256(verifier.encode()).digest()),
        "code_challenge_method": "S256",
    }
    if conf["art"] == "oidc":
        params["nonce"] = nonce
    trenner = "&" if urllib.parse.urlsplit(authorize).query else "?"
    return authorize + trenner + urllib.parse.urlencode(params), state


def sp_entity_id(conf: dict[str, Any], rueckruf: str) -> str:
    """Entity-ID des Tools: eingetragen oder die Adresse der Metadaten."""
    return conf.get("saml_sp_entity_id") or rueckruf.rsplit("/", 1)[0] + "/saml/metadata"


def _start_saml(conf: dict[str, Any], kennung: str, acs: str, erlaubt: list[str] | None) -> tuple[str, str]:
    from . import saml

    _https_host(conf["saml_sso_url"], "saml_sso_url", erlaubt)
    state = secrets.token_urlsafe(32)
    url, anfrage_id = saml.anfrage_url(conf["saml_sso_url"], sp_entity_id(conf, acs), acs, state)
    jetzt = time.time()
    with _states_lock:
        for s in [s for s, v in _states.items() if v["bis"] <= jetzt]:
            del _states[s]
        if len(_states) >= MAX_STATES:
            raise DienstFehler("zu viele offene Anmeldungen, bitte spaeter erneut", "voll")
        _states[state] = {"mandant": kennung, "saml_id": anfrage_id, "rueckruf": acs, "bis": jetzt + STATE_TTL}
    return url, state


def rueckruf_saml(
    conf: dict[str, Any], kennung: str, state: str, cookie_state: str | None, antwort: str
) -> tuple[str, str]:
    """(Benutzername, Rolle) aus der SAML-Antwort; state = RelayState."""
    from . import saml

    with _states_lock:
        eintrag = _states.pop(state, None) if state else None
    if eintrag is None or eintrag["bis"] <= time.time() or "saml_id" not in eintrag:
        raise DienstFehler("Anmeldung abgelaufen oder unbekannt", "state")
    if eintrag["mandant"] != kennung or not cookie_state or not secrets.compare_digest(cookie_state, state):
        raise DienstFehler("Anmeldung gehoert nicht zu dieser Sitzung", "state")
    if not conf.get("aktiv") or conf["art"] != "saml":
        raise DienstFehler("kein SAML-Anmeldedienst eingerichtet", "aus")
    acs = eintrag["rueckruf"]
    name, gruppen = saml.antwort_pruefen(antwort, conf, sp_entity_id(conf, acs), acs, eintrag["saml_id"])
    if not NAME_RE.fullmatch(name):
        raise DienstFehler("Benutzername fehlt oder ist ungueltig", "name")
    rolle = rolle_aus_gruppen(conf, gruppen)
    if rolle is None:
        raise DienstFehler("keine Gruppe mit Zugang", "rolle")
    return name, rolle


def _feld(daten: dict[str, Any], name: str) -> Any:
    """Feld aus den Benutzerdaten; Punkt fuer verschachtelte Felder (realm_access.roles)."""
    wert: Any = daten
    for teil in name.split("."):
        if not isinstance(wert, dict) or teil not in wert:
            return None
        wert = wert[teil]
    return wert


def rolle_aus_gruppen(conf: dict[str, Any], gruppen: list[str]) -> str | None:
    beste = None
    for r in ROLLEN:
        if set(conf["rollen"].get(r, [])) & set(gruppen):
            beste = r
    return beste


def rueckruf(
    conf: dict[str, Any], kennung: str, state: str, cookie_state: str | None, code: str, erlaubt: list[str] | None
) -> tuple[str, str, str | None]:
    """(Benutzername, Rolle, ID-Token) nach erfolgreicher Anmeldung, sonst DienstFehler. Das ID-Token
    (nur OpenID Connect) dient beim Abmelden als ``id_token_hint`` (D-110)."""
    with _states_lock:
        eintrag = _states.pop(state, None) if state else None
    if eintrag is None or eintrag["bis"] <= time.time() or "saml_id" in eintrag:
        raise DienstFehler("Anmeldung abgelaufen oder unbekannt", "state")
    if eintrag["mandant"] != kennung or not cookie_state or not secrets.compare_digest(cookie_state, state):
        raise DienstFehler("Anmeldung gehoert nicht zu dieser Sitzung", "state")
    if not conf.get("aktiv"):
        raise DienstFehler("kein Anmeldedienst eingerichtet", "aus")
    if conf["art"] == "oidc":
        disco = _discovery(conf, erlaubt)
        token_url = disco["token_endpoint"]
    else:
        disco = {}
        token_url = conf["token_url"]
        _https_host(token_url, "token_url", erlaubt)
    daten = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": eintrag["rueckruf"],
        "code_verifier": eintrag["verifier"],
        "client_id": conf["client_id"],
    }
    kopf: dict[str, str] = {}
    if conf["client_auth"] == "post":
        daten["client_secret"] = conf["client_secret"]
    elif conf["client_secret"]:
        roh = f"{urllib.parse.quote(conf['client_id'], safe='')}:{urllib.parse.quote(conf['client_secret'], safe='')}"
        kopf["Authorization"] = "Basic " + base64.b64encode(roh.encode()).decode()
    token = _http("POST", token_url, daten, kopf)
    if not isinstance(token, dict) or not isinstance(token.get("access_token"), str):
        raise DienstFehler("Token-Antwort ohne access_token", "token")
    if conf["art"] == "oidc":
        claims = _id_token_pruefen(conf, disco, token.get("id_token"), eintrag["nonce"])
        if _feld(claims, conf["claim_gruppen"]) is None and isinstance(disco.get("userinfo_endpoint"), str):
            info = _http("GET", disco["userinfo_endpoint"], kopf={"Authorization": f"Bearer {token['access_token']}"})
            if isinstance(info, dict) and info.get("sub") == claims.get("sub"):
                claims = {**info, **claims}
    else:
        _https_host(conf["userinfo_url"], "userinfo_url", erlaubt)
        claims = _http("GET", conf["userinfo_url"], kopf={"Authorization": f"Bearer {token['access_token']}"})
        if not isinstance(claims, dict):
            raise DienstFehler("Benutzerinfo ungueltig", "token")
    name = _feld(claims, conf["claim_name"])
    if not isinstance(name, str) or not NAME_RE.fullmatch(name):
        raise DienstFehler("Benutzername fehlt oder ist ungueltig", "name")
    roh_gruppen = _feld(claims, conf["claim_gruppen"])
    gruppen = [roh_gruppen] if isinstance(roh_gruppen, str) else roh_gruppen if isinstance(roh_gruppen, list) else []
    rolle = rolle_aus_gruppen(conf, [str(g) for g in gruppen])
    if rolle is None:
        raise DienstFehler("keine Gruppe mit Zugang", "rolle")
    id_token = token.get("id_token") if conf["art"] == "oidc" else None
    return name, rolle, id_token if isinstance(id_token, str) else None


def abmelde_url(conf: dict[str, Any], erlaubt: list[str] | None, nach: str, id_token: str | None) -> str | None:
    """D-110: Abmelden auch beim Anmeldedienst (OpenID Connect RP-Initiated Logout 1.0). Adresse des
    ``end_session_endpoint`` aus der Discovery mit ``client_id``, ``post_logout_redirect_uri`` und
    ``id_token_hint``; None, wenn der Dienst keinen Endpunkt nennt, er nicht freigegeben ist oder es
    kein OpenID Connect ist (OAuth 2.0 kennt kein Abmelden, SAML Single Logout ist nicht umgesetzt)."""
    if not conf.get("aktiv") or conf.get("art") != "oidc":
        return None
    try:
        ende = _discovery(conf, erlaubt).get("end_session_endpoint")
        if not isinstance(ende, str):
            return None
        _https_host(ende, "end_session_endpoint", erlaubt)
    except DienstFehler as exc:
        log.warning("Abmelden beim Anmeldedienst nicht moeglich: %s", exc)
        return None
    params = {"client_id": conf["client_id"], "post_logout_redirect_uri": nach}
    if id_token:
        params["id_token_hint"] = id_token
    trenner = "&" if urllib.parse.urlsplit(ende).query else "?"
    return ende + trenner + urllib.parse.urlencode(params)


def _id_token_pruefen(conf: dict[str, Any], disco: dict[str, Any], id_token: Any, nonce: str) -> dict[str, Any]:
    if not isinstance(id_token, str):
        raise DienstFehler("ID-Token fehlt", "token")
    try:
        kopf = jwt.get_unverified_header(id_token)
        if kopf.get("alg") not in ALGORITHMEN:
            raise DienstFehler("ID-Token: Verfahren nicht erlaubt", "token")
        schluessel = None
        for k in jwt.PyJWKSet.from_dict(disco["_jwks"]).keys:
            if k.key_id == kopf.get("kid") or (kopf.get("kid") is None and len(disco["_jwks"]["keys"]) == 1):
                schluessel = k
        if schluessel is None:
            raise DienstFehler("ID-Token: Schluessel unbekannt", "token")
        claims = jwt.decode(
            id_token,
            schluessel.key,
            algorithms=ALGORITHMEN,
            audience=conf["client_id"],
            issuer=disco["issuer"],
            options={"require": ["exp", "iat", "iss", "aud", "sub"]},
            leeway=60,
        )
    except jwt.PyJWTError as exc:
        raise DienstFehler(f"ID-Token ungueltig: {type(exc).__name__}", "token") from exc
    if not isinstance(claims.get("nonce"), str) or not secrets.compare_digest(claims["nonce"], nonce):
        raise DienstFehler("ID-Token: nonce stimmt nicht", "token")
    return dict(claims)
