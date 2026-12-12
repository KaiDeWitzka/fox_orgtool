"""Online-Hilfe (W31, D-76): /help und /help/en rendern das Benutzerhandbuch (docs/02,
gespiegelt nach app/assets/help). Login-Pflicht wie der Rest der App."""

from pathlib import Path


def test_help_ohne_session_redirect_zu_login(tmp_path) -> None:
    from fastapi.testclient import TestClient

    from app.config import Settings
    from app.web import create_app

    s = Settings(data_dir=str(tmp_path / "data"), auth_enabled=True, auth_user="admin", auth_pass="ci-secret")
    c = TestClient(create_app(s), follow_redirects=False)
    for path in ("/help", "/help/en"):
        r = c.get(path)
        assert r.status_code == 303 and r.headers["location"] == "/login"


def test_help_rendert_handbuch_de_en(auth_client) -> None:
    auth_client.follow_redirects = False
    assert auth_client.post("/api/login", json={"username": "admin", "password": "ci-secret"}).status_code == 200
    r = auth_client.get("/help")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert "<h2" in r.text and "Organigramm" in r.text
    assert "script" not in r.text.lower()  # kein Inline-JS (CSP)
    assert "Content-Security-Policy" in r.headers
    r_en = auth_client.get("/help/en")
    assert r_en.status_code == 200 and "<h2" in r_en.text


def test_help_spiegel_deckt_docs02_ab() -> None:
    """app/assets/help ist die Kopie von docs/02 (ins Image wird nur app/ kopiert)."""
    root = Path(__file__).resolve().parent.parent
    for name in ("handbuch.md", "handbuch.en.md"):
        asset = (root / "app/assets/help" / name).read_bytes()
        doc = (
            root
            / "docs"
            / (
                "02-benutzerhandbuch.md"
                if name.endswith(".md") and name == "handbuch.md"
                else "02-benutzerhandbuch.en.md"
            )
        ).read_bytes()
        assert asset == doc, f"{name} weicht von docs/02 ab"
