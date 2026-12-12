"""D-80: Kopfzeile bleibt auf Desktop-Breiten einzeilig.

Die Kopfzeile darf weiter umbrechen (WCAG 1.4.10 Reflow bis 320 px). Auf Desktop-Breiten
umgebrochen ist sie nur, weil Organigramm-Auswahl (560 px) und Suche (360 px) starr waren.
Der Test sichert die Regeln, mit denen beide sich anpassen und die Buttons nicht umbrechen.
Gemessen mit Chrome: einzeilig ab 1280 px in de und en, kein Ueberlauf bei 320 px.
"""

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "app" / "static" / "styles.css").read_text(encoding="utf-8")


def _regel(selektor: str) -> dict[str, str]:
    """Erste Regel mit genau diesem Selektor (ausserhalb von @media) als Eigenschaften-Dict."""
    ohne_kommentare = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    oben = re.sub(r"@media[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", ohne_kommentare)
    m = re.search(r"(?:^|\})\s*" + re.escape(selektor) + r"\s*\{([^}]*)\}", oben)
    assert m, f"Regel {selektor} fehlt"
    return {k.strip(): v.strip() for k, v in (z.split(":", 1) for z in m.group(1).split(";") if ":" in z)}


def test_kopfzeile_darf_umbrechen() -> None:
    assert _regel(".appbar").get("flex-wrap") == "wrap"


def test_auswahl_und_suche_wachsen_von_kleiner_grundbreite() -> None:
    """In einer umbrechenden Flex-Zeile wird vor dem Schrumpfen umgebrochen. Deshalb kleine
    Grundbreite plus Wachsen bis zum Maximum statt starrer Breite."""
    docbar = _regel(".appbar .docbar")
    assert docbar.get("flex") == "1 1 18rem" and docbar.get("min-width") == "0"
    assert docbar.get("flex-wrap") == "nowrap"
    assert _regel(".appbar .docbar-pick").get("min-width") == "0"
    select = _regel(".appbar .docbar select")
    assert select.get("width") == "100%" and select.get("text-overflow") == "ellipsis"
    suche = _regel(".appsearch")
    assert suche.get("flex") == "1 1 14rem" and suche.get("max-width") == "360px"
    assert "width" not in suche


def test_buttons_der_kopfzeile_brechen_nicht_um() -> None:
    btn = _regel(".appbar .btn")
    assert btn.get("white-space") == "nowrap" and btn.get("flex") == "none"
