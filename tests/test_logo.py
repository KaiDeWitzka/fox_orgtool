"""D-44: Logo (Variante B, Fuchskopf mit Organigramm) als Datei, Favicon und in der Kopfzeile."""

import re
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import effective_settings
from app.web import create_app

STATIC = Path(__file__).resolve().parents[1] / "app" / "static"
ROOT = Path(__file__).resolve().parents[1]


def _svg_ok(text: str) -> None:
    assert text.lstrip().startswith("<svg")
    # barrierefrei: als Bild benannt
    assert 'role="img"' in text and "<title" in text
    # keine aktiven Inhalte (Grundschutz: SVG wird ausgeliefert und eingebettet)
    for bad in ("<script", "onload", "onclick", "javascript:", "foreignObject", 'href="http'):
        assert bad not in text, bad


def test_logo_und_favicon_dateien() -> None:
    logo = (STATIC / "logo.svg").read_text(encoding="utf-8")
    fav = (STATIC / "favicon.svg").read_text(encoding="utf-8")
    _svg_ok(logo)
    _svg_ok(fav)
    # Variante B: Fuchsorange + Mini-Organigramm (Wurzel + drei Einheiten)
    assert "#E2611B" in logo and "#E2611B" in fav
    assert len(re.findall(r"<rect ", logo)) == 4
    png = (STATIC / "apple-touch-icon.png").read_bytes()
    assert png[:8] == b"\x89PNG\r\n\x1a\n"


def test_logo_in_kopfzeile_und_head(tmp_path) -> None:
    c = TestClient(create_app(effective_settings(data_dir=str(tmp_path), auth_enabled=False)))
    html = c.get("/").text
    # dekorativ neben dem Namen: leerer Alt-Text, feste Groesse gegen Layout-Sprung
    assert re.search(r'<img class="brand-logo" src="/static/logo.svg" alt="" width="\d+" height="\d+"', html)
    assert '<link rel="icon" href="/static/logo.svg" type="image/svg+xml"' in html  # D-64: Logo als Tab-Icon
    assert '<link rel="apple-touch-icon" href="/static/apple-touch-icon.png"' in html
    for path, ctype in (("/static/logo.svg", "image/svg+xml"), ("/static/apple-touch-icon.png", "image/png")):
        r = c.get(path)
        assert r.status_code == 200 and r.headers["content-type"].startswith(ctype), path


def test_readme_zeigt_logo() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert re.search(r'<img src="app/static/logo.svg" alt="[^"]*Logo[^"]*"', readme)
