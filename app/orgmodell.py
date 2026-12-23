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
_ORGANISATION = (
    "ministerium",
    "bundesministerium",
    "bundeskanzleramt",
    "staatskanzlei",
    "behoerde",
    "organisation",
    # D-54 Kommune: Verwaltungsspitze bzw. die Verwaltung selbst
    "verwaltungsspitze",
    "stadtverwaltung",
    "gemeindeverwaltung",
    "kreisverwaltung",
    "landratsamt",
)
_ORGANISATION_PREFIX = (
    "minister",
    "direktor",
    "praesident",
    "oberbuergermeister",
    "buergermeister",
    "landrat",
    "landraetin",
)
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
    return _art_kategorie(unit, k) or "sonstige"


def _art_kategorie(unit: Unit, k: str) -> str | None:
    """D-117: Typen der Organisationsart (Unternehmen, Bildung) sind bekannt: Leitungsebene =
    'organisation', sonst 'linie'. In der eigenen Organisation sind alle Typen Linie, die keine
    Sonderform sind (die Ebenen benennt die Organisation selbst)."""
    from .colors import type_rank  # spaet: colors -> orgart -> orgmodell
    from .orgart import aktive_art

    art = aktive_art()
    if art in ("unternehmen", "bildung"):
        r = type_rank(unit, art)
        return None if r is None else ("organisation" if r == 0 else "linie")
    if art == "eigene" and k not in _SONSTIGE_BEKANNT:
        return "linie"
    return None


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
    """GGO-Richtwerte gelten nur fuer Bundesministerien (Abschnitt 4). Mit Traeger-Angabe
    (D-54) entscheidet sie; ohne wird der Bund an der Wurzel erkannt (D-52)."""
    t = traeger_von(doc)
    if t:
        return t == "bund" and all(
            norm_behoerdenstufe(r.authority_level) in ("", "oberste") for r in doc.organisations if r.carrier
        )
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


# --- D-54: Traeger, Behoerdenstufe, Relationen ---------------------------------------------

TRAEGER = ("bund", "land", "kommune", "mittelbar")
BEHOERDENSTUFEN = ("oberste", "obere", "mittlere", "untere")


def norm_traeger(value: str | None) -> str:
    """Traeger auf bund/land/kommune/mittelbar, sonst "" (unbekannt)."""
    k = schluessel(value)
    if not k:
        return ""
    if k.startswith("bund"):
        return "bund"
    if k in ("freistaat", "stadtstaat"):
        return "land"
    if k.startswith(("kommun", "gemeinde", "stadt", "kreis", "landkreis")):
        return "kommune"
    if k.startswith("land"):
        return "land"
    if k.startswith(("mittelbar", "anstalt", "koerperschaft", "stiftung")):
        return "mittelbar"
    return ""


def norm_behoerdenstufe(value: str | None) -> str:
    """Behoerdenstufe auf oberste/obere/mittlere/untere, sonst ""."""
    k = schluessel(value)
    if not k:
        return ""
    for stufe, praefixe in (
        ("oberste", ("oberste",)),
        ("obere", ("obere", "oberbehoerde", "landesoberbehoerde", "bundesoberbehoerde")),
        ("mittlere", ("mittel", "bezirksregierung", "regierungspraesidium")),
        ("untere", ("untere", "unterbehoerde")),
    ):
        if k.startswith(praefixe):
            return stufe
    return ""


def traeger_von(doc: OrgDocument) -> str:
    """Traeger des Dokuments: Angabe an der Hauptorganisation (bzw. der ersten Wurzel mit
    Angabe); "" wenn keine. Ein Dokument beschreibt eine Organisation (Abschnitt 6.1)."""
    roots = sorted(doc.organisations, key=lambda r: not r.is_main)
    for root in roots:
        t = norm_traeger(root.carrier)
        if t:
            return t
    return ""


_ABTEILUNGS_LISTE = re.compile(r"Abteilung(?:en)?\s+(.+)$", re.IGNORECASE)


def abgeleitete_betreuung(doc: OrgDocument) -> list[tuple[str, str]]:
    """Zustaendigkeiten, die nur im Namen einer Leitungsfunktion stehen (Abschnitt 7), z. B.
    "Parlamentarische Staatssekretaerin (Abteilungen DS, DI und DW)" -> (PStS, Abteilung DS) ...
    Treffer nur ueber das Kuerzel (alt_name) einer Einheit mit Ebene Abteilung."""
    by_code: dict[str, str] = {}
    for u in doc.iter_units():
        if u.alt_name and schluessel(u.type).endswith("abteilung") and not schluessel(u.type).startswith("unter"):
            by_code.setdefault(u.alt_name.strip(), u.id)
    out: list[tuple[str, str]] = []
    for u in doc.iter_units():
        if kategorie(u) != "leitungsfunktion":
            continue
        m = _ABTEILUNGS_LISTE.search(u.name.replace("(", " ").replace(")", " ").strip())
        if not m:
            continue
        teile = re.split(r",|/|\bund\b|&", m.group(1))
        for teil in teile:
            code = teil.strip()
            target = by_code.get(code)
            if target and target != u.id:
                out.append((u.id, target))
    return out
