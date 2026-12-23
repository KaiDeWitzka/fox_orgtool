"""Assistent "Daten -> Orga" (W15, UC 11).

Baut aus den Antworten des Schritt-Dialogs im Tab "Erstellen" ein Organigramm. Die
vorgeschlagenen Ebenen, Typen und Leitungsrollen folgen dem Organisationsmodell
(docs/08-organisationsmodell.md, D-52/D-54). Was der Nutzer nicht eintraegt, wird nicht ergaenzt
(Regel "nie raten", Abschnitt 8); Personendaten nur, wenn er sie selbst eingibt (6.3).

Geprueft wird serverseitig, nicht nur im Browser: Pflichtangaben, kontrollierte Werte (Traeger,
Behoerdenstufe, Status), eindeutige Schluessel, vorhandene Eltern, keine Zyklen, Laengen.
"""

import re
from typing import Any

from .models import STATUS_WERTE, Matrix, MatrixCell, OrgDocument, Position, Unit
from .orgart import MAX_EBENEN, pruefe_ebenen
from .orgmodell import BEHOERDENSTUFEN, TRAEGER
from .parsers import ParseError

MAX_UNITS = 2000
MAX_POSITIONS = 50  # je Einheit
MAX_TEXT = 300  # Zeichen je Feld
_KEY = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_AGS = re.compile(r"^\d{8}$|^\d{12}$")
_URL = re.compile(r"^https?://\S+$")
CONTACT_KEYS = ("email", "tel", "url")


class WizardError(ParseError):
    """Eingabe des Assistenten ist unvollstaendig oder widerspruechlich (Meldung fuer die UI)."""


# Sondertypen (Organisationsmodell 6.2): duerfen an jeder Einheit haengen, legen keine Ebene fest.
_SONDERTYPEN: list[dict[str, str]] = [
    {"type": "Stabsstelle", "role": "Leitung"},
    {"type": "Projektgruppe", "role": "Leitung der Organisationseinheit"},
    {"type": "Arbeitsgruppe", "role": "Leitung der Organisationseinheit"},
    {"type": "Sonderaufgabe", "role": "Leitung der Organisationseinheit"},
    {"type": "Beauftragte", "role": ""},
    {"type": "Beratungsgremium", "role": "Vorsitz"},
    {"type": "Personalrat", "role": "Vorsitz"},
    {"type": "Betriebsrat", "role": "Vorsitz"},
]

# Ebenen je Traeger. "types": erlaubte Bezeichnungen (erste = Vorschlag), "role": vorgeschlagene
# Leitungsrolle, "label": Ebenen-Label (Synonyme wie Fachbereich = Amt, Organisationsmodell 6.1),
# "optional": darf im Schritt "Ebenen" abgewaehlt werden, "preset": vorab angehakt.
_BUND_LAND: list[dict[str, Any]] = [
    {
        "id": "leitungsfunktion",
        "label": "Leitungsfunktion",
        "types": ["Staatssekretär", "Parlamentarischer Staatssekretär", "Parlamentarische Staatssekretärin"],
        "role": "Staatssekretär:in",
        "optional": True,
        "preset": True,
    },
    {
        "id": "abteilung",
        "label": "Abteilung",
        "types": ["Abteilung"],
        "role": "Abteilungsleitung",
        "optional": False,
        "preset": True,
    },
    {
        "id": "unterabteilung",
        "label": "Unterabteilung",
        "types": ["Unterabteilung", "Referatsgruppe", "Gruppe"],
        "role": "Unterabteilungsleitung",
        "optional": True,
        "preset": False,  # nur bei sachlicher Notwendigkeit (Organisationsmodell 4)
    },
    {
        "id": "referat",
        "label": "Referat",
        "types": ["Referat"],
        "role": "Referatsleitung",
        "optional": False,
        "preset": True,
    },
]

VORLAGEN: dict[str, dict[str, Any]] = {
    "bund": {
        "root_types": ["Bundesministerium", "Bundesbehörde", "Bundeskanzleramt"],
        "root_role": "Bundesminister:in",
        "authority_levels": True,
        "levels": _BUND_LAND,
    },
    "land": {
        "root_types": ["Ministerium", "Landesbehörde", "Staatskanzlei"],
        "root_role": "Minister:in",
        "authority_levels": True,
        "levels": _BUND_LAND,
    },
    "kommune": {
        "root_types": ["Stadtverwaltung", "Gemeindeverwaltung", "Kreisverwaltung"],
        "root_role": "Oberbürgermeister:in",
        "authority_levels": False,
        "levels": [
            {
                "id": "dezernat",
                "label": "Dezernat",
                "types": ["Dezernat"],
                "role": "Beigeordnete:r",
                "optional": True,
                "preset": True,
            },
            {
                "id": "amt",
                "label": "Amt",
                "types": ["Amt", "Fachbereich"],
                "role": "Amtsleitung",
                "optional": False,
                "preset": True,
            },
            {
                "id": "sachgebiet",
                "label": "Sachgebiet",
                "types": ["Abteilung", "Sachgebiet", "Fachdienst"],
                "role": "Abteilungsleitung",
                "optional": True,
                "preset": True,
            },
        ],
    },
    "mittelbar": {
        "root_types": ["Anstalt des öffentlichen Rechts", "Körperschaft des öffentlichen Rechts", "Stiftung"],
        "root_role": "Präsident:in",
        "authority_levels": False,
        "levels": [
            {
                "id": "abteilung",
                "label": "Abteilung",
                "types": ["Abteilung", "Bereich"],
                "role": "Abteilungsleitung",
                "optional": False,
                "preset": True,
            },
            {
                "id": "referat",
                "label": "Referat",
                "types": ["Referat", "Team"],
                "role": "Referatsleitung",
                "optional": True,
                "preset": True,
            },
        ],
    },
}


# D-117: Vorlagen je Organisationsart ausserhalb der Verwaltung (kein Traeger, keine Behoerdenstufe).
# Die Typen passen zu den Ebenen-Tabellen in app/colors.py.
ART_VORLAGEN: dict[str, dict[str, Any]] = {
    "unternehmen": {
        "root_types": ["Unternehmen", "GmbH", "AG", "Konzern"],
        "root_role": "Geschäftsführung",
        "authority_levels": False,
        "levels": [
            {
                "id": "bereich",
                "label": "Bereich",
                "types": ["Bereich", "Geschäftsbereich", "Ressort"],
                "role": "Bereichsleitung",
                "optional": True,
                "preset": True,
            },
            {
                "id": "abteilung",
                "label": "Abteilung",
                "types": ["Abteilung"],
                "role": "Abteilungsleitung",
                "optional": False,
                "preset": True,
            },
            {
                "id": "team",
                "label": "Team",
                "types": ["Team", "Gruppe"],
                "role": "Teamleitung",
                "optional": True,
                "preset": True,
            },
        ],
    },
    "bildung": {
        "root_types": ["Volkshochschule", "Schule", "Hochschule", "Akademie"],
        "root_role": "Leitung",
        "authority_levels": False,
        "levels": [
            {
                "id": "fachbereich",
                "label": "Fachbereich",
                "types": ["Fachbereich", "Fakultät"],
                "role": "Fachbereichsleitung",
                "optional": False,
                "preset": True,
            },
            {
                "id": "programmbereich",
                "label": "Programmbereich",
                "types": ["Programmbereich", "Institut"],
                "role": "Programmbereichsleitung",
                "optional": True,
                "preset": True,
            },
            {
                "id": "team",
                "label": "Team",
                "types": ["Team", "Lehrstuhl"],
                "role": "Teamleitung",
                "optional": True,
                "preset": False,
            },
        ],
    },
    # D-118 (W71): Ebenen benennt die Organisation selbst; "beispiel" fuellt den Schritt "Ebenen" vor (Verein)
    "eigene": {
        "root_types": ["Verein", "Verband", "Stiftung", "Organisation"],
        "root_role": "Vorstand",
        "authority_levels": False,
        "frei": True,
        "beispiel": ["Ressort", "Arbeitskreis"],
        "max_levels": MAX_EBENEN,
        "levels": [],
    },
}


def vorlagen() -> dict[str, Any]:
    """Vorschlaege fuer die UI: Ebenen je Traeger, Sondertypen, kontrollierte Werte."""
    return {
        "carriers": list(TRAEGER),
        "authority_levels": list(BEHOERDENSTUFEN),
        "status": list(STATUS_WERTE),
        "special": _SONDERTYPEN,
        "templates": {**VORLAGEN, **ART_VORLAGEN},
    }


def _text(raw: Any, field: str, *, required: bool = False) -> str:
    if raw is None:
        raw = ""
    if not isinstance(raw, (str, int, float)):
        raise WizardError(f"{field}: Text erwartet")
    value = " ".join(str(raw).split())
    if required and not value:
        raise WizardError(f"{field} fehlt")
    if len(value) > MAX_TEXT:
        raise WizardError(f"{field} ist zu lang (höchstens {MAX_TEXT} Zeichen)")
    return value


def valid_email(value: str) -> bool:
    """Einfache Form name@domain.tld, linear geprueft (keine Regex: CodeQL py/polynomial-redos)."""
    if any(c.isspace() for c in value) or value.count("@") != 1:
        return False
    local, domain = value.split("@")
    labels = domain.split(".")
    return bool(local) and len(labels) >= 2 and all(labels)


def _contact(raw: Any, name: str) -> tuple[dict[str, object], dict[str, object]]:
    data = raw if isinstance(raw, dict) else {}
    contact: dict[str, object] = {}
    for key in CONTACT_KEYS:
        value = _text(data.get(key), f"Kontakt ({key}) bei „{name}“")
        if not value:
            continue
        if key == "email" and not valid_email(value):
            raise WizardError(f"E-Mail bei „{name}“ ist ungültig")
        if key == "url" and not _URL.match(value):
            raise WizardError(f"Webadresse bei „{name}“ muss mit http:// oder https:// beginnen")
        contact[key] = value
    adr = _text(data.get("adr"), f"Anschrift bei „{name}“")
    return contact, ({"adr": adr} if adr else {})


def _positions(raw: Any, name: str) -> list[Position]:
    items = raw if isinstance(raw, list) else []
    if len(items) > MAX_POSITIONS:
        raise WizardError(f"zu viele Posten bei „{name}“ (höchstens {MAX_POSITIONS})")
    out = []
    for p in items:
        if not isinstance(p, dict):
            continue
        role = _text(p.get("role"), f"Rolle bei „{name}“")
        person = _text(p.get("person"), f"Person bei „{name}“")
        status = _text(p.get("status"), f"Status bei „{name}“")
        if status and status not in STATUS_WERTE:
            raise WizardError(f"Status bei „{name}“ muss besetzt, unbesetzt oder vertreten sein")
        deputy = _text(p.get("deputy"), f"Vertretung bei „{name}“")
        remark = _text(p.get("remark"), f"Bemerkung bei „{name}“")
        if not role:
            if person or status or deputy or remark:
                raise WizardError(f"ein Posten bei „{name}“ hat Angaben, aber keine Rolle")
            continue  # leere Zeile
        out.append(Position(role=role, status=status, person_name=person, deputy=deputy, remark=remark))
    return out


def _org_unit(raw: Any) -> Unit:
    org = raw if isinstance(raw, dict) else {}
    name = _text(org.get("name"), "Name der Organisation", required=True)
    vorlage = _text(org.get("vorlage"), "Vorlage").lower()
    if vorlage:
        return _art_org_unit(org, name, vorlage)
    carrier = _text(org.get("carrier"), "Träger", required=True).lower()
    if carrier not in TRAEGER:
        raise WizardError("Träger muss Bund, Land, Kommune oder mittelbar sein")
    level = _text(org.get("authority_level"), "Behördenstufe").lower()
    if level and level not in BEHOERDENSTUFEN:
        raise WizardError("Behördenstufe muss oberste, obere, mittlere oder untere sein")
    if level and not VORLAGEN[carrier]["authority_levels"]:
        raise WizardError("eine Behördenstufe gibt es nur bei Bund und Land")
    ags = _text(org.get("ags"), "Gemeindeschlüssel")
    if ags and (carrier != "kommune" or not _AGS.match(ags)):
        raise WizardError("Gemeindeschlüssel: 8 oder 12 Ziffern, nur bei einer Kommune")
    contact, address = _contact(org.get("contact"), name)
    return Unit(
        id="org",
        name=name,
        alt_name=_text(org.get("alt_name"), "Kürzel der Organisation"),
        type=_text(org.get("type"), "Art der Organisation") or VORLAGEN[carrier]["root_types"][0],
        is_main=True,
        carrier=carrier,
        authority_level=level,
        federal_state=_text(org.get("federal_state"), "Bundesland"),
        ags=ags,
        legal_form=_text(org.get("legal_form"), "Rechtsform"),
        purpose=_text(org.get("purpose"), "Aufgabe"),
        contact=contact,
        address=address,
        positions=_positions(org.get("positions"), name),
    )


def _art_org_unit(org: dict[str, Any], name: str, vorlage: str) -> Unit:
    """D-117: Organisation nach einer Vorlage der Organisationsart; Angaben der Verwaltung
    (Traeger, Behoerdenstufe, Bundesland, Gemeindeschluessel) gibt es dort nicht."""
    if vorlage not in ART_VORLAGEN:
        raise WizardError("Vorlage muss Unternehmen, Bildung oder eigene Organisation sein")
    for feld, text in (
        ("carrier", "Träger"),
        ("authority_level", "Behördenstufe"),
        ("federal_state", "Bundesland"),
        ("ags", "Gemeindeschlüssel"),
    ):
        if _text(org.get(feld), text):
            raise WizardError(f"{text} gibt es nur in der Verwaltung")
    contact, address = _contact(org.get("contact"), name)
    return Unit(
        id="org",
        name=name,
        alt_name=_text(org.get("alt_name"), "Kürzel der Organisation"),
        type=_text(org.get("type"), "Art der Organisation") or ART_VORLAGEN[vorlage]["root_types"][0],
        is_main=True,
        legal_form=_text(org.get("legal_form"), "Rechtsform"),
        purpose=_text(org.get("purpose"), "Aufgabe"),
        contact=contact,
        address=address,
        positions=_positions(org.get("positions"), name),
    )


def _units(raw: Any) -> tuple[list[str], dict[str, Unit], dict[str, str]]:
    items = [u for u in (raw if isinstance(raw, list) else []) if isinstance(u, dict)]
    if len(items) > MAX_UNITS:
        raise WizardError(f"zu viele Einheiten (höchstens {MAX_UNITS})")
    keys: list[str] = []
    nodes: dict[str, Unit] = {}
    parent_of: dict[str, str] = {}
    for u in items:
        key = str(u.get("key") or "")
        if not _KEY.match(key) or key == "org":
            raise WizardError("jede Einheit braucht einen gültigen Schlüssel")
        if key in nodes:
            raise WizardError(f"Schlüssel doppelt: {key}")
        name = _text(u.get("name"), "Name einer Einheit", required=True)
        utype = _text(u.get("type"), f"Typ bei „{name}“", required=True)
        contact, address = _contact(u.get("contact"), name)
        nodes[key] = Unit(
            id=key,
            name=name,
            alt_name=_text(u.get("alt_name"), f"Kürzel bei „{name}“"),
            type=utype,
            level_label=_text(u.get("level_label"), f"Ebene bei „{name}“"),
            purpose=_text(u.get("purpose"), f"Aufgabe bei „{name}“"),
            contact=contact,
            address=address,
            positions=_positions(u.get("positions"), name),
        )
        keys.append(key)
        parent_of[key] = str(u.get("parent") or "org")
    return keys, nodes, parent_of


def _matrix_keys(payload: dict[str, Any], field: str, label: str, keys: list[str]) -> list[str]:
    raw = payload.get(field)
    items = [x.strip() for x in (raw if isinstance(raw, list) else str(raw or "").split(",")) if x.strip()]
    if not items:
        raise WizardError(f"{label} der Matrix fehlt")
    for k in items:
        if k != "org" and k not in keys:
            raise WizardError(f"{label} „{k}“ ist keine bekannte Einheit")
        if not _KEY.match(k):
            raise WizardError(f"{label} „{k}“ ist kein gueltiger Schluessel")
    if len(set(items)) != len(items):
        raise WizardError(f"{label} der Matrix doppelt vergeben")
    return items


def _matrix(payload: dict[str, Any], keys: list[str]) -> Matrix | None:
    """W33/D-78: Matrix-Raster aus den Assistenten-Antworten (nur wenn Schritt 1 "ja"); Zellen mit
    Aufgaben seit W38 (D-83)."""
    if not payload.get("matrix"):
        return None
    owner = str(payload.get("matrix_owner") or "org")
    if owner != "org" and owner not in keys:
        raise WizardError("verantwortliche Einheit der Matrix fehlt")
    rows = _matrix_keys(payload, "matrix_rows", "Zeilen", keys)
    columns = _matrix_keys(payload, "matrix_columns", "Spalten", keys)
    return Matrix(
        title=_text(payload.get("matrix_title"), "Matrix-Titel"),
        owner=owner,
        rows=rows,
        columns=columns,
        cells=_matrix_cells(payload.get("matrix_cells"), rows, columns),
    )


def _matrix_cells(raw: Any, rows: list[str], columns: list[str]) -> list[MatrixCell]:
    """D-83 (W38): Aufgaben je Zelle (Text und verantwortliche Person); leere Zellen fallen weg."""
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise WizardError("Zellen der Matrix muessen eine Liste sein")
    out: list[MatrixCell] = []
    seen: set[tuple[str, str]] = set()
    for c in raw:
        if not isinstance(c, dict):
            raise WizardError("Zelle der Matrix ist ungueltig")
        row, col = str(c.get("row") or ""), str(c.get("column") or "")
        if row not in rows or col not in columns:
            raise WizardError(f"Zelle ({row}, {col}) liegt nicht im Raster")
        if (row, col) in seen:
            raise WizardError(f"Zelle ({row}, {col}) ist doppelt angegeben")
        seen.add((row, col))
        label = _text(c.get("label"), "Aufgabe in der Zelle")
        responsible = _text(c.get("responsible"), "Verantwortliche Person in der Zelle")
        if label or responsible:
            out.append(MatrixCell(row=row, column=col, label=label, responsible=responsible))
    return out


def _ebenen(payload: dict[str, Any]) -> list[str]:
    """D-118: eigene Ebenen nur bei der Vorlage "eigene"; hier streng (der Assistent korrigiert nichts still)."""
    roh = payload.get("org")
    org: dict[str, Any] = roh if isinstance(roh, dict) else {}
    raw = payload.get("levels")
    if str(org.get("vorlage") or "").lower() != "eigene":
        if raw:
            raise WizardError("eigene Ebenen gibt es nur bei der eigenen Organisation")
        return []
    levels, issues = pruefe_ebenen(raw if raw is not None else [])
    if issues:
        raise WizardError(issues[0].removeprefix("Ebenen: "))
    if not levels:
        raise WizardError("mindestens eine Ebene unter der Leitung angeben")
    return levels


def build_wizard_document(payload: dict[str, Any]) -> OrgDocument:
    """Antworten des Assistenten in ein Organigramm uebersetzen; WizardError bei Fehlern."""
    root = _org_unit(payload.get("org"))
    keys, nodes, parent_of = _units(payload.get("units"))
    alt_codes: dict[str, str] = {}
    for key in keys:
        code = nodes[key].alt_name.lower()
        if code and code in alt_codes:
            raise WizardError(f"Kürzel „{nodes[key].alt_name}“ kommt doppelt vor")
        if code:
            alt_codes[code] = key
    for key in keys:
        p = parent_of[key]
        if p != "org" and p not in nodes:
            raise WizardError(f"übergeordnete Einheit von „{nodes[key].name}“ fehlt")
    for key in keys:  # Zyklen ablehnen
        seen, cur = {key}, parent_of[key]
        while cur != "org":
            if cur in seen:
                raise WizardError(f"Zyklus in der Hierarchie bei „{nodes[key].name}“")
            seen.add(cur)
            cur = parent_of[cur]
    for key in keys:
        parent = root if parent_of[key] == "org" else nodes[parent_of[key]]
        parent.children.append(nodes[key])
    title = _text(payload.get("title"), "Titel") or f"Organigramm {root.name}"
    roh = payload.get("org")
    vorlage = str(roh.get("vorlage") or "").lower() if isinstance(roh, dict) else ""
    return OrgDocument(
        levels=_ebenen(payload),
        org_art=vorlage or "verwaltung",  # D-119: gewaehlte Art reist mit der Datei
        title=title,
        version=_text(payload.get("version"), "Version"),
        note="Mit dem Assistenten erstellt (W15)",
        organisations=[root],
        matrix=_matrix(payload, keys),
    )
