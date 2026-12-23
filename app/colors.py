"""Farbschemata auf Wunsch (`?scheme=aus|ebenen|zweige|typen`), z. B. wie im Referenz-Sunburst
(blau -> gruen nach Ebene). 'typen' faerbt nach Einheitentyp (Abteilung, Unterabteilung,
Referatsgruppe, Referat bekommen je eine eigene Farbe). Ein gewaehltes Schema gewinnt vor der
Dokument-eigenen bgColor (D-30); 'aus' zeigt die Dokumentfarben.

Die Farben sind als CSS-Variablen in der SVG definiert (hell/dunkel automatisch), damit der
Kontrast zum Text in beiden Themes stimmt (BITV/WCAG)."""

import zlib

from .models import OrgDocument, Unit
from .orgart import dokument_ebene, profil_von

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


# Ebenen (D-30): die klassischen Hierarchie-Kategorien einer Behoerde. Gleiche Ebene =
# gleiche Farbe (Schema 'ebenen') und im Baum dieselbe Zeile, egal auf welcher Tiefe die
# Einheit im Quellbaum haengt (z. B. Abteilung direkt unter der Leitung).
RANK_LEITUNG = 0  # Minister/in, Direktor/in, Praesident/in (bzw. die Behoerde als Wurzel)
RANK_STS = 1  # Staatssekretaer/in, Parlamentarische/r Staatssekretaer/in
RANK_ABTEILUNG = 2
RANK_UNTERABTEILUNG = 3  # Unterabteilung, Referatsgruppe
RANK_REFERAT = 4

_TYPE_RANK = {
    "ministerium": RANK_LEITUNG,
    "bundesministerium": RANK_LEITUNG,
    "behoerde": RANK_LEITUNG,
    "organisation": RANK_LEITUNG,
    "abteilung": RANK_ABTEILUNG,
    "unterabteilung": RANK_UNTERABTEILUNG,
    "referatsgruppe": RANK_UNTERABTEILUNG,
    "referat": RANK_REFERAT,
}
_RANK_PREFIX = (
    ("minister", RANK_LEITUNG),  # Minister, Ministerin (nicht: Ministerbuero, s. u.)
    ("direktor", RANK_LEITUNG),
    ("praesident", RANK_LEITUNG),
)


def _norm_type(unit: Unit) -> str:
    t = " ".join((unit.type or "").lower().split())
    return t.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")


def is_staff(unit: Unit) -> bool:
    """Stab/Stabsstelle/Stabsreferat: haengt seitlich an der Einheit, der er zugeordnet ist,
    und steht auf deren Ebene (D-30)."""
    return _norm_type(unit).startswith("stab")


# D-54: In der Kommune bedeutet "Abteilung" eine Ebene unter dem Amt (Organisationsmodell 5).
# Gleiche Zeilen-/Farbnummern, andere Bezeichnungen (KOMMUNE_RANK_LABELS in app/metrics.py).
_KOMMUNE_RANK = {
    "verwaltungsspitze": RANK_LEITUNG,
    "buergermeister": RANK_LEITUNG,
    "buergermeisterin": RANK_LEITUNG,
    "oberbuergermeister": RANK_LEITUNG,
    "oberbuergermeisterin": RANK_LEITUNG,
    "landrat": RANK_LEITUNG,
    "landraetin": RANK_LEITUNG,
    "stadtverwaltung": RANK_LEITUNG,
    "gemeindeverwaltung": RANK_LEITUNG,
    "kreisverwaltung": RANK_LEITUNG,
    "dezernat": RANK_STS,
    "amt": RANK_ABTEILUNG,
    "fachbereich": RANK_ABTEILUNG,
    "fachdienst": RANK_UNTERABTEILUNG,
    "abteilung": RANK_UNTERABTEILUNG,
    "sachgebiet": RANK_UNTERABTEILUNG,
}


def _kommune_rank(t: str) -> int | None:
    if t in _KOMMUNE_RANK:
        return _KOMMUNE_RANK[t]
    if t.startswith(("buergermeister", "oberbuergermeister", "landraetin", "landrat", "verwaltungsspitze")):
        return RANK_LEITUNG
    for suffix in ("amt", "fachbereich", "fachdienst", "sachgebiet", "dezernat"):
        if t.endswith(suffix):  # Sozialamt, Jugendamt, ...
            return _KOMMUNE_RANK[suffix]
    return None


# D-116: Organisationsart Unternehmen und Bildung (Kai 2026-12-23). Gleiche Ebenen-Nummern wie in
# der Verwaltung, damit Farben, Zeilen und Kennzahlen dieselbe Logik nutzen. Ebene 4 bleibt frei.
_UNTERNEHMEN_RANK = {
    "unternehmen": RANK_LEITUNG,
    "konzern": RANK_LEITUNG,
    "holding": RANK_LEITUNG,
    "gesellschaft": RANK_LEITUNG,
    "firma": RANK_LEITUNG,
    "gmbh": RANK_LEITUNG,
    "ag": RANK_LEITUNG,
    "vorstand": RANK_LEITUNG,
    "geschaeftsfuehrung": RANK_LEITUNG,
    "geschaeftsleitung": RANK_LEITUNG,
    "unternehmensleitung": RANK_LEITUNG,
    "konzernleitung": RANK_LEITUNG,
    "bereich": RANK_STS,
    "geschaeftsbereich": RANK_STS,
    "unternehmensbereich": RANK_STS,
    "zentralbereich": RANK_STS,
    "ressort": RANK_STS,
    "vorstandsressort": RANK_STS,
    "division": RANK_STS,
    "sparte": RANK_STS,
    "abteilung": RANK_ABTEILUNG,
    "hauptabteilung": RANK_ABTEILUNG,
    "fachabteilung": RANK_ABTEILUNG,
    "team": RANK_UNTERABTEILUNG,
    "gruppe": RANK_UNTERABTEILUNG,
}
_UNTERNEHMEN_ENDUNG = (
    ("bereich", RANK_STS),
    ("ressort", RANK_STS),
    ("abteilung", RANK_ABTEILUNG),
    ("team", RANK_UNTERABTEILUNG),
)

_BILDUNG_RANK = {
    "volkshochschule": RANK_LEITUNG,
    "vhs": RANK_LEITUNG,
    "schule": RANK_LEITUNG,
    "hochschule": RANK_LEITUNG,
    "fachhochschule": RANK_LEITUNG,
    "universitaet": RANK_LEITUNG,
    "akademie": RANK_LEITUNG,
    "bildungszentrum": RANK_LEITUNG,
    "bildungseinrichtung": RANK_LEITUNG,
    "direktion": RANK_LEITUNG,
    "leitung": RANK_LEITUNG,
    "schulleitung": RANK_LEITUNG,
    "hochschulleitung": RANK_LEITUNG,
    "rektorat": RANK_LEITUNG,
    "praesidium": RANK_LEITUNG,
    "geschaeftsfuehrung": RANK_LEITUNG,
    "fachbereich": RANK_STS,
    "fakultaet": RANK_STS,
    "programmbereich": RANK_ABTEILUNG,
    "institut": RANK_ABTEILUNG,
    "fachgruppe": RANK_ABTEILUNG,
    "team": RANK_UNTERABTEILUNG,
    "lehrstuhl": RANK_UNTERABTEILUNG,
}
_BILDUNG_ENDUNG = (
    ("schule", RANK_LEITUNG),  # Berufsschule, Musikschule
    ("programmbereich", RANK_ABTEILUNG),
    ("fachbereich", RANK_STS),
    ("fakultaet", RANK_STS),
    ("institut", RANK_ABTEILUNG),
    ("team", RANK_UNTERABTEILUNG),
)
_ART_TABELLEN = {"unternehmen": (_UNTERNEHMEN_RANK, _UNTERNEHMEN_ENDUNG), "bildung": (_BILDUNG_RANK, _BILDUNG_ENDUNG)}


def _art_rank(t: str, art: str) -> int | None:
    tabelle, endungen = _ART_TABELLEN[art]
    if t.startswith("stab"):  # Stabsbereich, Stabsstelle: Ebene der zugeordneten Einheit (D-30)
        return None
    if t in tabelle:
        return tabelle[t]
    if art == "unternehmen" and t.startswith(("geschaeftsfuehr", "vorstand")):
        return RANK_LEITUNG
    if art == "bildung" and t.startswith(("direktor", "rektor", "praesident")):
        return RANK_LEITUNG
    for endung, rank in endungen:
        if t.endswith(endung):
            return rank
    return None


def type_rank(unit: Unit, carrier: str = "") -> int | None:
    """Ebene allein aus dem Typ (bzw. dem Ebenen-Label der Quelle), None wenn der Typ keine
    Ebene festlegt (Stab, Projektgruppe, Beauftragte, ...). `carrier` = Profil aus
    `orgart.profil_von`: normierter Traeger (D-54) oder Organisationsart (D-116); ohne Angabe
    gilt die Bundes-Gliederung (D-30)."""
    if carrier in _ART_TABELLEN:
        for raw in (unit.level_label, unit.type):
            r = _art_rank(_norm_type(Unit(id="", name="", type=raw)).replace(" ", ""), carrier)
            if r is not None:
                return r
        return None
    if carrier == "eigene":  # ohne festgelegte Ebenen zaehlt nur der Aufbau
        return None
    if carrier == "kommune":
        for raw in (unit.level_label, unit.type):
            t = _norm_type(Unit(id="", name="", type=raw)).replace(" ", "")
            r = _kommune_rank(t)
            if r is not None:
                return r
        return None
    if unit.level_label:
        r = type_rank(Unit(id="", name="", type=unit.level_label))
        if r is not None:
            return r
    t = _norm_type(unit)
    if t in _TYPE_RANK:
        return _TYPE_RANK[t]
    if "staatssekret" in t or "staatsminister" in t:
        return RANK_STS
    for prefix, rank in _RANK_PREFIX:
        if t.startswith(prefix) and t not in ("ministerbuero",):
            return rank
    return None


def rank_map(doc: OrgDocument) -> dict[str, int]:
    """unit.id -> Ebene. Bekannter Typ: feste Ebene. Stab: Ebene der Einheit, der er
    zugeordnet ist. Sonst (Projektgruppe, Arbeitsgruppe, Sonstige, ...): eine Ebene unter
    der uebergeordneten Einheit; Wurzeln ohne bekannten Typ: Leitungsebene."""
    carrier = profil_von(doc)
    out: dict[str, int] = {}

    def walk(u: Unit, parent_rank: int | None) -> None:
        # D-118: eigene Ebenen der Datei; Wurzeln bleiben Leitung
        if carrier == "dokument":
            r = RANK_LEITUNG if parent_rank is None else dokument_ebene(doc, u)
        else:
            r = type_rank(u, carrier)
        if r is None:
            if parent_rank is None:
                r = RANK_LEITUNG
            elif is_staff(u):
                r = parent_rank
            else:
                r = parent_rank + 1
        out[u.id] = r
        for c in u.children:
            walk(c, r)

    for root in doc.organisations:
        walk(root, None)
    return out


def level_index(unit: Unit, doc: OrgDocument) -> int:
    """Palette-Index fuer Schema 'ebenen' = Ebene (Leitung=0, StS/PStS=1, Abteilung=2,
    Unterabteilung/Referatsgruppe=3, Referat=4; Stab = Ebene seiner Einheit)."""
    rank = rank_map(doc).get(unit.id)
    if rank is None:  # Einheit nicht im Dokument: nur der Typ zaehlt
        rank = type_rank(unit) or RANK_LEITUNG
    return rank % 10


def scheme_fill_class(scheme: str, unit: Unit, doc: OrgDocument) -> str | None:
    """CSS-Klasse ot-fill-N fuer das Schema, oder None bei 'aus'. Ein gewaehltes Schema
    gewinnt vor der Dokumentfarbe (D-30); 'aus' zeigt die Dokumentfarben."""
    if scheme == "aus":
        return None
    if scheme == "ebenen":
        return f"ot-fill-{level_index(unit, doc)}"
    if scheme == "zweige":
        return f"ot-fill-{root_index_map(doc).get(unit.id, 0) % 10}"
    if scheme == "typen":
        return f"ot-fill-{type_index(unit) % 10}"
    return None
