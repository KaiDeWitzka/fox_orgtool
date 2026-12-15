from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import effective_settings
from app.web import create_app

REPO = Path(__file__).resolve().parents[1]
EXAMPLE_JSON = REPO / "examples" / "organigramm-beispiel.json"
EXAMPLE_TTL = REPO / "examples" / "organigramm-beispiel.ttl"
MINI_JSON = REPO / "tests" / "fixtures" / "mini.json"
MINI_TTL = REPO / "tests" / "fixtures" / "mini.ttl"


@pytest.fixture(autouse=True)
def _login_throttle_zuruecksetzen() -> None:
    """Das Login-Throttle ist ein globales Objekt im Prozess (eine IP „testclient“ fuer alle Tests).
    Ohne Zuruecksetzen summieren sich Fehlversuche ueber die ganze Suite, und spaetere Login-Tests
    bekommen 429, sobald genug Tests dazukommen (W45). Jeder Test startet deshalb frisch."""
    from app.auth import throttle

    with throttle._lock:
        throttle._fails.clear()
        throttle._locked.clear()


def make_client(tmp_path: Path, auth_enabled: bool = False, **overrides: object) -> TestClient:
    settings = effective_settings(data_dir=str(tmp_path / "data"), auth_enabled=auth_enabled, **overrides)
    app = create_app(settings)
    return TestClient(app)


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    with make_client(tmp_path) as c:
        yield c


@pytest.fixture()
def auth_client(tmp_path: Path) -> TestClient:
    settings = effective_settings(
        data_dir=str(tmp_path / "data"), auth_enabled=True, auth_user="admin", auth_pass="ci-secret"
    )
    app = create_app(settings)
    with TestClient(app) as c:
        yield c
