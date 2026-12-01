"""Optionaler HTTP-Basic-Auth-Schutz (ORGT_AUTH_ENABLED=true).

Interne App: Default aus (nur Loopback), in Compose/Runtipi hinter dem eigenen
Reverse-Proxy kann ORGT_AUTH_ENABLED=true gesetzt werden. Passwort-Hashes werden
nie geloggt; Pruefung in konstanter Zeit. Rollen/Freigabeprozess folgen in Welle 8.
"""

import base64
import hmac

from fastapi import Request
from fastapi.responses import JSONResponse, Response

from .config import Settings
from .security import LoginThrottle

throttle = LoginThrottle()

PUBLIC_PATHS = ("/api/health", "/api/v1/health", "/static/", "/favicon.ico")  # v1-Health analog oeffentlich (W7)


def _check_basic(header: str, settings: Settings) -> bool:
    try:
        scheme, _, blob = header.partition(" ")
        if scheme.lower() != "basic":
            return False
        user, _, password = base64.b64decode(blob).decode("utf-8", "replace").partition(":")
    except ValueError:
        return False
    ok_user = hmac.compare_digest(user, settings.auth_user)
    ok_pass = hmac.compare_digest(password, settings.auth_pass or "")
    return ok_user and ok_pass and bool(settings.auth_pass)


def auth_middleware(settings: Settings):
    """FastAPI-Middleware: schuetzt alles ausser PUBLIC_PATHS, wenn Auth aktiv."""

    async def middleware(request: Request, call_next):
        if not settings.auth_enabled or request.url.path.startswith(PUBLIC_PATHS):
            return await call_next(request)
        ip = request.client.host if request.client else "?"
        header = request.headers.get("authorization", "")
        user = "?"
        if header.lower().startswith("basic "):
            try:
                user = base64.b64decode(header[6:]).decode("utf-8", "replace").partition(":")[0] or "?"
            except ValueError:
                user = "?"
        if throttle.is_locked(ip, user):
            return JSONResponse({"detail": "zu viele fehlgeschlagene Versuche, spaeter erneut"}, status_code=429)
        if _check_basic(header, settings):
            throttle.register_success(ip, user)
            return await call_next(request)
        throttle.register_failure(ip, user)
        return Response(
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="fox_orgtool", charset="UTF-8"'},
            content='{"detail": "anmeldung erforderlich"}',
            media_type="application/json",
        )

    return middleware
