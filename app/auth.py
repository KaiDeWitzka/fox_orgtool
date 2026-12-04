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

from .config import Settings
from .security import LoginThrottle
from .users import load_users, verify_user

throttle = LoginThrottle()

router = APIRouter()

SESSION_COOKIE = "orgtool_session"
SESSION_TTL = 12 * 3600
MAX_SESSIONS = 200
SESSIONS: dict[str, tuple[str, float]] = {}  # token -> (username, expires)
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
    "/branding.css",
    "/branding/logo",
)


def _prune_sessions(now: float) -> None:
    with _sessions_lock:
        for token in [t for t, (_, exp) in SESSIONS.items() if exp <= now]:
            del SESSIONS[token]
        if len(SESSIONS) > MAX_SESSIONS:
            for token, _ in sorted(SESSIONS.items(), key=lambda kv: kv[1][1])[: len(SESSIONS) - MAX_SESSIONS]:
                del SESSIONS[token]


def create_session(username: str) -> str:
    now = time.time()
    token = secrets.token_urlsafe(32)
    with _sessions_lock:
        # W27/D-71: eine Kennung = eine aktive Sitzung; neue Anmeldung beendet alle alten Sessions derselben Kennung
        for old in [t for t, (u, _exp) in SESSIONS.items() if u == username]:
            del SESSIONS[old]
        SESSIONS[token] = (username, now + SESSION_TTL)
    global _last_prune
    if now - _last_prune > _PRUNE_EVERY:
        _last_prune = now
        _prune_sessions(now)
    return token


def is_valid_session(token: str | None) -> str | None:
    """Username bei gueltiger Session, sonst None."""
    if not token:
        return None
    entry = SESSIONS.get(token)
    if entry is None:
        return None
    if entry[1] <= time.time():
        with _sessions_lock:
            SESSIONS.pop(token, None)
        return None
    return entry[0]


def destroy_session(token: str | None) -> None:
    if token:
        with _sessions_lock:
            SESSIONS.pop(token, None)


def _role_of(settings: Settings, user: str) -> str | None:
    """Rolle aus dem User-Store; ohne Store Env-Fallback (admin)."""
    users = load_users(settings.data_dir)
    if users:
        rec = users.get(user)
        return rec["role"] if rec else None
    if user == settings.auth_user and settings.auth_pass:
        return "admin"
    return None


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
    settings = request.app.state.settings
    ip = request.client.host if request.client else "?"
    if throttle.is_locked(ip, body.username):
        return JSONResponse({"detail": "zu viele fehlgeschlagene Versuche, spaeter erneut"}, status_code=429)
    role = verify_user(settings.data_dir, settings, body.username, body.password)
    if not role:
        throttle.register_failure(ip, body.username)
        return JSONResponse({"detail": "anmeldung fehlgeschlagen"}, status_code=401)
    throttle.register_success(ip, body.username)
    token = create_session(body.username)
    resp = JSONResponse({"ok": True, "user": body.username, "role": role})
    secure = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
    resp.set_cookie(SESSION_COOKIE, token, max_age=SESSION_TTL, httponly=True, samesite="lax", secure=secure, path="/")
    return resp


@router.post("/api/logout")
def logout(request: Request) -> Response:
    destroy_session(request.cookies.get(SESSION_COOKIE))
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(SESSION_COOKIE, path="/")
    return resp


def auth_middleware(settings: Settings):
    """FastAPI-Middleware: schuetzt alles ausser PUBLIC_PATHS, wenn Auth aktiv (Default an)."""

    async def middleware(request: Request, call_next):
        path = request.url.path
        if not settings.auth_enabled or path.startswith(PUBLIC_PATHS):
            return await call_next(request)
        ip = request.client.host if request.client else "?"
        user = "?"
        # 1) Session-Cookie (Web-UI nach Login)
        session_user = is_valid_session(request.cookies.get(SESSION_COOKIE))
        if session_user:
            role = _role_of(settings, session_user)
            if role:
                throttle.register_success(ip, session_user)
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
            role = verify_user(settings.data_dir, settings, parsed[0], parsed[1])
            if role:
                throttle.register_success(ip, parsed[0])
                request.state.user = parsed[0]
                request.state.role = role
                return await call_next(request)
        throttle.register_failure(ip, user)
        if path.startswith("/api/"):
            return JSONResponse({"detail": "anmeldung erforderlich"}, status_code=401)
        return RedirectResponse("/login", status_code=303)

    return middleware
