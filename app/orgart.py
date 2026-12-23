"""Organisationsart je Mandant (D-116): Verwaltung, Unternehmen, Bildung oder eigene Organisation.

Die Art bestimmt, welche Einheitentypen auf welcher Ebene stehen (Farbschema "Ebenen", Zeilen im
Baum, Kennzahlen je Ebene). Sie ist eine Laufzeit-Einstellung des Mandanten (``org_art``) und gilt
fuer die laufende Anfrage ueber eine Kontextvariable, die ``web.mandant_middleware`` setzt. So
brauchen SVG, PDF, Bericht und API v1 keine zusaetzlichen Parameter, und alles ausserhalb einer
Anfrage (Kommandozeile, Tests) bleibt bei der Verwaltung, also beim bisherigen Verhalten.

Verwaltung behaelt die Unterscheidung nach Traeger (Bund/Land nach D-30, Kommune nach D-54).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from .models import OrgDocument
from .orgmodell import traeger_von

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


def profil_von(doc: OrgDocument) -> str:
    """Profil fuer die Ebenen eines Dokuments: bei Verwaltung der Traeger ("bund", "land",
    "kommune", "mittelbar" oder ""), sonst die Organisationsart."""
    art = aktive_art()
    if art == STANDARD:
        return traeger_von(doc)
    return art
