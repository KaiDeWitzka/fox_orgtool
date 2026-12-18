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

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field

from . import protokoll
from .config import Settings
from .mandanten import Mandant
from .mandanten import mandant_der_anfrage as get_mandant
from .security import LoginThrottle
from .users import load_users, verify_user

throttle = LoginThrottle()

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
SESSIONS: dict[str, tuple[str, str, float]] = {}  # token -> (mandant, username, expires); D-99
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
    "/branding.css",
    "/branding/logo",
)


def _prune_sessions(now: float) -> None:
    with _sessions_lock:
        for token in [t for t, (_m, _u, exp) in SESSIONS.items() if exp <= now]:
            del SESSIONS[token]
        if len(SESSIONS) > MAX_SESSIONS:
            for token, _ in sorted(SESSIONS.items(), key=lambda kv: kv[1][2])[: len(SESSIONS) - MAX_SESSIONS]:
                del SESSIONS[token]


def create_session(username: str, mandant: str) -> str:
    now = time.time()
    token = secrets.token_urlsafe(32)
    with _sessions_lock:
        # W27/D-71: eine Kennung = eine aktive Sitzung; neue Anmeldung beendet alle alten Sessions
        # derselben Kennung - nur im eigenen Mandanten (D-99: admin in A beendet nie admin in B)
        for old in [t for t, (m, u, _exp) in SESSIONS.items() if u == username and m == mandant]:
            del SESSIONS[old]
        SESSIONS[token] = (mandant, username, now + SESSION_TTL)
    global _last_prune
    if now - _last_prune > _PRUNE_EVERY:
        _last_prune = now
        _prune_sessions(now)
    return token


def is_valid_session(token: str | None, mandant: str) -> str | None:
    """Username bei gueltiger Session dieses Mandanten, sonst None (D-99: Sitzung an Mandant gebunden)."""
    if not token:
        return None
    entry = SESSIONS.get(token)
    if entry is None:
        return None
    if entry[2] <= time.time():
        with _sessions_lock:
            SESSIONS.pop(token, None)
        return None
    if entry[0] != mandant:
        return None
    return entry[1]


def destroy_session(token: str | None) -> None:
    if token:
        with _sessions_lock:
            SESSIONS.pop(token, None)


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


@router.post("/api/login")
def login(body: LoginRequest, request: Request) -> Response:
    mandant = get_mandant(request)
    settings = mandant.settings
    ip = request.client.host if request.client else "?"
    key = _throttle_key(mandant, body.username)
    if throttle.is_locked(ip, key):
        return JSONResponse({"detail": "zu viele fehlgeschlagene Versuche, spaeter erneut"}, status_code=429)
    role = verify_user(settings.data_dir, settings, body.username, body.password, env_admin=mandant.env_admin)
    if not role:
        throttle.register_failure(ip, key)
        # unbekannte Namen nicht protokollieren: oft ein versehentlich ins Namensfeld getipptes Passwort
        bekannt = body.username in load_users(settings.data_dir)
        _protokoll(mandant, "anmeldung_fehlgeschlagen", body.username if bekannt else "(unbekannt)", ip)
        return JSONResponse({"detail": "anmeldung fehlgeschlagen"}, status_code=401)
    throttle.register_success(ip, key)
    _protokoll(mandant, "anmeldung", body.username, ip)
    token = create_session(body.username, mandant.kennung)
    resp = JSONResponse({"ok": True, "user": body.username, "role": role})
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
    if len(body.password) < 12:
        return JSONResponse({"detail": "Passwort zu kurz (mindestens 12 Zeichen)"}, status_code=400)
    benutzer = einrichtung_einloesen(mandant.settings.data_dir, body.token, body.password)
    if benutzer is None:
        throttle.register_failure(ip, key)
        return JSONResponse({"detail": "Link ungueltig, abgelaufen oder schon benutzt"}, status_code=404)
    throttle.register_success(ip, key)
    _protokoll(mandant, "einrichtung", benutzer, ip)
    return JSONResponse({"ok": True, "user": benutzer})


def _protokoll(mandant: Mandant, aktion: str, benutzer: str, ip: str) -> None:
    protokoll.nutzung(mandant.settings.data_dir, aktion, benutzer, tage=mandant.settings.retention_days, ip=ip)


@router.post("/api/logout")
def logout(request: Request) -> Response:
    token = request.cookies.get(session_cookie_name(request))
    mandant = get_mandant(request)
    benutzer = is_valid_session(token, mandant.kennung)
    if benutzer:
        _protokoll(mandant, "abmeldung", benutzer, request.client.host if request.client else "?")
    destroy_session(token)
    resp = JSONResponse({"ok": True})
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
        session_user = is_valid_session(request.cookies.get(session_cookie_name(request)), mandant.kennung)
        if session_user:
            role = _role_of(mandant, session_user)
            if role:
                throttle.register_success(ip, _throttle_key(mandant, session_user))
                request.state.user = session_user
                request.state.role = role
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
            if role:
                throttle.register_success(ip, _throttle_key(mandant, parsed[0]))
                request.state.user = parsed[0]
                request.state.role = role
                return await call_next(request)
        throttle.register_failure(ip, _throttle_key(mandant, user))
        if path.startswith("/api/"):
            return JSONResponse({"detail": "anmeldung erforderlich"}, status_code=401)
        return RedirectResponse("/login", status_code=303)

    return middleware
