"""Optionaler HTTP-Basic-Auth-Schutz (ORGT_AUTH_ENABLED=true) mit Rollen (W8).

Interne App: Default aus (nur Loopback), in Compose/Runtipi hinter dem eigenen
Reverse-Proxy kann ORGT_AUTH_ENABLED=true gesetzt werden. Passwort-Hashes werden
nie geloggt; Pruefung in konstanter Zeit. User/Rollen kommen aus dem Store im
Daten-Volume (app/users.py), Env-Fallback = admin. Bei Erfolg setzt die Middleware
request.state.user und request.state.role.
"""

import base64

from fastapi import Request
from fastapi.responses import JSONResponse, Response

from .config import Settings
from .security import LoginThrottle
from .users import verify_user

throttle = LoginThrottle()

PUBLIC_PATHS = ("/api/health", "/api/v1/health", "/static/", "/favicon.ico")  # v1-Health analog oeffentlich (W7)


def _parse_basic(header: str) -> tuple[str, str] | None:
    try:
        scheme, _, blob = header.partition(" ")
        if scheme.lower() != "basic":
            return None
        user, _, password = base64.b64decode(blob).decode("utf-8", "replace").partition(":")
    except ValueError:
        return None
    return user, password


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
        parsed = _parse_basic(header)
        role = verify_user(settings.data_dir, settings, parsed[0], parsed[1]) if parsed else None
        if role and parsed:
            throttle.register_success(ip, user)
            request.state.user = parsed[0]
            request.state.role = role
            return await call_next(request)
        throttle.register_failure(ip, user)
        return Response(
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="fox_orgtool", charset="UTF-8"'},
            content='{"detail": "anmeldung erforderlich"}',
            media_type="application/json",
        )

    return middleware
