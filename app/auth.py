"""Anmeldung: Session-Cookie ueber Login-Seite (wie fox_netmap) + Basic Auth fuer API-Clients.

Login-Pflicht ist Default (ORGT_AUTH_ENABLED=true; nur explizites false deaktiviert sie fuer
lokale Entwicklung). Ohne Session und ohne gueltigen Basic-Header: API-Pfade -> 401 JSON,
Seiten -> Redirect auf /login. Beim ersten Start ohne User-Store wird ein admin angelegt
(ORGT_AUTH_PASS oder Zufallspasswort in initial-admin-password.txt, Rechte 0600).
Passwort-Hashes werden nie geloggt; Pruefung in konstanter Zeit; Login-Throttle gegen Brute Force.
"""

import base64
import secrets
import threading
import time
from collections.abc import Callable

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field

from . import anmeldedienst, protokoll, totp, verzeichnis
from .config import Settings
from .logsetup import get_logger
from .mandanten import Mandant
from .mandanten import mandant_der_anfrage as get_mandant
from .security import LoginThrottle
from .users import MIN_PASSWORT, load_users, save_users, verify_user

throttle = LoginThrottle()
log = get_logger("auth")

router = APIRouter()

SESSION_COOKIE = "orgtool_session"
# D-100: bei HTTPS mit Praefix __Host-: der Browser nimmt das Cookie nur mit Secure, Path=/ und ohne
# Domain an. So kann keine andere Adresse (auch keine Subdomain eines anderen Mandanten) es setzen.
SESSION_COOKIE_HTTPS = "__Host-orgtool_session"


def _ist_https(request: Request) -> bool:
    return request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"


def session_cookie_name(request: Request) -> str:
    return SESSION_COOKIE_HTTPS if _ist_https(request) else SESSION_COOKIE


SESSION_TTL = 12 * 3600
MAX_SESSIONS = 200
# token -> (mandant, username, expires, rolle); rolle nur bei Anmeldung ueber den Anmeldedienst (D-102),
# sonst None und die Rolle kommt aus dem Benutzerspeicher. D-99: an den Mandanten gebunden
# 5. Feld: Herkunft "lokal", "dienst" (OIDC/OAuth 2.0/SAML) oder "verzeichnis" (AD/LDAP, D-103)
SESSIONS: dict[str, tuple[str, str, float, str | None, str]] = {}
_sessions_lock = threading.Lock()
_last_prune = 0.0
_PRUNE_EVERY = 60.0

# oeffentlich ohne Anmeldung: Health, Login, statische Dateien, Login-Seite
# /branding.css und /branding/logo: Farben und Logo auch auf der Anmeldeseite (D-69); beides
# enthaelt keine Organigramm-Daten
PUBLIC_PATHS = (
    "/api/health",
    "/api/v1/health",
    "/api/login",
    "/static/",
    "/favicon.ico",
    "/login",
    "/einrichten",  # Einmal-Link fuer den ersten Administrator (D-100), prueft den Link selbst
    "/api/einrichten",
    "/api/anmeldung/",  # Anmeldedienst (D-102): Start und Rueckruf, pruefen state und Mandant selbst
    "/api/anmeldedienst/oeffentlich",  # nur: eingeschaltet ja/nein und Anzeigename
    "/branding.css",
    "/branding/logo",
)


def _prune_sessions(now: float) -> None:
    with _sessions_lock:
        for token in [t for t, (_m, _u, exp, _r, _q) in SESSIONS.items() if exp <= now]:
            del SESSIONS[token]
        if len(SESSIONS) > MAX_SESSIONS:
            for token, _ in sorted(SESSIONS.items(), key=lambda kv: kv[1][2])[: len(SESSIONS) - MAX_SESSIONS]:
                del SESSIONS[token]
        for token in [t for t in _ID_TOKENS if t not in SESSIONS]:
            del _ID_TOKENS[token]


# D-110: ID-Token je Sitzung (nur Anmeldedienst mit OpenID Connect), fuer das Abmelden beim Dienst.
# Nur im Speicher, nie im Browser oder auf der Platte; faellt mit der Sitzung weg.
_ID_TOKENS: dict[str, str] = {}


def create_session(
    username: str, mandant: str, rolle: str | None = None, quelle: str = "lokal", id_token: str | None = None
) -> str:
    now = time.time()
    token = secrets.token_urlsafe(32)
    with _sessions_lock:
        # W27/D-71: eine Kennung = eine aktive Sitzung; neue Anmeldung beendet alle alten Sessions
        # derselben Kennung - nur im eigenen Mandanten (D-99: admin in A beendet nie admin in B) und
        # nur derselben Herkunft (lokales Konto oder Anmeldedienst, D-102)
        for old in [t for t, (m, u, _exp, _r, q) in SESSIONS.items() if u == username and m == mandant and q == quelle]:
            del SESSIONS[old]
            _ID_TOKENS.pop(old, None)
        SESSIONS[token] = (mandant, username, now + SESSION_TTL, rolle, quelle)
        if id_token:
            _ID_TOKENS[token] = id_token
    global _last_prune
    if now - _last_prune > _PRUNE_EVERY:
        _last_prune = now
        _prune_sessions(now)
    return token


def session_info(token: str | None, mandant: str) -> tuple[str, str | None, str] | None:
    """(Username, Rolle aus Anmeldedienst/Verzeichnis oder None, Herkunft) bei gueltiger Session."""
    if not token:
        return None
    entry = SESSIONS.get(token)
    if entry is None:
        return None
    if entry[2] <= time.time():
        with _sessions_lock:
            SESSIONS.pop(token, None)
            _ID_TOKENS.pop(token, None)
        return None
    if entry[0] != mandant:
        return None
    return entry[1], entry[3], entry[4]


def is_valid_session(token: str | None, mandant: str) -> str | None:
    """Username bei gueltiger Session dieses Mandanten, sonst None (D-99: Sitzung an Mandant gebunden)."""
    info = session_info(token, mandant)
    return info[0] if info else None


def destroy_session(token: str | None) -> None:
    if token:
        with _sessions_lock:
            SESSIONS.pop(token, None)
            _ID_TOKENS.pop(token, None)


def _role_of(mandant: Mandant, user: str) -> str | None:
    """Rolle aus dem User-Store des Mandanten; ohne Store Env-Fallback (admin), nur im Modus einzeln."""
    settings = mandant.settings
    users = load_users(settings.data_dir)
    if users:
        rec = users.get(user)
        return rec["role"] if rec else None
    if mandant.env_admin and user == settings.auth_user and settings.auth_pass:
        return "admin"
    return None


def _throttle_key(mandant: Mandant, user: str) -> str:
    """Drosselung je Mandant und Benutzer (D-99); im Modus einzeln wie bisher nur der Name."""
    return user if mandant.env_admin else f"{mandant.kennung}/{user}"


def _parse_basic(header: str) -> tuple[str, str] | None:
    try:
        scheme, _, blob = header.partition(" ")
        if scheme.lower() != "basic":
            return None
        user, _, password = base64.b64decode(blob).decode("utf-8", "replace").partition(":")
    except ValueError:
        return None
    return user, password


class LoginRequest(BaseModel):
    username: str = Field(max_length=128)
    password: str = Field(max_length=1024)
    code: str = Field(default="", max_length=16)  # Zwei-Faktor (D-104), nur wenn eingerichtet


@router.post("/api/login")
def login(body: LoginRequest, request: Request) -> Response:
    mandant = get_mandant(request)
    settings = mandant.settings
    ip = request.client.host if request.client else "?"
    key = _throttle_key(mandant, body.username)
    if throttle.is_locked(ip, key):
        return JSONResponse({"detail": "zu viele fehlgeschlagene Versuche, spaeter erneut"}, status_code=429)
    role = verify_user(settings.data_dir, settings, body.username, body.password, env_admin=mandant.env_admin)
    quelle = "lokal"
    name = body.username
    if not role:
        # D-103: kein lokales Konto passt -> Verzeichnisdienst der Behoerde, falls eingerichtet
        treffer = _verzeichnis_anmelden(mandant, body.username, body.password, ip)
        if treffer:
            name, role = treffer
            quelle = "verzeichnis"
    if not role:
        throttle.register_failure(ip, key)
        # unbekannte Namen nicht protokollieren: oft ein versehentlich ins Namensfeld getipptes Passwort
        bekannt = body.username in load_users(settings.data_dir)
        _protokoll(mandant, "anmeldung_fehlgeschlagen", body.username if bekannt else "(unbekannt)", ip)
        return JSONResponse({"detail": "anmeldung fehlgeschlagen"}, status_code=401)
    dienst = anmeldedienst.laden(settings.data_dir)
    if quelle == "lokal" and dienst["aktiv"] and dienst["lokal_nur_admins"] and role != "admin":
        # D-102: bei eingerichtetem Anmeldedienst lokale Konten nur noch als Notfallzugang
        _protokoll(mandant, "anmeldung_fehlgeschlagen", body.username, ip)
        return JSONResponse({"detail": "nur ueber den Anmeldedienst", "code": "nur_dienst"}, status_code=403)
    if quelle == "lokal":
        fehlt = _zweiter_faktor(mandant, name, body.code, ip, key)
        if fehlt is not None:
            return fehlt
    throttle.register_success(ip, key)
    if quelle == "lokal":
        _protokoll(mandant, "anmeldung", name, ip)
        token = create_session(name, mandant.kennung)
    else:
        protokoll.nutzung(
            settings.data_dir, "anmeldung", name, tage=settings.retention_days, ip=ip, quelle="ldap", rolle=role
        )
        token = create_session(name, mandant.kennung, role, "verzeichnis")
    resp = JSONResponse({"ok": True, "user": name, "role": role})
    secure = _ist_https(request)
    resp.set_cookie(
        session_cookie_name(request), token, max_age=SESSION_TTL, httponly=True, samesite="lax", secure=secure, path="/"
    )
    return resp


class EinrichtenRequest(BaseModel):
    token: str = Field(min_length=20, max_length=128)
    password: str = Field(max_length=1024)


@router.post("/api/einrichten")
def einrichten(body: EinrichtenRequest, request: Request) -> Response:
    """Einmal-Link einloesen (D-100): Passwort des eingeladenen Administrators setzen.
    Gedrosselt wie die Anmeldung; falscher, abgelaufener oder benutzter Link: 404."""
    from .mandanten import einrichtung_einloesen

    mandant = get_mandant(request)
    ip = request.client.host if request.client else "?"
    key = _throttle_key(mandant, "(einrichten)") if not mandant.env_admin else "(einrichten)"
    if throttle.is_locked(ip, key):
        return JSONResponse({"detail": "zu viele fehlgeschlagene Versuche, spaeter erneut"}, status_code=429)
    if len(body.password) < MIN_PASSWORT:
        return JSONResponse({"detail": f"Passwort zu kurz (mindestens {MIN_PASSWORT} Zeichen)"}, status_code=400)
    benutzer = einrichtung_einloesen(mandant.settings.data_dir, body.token, body.password)
    if benutzer is None:
        throttle.register_failure(ip, key)
        return JSONResponse({"detail": "Link ungueltig, abgelaufen oder schon benutzt"}, status_code=404)
    throttle.register_success(ip, key)
    _protokoll(mandant, "einrichtung", benutzer, ip)
    return JSONResponse({"ok": True, "user": benutzer})


ANMELDUNG_COOKIE = "orgtool_anmeldung"
ANMELDUNG_PFAD = "/api/anmeldung"


def abmelde_ruecksprung(request: Request) -> str:
    """D-110: Adresse, zu der der Anmeldedienst nach dem Abmelden zurueckleitet (beim Dienst als
    erlaubte Adresse nach dem Abmelden eintragen)."""
    return f"{'https' if _ist_https(request) else 'http'}://{request.headers.get('host', '')}/login"


def _rueckruf_url(request: Request, endung: str = "rueckruf") -> str:
    host = request.headers.get("host", "")
    return f"{'https' if _ist_https(request) else 'http'}://{host}{ANMELDUNG_PFAD}/{endung}"


def _fehlerseite(code: str) -> RedirectResponse:
    resp = RedirectResponse(f"/login?fehler={code}", status_code=303)
    resp.delete_cookie(ANMELDUNG_COOKIE, path=ANMELDUNG_PFAD)
    return resp


@router.get("/api/anmeldedienst/oeffentlich")
def anmeldedienst_oeffentlich(request: Request) -> dict[str, object]:
    conf = anmeldedienst.laden(get_mandant(request).settings.data_dir)
    return {"aktiv": bool(conf["aktiv"]), "name": conf["name"] or "Anmeldedienst"}


@router.get(ANMELDUNG_PFAD + "/start")
def anmeldung_start(request: Request) -> Response:
    """D-102: Weiterleitung zum Anmeldedienst der Behoerde (Authorization Code Flow mit PKCE)."""
    mandant = get_mandant(request)
    conf = anmeldedienst.laden(mandant.settings.data_dir)
    saml = conf["art"] == "saml"
    rueckruf = _rueckruf_url(request, "saml" if saml else "rueckruf")
    try:
        ziel, state = anmeldedienst.start(conf, mandant.kennung, rueckruf, mandant.dienst_hosts)
    except anmeldedienst.DienstFehler as exc:
        log.warning("Anmeldedienst Start fehlgeschlagen (%s): %s", mandant.kennung, exc)
        return _fehlerseite(exc.code)
    resp = RedirectResponse(ziel, status_code=303)
    resp.set_cookie(
        ANMELDUNG_COOKIE,
        state,
        max_age=anmeldedienst.STATE_TTL,
        httponly=True,
        # SAML kommt per POST vom Anmeldedienst zurueck (seitenuebergreifend): Lax wuerde das Cookie
        # nicht mitsenden. Darum bei SAML SameSite=None, was Browser nur mit Secure (HTTPS) annehmen.
        samesite="none" if saml and _ist_https(request) else "lax",
        secure=_ist_https(request),
        path=ANMELDUNG_PFAD,
    )
    return resp


@router.get(ANMELDUNG_PFAD + "/saml/metadata")
def saml_metadaten(request: Request) -> Response:
    """D-103: SAML-Metadaten des Tools (Service Provider) zum Eintragen beim Anmeldedienst."""
    from . import saml

    conf = anmeldedienst.laden(get_mandant(request).settings.data_dir)
    acs = _rueckruf_url(request, "saml")
    return Response(
        saml.metadaten(anmeldedienst.sp_entity_id(conf, acs), acs), media_type="application/samlmetadata+xml"
    )


@router.post(ANMELDUNG_PFAD + "/saml")
async def saml_acs(request: Request) -> Response:
    """D-103: Assertion Consumer Service (HTTP-POST vom Anmeldedienst)."""
    mandant = get_mandant(request)
    form = await request.form(max_files=0, max_fields=4, max_part_size=1024 * 1024)
    antwort, state = str(form.get("SAMLResponse") or ""), str(form.get("RelayState") or "")
    conf = anmeldedienst.laden(mandant.settings.data_dir)
    return _dienst_abschluss(
        request,
        mandant,
        conf,
        lambda: (
            *anmeldedienst.rueckruf_saml(conf, mandant.kennung, state, request.cookies.get(ANMELDUNG_COOKIE), antwort),
            None,
        ),
    )


@router.get(ANMELDUNG_PFAD + "/rueckruf")
def anmeldung_rueckruf(request: Request, code: str = "", state: str = "", error: str = "") -> Response:
    """D-102: Rueckkehr vom Anmeldedienst (OIDC/OAuth 2.0). Erfolg: Sitzung mit der Rolle aus den Gruppen."""
    mandant = get_mandant(request)
    conf = anmeldedienst.laden(mandant.settings.data_dir)

    def pruefen() -> tuple[str, str, str | None]:
        if error:
            raise anmeldedienst.DienstFehler("Anmeldedienst hat abgelehnt", "abgelehnt")
        return anmeldedienst.rueckruf(
            conf, mandant.kennung, state, request.cookies.get(ANMELDUNG_COOKIE), code, mandant.dienst_hosts
        )

    return _dienst_abschluss(request, mandant, conf, pruefen)


def _dienst_abschluss(
    request: Request, mandant: Mandant, conf: dict[str, object], pruefen: Callable[[], tuple[str, str, str | None]]
) -> Response:
    """Gemeinsamer Abschluss fuer OIDC, OAuth 2.0 und SAML: drosseln, pruefen, protokollieren,
    Sitzung setzen; Fehler fuehren zur Anmeldeseite mit einem Code, nie mit Details."""
    ip = request.client.host if request.client else "?"
    key = _throttle_key(mandant, "(anmeldedienst)") if not mandant.env_admin else "(anmeldedienst)"
    if throttle.is_locked(ip, key):
        return _fehlerseite("gesperrt")
    try:
        name, rolle, id_token = pruefen()
    except anmeldedienst.DienstFehler as exc:
        throttle.register_failure(ip, key)
        log.warning("Anmeldedienst fehlgeschlagen (%s): %s", mandant.kennung, exc)
        protokoll.nutzung(
            mandant.settings.data_dir,
            "anmeldung_fehlgeschlagen",
            "(anmeldedienst)",
            tage=mandant.settings.retention_days,
            ip=ip,
            quelle=conf["art"],
            grund=exc.code,
        )
        return _fehlerseite(exc.code)
    throttle.register_success(ip, key)
    token = create_session(name, mandant.kennung, rolle, "dienst", id_token)
    protokoll.nutzung(
        mandant.settings.data_dir,
        "anmeldung",
        name,
        tage=mandant.settings.retention_days,
        ip=ip,
        quelle=conf["art"],
        rolle=rolle,
    )
    resp = RedirectResponse("/", status_code=303)
    resp.delete_cookie(ANMELDUNG_COOKIE, path=ANMELDUNG_PFAD)
    resp.set_cookie(
        session_cookie_name(request),
        token,
        max_age=SESSION_TTL,
        httponly=True,
        samesite="lax",
        secure=_ist_https(request),
        path="/",
    )
    return resp


def _zweiter_faktor(mandant: Mandant, name: str, eingabe: str, ip: str, key: str) -> Response | None:
    """D-104: Hat das lokale Konto Zwei-Faktor, muss ein gueltiger, noch nicht benutzter Code
    mitkommen. None = in Ordnung (Zeitschritt gespeichert), sonst die Fehlerantwort."""
    data_dir = mandant.settings.data_dir
    users = load_users(data_dir)
    rec = users.get(name)
    if not rec or not rec.get("totp"):
        return None
    if not eingabe:
        # Passwort stimmt; kein Fehlversuch zaehlen, die Seite fragt nach dem Code
        return JSONResponse(
            {"detail": "Code der Zwei-Faktor-Anmeldung fehlt", "code": "zweiter_faktor"}, status_code=401
        )
    schritt = totp.pruefen(rec["totp"], eingabe, int(rec.get("totp_schritt") or 0))
    if schritt is None:
        throttle.register_failure(ip, key)
        _protokoll(mandant, "anmeldung_fehlgeschlagen", name, ip)
        return JSONResponse(
            {"detail": "Code falsch oder schon benutzt", "code": "zweiter_faktor_falsch"}, status_code=401
        )
    users[name] = {**rec, "totp_schritt": str(schritt)}
    save_users(data_dir, users)
    return None


def _verzeichnis_anmelden(mandant: Mandant, name: str, passwort: str, ip: str) -> tuple[str, str] | None:
    """D-103: Anmeldung am AD/LDAP der Behoerde; None, wenn nicht eingerichtet oder abgelehnt."""
    conf = verzeichnis.laden(mandant.settings.data_dir)
    if not conf["aktiv"]:
        return None
    try:
        return verzeichnis.anmelden(conf, name, passwort, mandant.dienst_hosts)
    except anmeldedienst.DienstFehler as exc:
        log.warning("Verzeichnis-Anmeldung abgelehnt (%s): %s", mandant.kennung, exc.code)
        if exc.code == "rolle":
            protokoll.nutzung(
                mandant.settings.data_dir,
                "anmeldung_fehlgeschlagen",
                name,
                tage=mandant.settings.retention_days,
                ip=ip,
                quelle="ldap",
                grund="rolle",
            )
        return None


def _sitzungsrolle(mandant: Mandant, info: tuple[str, str | None, str]) -> str | None:
    """Rolle einer Sitzung: lokal aus dem Benutzerspeicher; aus Anmeldedienst (D-102) oder
    Verzeichnis (D-103) aus der Sitzung, aber nur solange die Quelle eingeschaltet ist."""
    name, rolle, quelle = info
    if quelle == "lokal":
        return _role_of(mandant, name)
    data_dir = mandant.settings.data_dir
    an = anmeldedienst.laden(data_dir)["aktiv"] if quelle == "dienst" else verzeichnis.laden(data_dir)["aktiv"]
    return rolle if an else None


def _protokoll(mandant: Mandant, aktion: str, benutzer: str, ip: str) -> None:
    protokoll.nutzung(mandant.settings.data_dir, aktion, benutzer, tage=mandant.settings.retention_days, ip=ip)


@router.post("/api/logout")
def logout(request: Request) -> Response:
    token = request.cookies.get(session_cookie_name(request))
    mandant = get_mandant(request)
    benutzer = is_valid_session(token, mandant.kennung)
    if benutzer:
        _protokoll(mandant, "abmeldung", benutzer, request.client.host if request.client else "?")
    antwort: dict[str, object] = {"ok": True}
    # D-110: ueber den Anmeldedienst (OpenID Connect) angemeldet -> auch dort abmelden (Restrisiko R6)
    with _sessions_lock:
        eintrag = SESSIONS.get(token or "")
        id_token = _ID_TOKENS.get(token or "")
    if benutzer and eintrag and eintrag[4] == "dienst":
        conf = anmeldedienst.laden(mandant.settings.data_dir)
        weiter = anmeldedienst.abmelde_url(conf, mandant.dienst_hosts, abmelde_ruecksprung(request), id_token)
        if weiter:
            antwort["weiter"] = weiter
    destroy_session(token)
    resp = JSONResponse(antwort)
    resp.delete_cookie(SESSION_COOKIE, path="/")
    resp.delete_cookie(SESSION_COOKIE_HTTPS, path="/", secure=True)
    return resp


def auth_middleware(settings: Settings):
    """FastAPI-Middleware: schuetzt alles ausser PUBLIC_PATHS, wenn Auth aktiv (Default an)."""

    async def middleware(request: Request, call_next):
        path = request.url.path
        if not settings.auth_enabled or path.startswith(PUBLIC_PATHS):
            return await call_next(request)
        ip = request.client.host if request.client else "?"
        user = "?"
        mandant = get_mandant(request)
        # 1) Session-Cookie (Web-UI nach Login), nur fuer den eigenen Mandanten gueltig
        info = session_info(request.cookies.get(session_cookie_name(request)), mandant.kennung)
        if info:
            session_user = info[0]
            role = _sitzungsrolle(mandant, info)
            if role:
                throttle.register_success(ip, _throttle_key(mandant, session_user))
                request.state.user = session_user
                request.state.role = role
                request.state.quelle = info[2]  # D-104: lokal, dienst oder verzeichnis
                return await call_next(request)
        # 2) Basic Auth (API-Clients)
        header = request.headers.get("authorization", "")
        if header.lower().startswith("basic "):
            try:
                user = base64.b64decode(header[6:]).decode("utf-8", "replace").partition(":")[0] or "?"
            except ValueError:
                user = "?"
        parsed = _parse_basic(header)
        if parsed:
            ms = mandant.settings
            role = verify_user(ms.data_dir, ms, parsed[0], parsed[1], env_admin=mandant.env_admin)
            if role and load_users(ms.data_dir).get(parsed[0], {}).get("totp"):
                # D-104: Basic Auth kann keinen zweiten Faktor mitschicken -> fuer solche Konten gesperrt
                role = None
            if role:
                throttle.register_success(ip, _throttle_key(mandant, parsed[0]))
                request.state.user = parsed[0]
                request.state.role = role
                request.state.quelle = "lokal"
                return await call_next(request)
        # D-120: nur mitgeschickte, falsche Zugangsdaten sind ein Fehlversuch. Aufrufe ohne Anmeldung
        # (Scanner auf /.env, Lesezeichen vor dem Login) zaehlen nicht; sonst sperrten 20 davon die IP,
        # hinter einem Proxy ohne ORGT_FORWARDED_ALLOW_IPS also alle Besucher.
        if header.lower().startswith("basic "):
            throttle.register_failure(ip, _throttle_key(mandant, user))
        if path.startswith("/api/"):
            return JSONResponse({"detail": "anmeldung erforderlich"}, status_code=401)
        return RedirectResponse("/login", status_code=303)

    return middleware
