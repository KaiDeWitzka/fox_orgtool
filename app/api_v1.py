"""UC6 / Welle 7: versionierte REST-API /api/v1 mit stabilem Vertrag.

Die v1 wird als eigene FastAPI-Sub-App unter /api/v1 gemountet und hat ein eigenes
OpenAPI-Schema (/api/v1/openapi.json). Sie registriert exakt denselben Router wie v0
(include_router ohne Prefix) — dadurch ist der Vertrag per Konstruktion identisch;
Aenderungen an v0 aendern v1 nicht implizit, weil kuenftige Aenderungen nur v0 betreffen
duerfen (D-35). Auth/CSRF/Security-Header der Haupt-App gelten auch fuer das Mount.
"""

import sqlite3

from fastapi import APIRouter, FastAPI

from . import __version__, api
from .config import Settings


def create_v1_app(settings: Settings, conn: sqlite3.Connection) -> FastAPI:
    app = FastAPI(
        title="fox_orgtool API v1",
        version=__version__,
        docs_url=None,
        redoc_url=None,
        openapi_url="/openapi.json",  # wird ueber das Mount zu /api/v1/openapi.json
    )
    app.state.settings = settings
    app.state.conn = conn
    router_v1 = APIRouter()
    router_v1.include_router(api.router)  # gleicher Vertrag, versionierter Pfad
    app.include_router(router_v1)
    return app
