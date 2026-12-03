"""Karten-Stil der SVG-Karte (D-63, Design "Ruhige Werkbank", Welle 2).

Kopfzeile mit Kuerzel-Chip und Typ, darunter der Name; Hauptorganisation in Akzentfarbe;
Farbschema faerbt Chip bzw. Punkt statt der ganzen Karte. Kontrast WCAG 2.1 AA in beiden Themes,
Linien als Strukturgrafik mindestens 3:1 (WCAG 1.4.11).
"""

import re
from pathlib import Path

import pytest

from app.layout import head_width, node_size, tree_layout, type_width
from app.models import OrgDocument, Unit
from app.parsers import parse_document
from app.svg import _CSS, render_svg

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "organigramm-beispiel.json"


def _doc() -> OrgDocument:
    return parse_document(EXAMPLE.name, EXAMPLE.read_bytes())


def _vars(selector: str) -> dict[str, str]:
    m = re.search(re.escape(selector) + r"\{([^{}]*)\}", _CSS)
    assert m, selector
    return dict(re.findall(r"--ot-([a-z-]+):(#[0-9a-f]{6})", m.group(1)))


def _lum(h: str) -> float:
    def f(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (int(h[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _ratio(a: str, b: str) -> float:
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


THEMES = {"hell": _vars(".ot[data-theme=hell]"), "dunkel": _vars(".ot[data-theme=dunkel]")}


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize(
    ("text", "grund"),
    [("fg", "card"), ("mut", "card"), ("fg", "bg"), ("mut", "bg"), ("on-acc", "accent"), ("fg", "chip")],
)
def test_kartentext_kontrast(theme: str, text: str, grund: str) -> None:
    v = THEMES[theme]
    assert _ratio(v[text], v[grund]) >= 4.5, (theme, text, grund)


@pytest.mark.parametrize("theme", THEMES)
def test_linien_und_auswahl_mindestens_3_zu_1(theme: str) -> None:
    v = THEMES[theme]
    assert _ratio(v["edge"], v["bg"]) >= 3.0
    assert _ratio(v["accent"], v["card"]) >= 3.0  # Auswahl- und Fokusrand
    assert _ratio(v["match"], v["card"]) >= 3.0  # Suchtreffer


def test_auto_dunkel_gleich_dunkel() -> None:
    m = re.search(r"@media \(prefers-color-scheme: dark\)\{\.ot:not\(\[data-theme=hell\]\)\{([^{}]*)\}", _CSS)
    assert m and dict(re.findall(r"--ot-([a-z-]+):(#[0-9a-f]{6})", m.group(1))) == THEMES["dunkel"]


def test_karte_mit_chip_typ_und_name() -> None:
    svg = render_svg(_doc(), tree_layout(_doc()))
    g = re.search(r'<g class="ot-node"[^>]*aria-label="Referat R1,[^"]*"[^>]*>(.*?)</g>', svg)
    assert g, "Referat R1 fehlt"
    body = g.group(1)
    assert 'class="ot-card"' in body and 'rx="12"' in body
    assert re.search(r'<rect class="ot-chip"[^>]*/><text class="ot-code"[^>]*>R1</text>', body)
    assert '<text class="ot-type"' in body and ">REFERAT</text>" in body
    assert re.search(r'<text class="ot-name"[^>]*>Referat R1</text>', body)
    assert "text-anchor" not in body  # linksbuendig wie im Entwurf


def test_hauptorganisation_in_akzentfarbe() -> None:
    svg = render_svg(_doc(), tree_layout(_doc()))
    roots = re.findall(r'<g class="ot-node[^"]*" data-id="[^"]*" data-root="1"', svg)
    assert len(roots) == 1
    assert ".ot .ot-node[data-root] .ot-card{fill:var(--ot-accent)" in svg


def test_dokumentfarbe_bleibt_auf_der_karte_ohne_akzent() -> None:
    doc = OrgDocument(
        title="t", organisations=[Unit(id="r", name="Haus", type="Behörde", bg_color="#ffcc00", is_main=True)]
    )
    svg = render_svg(doc, tree_layout(doc))
    assert re.search(r'<rect class="ot-card"[^>]*fill="#ffcc00"', svg)
    assert 'data-root="1"' not in svg  # eigene Farbe gewinnt, dann kein Akzent (Textkontrast)


def test_schema_faerbt_chip_und_punkt_nicht_die_karte() -> None:
    doc = OrgDocument(
        title="t",
        organisations=[
            Unit(
                id="r",
                name="Haus",
                alt_name="H",
                type="Behörde",
                is_main=True,
                children=[Unit(id="a", name="Abteilung Ohne Kürzel", type="Abteilung")],
            )
        ],
    )
    svg = render_svg(doc, tree_layout(doc), scheme="ebenen")
    assert ".ot .ot-fill-0 .ot-chip,.ot .ot-fill-0 .ot-dot," in svg
    assert ".ot-fill-0 rect" not in svg
    g = re.search(r'data-id="a"[^>]*>(.*?)</g>', svg)
    assert g and 'class="ot-dot"' in g.group(1) and 'class="ot-chip"' not in g.group(1)
    assert 'class="ot-dot"' not in render_svg(doc, tree_layout(doc), scheme="aus")


def test_kopfzeile_passt_in_die_karte() -> None:
    """Die Kartenbreite rechnet die Kopfzeile mit ein; nichts ragt ueber den Innenrand."""
    doc = _doc()
    lay = tree_layout(doc)
    svg = render_svg(doc, lay)
    for m in re.finditer(r'data-id="([^"]+)"[^>]*>(.*?)</g>', svg):
        box = lay.boxes[m.group(1)]
        for x, txt in re.findall(r'<text class="ot-type" x="([\d.]+)"[^>]*>([^<]+)</text>', m.group(2)):
            assert float(x) + type_width(txt) <= box.x + box.w - 12 + 0.5, (m.group(1), txt)
    u = next(u for u in doc.iter_units() if u.type == "Stabsstelle")
    assert node_size(u)[0] >= head_width(u) + 24 or node_size(u)[0] == 230


def test_pdf_breiten_unveraendert() -> None:
    """Die Kopfzeile gilt nur fuer die Bildschirm-Karte; Druckkaesten (with_positions) bleiben."""
    u = Unit(id="s", name="S", alt_name="KURZ", type="Parlamentarische Staatssekretärin")
    assert node_size(u, with_positions=False)[0] > node_size(u, with_positions=True)[0]


def test_auswahl_mit_ring_filter() -> None:
    svg = render_svg(_doc(), tree_layout(_doc()), selected=_doc().organisations[0].id)
    assert '<filter id="ot-ring"' in svg and '<filter id="ot-shadow"' in svg
    assert "filter:url(#ot-ring)" in svg and ".ot .ot-ring-c{flood-color:var(--ot-ring)}" in svg
