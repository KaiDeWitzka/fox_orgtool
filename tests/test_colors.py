"""Farben: Schema 'ebenen' nach Typ-Rang (einheitlicher Beginn je Ebene) + BITV/WCAG-Kontrast."""

from app.colors import PALETTE_DARK, PALETTE_LIGHT, level_index, scheme_fill_class
from app.layout import tree_layout
from app.models import OrgDocument, Unit
from app.svg import render_svg


def _lum(hexc: str) -> float:
    def f(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (int(hexc[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _ratio(a: str, b: str) -> float:
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def test_palette_contrast_wcag_aa() -> None:
    """BITV 2.0 / WCAG 2.1 AA: Text auf Palette-Fuellung mind. 4.5:1 (hell UND dunkel),
    Markierungs-/Selektions-Rahmen (non-text, WCAG 1.4.11) mind. 3:1 gegen Kartengrund."""
    for c in PALETTE_LIGHT:
        assert _ratio(c, "#1b1f24") >= 4.5, f"hell {c} < 4.5:1"
    for c in PALETTE_DARK:
        assert _ratio(c, "#e6edf3") >= 4.5, f"dunkel {c} < 4.5:1"
    for c in ("#16a34a", "#a16207", "#2563eb", "#b45309", "#1a7f37"):  # neu/verschoben/geaendert/sel/match
        assert _ratio(c, "#f6f8fa") >= 3.0, f"Stroke {c} hell < 3:1"
        assert _ratio(c, "#161b22") >= 3.0, f"Stroke {c} dunkel < 3:1"


def test_ebenen_scheme_uses_type_rank_not_depth() -> None:
    """'ebenen' faerbt nach Typ-Rang: Abteilungen (egal welche Tiefe) eine Farbe,
    Unterabteilungen/Referatsgruppen die naechste, Referate die dritte."""
    root = Unit(
        id="root",
        name="Ministerium",
        type="Bundesministerium",
        children=[
            Unit(
                id="a1",
                name="Abteilung A",
                type="Abteilung",
                children=[Unit(id="r1", name="Referat 1", type="Referat")],
            ),
            # Abteilung auf TIEFE 2 (unter einer Stabsstelle) -> trotzdem Rang 1 wie a1
            Unit(
                id="s1",
                name="Stabsstelle",
                type="Stabsstelle",
                children=[Unit(id="a2", name="Abteilung B", type="Abteilung")],
            ),
        ],
    )
    doc = OrgDocument(title="t", organisations=[root])
    cls = {u.id: scheme_fill_class("ebenen", u, doc) for u in doc.iter_units()}
    assert cls["a1"] == cls["a2"]  # beide Abteilungen gleiche Farbe trotz unterschiedlicher Tiefe
    assert cls["r1"] != cls["a1"]  # Referat eigene Farbe
    assert cls["root"] != cls["a1"]  # Wurzel eigene Farbe
    # Stab (D-30): Ebene der Einheit, der er zugeordnet ist (hier die Leitung)
    assert cls["s1"] == cls["root"] == "ot-fill-0"
    svg = render_svg(doc, tree_layout(doc), scheme="ebenen")
    assert svg.count('class="ot-node ot-fill-') >= 4


def test_ebenen_type_rank_values() -> None:
    doc = OrgDocument(title="t", organisations=[Unit(id="r", name="R", type="Bundesministerium")])
    abt = Unit(id="a", name="A", type="Abteilung")
    unt = Unit(id="u", name="U", type="Unterabteilung")
    grp = Unit(id="g", name="G", type="Referatsgruppe")
    ref = Unit(id="f", name="F", type="Referat")
    root_u = Unit(id="r", name="R", type="Bundesministerium")
    for u in (abt, unt, grp, ref):
        assert level_index(u, doc) != level_index(root_u, doc)
    assert level_index(unt, doc) == level_index(grp, doc)  # Unterabteilung == Referatsgruppe
    assert level_index(abt, doc) < level_index(unt, doc) < level_index(ref, doc)
