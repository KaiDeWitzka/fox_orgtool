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
from .models import OrgDocument, Task, Unit
from .orgmodell import traeger_von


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
    sonst die Einheit selbst, aber nur, wenn sie Untereinheiten hat (sie ist dann selbst die
    Gliederungsebene, z. B. eine Unterabteilung mit eigenen Aufgaben). Es zaehlt nur der Typ bzw.
    das Ebenen-Label (``type_rank``), nicht die abgeleitete Ebene: Staebe, Projektgruppen, Bueros
    oder Einheiten ohne Typ sind keine Abteilung. In der Kommune hat das Sachgebiet denselben Rang wie
    die Abteilung; als unterste Einheit ohne Untereinheiten nennt es sich deshalb nie selbst."""
    for u in chain[1:]:
        if type_rank(u, carrier) == rank:
            return u
    me = chain[0]
    if me.children and type_rank(me, carrier) == rank:
        return me
    return None


def kiras_data(doc: OrgDocument, exported: dt.date | None = None) -> tuple[dict[str, Any], KirasInfo]:
    """Daten im KIRAS-Format und die Angaben dazu. Exportiert werden alle Einheiten mit mindestens
    einer Aufgabe, in der Reihenfolge des Organigramms."""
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
    chosen = [u for u in doc.iter_units() if by_unit.get(u.id)]
    names = Counter(u.name or u.id for u in chosen)
    pairs = Counter((u.name or u.id, u.alt_name) for u in chosen)
    # unveraenderte Namen zuerst belegen, damit ein Zusatz nie einen echten Namen trifft
    taken: set[str] = set()
    reserved = {u.name or u.id for u in chosen if names[u.name or u.id] == 1}
    out_units: list[dict[str, Any]] = []
    for u in doc.iter_units():
        mine = by_unit.get(u.id)
        if not mine:
            continue
        chain = [u]
        while chain[-1].id in parents:
            chain.append(units[parents[chain[-1].id]])
        general = _level_unit(chain, carrier, RANK_ABTEILUNG)
        directorate = _level_unit(chain, carrier, RANK_UNTERABTEILUNG)
        orig = u.name or u.id
        name = _kiras_name(u, names, pairs)
        # Ein Zusatz darf weder einen schon vergebenen noch einen echten Namen treffen
        # (eine andere Einheit heisst woertlich "Grundsatz (B 1)")
        n = 0
        while name in taken or (name != orig and name in reserved):
            n += 1
            name = f"{orig} ({u.id})" if n == 1 else f"{orig} ({u.id}-{n})"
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
                "tasks": [_task(t) for t in mine],
            }
        )
        info.tasks += len(mine)
    info.units = len(out_units)
    data = {
        "name": doc.title or (main.name if main else "Organigramm"),
        # KIRAS nutzt das Kuerzel als Dateiname und im URL-Pfad: kein "/" (D-85)
        "abbreviation": ((main.alt_name or main.name) if main else "").replace("/", "-"),
        "last_exported": (exported or dt.datetime.now(dt.UTC).date()).isoformat(),  # wie db.py: UTC
        "units": out_units,
    }
    return data, info


def to_kiras(doc: OrgDocument, exported: dt.date | None = None) -> bytes:
    data, _ = kiras_data(doc, exported)
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
