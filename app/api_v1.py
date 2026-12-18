"""UC6 / Welle 7 + W10 (R7, D-40) + D-64: versionierte REST-API /api/v1.

Die v1 wird als eigene FastAPI-Sub-App unter /api/v1 gemountet und hat ein eigenes
OpenAPI-Schema (/api/v1/openapi.json). W10/R7: v1 registriert NICHT mehr denselben Router
wie v0, sondern explizite Allowlists (V1_READONLY_PATHS, V1_WRITE_PATHS) — so aendert eine
kuenftige v0-Aenderung den v1-Vertrag nie implizit. D-64 (Kai, vor Release 1.0.0): erste
schreibende v1-Endpunkte fuer externe Nutzung, einzeln und bewusst aufgenommen:
POST /documents (Upload) und POST /documents/{uuid}/pseudonymize — beide brauchen Rolle
editor (require_role in den v0-Handlern); alle uebrigen Schreibzugriffe bleiben in v1
404/405. v0 (/api) bleibt der volle Vertrag fuer UI und lokalen Einsatz.
Auth (Session/Basic)/CSRF/Security-Header der Haupt-App gelten auch fuer das Mount.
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
        "/documents/{uuid}/export",  # W22/D-66: JSON/TTL-Export des geprüften Modells
        "/documents/{uuid}/report",
        "/documents/{uuid}/report/export",  # D-97: Bericht als Wiki-Text/Markdown
        "/documents/{uuid}/metrics",
        "/documents/{uuid}/metrics.csv",
        "/documents/{uuid}/search",
        "/documents/{uuid}/reachability",
        "/documents/{uuid}/gvpl",  # D-87: Geschaeftsverteilungsplan lesend
        "/compare",
    }
)


# D-64: erste schreibende v1-Endpunkte (externe Nutzung), einzeln freigegeben
V1_WRITE_PATHS = frozenset(
    {
        ("POST", "/documents"),
        ("POST", "/documents/{uuid}/pseudonymize"),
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
        if not isinstance(route, APIRoute):
            continue
        methods = route.methods or set()
        if (methods == {"GET"} and route.path in V1_READONLY_PATHS) or any(
            (m, route.path) in V1_WRITE_PATHS for m in methods
        ):
            router_v1.routes.append(route)
    app.include_router(router_v1)
    return app
