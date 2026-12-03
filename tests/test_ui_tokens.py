"""Grundwerte der Oberflaeche (D-62, Design "Ruhige Werkbank"): Kontrast und lokale Schrift.

BITV 2.0 / WCAG 2.1 AA: jede Textfarbe auf ihrem Grund mindestens 4,5:1, in Hell und Dunkel.
Die Schrift kommt aus dem eigenen Image (keine Anfragen an Dritte), CSP font-src 'self'.
"""

import re
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "app" / "static"
CSS = (STATIC / "styles.css").read_text(encoding="utf-8")


def _block(selector: str) -> dict[str, str]:
    m = re.search(re.escape(selector) + r"\s*\{([^{}]*)\}", CSS)
    assert m, selector
    return dict(re.findall(r"--([a-z-]+):\s*(#[0-9a-fA-F]{6})", m.group(1)))


def _lum(hexc: str) -> float:
    def f(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (int(hexc[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _ratio(a: str, b: str) -> float:
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


LIGHT = _block(":root")
DARK = _block('html[data-theme="dunkel"]')
# (Textfarbe, Grund): alle Kombinationen, die die Oberflaeche zeigt
PAIRS = [
    ("fg", "bg"),
    ("fg", "surface"),
    ("fg", "side"),
    ("fg", "hover"),
    ("mut", "bg"),
    ("mut", "surface"),
    ("mut", "side"),
    ("accent", "surface"),
    ("accent", "acc-soft"),
    ("accent", "side"),
    ("accent-fg", "accent"),
    ("warn-fg", "warn-bg"),
    ("ok", "surface"),
    ("bad", "surface"),
]


@pytest.mark.parametrize(("name", "tokens"), [("hell", LIGHT), ("dunkel", DARK)])
@pytest.mark.parametrize(("text", "ground"), PAIRS)
def test_textkontrast_mindestens_aa(name: str, tokens: dict[str, str], text: str, ground: str) -> None:
    ratio = _ratio(tokens[text], tokens[ground])
    assert ratio >= 4.5, f"{name}: --{text} auf --{ground} nur {ratio:.2f}:1"


def test_fokusring_sichtbar() -> None:
    """WCAG 1.4.11: Fokusring mindestens 3:1 gegen Flaeche und Grund."""
    for tokens in (LIGHT, DARK):
        for ground in ("surface", "bg", "side"):
            assert _ratio(tokens["focus"], tokens[ground]) >= 3.0


def test_auto_dunkel_gleich_dunkel() -> None:
    m = re.search(r'@media \(prefers-color-scheme: dark\)\s*\{\s*html\[data-theme="auto"\]\s*\{([^{}]*)\}', CSS)
    assert m
    auto = dict(re.findall(r"--([a-z-]+):\s*(#[0-9a-fA-F]{6})", m.group(1)))
    assert auto == DARK


def test_schrift_lokal_und_keine_fremdquellen() -> None:
    assert (STATIC / "fonts" / "inter-latin-wght-normal.woff2").stat().st_size > 10_000
    assert "SIL Open Font License" in (STATIC / "fonts" / "Inter-OFL.txt").read_text(encoding="utf-8")
    urls = re.findall(r"url\(([^)]*)\)", CSS)
    assert urls and all(u.strip("\"'").startswith("/static/") for u in urls), urls
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert "fonts.googleapis" not in CSS + html and "http://" not in CSS and "https://" not in CSS
