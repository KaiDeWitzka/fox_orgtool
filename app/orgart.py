"""Organisationsart je Mandant (D-116): Verwaltung, Unternehmen, Bildung oder eigene Organisation.

Die Art bestimmt, welche Einheitentypen auf welcher Ebene stehen (Farbschema "Ebenen", Zeilen im
Baum, Kennzahlen je Ebene). Sie ist eine Laufzeit-Einstellung des Mandanten (``org_art``) und gilt
fuer die laufende Anfrage ueber eine Kontextvariable, die ``web.mandant_middleware`` setzt. So
brauchen SVG, PDF, Bericht und API v1 keine zusaetzlichen Parameter, und alles ausserhalb einer
Anfrage (Kommandozeile, Tests) bleibt bei der Verwaltung, also beim bisherigen Verhalten.

Verwaltung behaelt die Unterscheidung nach Traeger (Bund/Land nach D-30, Kommune nach D-54).
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from .models import OrgDocument, Unit
from .orgmodell import schluessel, traeger_von

ARTEN = ("verwaltung", "unternehmen", "bildung", "eigene")
STANDARD = "verwaltung"

_aktiv: ContextVar[str] = ContextVar("org_art", default=STANDARD)


def aktive_art() -> str:
    """Organisationsart der laufenden Anfrage (ausserhalb einer Anfrage: Verwaltung)."""
    return _aktiv.get()


def setze(art: str) -> object:
    """Art fuer den laufenden Kontext setzen; unbekannte Werte zaehlen als Verwaltung."""
    return _aktiv.set(art if art in ARTEN else STANDARD)


def zuruecksetzen(token: object) -> None:
    _aktiv.reset(token)  # type: ignore[arg-type]


@contextmanager
def mit_art(art: str) -> Iterator[None]:
    """Fuer Tests und Kommandozeile: Art voruebergehend setzen."""
    token = setze(art)
    try:
        yield
    finally:
        zuruecksetzen(token)


def art_von(doc: OrgDocument) -> str:
    """D-119: Organisationsart des Dokuments (aus dem Assistenten), sonst die des Mandanten."""
    return doc.org_art if doc.org_art in ARTEN else aktive_art()


@contextmanager
def art_des_dokuments(doc: OrgDocument) -> Iterator[None]:
    """Kategorien und Hinweise eines Dokuments nach seiner eigenen Art bestimmen (Bericht, Klartext)."""
    with mit_art(art_von(doc)):
        yield


def pruefe_art(raw: Any) -> tuple[str, list[str]]:
    """D-119: Organisationsart aus der Datei; Unbekanntes faellt weg und wird gemeldet."""
    if raw is None or raw == "":
        return "", []
    wert = str(raw).strip().lower() if isinstance(raw, str) else ""
    if wert in ARTEN:
        return wert, []
    return "", ["Ebenen: Organisationsart muss verwaltung, unternehmen, bildung oder eigene sein, Angabe ignoriert"]


def profil_von(doc: OrgDocument) -> str:
    """Profil fuer die Ebenen eines Dokuments: "dokument", wenn die Datei eigene Ebenen festlegt
    (D-118, gilt ueberall gleich); sonst bei Verwaltung der Traeger ("bund", "land", "kommune",
    "mittelbar" oder ""), sonst die Organisationsart."""
    if doc.levels:
        return "dokument"
    art = art_von(doc)
    if art == STANDARD:
        return traeger_von(doc)
    return art


# --- D-118 (W71): eigene Ebenen im Dokument ------------------------------------------------------

MAX_EBENEN = 4  # unter der Leitung; das Farbschema "Ebenen" hat Leitung + vier Stufen
EBENE_MAX_LEN = 60


def pruefe_ebenen(raw: Any) -> tuple[list[str], list[str]]:
    """Ebenen-Bezeichnungen aus der Datei: (gueltige Ebenen, Korrekturen). Ungueltiges faellt weg
    und wird gemeldet, statt die ganze Datei abzulehnen (wie Matrix und GVPL, D-75/D-84)."""
    if raw is None or raw == []:
        return [], []
    if not isinstance(raw, list):
        return [], ["Ebenen: die Angabe „levels“ muss eine Liste von Bezeichnungen sein"]
    out: list[str] = []
    issues: list[str] = []
    gesehen: set[str] = set()
    for i, eintrag in enumerate(raw, start=1):
        name = " ".join(str(eintrag).split()) if isinstance(eintrag, (str, int, float)) else ""
        if not name:
            issues.append(f"Ebenen: Eintrag {i} ist leer oder kein Text, weggelassen")
        elif len(name) > EBENE_MAX_LEN or any(unicodedata.category(c) in ("Cc", "Cf") for c in name):
            issues.append(f"Ebenen: Eintrag {i} ist länger als {EBENE_MAX_LEN} Zeichen oder enthält Steuerzeichen")
        elif schluessel(name) in gesehen:
            issues.append(f"Ebenen: „{name}“ kommt doppelt vor, weggelassen")
        elif len(out) == MAX_EBENEN:
            issues.append(f"Ebenen: höchstens {MAX_EBENEN} unter der Leitung, „{name}“ weggelassen")
        else:
            out.append(name)
            gesehen.add(schluessel(name))
    return out, issues


def dokument_ebene(doc: OrgDocument, unit: Unit) -> int | None:
    """Ebene einer Einheit aus den Ebenen des Dokuments (1 = erste unter der Leitung), None wenn
    ihr Typ bzw. Ebenen-Label keine der Ebenen ist."""
    if not doc.levels:
        return None
    nummer = {schluessel(name): i + 1 for i, name in enumerate(doc.levels)}
    for raw in (unit.level_label, unit.type):
        if raw and schluessel(raw) in nummer:
            return nummer[schluessel(raw)]
    return None
