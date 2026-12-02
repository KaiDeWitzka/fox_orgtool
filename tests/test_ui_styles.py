"""UI-Stile, die fuer die Bedienung wichtig sind (Barrierefreiheit, WCAG 2.1 AA)."""

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "app" / "static" / "styles.css").read_text(encoding="utf-8")


def _rule(selector_part: str) -> str:
    """Deklarationsblock der ersten Regel, deren Selektorliste `selector_part` enthaelt."""
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", CSS):
        if selector_part in [s.strip() for s in m.group(1).split(",")]:
            return m.group(2)
    return ""


def test_gesperrter_hauptknopf_sieht_gesperrt_aus() -> None:
    """Regression: ein gesperrtes "Freigeben" (.btn.primary:disabled) sah aus wie der aktive
    Hauptknopf (volle Deckkraft, Hand-Cursor)."""
    block = _rule(".btn.primary:disabled")
    assert block, "keine Regel fuer .btn.primary:disabled"
    assert "cursor: not-allowed" in block
    m = re.search(r"opacity:\s*([0-9.]+)", block)
    assert m and float(m.group(1)) <= 0.6


def test_hover_aendert_gesperrten_hauptknopf_nicht() -> None:
    assert ".btn.primary:not(:disabled):hover" in CSS
    assert not re.search(r"\.btn\.primary:hover\s*\{", CSS)
