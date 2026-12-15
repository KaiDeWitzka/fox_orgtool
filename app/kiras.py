"""Export im Format von KIRAS (BMUV-Datenlabor) (D-85).

KIRAS erwartet einen Geschaeftsverteilungsplan als flache Liste von Einheiten, an denen Abteilung
und Unterabteilung als Text haengen (``directorate_general_*`` bzw. ``directorate_*``). Im Tool
stehen diese Angaben nur im Organigramm; der Export berechnet sie aus der Hierarchie (Ebenen nach
``rank_map``, D-30/D-54). Die Exportdatei ist ein Schnappschuss, deshalb stehen die Namen dort als
Kopie. Uebernommen ist nur das Format, kein Code von KIRAS.
"""

import datetime as dt
import json
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from .colors import RANK_ABTEILUNG, RANK_UNTERABTEILUNG, type_rank
from .models import Gvpl, OrgDocument, Subtask, Task, Unit
from .orgmodell import schluessel, traeger_von


@dataclass
class KirasInfo:
    """Was beim Export wegfaellt oder angepasst wird (fuer Oberflaeche, API und Tests)."""

    units: int = 0
    tasks: int = 0
    orphans: int = 0  # Aufgaben, deren Einheit im Organigramm fehlt (nicht exportiert)
    renamed: list[str] = field(default_factory=list)  # gleichnamige Einheiten mit Zusatz


def _task(t: Task) -> dict[str, Any]:
    # KIRAS liest Teilaufgaben nur, wenn die Liste nicht None ist, und laesst eine Aufgabe mit
    # leerer Liste dann ganz aus. Ohne Teilaufgaben steht deshalb null statt [].
    subs = [{"description": s.description} for s in t.subtasks]
    return {"description": t.description, "subtasks": subs or None}


def _kiras_name(u: Unit, names: Counter[str], pairs: Counter[tuple[str, str]]) -> str:
    name = u.name or u.id
    if names[name] < 2:
        return name
    extra = u.alt_name if u.alt_name and pairs[(name, u.alt_name)] == 1 else u.id
    return f"{name} ({extra})"


def _level_unit(chain: list[Unit], carrier: str, rank: int) -> Unit | None:
    """Einheit der Ebene ``rank`` fuer die Einheit ``chain[0]``: zuerst die naechste uebergeordnete,
    sonst die Einheit selbst (eine Abteilung oder Unterabteilung mit eigenen Aufgaben), ausser einem
    kommunalen Sachgebiet ohne Untereinheiten (Advisor W40/W41: sonst geht beim Rundlauf eine
    Ebene ohne Aufgaben darunter verloren). Es zaehlt nur der Typ bzw.
    das Ebenen-Label (``type_rank``), nicht die abgeleitete Ebene: Staebe, Projektgruppen, Bueros
    oder Einheiten ohne Typ sind keine Abteilung. In der Kommune hat das Sachgebiet denselben Rang wie
    die Abteilung; als unterste Einheit ohne Untereinheiten nennt es sich deshalb nie selbst."""
    for u in chain[1:]:
        if type_rank(u, carrier) == rank:
            return u
    me = chain[0]
    if type_rank(me, carrier) == rank and (me.children or not _ist_sachgebiet(me)):
        return me
    return None


def _ist_sachgebiet(u: Unit) -> bool:
    """Kommunales Sachgebiet: hat den Rang der Abteilung, ist aber die unterste Arbeitseinheit."""
    return "sachgebiet" in (schluessel(u.level_label), schluessel(u.type))


def kiras_data(doc: OrgDocument, exported: dt.datetime | None = None) -> tuple[dict[str, Any], KirasInfo]:
    """Daten im KIRAS-Format und die Angaben dazu. Exportiert werden alle Einheiten in der
    Reihenfolge des Organigramms (D-94); Einheiten ohne Aufgaben stehen mit ``tasks: null`` darin.
    KIRAS laesst solche Einheiten beim Abgleich aus; eine leere Liste ``[]`` braeche dort die
    Aehnlichkeitsrechnung (leeres Array), deshalb null."""
    info = KirasInfo()
    tasks = doc.gvpl.tasks if doc.gvpl is not None else []
    by_unit: dict[str, list[Task]] = {}
    known = {u.id for u in doc.iter_units()}
    for t in tasks:
        if t.unit in known:
            by_unit.setdefault(t.unit, []).append(t)
        else:
            info.orphans += 1
    carrier = traeger_von(doc)
    parents = doc.parent_map()
    units = {u.id: u for u in doc.iter_units()}
    roots = [r for r in doc.organisations if r.is_main] or doc.organisations[:1]
    main = roots[0] if roots else None
    # KIRAS fuehrt Einheiten ueber den Namen: gleichnamige Einheiten bekommen alle einen Zusatz,
    # das Kuerzel, wenn es unter ihnen eindeutig ist, sonst die ID
    # Zusaetze nur unter Einheiten mit Aufgaben: KIRAS laesst Einheiten mit ``tasks: null`` beim
    # Abgleich aus, gleiche Namen stoeren dort nicht. Ein Zusatz an einer Ebene oder der Wurzel
    # liesse sie beim Import doppelt entstehen (Advisor W48).
    chosen = [u for u in doc.iter_units() if by_unit.get(u.id)]
    names = Counter(u.name or u.id for u in chosen)
    pairs = Counter((u.name or u.id, u.alt_name) for u in chosen)
    # unveraenderte Namen zuerst belegen, damit ein Zusatz nie einen echten Namen trifft (auch
    # nicht den einer Einheit ohne Aufgaben)
    taken: set[str] = set()
    reserved = {u.name or u.id for u in doc.iter_units() if names[u.name or u.id] < 2}
    out_units: list[dict[str, Any]] = []
    for u in doc.iter_units():
        mine = by_unit.get(u.id, [])
        chain = [u]
        while chain[-1].id in parents:
            chain.append(units[parents[chain[-1].id]])
        general = _level_unit(chain, carrier, RANK_ABTEILUNG)
        directorate = _level_unit(chain, carrier, RANK_UNTERABTEILUNG)
        orig = u.name or u.id
        name = _kiras_name(u, names, pairs) if mine else orig
        # Ein Zusatz darf weder einen schon vergebenen noch einen echten Namen treffen
        # (eine andere Einheit heisst woertlich "Grundsatz (B 1)")
        n = 0
        while mine and (name in taken or (name != orig and name in reserved)):
            n += 1
            name = f"{orig} ({u.id})" if n == 1 else f"{orig} ({u.id}-{n})"
        if mine:
            taken.add(name)
        if name != orig:
            info.renamed.append(orig)
        out_units.append(
            {
                "name": name,
                "description": u.purpose,
                "directorate_general_name": general.name if general else None,
                "directorate_general_description": (general.purpose or None) if general else None,
                "directorate_name": directorate.name if directorate else None,
                "directorate_description": (directorate.purpose or None) if directorate else None,
                "tasks": [_task(t) for t in mine] or None,
            }
        )
        info.tasks += len(mine)
    info.units = len(out_units)
    data = {
        # KIRAS fuehrt hier den Namen der Behoerde; beim Import wird er zur Wurzel (D-86)
        "name": (main.name if main else "") or doc.title or "Organigramm",
        # KIRAS nutzt das Kuerzel als Dateiname und im URL-Pfad: kein "/" (D-85)
        "abbreviation": ((main.alt_name or main.name) if main else "").replace("/", "-"),
        # D-86: Zeitstempel statt Datum, sonst ignoriert KIRAS einen zweiten Export am selben Tag
        # (Zwischenspeicher je Kuerzel und last_exported); ohne Doppelpunkte, weil KIRAS den Wert
        # in einen Dateinamen schreibt (ISO 8601, Zeit im Basisformat, UTC)
        "last_exported": (exported or dt.datetime.now(dt.UTC)).astimezone(dt.UTC).strftime("%Y-%m-%dT%H%M%SZ"),
        "units": out_units,
    }
    return data, info


def to_kiras(doc: OrgDocument, exported: dt.datetime | None = None) -> bytes:
    data, _ = kiras_data(doc, exported)
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


# --- Import (D-86) ------------------------------------------------------------------------------

KIRAS_MAX_UNITS = 5000  # Obergrenze gegen ueberlange Dateien (Grundschutz: Eingaben begrenzen)


class KirasError(ValueError):
    """Datei ist keine lesbare KIRAS-Datei; ``public`` ist eine feste, weitergebbare Meldung."""

    def __init__(self, public: str) -> None:
        super().__init__(public)
        self.public = public


def is_kiras(data: object) -> bool:
    """KIRAS-Datei erkennen: kein Organigramm (``organisations``), aber ``units`` und die
    Kopfangaben von KIRAS."""
    return (
        isinstance(data, dict)
        and "organisations" not in data
        and "units" in data
        and ("abbreviation" in data or "last_exported" in data)
    )


def _txt(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def _kiras_tasks(raw: object, where: str, notes: list[str]) -> list[Task]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        notes.append(f"GVPL: KIRAS: „tasks“ von {where} ist keine Liste und fällt weg")
        return []
    out: list[Task] = []
    for n, t in enumerate(raw, 1):
        if not isinstance(t, dict):
            notes.append(f"GVPL: KIRAS: Aufgabe {n} von {where} ist kein Objekt und fällt weg")
            continue
        subs_raw = t.get("subtasks")
        if subs_raw is not None and not isinstance(subs_raw, list):
            notes.append(f"GVPL: KIRAS: Teilaufgaben der Aufgabe {n} von {where} sind keine Liste und fallen weg")
            subs_raw = None
        subs = []
        for k, s in enumerate(subs_raw or [], 1):
            if isinstance(s, dict):
                subs.append(Subtask(description=_txt(s.get("description"))))
            else:
                notes.append(f"GVPL: KIRAS: Teilaufgabe {n}.{k} von {where} ist kein Objekt und fällt weg")
        out.append(Task(description=_txt(t.get("description")), subtasks=subs))
    return out


def _feld(d: dict[str, Any], key: str, where: str, notes: list[str]) -> str:
    """Textfeld lesen; ein anderer Typ als Text oder null wird gemeldet statt still geleert."""
    value = d.get(key)
    if value is not None and not isinstance(value, str):
        notes.append(f"GVPL: KIRAS: „{key}“ von {where} ist kein Text und bleibt leer")
        return ""
    return _txt(value)


def _beschreibung(unit: Unit, desc: str, where: str, notes: list[str]) -> None:
    """Erste nicht leere Beschreibung zaehlt; eine abweichende spaetere wird gemeldet."""
    if not desc:
        return
    if not unit.purpose:
        unit.purpose = desc
    elif desc != unit.purpose:
        notes.append(
            f"GVPL: KIRAS: {where} nennt für „{unit.name}“ eine andere Beschreibung („{desc[:60]}“), es gilt die erste"
        )


def from_kiras(data: dict[str, Any]) -> OrgDocument:
    """KIRAS-Datei als neues Organigramm mit Geschaeftsverteilungsplan. Aus den Texten
    ``directorate_general_name`` und ``directorate_name`` entstehen Abteilungen und
    Unterabteilungen, aus jeder Einheit ein Referat; jede Einheit bekommt eine neue ID. Traegt
    eine Einheit den Namen ihrer Unterabteilung bzw. Abteilung bzw. (ohne beide) der Wurzel, so
    schreibt der Export deren eigene Aufgaben: sie haengen dann an dieser Ebene. Was KIRAS nicht
    kennt (Leitung, Staebe, Posten, Personen, Beziehungen), fehlt. Hinweise in ``gvpl_issues``."""
    units_raw = data.get("units")
    if not isinstance(units_raw, list):
        raise KirasError("KIRAS-Datei: „units“ muss eine Liste sein")
    notes: list[str] = []
    if len(units_raw) > KIRAS_MAX_UNITS:
        notes.append(f"GVPL: KIRAS: mehr als {KIRAS_MAX_UNITS} Einheiten, die übrigen fallen weg")
        units_raw = units_raw[:KIRAS_MAX_UNITS]
    name = _feld(data, "name", "der Datei", notes) or "Organisation"
    root = Unit(
        id="kiras",
        name=name,
        alt_name=_feld(data, "abbreviation", "der Datei", notes),
        type="Organisation",
        is_main=True,
    )
    generals: dict[str, Unit] = {}
    directorates: dict[tuple[str, str], Unit] = {}
    tasks: list[Task] = []
    seen: set[tuple[str, str, str]] = set()

    def level(store: dict[Any, Unit], key: Any, uname: str, typ: str, parent: Unit, prefix: str) -> Unit:
        if key not in store:
            store[key] = Unit(id=f"{prefix}{len(store) + 1}", name=uname, type=typ)
            parent.children.append(store[key])
        return store[key]

    for n, u in enumerate(units_raw, 1):
        if not isinstance(u, dict):
            notes.append(f"GVPL: KIRAS: Einheit {n} ist kein Objekt und fällt weg")
            continue
        where = f"Einheit {n}"
        uname = _feld(u, "name", where, notes)
        if not uname:
            notes.append(f"GVPL: KIRAS: Einheit {n} hat keinen Namen und fällt weg")
            continue
        where = f"„{uname[:80]}“"
        al = _feld(u, "directorate_general_name", where, notes)
        ual = _feld(u, "directorate_name", where, notes)
        parent = root
        if al:
            parent = level(generals, al, al, "Abteilung", root, "k-a")
            _beschreibung(parent, _feld(u, "directorate_general_description", where, notes), where, notes)
        if ual:
            parent = level(directorates, (al, ual), ual, "Unterabteilung", parent, "k-u")
            _beschreibung(parent, _feld(u, "directorate_description", where, notes), where, notes)
        desc = _feld(u, "description", where, notes)
        own = ual if ual else (al if al else name)
        if uname == own:
            target = parent  # eigene Aufgaben der Ebene (so schreibt sie der Export)
            _beschreibung(target, desc, where, notes)
            what = "wird mit der gleichnamigen Ebene zusammengeführt"
        else:
            target = Unit(id=f"k-r{n}", name=uname, type="Referat", purpose=desc)
            parent.children.append(target)
            what = "wird mehrfach übernommen"
        if (al, ual, uname) in seen:
            notes.append(f"GVPL: KIRAS: Einheit {where} steht mehrfach in der Datei und {what}")
        seen.add((al, ual, uname))
        for t in _kiras_tasks(u.get("tasks"), where, notes):
            tasks.append(t.model_copy(update={"unit": target.id}))
    stand = _feld(data, "last_exported", "der Datei", notes)
    return OrgDocument(
        title=name,
        version=stand,
        note=f"Aus KIRAS übernommen (Stand {stand or 'unbekannt'}); Leitung, Stäbe, Posten und Beziehungen fehlen.",
        source_format="kiras",
        organisations=[root],
        gvpl=Gvpl(title=f"Geschäftsverteilungsplan {name}", as_of=stand, tasks=tasks),
        gvpl_issues=notes,
    )
