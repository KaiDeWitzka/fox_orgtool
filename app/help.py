"""Online-Hilfe (W31, D-76): Benutzerhandbuch (docs/02, gespiegelt nach app/assets/help)
als HTML-Seiten unter /help (de) und /help/en. Login-Pflicht wie der Rest der App.
Kein Inline-JS, daher CSP-konform (STATIC_HEADERS).

D-79: Die Bilder des Handbuchs (docs/screenshots/*.png) liegen als Kopie unter
app/assets/help/bilder und werden unter /help/bilder/<name>.png ausgeliefert. Beim Rendern
werden Bildpfade dorthin umgeschrieben und Verweise auf andere Dokumente auf das Repository
gelenkt (das Technikhandbuch ist nicht Teil der Online-Hilfe)."""

import re
from functools import lru_cache
from pathlib import Path

from markdown_it import MarkdownIt

HELP_DIR = Path(__file__).parent / "assets" / "help"

_FILES = {"de": "handbuch.md", "en": "handbuch.en.md"}

BILDER_DIR = HELP_DIR / "bilder"
# Nur feste, einfache Namen: kein Pfad, keine Punkte ausser .de/.en und .png
BILD_NAME_RE = re.compile(r"[a-z0-9-]{1,40}\.(de|en)\.png")
REPO_DOCS = "https://github.com/KaiDeWitzka/fox_orgtool/blob/main/docs/"


@lru_cache(maxsize=1)
def _bilder() -> dict[str, Path]:
    """Feste Liste der vorhandenen Bilder; der Pfad entsteht nie aus der Anfrage."""
    return {p.name: p for p in BILDER_DIR.glob("*.png") if BILD_NAME_RE.fullmatch(p.name)}


def bild_pfad(name: str) -> Path | None:
    """Pfad eines Hilfe-Bildes oder None, wenn der Name nicht in der festen Liste steht.

    CodeQL-Härtung (Alert auf /help/bilder/{name}): selbst wenn ein Name durchkäme, darf
    der aufgelöste Pfad nur direkt im Bilder-Ordner liegen — kein ../, kein Unterordner.
    """
    path = _bilder().get(name)
    if path is None:
        return None
    resolved = path.resolve()
    if resolved.parent != BILDER_DIR.resolve():
        return None
    return resolved


@lru_cache(maxsize=4)
def render_help(lang: str) -> str:
    """Markdown -> HTML (commonmark + Tabellen; raw HTML wird escaped)."""
    path = HELP_DIR / _FILES[lang]
    src = path.read_text(encoding="utf-8")
    md = MarkdownIt("commonmark").enable("table")
    html = str(md.render(src))
    html = html.replace('src="screenshots/', 'src="/help/bilder/')
    # Verweise auf andere Dokumente (05-technikhandbuch.md usw.) zeigen ins Repository
    return re.sub(r'href="((?:0\d|[a-z])[\w.-]*\.md)"', lambda m: f'href="{REPO_DOCS}{m.group(1)}"', html)


def help_page(lang: str) -> str:
    """Vollstaendige HTML-Seite fuer /help."""
    title = "Online-Hilfe" if lang == "de" else "Online help"
    back = "Zurück zur App" if lang == "de" else "Back to the app"
    body = render_help(lang)
    return (
        f'<!doctype html>\n<html lang="{lang}">\n<head>\n<meta charset="utf-8">\n'
        f'<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{title} - fox_orgtool</title>\n"
        f'<link rel="stylesheet" href="/static/styles.css">\n'
        f'<link rel="icon" type="image/svg+xml" href="/static/favicon.svg">\n'
        f'</head>\n<body class="help-page">\n'
        f'<main class="help">\n<p><a href="/">{back} (fox_orgtool)</a></p>\n{body}\n</main>\n'
        f"</body>\n</html>\n"
    )
