"""UC6 / Welle 7 + W10 (R7, Kai-Entscheidung D-40): versionierte REST-API /api/v1 — NUR LESEND.

Die v1 wird als eigene FastAPI-Sub-App unter /api/v1 gemountet und hat ein eigenes
OpenAPI-Schema (/api/v1/openapi.json). W10/R7: v1 registriert NICHT mehr denselben Router
wie v0, sondern eine explizite Allowlist nur lesender GET-Endpunkte (V1_READONLY_PATHS) —
so aendert eine kuenftige v0-Aenderung den v1-Vertrag nie implizit (das Gegenteil war beim
Router-Spiegel der Fall, siehe Review Runde 7). Schreibende Endpunkte (Upload, Delete, Status,
Pseudonymize, Check/Format, Users, Settings) existieren in v1 nicht (404/405) und werden
von dort auch kuenftig nicht gespiegelt; v0 (/api) bleibt der volle Vertrag fuer UI und
lokalen Einsatz. Auth/CSRF/Security-Header der Haupt-App gelten auch fuer das Mount.
"""

import sqlite3

from fastapi import APIRouter, FastAPI
from fastapi.routing import APIRoute

from . import __version__, api
from .config import Settings

# W10/R7 (D-40): explizite read-only-Allowlist — v1 bietet GENAU diese GET-Pfade
V1_READONLY_PATHS = frozenset(
    {
        "/health",
        "/meta",
        "/documents",
        "/documents/{uuid}",
        "/documents/{uuid}/svg",
        "/documents/{uuid}/pdf",
        "/documents/{uuid}/file",
        "/documents/{uuid}/report",
        "/documents/{uuid}/metrics",
        "/documents/{uuid}/metrics.csv",
        "/documents/{uuid}/search",
        "/documents/{uuid}/reachability",
        "/compare",
    }
)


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
    for route in api.router.routes:
        if isinstance(route, APIRoute) and route.methods == {"GET"} and route.path in V1_READONLY_PATHS:
            router_v1.routes.append(route)
    app.include_router(router_v1)
    return app
