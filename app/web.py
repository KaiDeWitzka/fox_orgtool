"""FastAPI-App-Factory: Seiten, statische Dateien, Security-Header, Auth, API."""

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import api, api_v1, branding, db, pseudonym
from .auth import auth_middleware
from .auth import router as auth_router
from .config import Settings
from .logsetup import get_logger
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
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        has_credentials = bool(request.headers.get("authorization")) or bool(request.cookies)
        if has_credentials:
            origin = request.headers.get("origin") or request.headers.get("referer")
            if origin:
                host = request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
                if urlparse(origin).netloc and urlparse(origin).netloc != host:
                    return JSONResponse({"detail": "forbidden origin"}, status_code=403)
    return await call_next(request)


def create_app(settings: Settings | None = None) -> FastAPI:
    from .config import get_settings

    settings = settings or get_settings()
    Path(settings.data_dir).mkdir(parents=True, exist_ok=True)
    conn = db.connect(settings.data_dir)
    # Laufzeit-Einstellungen aus dem Daten-Volume ueber die Umgebung legen (D-38)
    from .config import apply_stored_settings

    settings = apply_stored_settings(conn, settings)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        api.cleanup_storage_conn(conn, settings)  # W10/R9: Auto-Loeschung (Retention/Cap) beim Start
        # R11 (Review zu W12): Mapping-Rechte reparieren + verwaiste Mappings entfernen (DSGVO, D-45)
        pseudonym.repair_mapping_permissions(settings.data_dir)
        orphaned = pseudonym.cleanup_orphan_mappings(settings.data_dir, {r["uuid"] for r in db.list_documents(conn)})
        if orphaned:
            logger.info("Verwaiste Pseudonym-Mappings entfernt: %d", len(orphaned))
        yield
        conn.close()

    ensure_default_user(settings.data_dir, settings)  # Login-Pflicht: erster Start legt admin an

    app = FastAPI(
        title="fox_orgtool",
        docs_url=None,
        redoc_url=None,
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.conn = conn

    app.middleware("http")(auth_middleware(settings))
    app.middleware("http")(_csrf_origin_middleware)

    @app.middleware("http")
    async def headers_middleware(request: Request, call_next: _CallNext) -> Response:
        response = await call_next(request)
        for name, value in STATIC_HEADERS.items():
            response.headers.setdefault(name, value)
        return response

    app.include_router(api.router, prefix="/api")
    app.include_router(auth_router)  # /api/login, /api/logout (Login-Pflicht)
    app.mount("/api/v1", api_v1.create_v1_app(settings, conn))  # versionierter Vertrag (UC6 / W7)

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/login", include_in_schema=False)
    def login_page() -> FileResponse:
        return FileResponse(STATIC_DIR / "login.html")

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
