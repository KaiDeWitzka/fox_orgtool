"""Geschaeftsverteilungsplan bearbeiten (D-90, Server; Oberflaeche folgt in der naechsten Welle).

Wie „Darstellung anpassen“ (D-73): Der neue GVPL wird geprueft, gezielt in die Quelldatei
geschrieben (JSON: nur der Block ``gvpl``; TTL: nur die GVPL-Angaben im Graphen) und als neue
Version gespeichert. Alles andere in der Datei bleibt erhalten. Anders als beim Einlesen (D-84)
wird nichts still gekuerzt oder verworfen: Eine Bearbeitung mit Fehlern wird abgelehnt.
"""

import copy
import json
from typing import Any

from rdflib import RDF, BNode, Graph, URIRef

from .models import Gvpl, OrgDocument, Subtask, Task
from .parsers import _SKIP_CLASSES, GVPL_MAX_SUBTASKS, GVPL_MAX_TASKS, GVPL_MAX_TEXT, _finish_gvpl
from .writer import BASE, ORGT, _slug, _ttl_gvpl, gvpl_to_json


class GvplEditError(ValueError):
    """Bearbeitung abgelehnt; ``public`` ist eine feste, weitergebbare Meldung."""

    def __init__(self, public: str) -> None:
        super().__init__(public)
        self.public = public


def _text(value: object, where: str) -> str:
    if not isinstance(value, str):
        raise GvplEditError(f"{where}: Text erwartet")
    t = value.strip()
    if not t:
        raise GvplEditError(f"{where}: Text fehlt")
    if len(t) > GVPL_MAX_TEXT:
        raise GvplEditError(f"{where}: länger als {GVPL_MAX_TEXT} Zeichen")
    return t


def _opt_text(value: object, where: str) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise GvplEditError(f"{where}: Text erwartet")
    if len(value.strip()) > GVPL_MAX_TEXT:
        raise GvplEditError(f"{where}: länger als {GVPL_MAX_TEXT} Zeichen")
    return value.strip()


GVPL_EDIT_MAX_ID = 200  # Advisor W45: IDs begrenzen, keine Steuerzeichen
GVPL_EDIT_MAX_ENTRIES = 20000  # Aufgaben plus Teilaufgaben; begrenzt Datei und Rechenzeit


def _opt_id(value: object, where: str) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise GvplEditError(f"{where}: ID muss Text sein")
    v = value.strip()
    if len(v) > GVPL_EDIT_MAX_ID:
        raise GvplEditError(f"{where}: ID länger als {GVPL_EDIT_MAX_ID} Zeichen")
    if any(c < " " or c == "\x7f" for c in v):
        raise GvplEditError(f"{where}: ID enthält Steuerzeichen")
    return v


def _parse_subtasks(subs_raw: object, n: int) -> list[Subtask]:
    where = f"Aufgabe {n}"
    if subs_raw is None:
        return []
    if not isinstance(subs_raw, list):
        raise GvplEditError(f"{where}: „subtasks“ muss eine Liste sein")
    if len(subs_raw) > GVPL_MAX_SUBTASKS:
        raise GvplEditError(f"{where}: mehr als {GVPL_MAX_SUBTASKS} Teilaufgaben")
    subs: list[Subtask] = []
    sub_ids: set[str] = set()
    for k, s in enumerate(subs_raw, 1):
        swhere = f"Teilaufgabe {n}.{k}"
        if not isinstance(s, dict):
            raise GvplEditError(f"{swhere}: Objekt erwartet")
        sid = _opt_id(s.get("id"), swhere)
        if sid and sid in sub_ids:
            raise GvplEditError(f"{swhere}: ID „{sid}“ ist doppelt")
        sub_ids.add(sid)
        subs.append(Subtask(id=sid, description=_text(s.get("description"), swhere)))
    return subs


def parse_edit(doc: OrgDocument, payload: object) -> tuple[Gvpl, list[str]]:
    """Body ``{"gvpl": {"title", "asOf", "tasks": [...]}}`` pruefen. Abgelehnt werden falsche
    Typen, leere Texte, ueberschrittene Grenzen, doppelte IDs und Einheiten, die es im Dokument
    nicht gibt; erlaubt bleibt nur eine Aufgabe, die schon vorher mit derselben ID an dieser
    unbekannten Einheit hing (verwaist, D-84), damit Speichern nichts verliert. Fehlende IDs
    vergibt das Tool. Rueckgabe: GVPL und Hinweise (z. B. verwaiste Aufgaben)."""
    if not isinstance(payload, dict) or not isinstance(payload.get("gvpl"), dict):
        raise GvplEditError("Body muss {gvpl: {title, asOf, tasks}} sein")
    raw = payload["gvpl"]
    tasks_raw = raw.get("tasks", [])
    if not isinstance(tasks_raw, list):
        raise GvplEditError("„tasks“ muss eine Liste sein")
    if len(tasks_raw) > GVPL_MAX_TASKS:
        raise GvplEditError(f"mehr als {GVPL_MAX_TASKS} Aufgaben")
    entries = len(tasks_raw) + sum(
        len(t["subtasks"]) for t in tasks_raw if isinstance(t, dict) and isinstance(t.get("subtasks"), list)
    )
    if entries > GVPL_EDIT_MAX_ENTRIES:
        raise GvplEditError(f"mehr als {GVPL_EDIT_MAX_ENTRIES} Einträge (Aufgaben und Teilaufgaben zusammen)")
    units = {u.id for u in doc.iter_units()}
    orphans = {(t.id, t.unit) for t in (doc.gvpl.tasks if doc.gvpl else []) if t.unit not in units}
    tasks: list[Task] = []
    task_ids: set[str] = set()
    for n, t in enumerate(tasks_raw, 1):
        where = f"Aufgabe {n}"
        if not isinstance(t, dict):
            raise GvplEditError(f"{where}: Objekt erwartet")
        tid = _opt_id(t.get("id"), where)
        if tid and tid in task_ids:
            raise GvplEditError(f"{where}: ID „{tid}“ ist doppelt")
        task_ids.add(tid)
        unit = _opt_id(t.get("unit"), where)
        if not unit:
            raise GvplEditError(f"{where}: Einheit fehlt")
        if unit not in units and (tid, unit) not in orphans:
            raise GvplEditError(f"{where}: Einheit „{unit}“ gibt es im Organigramm nicht")
        subs = _parse_subtasks(t.get("subtasks", []), n)
        tasks.append(Task(id=tid, unit=unit, description=_text(t.get("description"), where), subtasks=subs))
    gv = Gvpl(
        title=_opt_text(raw.get("title"), "Titel"),
        as_of=_opt_text(raw.get("asOf", raw.get("as_of")), "Stand"),
        tasks=tasks,
    )
    # Fehlende IDs und Hinweise wie beim Einlesen (D-84); geprueft ist schon alles andere
    probe = doc.model_copy(update={"gvpl": gv, "gvpl_issues": []})
    probe = _finish_gvpl(probe)
    return probe.gvpl or gv, list(probe.gvpl_issues)


def apply_raw(fmt: str, raw: bytes, gv: Gvpl, doc: OrgDocument) -> bytes:
    """Neuen GVPL in die Quelldatei schreiben; alle anderen Angaben bleiben erhalten."""
    if fmt == "json":
        data = json.loads(raw.decode("utf-8-sig"))
        if not isinstance(data, dict):
            raise GvplEditError("Quelldatei ist kein JSON-Objekt")
        data = copy.copy(data)
        data["gvpl"] = gvpl_to_json(gv)
        return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if fmt == "ttl":
        return _apply_ttl(raw, gv, doc)
    raise GvplEditError("Geschäftsverteilungsplan bearbeiten geht nur für JSON und TTL")


_GVPL_TYPES = {"Geschaeftsverteilungsplan", "Aufgabe", "Teilaufgabe"}
_STRUKTUR = {*_SKIP_CLASSES, "Post", "Membership"}  # wie parsers: Einheiten, Organogramm, Posten


def _local(node: object) -> str:
    s = str(node)
    return s.rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def _gvpl_nodes(g: Graph) -> tuple[set[Any], URIRef | None]:
    """Alle Knoten des bisherigen GVPL so, wie der Parser sie liest (Advisor W45): Plaene ueber
    den Typ, von dort Aufgaben und Teilaufgaben ueber ``aufgabe``/``teilaufgabe`` (auch ohne Typ),
    dazu getypte Aufgaben/Teilaufgaben und alle Blank Nodes darunter. Rueckgabe: Knoten und der
    bisherige Ort des Plans (erste URI), damit er erhalten bleibt."""
    todo = [s for s, o in g.subject_objects(RDF.type) if _local(o) in _GVPL_TYPES]
    plan = next(
        (
            s
            for s, o in g.subject_objects(RDF.type)
            if _local(o) == "Geschaeftsverteilungsplan" and isinstance(s, URIRef)
        ),
        None,
    )

    def fremd(node: Any) -> bool:
        """Strukturknoten (Einheit, Organisation, Posten, Organogramm) gehoeren nie zum GVPL und
        werden nie gesammelt (Advisor W45: sonst ging eine Einheit verloren). Andere Zusatztypen
        schuetzen nicht, sonst bliebe der Text einer Aufgabe mit z. B. skos:Concept stehen."""
        return any(_local(o) in _STRUKTUR for o in g.objects(node, RDF.type))

    seen: set[Any] = set()
    while todo:
        n = todo.pop()
        if n in seen or fremd(n):
            continue
        seen.add(n)
        for p, o in g.predicate_objects(n):
            if _local(p) in ("aufgabe", "teilaufgabe") or isinstance(o, BNode):
                todo.append(o)
    return seen, plan


def _apply_ttl(raw: bytes, gv: Gvpl, doc: OrgDocument) -> bytes:
    g = Graph()
    g.parse(data=raw.decode("utf-8-sig"), format="turtle")
    if "orgt" not in {p for p, _ns in g.namespaces()}:
        g.bind("orgt", ORGT)
    old, plan = _gvpl_nodes(g)
    for node in old:  # samt Verweisen darauf, damit kein alter Text in der Datei bleibt
        for t in list(g.triples((node, None, None))):
            g.remove(t)
        for t in list(g.triples((None, None, node))):
            g.remove(t)
    base = BASE + _slug(doc.title or "organigramm") + "/"
    by_id: dict[str, URIRef] = {}
    for u in doc.iter_units():  # erste Fundstelle wie find (D-88)
        if u.uri:
            by_id.setdefault(u.id, URIRef(u.uri))
    _ttl_gvpl(g, gv, by_id, base, plan)
    return g.serialize(format="turtle").encode("utf-8")
