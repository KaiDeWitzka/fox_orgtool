"""Farbschemata auf Wunsch (`?scheme=aus|ebenen|zweige|typen`), z. B. wie im Referenz-Sunburst
(blau -> gruen nach Ebene). 'typen' faerbt nach Einheitentyp (Abteilung, Unterabteilung,
Referatsgruppe, Referat bekommen je eine eigene Farbe). Dokument-eigene bgColor gewinnt immer
vor dem Schema.

Die Farben sind als CSS-Variablen in der SVG definiert (hell/dunkel automatisch), damit der
Kontrast zum Text in beiden Themes stimmt (BITV/WCAG)."""

import zlib

from .models import OrgDocument, Unit

SCHEMES = {"aus", "ebenen", "zweige", "typen"}

# 10 Pastelltoene hell (dunkler Text) — als CSS-Variablen --sc0..--sc9 in app/svg.py
PALETTE_LIGHT = [
    "#dbeafe",  # blau
    "#d1fae5",  # gruen
    "#fef9c3",  # gelb
    "#fee2e2",  # rot
    "#ede9fe",  # violett
    "#cffafe",  # cyan
    "#ffe4e6",  # rosa
    "#e2e8f0",  # grau-blau
    "#dcfce7",  # hellgruen
    "#fae8ff",  # magenta
]
# dunkle Variante fuers Dark-Theme (heller Text) — ebenfalls als CSS-Variablen
PALETTE_DARK = [
    "#1e3a5f",
    "#14532d",
    "#713f12",
    "#7f1d1d",
    "#4c1d95",
    "#155e75",
    "#831843",
    "#374151",
    "#166534",
    "#701a75",
]


def depth_map(doc: OrgDocument) -> dict[str, int]:
    out: dict[str, int] = {}

    def walk(u: Unit, d: int) -> None:
        out[u.id] = d
        for c in u.children:
            walk(c, d + 1)

    for r in doc.organisations:
        walk(r, 0)
    return out


def root_index_map(doc: OrgDocument) -> dict[str, int]:
    """unit.id -> Index der Top-Level-Wurzel (Zweig)."""
    out: dict[str, int] = {}
    for i, r in enumerate(doc.organisations):
        for u in r.iter_units():
            out[u.id] = i
    return out


# Typ -> Palette-Index fuer Schema 'typen' (bekannte Organisationstypen fest verdrahtet,
# damit Abteilung/Unterabteilung/Referatsgruppe/Referat garantiert eigene Farben bekommen)
_TYPE_PALETTE = {
    "ministerium": 0,
    "bundesministerium": 0,
    "behoerde": 0,
    "organisation": 0,
    "abteilung": 1,
    "unterabteilung": 5,
    "referatsgruppe": 2,
    "referat": 4,
    "stabsstelle": 6,
    "stab": 6,
    "projektgruppe": 8,
    "arbeitsgruppe": 8,
    "sonderaufgabe": 8,
    "beauftragte": 7,
    "beratungsgremium": 7,
    "organisationseinheit": 7,
    "sonstige organisationseinheit": 7,
}


def type_index(unit: Unit) -> int:
    """Palette-Index nach Einheitentyp (Schema 'typen'); unbekannte Typen deterministisch
    (crc32, nicht hash() - das waere pro Prozess randomisiert) auf die Restfarben 7..9."""
    t = " ".join((unit.type or "").lower().split())
    if not t:
        return 0
    if t in _TYPE_PALETTE:
        return _TYPE_PALETTE[t]
    if "sekret" in t:  # Personen/Posten als Typ (z. B. StaatssekretaerIn)
        return 3
    return 7 + zlib.crc32(t.encode("utf-8")) % 3


# Rang der Einheitentypen fuer Schema 'ebenen': gleicher Rang = gleiche Farbe, egal auf
# welcher absoluten Tiefe die Einheit sitzt (Abteilungen beginnen immer auf Rang 1,
# Unterabteilungen/Referatsgruppen auf Rang 2, Referate auf Rang 3).
_TYPE_RANK = {
    "ministerium": 0,
    "bundesministerium": 0,
    "behoerde": 0,
    "organisation": 0,
    "abteilung": 1,
    "unterabteilung": 2,
    "referatsgruppe": 2,
    "referat": 3,
}


def level_index(unit: Unit, doc: OrgDocument) -> int:
    """Palette-Index fuer Schema 'ebenen': nach Typ-Rang (Abteilung=1, Unterabteilung/
    Referatsgruppe=2, Referat=3, Wurzel=0); Einheiten ohne bekannten Typ fallen auf die
    echte Hierarchie-Tiefe zurueck."""
    t = " ".join((unit.type or "").lower().split())
    if t in _TYPE_RANK:
        return _TYPE_RANK[t]
    return depth_map(doc).get(unit.id, 0) % 10


def scheme_fill_class(scheme: str, unit: Unit, doc: OrgDocument) -> str | None:
    """CSS-Klasse ot-fill-N fuer das Schema, oder None ('aus' bzw. Dokument hat bgColor)."""
    if scheme == "aus" or unit.bg_color:
        return None
    if scheme == "ebenen":
        return f"ot-fill-{level_index(unit, doc)}"
    if scheme == "zweige":
        return f"ot-fill-{root_index_map(doc).get(unit.id, 0) % 10}"
    if scheme == "typen":
        return f"ot-fill-{type_index(unit) % 10}"
    return None
