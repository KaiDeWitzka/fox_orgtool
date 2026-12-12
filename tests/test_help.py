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


def test_help_zeigt_bilder_und_liefert_sie_aus(auth_client) -> None:
    """D-79: Bilder des Handbuchs kommen ueber /help/bilder, Verweise auf andere Dokumente
    zeigen ins Repository statt ins Leere."""
    auth_client.follow_redirects = False
    assert auth_client.post("/api/login", json={"username": "admin", "password": "ci-secret"}).status_code == 200
    for path, endung in (("/help", ".de.png"), ("/help/en", ".en.png")):
        html = auth_client.get(path).text
        assert 'src="/help/bilder/' in html and 'src="screenshots/' not in html
        assert 'href="05-technikhandbuch' not in html
        assert "github.com/KaiDeWitzka/fox_orgtool/blob/main/docs/05-technikhandbuch" in html
        bild = html.split('src="/help/bilder/', 1)[1].split('"', 1)[0]
        assert bild.endswith(endung)
        r = auth_client.get(f"/help/bilder/{bild}")
        assert r.status_code == 200 and r.headers["content-type"] == "image/png"
        assert r.content[:8] == b"\x89PNG\r\n\x1a\n"
        assert r.headers.get("X-Content-Type-Options") == "nosniff"


def test_help_bilder_nur_erlaubte_namen(auth_client) -> None:
    auth_client.follow_redirects = False
    assert auth_client.post("/api/login", json={"username": "admin", "password": "ci-secret"}).status_code == 200
    for name in ("..%2Fhandbuch.md", "handbuch.md", "uebersicht.png", "fehlt.de.png", "UEBERSICHT.de.png"):
        assert auth_client.get(f"/help/bilder/{name}").status_code == 404, name


def test_help_bilder_ohne_session_redirect(tmp_path) -> None:
    from fastapi.testclient import TestClient

    from app.config import Settings
    from app.web import create_app

    s = Settings(data_dir=str(tmp_path / "data"), auth_enabled=True, auth_user="admin", auth_pass="ci-secret")
    c = TestClient(create_app(s), follow_redirects=False)
    r = c.get("/help/bilder/uebersicht.de.png")
    assert r.status_code == 303 and r.headers["location"] == "/login"


def test_bild_pfad_nur_aus_fester_liste() -> None:
    """D-79 (CodeQL py/path-injection): Der Pfad kommt aus der festen Bildliste, nie aus der Eingabe."""
    from app.help import BILDER_DIR, _bilder, bild_pfad

    namen = _bilder()
    assert "uebersicht.de.png" in namen and len(namen) >= 20
    assert bild_pfad("uebersicht.de.png") == namen["uebersicht.de.png"].resolve()
    assert bild_pfad("uebersicht.de.png").parent == BILDER_DIR.resolve()
    for boese in (
        "../handbuch.md",
        "/etc/passwd",
        "bilder/uebersicht.de.png",
        "..%2Fhandbuch.md",
        "uebersicht.de.png/..",
        "",
    ):
        assert bild_pfad(boese) is None
