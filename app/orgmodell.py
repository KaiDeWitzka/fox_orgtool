"""Organisationsmodell der deutschen Verwaltung (D-52, docs/08-organisationsmodell.md).

Leitet aus dem freien Typ-Text einer Einheit die Kategorie aus Abschnitt 6.2 ab. Die Kategorie
wird nicht gespeichert und veraendert die Quelldaten nicht: der Typ bleibt so, wie er geliefert
wurde, unbekannte Typen werden uebernommen und nur markiert.
"""

import re

from .models import OrgDocument, Unit

KATEGORIEN = (
    "organisation",  # Wurzel bzw. Leitung (Ministerium, Behoerde, Minister/in)
    "linie",
    "stab",
    "leitungsfunktion",
    "arbeitsgruppe",
    "projektgruppe",
    "sonderaufgabe",
    "gremium",
    "beauftragte",
    "mitbestimmung",
    "sonstige",
)

_LINIE = (
    "abteilung",
    "unterabteilung",
    "referatsgruppe",
    "referat",
    "gruppe",
    "dezernat",
    "amt",
    "fachbereich",
    "fachdienst",
    "sachgebiet",
)
_ORGANISATION = ("ministerium", "bundesministerium", "bundeskanzleramt", "staatskanzlei", "behoerde", "organisation")
_ORGANISATION_PREFIX = ("minister", "direktor", "praesident")
_MITBESTIMMUNG = (
    "personalrat",
    "gesamtpersonalrat",
    "hauptpersonalrat",
    "betriebsrat",
    "schwerbehindertenvertretung",
    "jugendundauszubildendenvertretung",
)
# Typ-Texte, die ausdruecklich "keine besondere Kategorie" sagen und daher nicht als unbekannt gelten.
_SONSTIGE_BEKANNT = ("", "sonstige", "sonstigeorganisationseinheit", "organisationseinheit", "einheit")

_CLASS_NAME = re.compile(r"^[A-Za-zÄÖÜäöüß]+$")


def schluessel(typ: str | None) -> str:
    """Vergleichsschluessel: klein, Umlaute als ae/oe/ue/ss, nur Buchstaben/Ziffern, ohne
    das Klassen-Suffix 'OrgUnit' aus TTL-Exporten."""
    t = (typ or "").lower()
    t = t.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    t = re.sub(r"[^a-z0-9]", "", t)
    if t.endswith("orgunit") and t != "orgunit":
        t = t[: -len("orgunit")]
    return t


def kategorie(unit: Unit) -> str:
    """Kategorie nach Abschnitt 6.2 (bzw. 'organisation' fuer die Wurzel/Leitung)."""
    k = schluessel(unit.type)
    if k.startswith("stab") or k.endswith(("stab", "stabsstelle")):
        return "stab"
    if "staatssekret" in k or "staatsminister" in k:
        return "leitungsfunktion"
    if k in _ORGANISATION or (k.startswith(_ORGANISATION_PREFIX) and k != "ministerbuero"):
        return "organisation"
    if "arbeitsgruppe" in k:
        return "arbeitsgruppe"
    if "projektgruppe" in k:
        return "projektgruppe"
    # Endung genuegt (Zentralabteilung, Grundsatzreferat, Sozialamt); Gruppen-Sonderformen
    # sind oben schon abgefangen.
    if k.endswith(_LINIE):
        return "linie"
    if "sonderaufgabe" in k:
        return "sonderaufgabe"
    if k in _MITBESTIMMUNG or k.endswith("personalrat"):
        return "mitbestimmung"
    if "beauftragt" in k:
        return "beauftragte"
    if "gremium" in k or k.endswith("rat") or "beirat" in k:
        return "gremium"
    return "sonstige"


def ist_unbekannt(unit: Unit) -> bool:
    """Typ liess sich keiner Kategorie zuordnen und ist auch kein ausdrueckliches 'Sonstige'."""
    return kategorie(unit) == "sonstige" and schluessel(unit.type) not in _SONSTIGE_BEKANNT


def typ_familie(typ: str | None) -> str:
    """Schluessel, unter dem gleichartige Typen zusammengefuehrt werden. Gender-Formen und
    TTL-Klassennamen fallen zusammen (z. B. 'Parlamentarische Staatssekretaerin' und
    'ParlamentarischeRStaatssekretaerInOrgUnit')."""
    k = schluessel(typ)
    if "staatssekret" in k:
        return "parlamentarischer staatssekretaer" if "parlament" in k else "staatssekretaer"
    if "staatsminister" in k:
        return "staatsminister"
    return k


def ist_klassenname(typ: str | None) -> bool:
    """Typ sieht nach einem RDF-Klassennamen statt einer Bezeichnung aus."""
    t = (typ or "").strip()
    if t.endswith("OrgUnit"):
        return True
    return bool(_CLASS_NAME.match(t)) and sum(1 for c in t[1:] if c.isupper()) >= 2


def ist_bund(doc: OrgDocument) -> bool:
    """GGO-Richtwerte gelten nur fuer Bundesministerien (Abschnitt 4). Ohne Traeger-Feld
    (W17) wird das an der Wurzel erkannt."""
    for root in doc.organisations:
        k = schluessel(root.type)
        name = schluessel(root.name)
        if k in ("bundesministerium", "bundeskanzleramt") or name.startswith(("bundesministerium", "bundeskanzleramt")):
            return True
    return False


def kategorien(doc: OrgDocument) -> dict[str, str]:
    """unit.id -> Kategorie. Eine Wurzel ist die Organisation selbst (Abschnitt 6.1), ausser
    sie ist erkennbar eine Einheit ausserhalb der Linie, die neben dem Ministerium steht
    (Beauftragte, Gremium, Personalrat; Abschnitt 7)."""
    roots = {r.id for r in doc.organisations}
    out: dict[str, str] = {}
    for u in doc.iter_units():
        k = kategorie(u)
        if u.id in roots and (k == "linie" or not schluessel(u.type)):
            k = "organisation"
        out[u.id] = k
    return out
