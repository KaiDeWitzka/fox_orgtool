"""FastAPI-App-Factory: Seiten, statische Dateien, Security-Header, Auth, API."""

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import api, api_v1, branding, orgart, protokoll
from .auth import auth_middleware
from .auth import router as auth_router
from .config import Settings
from .logsetup import get_logger
from .mandanten import Mandant, Mandanten, aufraeumen
from .security import STATIC_HEADERS
from .users import ensure_default_user

logger = get_logger("web")

STATIC_DIR = Path(__file__).parent / "static"

_CallNext = Callable[[Request], Awaitable[Response]]


class NoCacheStaticFiles(StaticFiles):
    async def get_response(self, path: str, scope) -> Response:
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


async def _csrf_origin_middleware(request: Request, call_next: _CallNext) -> Response:
    """Unsichere Methoden mit Credentials brauchen passenden Origin/Referer (same-origin).

    Ohne Origin/Referer (curl, API-Clients) bleibt der Request erlaubt; Browser senden
    bei Formularen/CSRF immer einen Origin-Header.
    """
    # SAML-Antwort kommt per Formular vom Anmeldedienst (andere Herkunft); geschuetzt durch die
    # signierte Antwort, die einmalige Anfrage-ID und das an den Browser gebundene state-Cookie (D-103)
    if request.method == "POST" and request.url.path == "/api/anmeldung/saml":
        return await call_next(request)
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        has_credentials = bool(request.headers.get("authorization")) or bool(request.cookies)
        if has_credentials:
            origin = request.headers.get("origin") or request.headers.get("referer")
            if origin:
                host = request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
                if urlparse(origin).netloc and urlparse(origin).netloc != host:
                    return JSONResponse({"detail": "forbidden origin"}, status_code=403)
    return await call_next(request)


# ohne Mandant erreichbar: enthaelt keine Daten (Container-Healthcheck fragt 127.0.0.1)
OHNE_MANDANT = frozenset({"/api/health", "/api/v1/health"})


def mandant_middleware(mandanten: Mandanten) -> Callable[[Request, _CallNext], Awaitable[Response]]:
    """D-99: ermittelt den Mandanten einmal je Anfrage aus dem Host-Header.

    Nur `Host` zaehlt, nie `X-Forwarded-Host`. Mehrere Host-Header, unbekannte oder gesperrte
    Adressen: 404 ohne Hinweis, ob es den Mandanten gibt."""

    async def middleware(request: Request, call_next: _CallNext) -> Response:
        if request.url.path in OHNE_MANDANT:
            return await call_next(request)
        hosts = request.headers.getlist("host")
        mandant = mandanten.fuer_host(hosts[0]) if len(hosts) == 1 else None
        if mandant is None:
            return JSONResponse({"detail": "nicht gefunden"}, status_code=404)
        if request.url.path.startswith("/api/"):
            warten = mandanten.anfrage_zulassen(mandant)
            if warten is not None:  # D-101: Limit je Mandant, die anderen merken nichts
                return JSONResponse(
                    {"detail": "zu viele Anfragen, bitte kurz warten"},
                    status_code=429,
                    headers={"Retry-After": str(warten)},
                )
        request.state.mandant = mandant
        # D-116: Organisationsart des Mandanten gilt fuer SVG, PDF, Bericht und API dieser Anfrage
        token = orgart.setze(mandant.settings.org_art)
        try:
            return await call_next(request)
        finally:
            orgart.zuruecksetzen(token)

    return middleware


def _lifespan(mandanten: Mandanten) -> Callable[[FastAPI], AbstractAsyncContextManager[None]]:
    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        # W10/R9 Auto-Loeschung, R11 Mapping-Pflege beim Start; im Modus "mehrere" beim Oeffnen
        # eines Mandanten (mandanten.Mandanten._oeffne)
        for m in mandanten.geoeffnete():
            aufraeumen(m)
        yield
        mandanten.schliessen()

    return lifespan


# schreibende Endpunkte, die nichts speichern (Pruefen, Vorschau): nicht ins Nutzungsprotokoll
OHNE_PROTOKOLL_ENDUNGEN = ("/check", "/format", "/vorschau", "/analyse")
OHNE_PROTOKOLL = frozenset(
    {"/api/login", "/api/logout", "/api/einrichten", "/api/anmeldung/saml"}
)  # protokollieren selbst


async def _nutzungsprotokoll_middleware(request: Request, call_next: _CallNext) -> Response:
    """D-100: jede erfolgreiche schreibende Anfrage ins Nutzungsprotokoll des Mandanten.

    Nur Methode, Pfad (mit Dokumentkennung), Status und Benutzer, nie Inhalte."""
    response = await call_next(request)
    pfad = request.url.path
    if (
        request.method in ("POST", "PUT", "PATCH", "DELETE")
        and response.status_code < 400
        and pfad not in OHNE_PROTOKOLL
        and not pfad.endswith(OHNE_PROTOKOLL_ENDUNGEN)
        and request.query_params.get("dry_run") != "1"
        and isinstance(getattr(request.state, "mandant", None), Mandant)
    ):
        m: Mandant = request.state.mandant
        protokoll.nutzung(
            m.settings.data_dir,
            "aenderung",
            str(getattr(request.state, "user", "") or "-"),
            tage=m.settings.retention_days,
            methode=request.method,
            pfad=pfad,
            status=response.status_code,
        )
    return response


def create_app(settings: Settings | None = None) -> FastAPI:
    from .config import get_settings

    settings = settings or get_settings()
    mandanten = Mandanten(settings)  # D-99: Mandant je Anfrage; "einzeln" = bisheriges Verhalten

    if not mandanten.mehrere:
        # Login-Pflicht: erster Start legt admin an. Im Modus "mehrere" legt die Kommandozeile den
        # ersten Administrator je Mandant an; der Env-Admin gilt dort nirgends.
        ensure_default_user(settings.data_dir, settings)

    app = FastAPI(
        title="fox_orgtool",
        docs_url=None,
        redoc_url=None,
        openapi_url="/api/openapi.json",
        lifespan=_lifespan(mandanten),
    )
    app.state.mandanten = mandanten

    app.middleware("http")(auth_middleware(settings))
    app.middleware("http")(_csrf_origin_middleware)
    app.middleware("http")(_nutzungsprotokoll_middleware)  # sieht den Benutzer aus der Auth
    app.middleware("http")(mandant_middleware(mandanten))  # vor Auth und CSRF: aeusserer Ring

    @app.middleware("http")
    async def headers_middleware(request: Request, call_next: _CallNext) -> Response:
        response = await call_next(request)
        for name, value in STATIC_HEADERS.items():
            response.headers.setdefault(name, value)
        return response

    app.include_router(api.router, prefix="/api")
    app.include_router(auth_router)  # /api/login, /api/logout (Login-Pflicht)
    app.mount("/api/v1", api_v1.create_v1_app())  # versionierter Vertrag (UC6 / W7)

    # W65/D-112: Seiten wie die Skripte unter /static mit no-cache ausliefern. Ohne den Kopf darf der
    # Browser eine alte Seite aus dem Cache nehmen und mit einem neuen Skript kombinieren (nach einem
    # Update: "$(...) is null", leere Seite, Anmeldung ohne Wirkung).
    seite_kopf = {"Cache-Control": "no-cache"}

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html", headers=seite_kopf)

    @app.get("/login", include_in_schema=False)
    def login_page() -> FileResponse:
        return FileResponse(STATIC_DIR / "login.html", headers=seite_kopf)

    @app.get("/einrichten", include_in_schema=False)
    def einrichten_page() -> FileResponse:
        """Einmal-Link (D-100): Seite zum Setzen des ersten Administrator-Passworts."""
        return FileResponse(STATIC_DIR / "einrichten.html", headers=seite_kopf)

    @app.get("/help", include_in_schema=False)
    def help_de() -> HTMLResponse:
        """Online-Hilfe (W31, D-76): Benutzerhandbuch de."""
        from .help import help_page

        return HTMLResponse(help_page("de"))

    @app.get("/help/en", include_in_schema=False)
    def help_en() -> HTMLResponse:
        """Online-Hilfe (W31, D-76): Benutzerhandbuch en."""
        from .help import help_page

        return HTMLResponse(help_page("en"))

    @app.get("/help/bilder/{name}", include_in_schema=False)
    def help_bild(name: str) -> FileResponse:
        """Bilder des Benutzerhandbuchs (D-79); nur erlaubte Namen aus app/assets/help/bilder."""
        from .help import bild_pfad

        path = bild_pfad(name)
        if path is None:
            raise HTTPException(status_code=404, detail="Bild nicht gefunden")
        return FileResponse(path, media_type="image/png")

    @app.get("/branding.css", include_in_schema=False)
    def branding_css(request: Request) -> Response:
        """Farben und Schriften des aktiven Branding-Profils (D-69); ohne Profil fast leer."""
        settings_now = api.get_settings(request)
        css = branding.app_css(branding.load(settings_now.data_dir), with_map=settings_now.brand_map)
        return Response(css, media_type="text/css", headers={"Cache-Control": "no-cache"})

    @app.get("/branding/logo", include_in_schema=False)
    def branding_logo(request: Request) -> Response:
        """Logo aus dem Daten-Volume. SVG kommt mit sandbox-CSP: auch direkt aufgerufen laeuft
        darin kein Skript (Logo ist hochgeladener Inhalt)."""
        found = branding.logo_path(api.get_settings(request).data_dir)
        if found is None:
            return Response(status_code=404)
        path, ctype = found
        return Response(
            path.read_bytes(),
            media_type=ctype,
            headers={
                "Cache-Control": "no-cache",
                "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
                "X-Content-Type-Options": "nosniff",
            },
        )

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon() -> FileResponse:
        return FileResponse(STATIC_DIR / "logo.svg", media_type="image/svg+xml")

    app.mount("/static", NoCacheStaticFiles(directory=STATIC_DIR), name="static")

    logger.info(
        "fox_orgtool gestartet: data_dir=%s host=%s port=%d auth=%s",
        settings.data_dir,
        settings.host,
        settings.port,
        settings.auth_enabled,
    )
    return app
