"""Parser: JSON-Export und TTL/RDF (W3C ORG + bundorgs-Vokabular) -> OrgDocument.

Das JSON-Schema entspricht dem Export des Open-Source-Organigramm-Tools
(Struktur: export/document/organisations, rekursiv ueber departments + organisations).
Das TTL-Mapping nutzt org:OrganizationalUnit, org:unitOf (Eltern), org:hasUnit (Kinder),
org:hasPost / org:Post / org:role (Posten), bundorgs:positionsstatus (Status wie
"N.N."/Unbesetzt/Stellvertretung), org:purpose (Zweck) und bundorgs:contains (Wurzel).
Namespace-URIs werden ueber lokale Namen aufgeloest, damit beliebige Basis-URIs
(z. B. example.org in Testdaten) funktionieren.
"""

import json
import re
from collections import Counter
from typing import Any

from rdflib import Graph, Literal, Namespace
from rdflib.collection import Collection
from rdflib.namespace import DCTERMS, ORG, RDF, RDFS, SKOS

from .kiras import KirasError, from_kiras, is_kiras
from .models import RELATION_ARTEN, Gvpl, Matrix, MatrixCell, OrgDocument, Position, Relation, Subtask, Task, Unit
from .orgart import pruefe_art, pruefe_ebenen
from .pdfua import PdfRemediationError, pdf_title

VCARD = Namespace("http://www.w3.org/2006/vcard/ns#")


class ParseError(ValueError):
    """Parse-Fehler mit oeffentlich weitergebbarer Meldung.

    `public` enthaelt weder Dateiinhalt noch Exception-/Stacktrace-Text (CodeQL
    py/stack-trace-exposure): nur feste Texte und Integer (Zeile/Spalte).
    """

    def __init__(self, public: str) -> None:
        super().__init__(public)
        self.public = public


_JSON_EXTS = {"json", "jsonld"}
_TTL_EXTS = {"ttl", "rdf", "n3", "turtle", "txt"}

_UNIT_CLASSES = ("OrganizationalUnit", "Organization")  # Organization = Hauptorganisation (Wurzel)
_SKIP_CLASSES = {*_UNIT_CLASSES, "Organogram", "OrganizationalCollaboration", "Site"}


def _local(uri: object) -> str:
    s = str(uri)
    return s.rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def detect_format(filename: str, raw: bytes) -> str:
    """Ermittelt das Format anhand von Dateiendung und Inhalt."""
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    head = raw[:4096].lstrip()
    if ext == "pdf" or head.startswith(b"%PDF-"):  # W14/UC10: PDF-Upload (barrierefrei remediiert)
        return "pdf"
    if ext in _JSON_EXTS or head.startswith(b"{"):
        return "json"
    if ext in _TTL_EXTS and ext != "txt":
        return "ttl"
    if b"@prefix" in head or b"@base" in head:
        return "ttl"
    if ext == "txt":
        # .txt ist bei diesem Tool die uebliche Ablage fuer TTL
        try:
            json.loads(raw.decode("utf-8"))
            return "json"
        except ValueError, UnicodeDecodeError:
            return "ttl"
    try:
        json.loads(raw.decode("utf-8"))
        return "json"
    except ValueError, UnicodeDecodeError:
        return "ttl"


def parse_document(filename: str, raw: bytes) -> OrgDocument:
    """Parst eine Datei in ein OrgDocument; ParseError mit sanitizierter Meldung bei Problemen."""
    if not raw.strip():
        raise ParseError("Datei ist leer")
    fmt = detect_format(filename, raw)
    if fmt == "pdf":
        return _parse_pdf(filename, raw)
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ParseError("Datei ist kein UTF-8-Text") from None
    if fmt == "json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ParseError(f"Ungueltiges JSON (Zeile {exc.lineno}, Spalte {exc.colno})") from None
        except ValueError:
            raise ParseError("Ungueltiges JSON") from None
        if is_kiras(data):  # D-86: KIRAS-Datei wird als neues Organigramm uebernommen
            try:
                return _derive_relations(_finish_gvpl(order_document(from_kiras(data))))
            except KirasError as exc:
                raise ParseError(exc.public) from None
        if not isinstance(data, dict) or "organisations" not in data:
            raise ParseError("JSON enthaelt kein 'organisations'-Array (kein Organigramm-Export?)")
        return _derive_relations(_finish_gvpl(_finish_matrix(order_document(_parse_json(data, source_format="json")))))
    return _derive_relations(_finish_gvpl(_finish_matrix(order_document(_parse_ttl(text, source_format="ttl")))))


# --- Matrix (D-75) -----------------------------------------------------------------------------


def _finish_matrix(doc: OrgDocument) -> OrgDocument:
    """Matrix gegen das Dokument pruefen: unbekannte, mehrfach vergebene und doppelt genannte
    IDs fallen weg, ohne Zeile oder Spalte gibt es keine Matrix. Jede Korrektur landet als
    Meldung in ``doc.matrix_issues`` (D-75: Bericht und Editor zeigen sie, statt still zu
    verwerfen). Fehlt ``owner``, gilt die Elterneinheit der ersten Zeile. Unter dem Owner stehen
    im Baum erst die uebrigen Einheiten, dann Spalten, dann Zeilen, sofern keine manuelle
    Reihenfolge gesetzt ist."""
    m = doc.matrix
    if m is None:
        return doc
    issues = doc.matrix_issues
    all_ids = [u.id for u in doc.iter_units()]
    dupes = {i for i, n in Counter(all_ids).items() if n > 1}  # linear (Advisor W45)
    units = {u.id: u for u in doc.iter_units()}
    parent: dict[str, str] = {c.id: u.id for u in doc.iter_units() for c in u.children}

    def keep(ids: list[str], what: str) -> list[str]:
        # W33: dieselbe Einheit darf gleichzeitig Zeile UND Spalte sein; doppelt zaehlt nur
        # innerhalb derselben Liste (frueher wurde die Spalte verworfen, weil sie schon Zeile war)
        seen: set[str] = set()
        out = []
        for i in ids:
            if i not in units:
                issues.append(f"Matrix: {what} „{i}“ gibt es im Dokument nicht (keine Einheit mit dieser ID)")
            elif i in dupes:
                issues.append(f"Matrix: {what} „{i}“ ist nicht eindeutig, die ID ist im Dokument mehrfach vergeben")
            elif i in seen:
                issues.append(f"Matrix: „{i}“ steht mehrfach in den {what}n, nur das erste Vorkommen zählt")
            else:
                seen.add(i)
                out.append(i)
        return out

    rows, cols = keep(m.rows, "Zeile"), keep(m.columns, "Spalte")

    def by_order(ids: list[str]) -> list[str]:
        # Manuelle Reihenfolge (D-73, "Nach links/rechts") gilt auch im Raster
        return sorted(ids, key=lambda i: (units[i].sort_order is None, units[i].sort_order or 0, ids.index(i)))

    rows, cols = by_order(rows), by_order(cols)
    if not rows or not cols:
        fehlt = " und ".join(x for x, v in (("Zeile", rows), ("Spalte", cols)) if not v)
        issues.append(f"Matrix: keine gültige {fehlt}, die Ansicht „Matrix“ ist für dieses Dokument nicht verfügbar")
        doc.matrix = None
        return doc
    owner = m.owner
    if owner not in units:
        owner = parent.get(rows[0], "")
        if m.owner:
            issues.append(f"Matrix: verantwortliche Einheit „{m.owner}“ gibt es nicht, verwendet wird „{owner or '-'}“")
    cells = []
    seen: set[tuple[str, str]] = set()
    for c in m.cells:
        if (c.row, c.column) in seen:
            issues.append(f"Matrix: Zelle ({c.row}, {c.column}) ist doppelt angegeben, es gilt die erste Angabe")
        elif c.row in rows and c.column in cols:
            seen.add((c.row, c.column))
            cells.append(c)
        else:
            issues.append(f"Matrix: Zelle ({c.row}, {c.column}) liegt außerhalb der Zeilen und Spalten und fällt weg")
    doc.matrix = m.model_copy(update={"rows": rows, "columns": cols, "owner": owner, "cells": cells})
    host = units.get(owner)
    if host is not None and not any(c.sort_order is not None for c in host.children):
        rank = {uid: i for i, uid in enumerate(cols + rows)}
        host.children.sort(key=lambda c: (c.id in rank, rank.get(c.id, 0)))  # stabil: Rest bleibt sortiert
    return doc


def _json_matrix(raw: Any) -> Matrix | None:
    m = _as_dict(raw)
    if not m:
        return None

    def ids(value: Any) -> list[str]:
        return [_str(v) for v in value if _str(v)] if isinstance(value, list) else []

    cells = [
        MatrixCell(
            row=_str(c.get("row")),
            column=_str(c.get("column") or c.get("col")),
            label=_str(c.get("label")),
            responsible=_str(c.get("responsible")),
        )
        for c in (m.get("cells") or [])
        if isinstance(c, dict)
    ]
    return Matrix(
        title=_str(m.get("title")),
        owner=_str(m.get("owner")),
        rows=ids(m.get("rows")),
        columns=ids(m.get("columns")),
        cells=cells,
    )


def _ttl_matrix(g: Graph, nodes: dict[str, Unit]) -> Matrix | None:
    """``?m a orgt:Matrix; orgt:zeilen ( ... ); orgt:spalten ( ... ); orgt:verantwortlich ?u``."""
    for s in _all_subjects(g):
        if not any(_local(t) == "Matrix" for t in g.objects(s, RDF.type)):
            continue

        def lst(name: str, s: Any = s) -> list[str]:
            for p, o in g.predicate_objects(s):
                if _local(p) == name:
                    # unbekannte Ressourcen behalten ihren lokalen Namen und werden gemeldet (D-75)
                    return [nodes[str(x)].id if str(x) in nodes else _local(x) for x in Collection(g, o)]
            return []

        owner = next(
            (nodes[str(o)].id for p, o in g.predicate_objects(s) if _local(p) == "verantwortlich" and str(o) in nodes),
            "",
        )

        def ref(node: Any, name: str) -> str:
            for p, o in g.predicate_objects(node):
                if _local(p) == name:
                    return nodes[str(o)].id if str(o) in nodes else _local(o)
            return ""

        def lit(node: Any, name: str) -> str:
            return next((str(o).strip() for p, o in g.predicate_objects(node) if _local(p) == name), "")

        # D-83 (W38): orgt:zelle [ orgt:zeile ?z ; orgt:spalte ?s ; rdfs:label "..." ; orgt:zustaendig "..." ]
        cells = [
            MatrixCell(
                row=ref(c, "zeile"),
                column=ref(c, "spalte"),
                label=_label(g, c) if (c, RDFS.label, None) in g else "",
                responsible=lit(c, "zustaendig"),
            )
            for p, c in sorted(g.predicate_objects(s), key=lambda po: str(po[1]))
            if _local(p) == "zelle"
        ]
        return Matrix(title=_label(g, s), owner=owner, rows=lst("zeilen"), columns=lst("spalten"), cells=cells)
    return None


# --- Geschaeftsverteilungsplan (D-84) ----------------------------------------------------------

GVPL_MAX_TASKS = 5000  # Obergrenzen gegen ueberlange Dateien (Grundschutz: Eingaben begrenzen)
GVPL_MAX_SUBTASKS = 200
GVPL_MAX_TEXT = 2000


def _gvpl_text(value: str, where: str, issues: list[str]) -> str:
    t = value.strip()
    if len(t) > GVPL_MAX_TEXT:
        issues.append(f"GVPL: {where} ist länger als {GVPL_MAX_TEXT} Zeichen und wurde gekürzt")
        t = t[:GVPL_MAX_TEXT]
    return t


def _gvpl_unique(
    wanted: str, seen: set[str], taken: set[str], prefix: str, nxt: dict[str, int] | None = None
) -> tuple[str, bool]:
    """Eindeutige ID: ``wanted``, solange sie frei ist, sonst ``prefix<n>``. Zweiter Wert: ersetzt?
    ``nxt`` merkt je Praefix, bis wohin alles belegt ist (die Mengen wachsen nur), damit viele
    fehlende IDs linear bleiben (Advisor W45: vorher 1000 x 200 Teilaufgaben ohne ID 3,1 s)."""
    if wanted and wanted not in seen:
        seen.add(wanted)
        return wanted, False
    n = nxt.get(prefix, 0) if nxt is not None else 0
    while f"{prefix}{n + 1}" in taken or f"{prefix}{n + 1}" in seen:
        n += 1
    if nxt is not None:
        nxt[prefix] = n + 1
    new = f"{prefix}{n + 1}"
    seen.add(new)
    taken.add(new)
    return new, bool(wanted)


def _gvpl_subtasks(t: Task, n: int, tid: str, issues: list[str]) -> list[Subtask]:
    raw = t.subtasks
    if len(raw) > GVPL_MAX_SUBTASKS:
        issues.append(f"GVPL: Aufgabe {n} hat mehr als {GVPL_MAX_SUBTASKS} Teilaufgaben, die übrigen fallen weg")
        raw = raw[:GVPL_MAX_SUBTASKS]
    seen: set[str] = set()
    taken = {s.id for s in raw if s.id}
    nxt: dict[str, int] = {}
    out: list[Subtask] = []
    for k, sub in enumerate(raw, 1):
        desc = _gvpl_text(sub.description, f"Teilaufgabe {n}.{k}", issues)
        if not desc:
            issues.append(f"GVPL: Teilaufgabe {n}.{k} hat keinen Text und fällt weg")
            continue
        sid, replaced = _gvpl_unique(sub.id, seen, taken, f"{tid}.", nxt)
        if replaced:
            issues.append(f"GVPL: Teilaufgaben-ID „{sub.id}“ ist in Aufgabe {n} doppelt und wird ersetzt")
        out.append(Subtask(id=sid, description=desc))
    return out


def _finish_gvpl(doc: OrgDocument) -> OrgDocument:
    """GVPL gegen das Dokument pruefen. Aufgaben ohne Text oder ohne Einheit fallen weg; Aufgaben,
    deren Einheit im Dokument fehlt, bleiben erhalten und werden gemeldet (verwaist, z. B. nach
    einer Umorganisation), damit niemand Aufgaben still verliert. Fehlende oder doppelte IDs
    bekommen eine neue, eindeutige ID. Jede Korrektur landet in ``doc.gvpl_issues``."""
    g = doc.gvpl
    if g is None:
        return doc
    issues = doc.gvpl_issues
    all_ids = [u.id for u in doc.iter_units()]
    units = set(all_ids)
    dupes = {i for i, n in Counter(all_ids).items() if n > 1}  # linear (Advisor/Messung W45)
    raw = g.tasks
    if len(raw) > GVPL_MAX_TASKS:
        issues.append(f"GVPL: mehr als {GVPL_MAX_TASKS} Aufgaben, die übrigen {len(raw) - GVPL_MAX_TASKS} fallen weg")
        raw = raw[:GVPL_MAX_TASKS]
    seen: set[str] = set()
    taken = {t.id for t in raw if t.id}
    nxt: dict[str, int] = {}
    tasks: list[Task] = []
    for n, t in enumerate(raw, 1):
        desc = _gvpl_text(t.description, f"Aufgabe {n}", issues)
        if not desc or not t.unit:
            # kein Textzitat: ein abgeschnittener Name liesse sich nicht mehr pseudonymisieren (D-87)
            grund = "hat keinen Text" if not desc else "nennt keine Einheit"
            k = len(t.subtasks)
            mit = f" mit {k} Teilaufgabe{'' if k == 1 else 'n'}" if k else ""
            issues.append(f"GVPL: Aufgabe {n} {grund} und fällt{mit} weg")
            continue
        if t.unit not in units:
            issues.append(f"GVPL: Aufgabe {n} gehört zur Einheit „{t.unit}“, die es im Dokument nicht gibt (verwaist)")
        elif t.unit in dupes:
            issues.append(f"GVPL: Einheit „{t.unit}“ der Aufgabe {n} ist nicht eindeutig, die ID ist mehrfach vergeben")
        tid, replaced = _gvpl_unique(t.id, seen, taken, "a-", nxt)
        if replaced:
            issues.append(f"GVPL: Aufgaben-ID „{t.id}“ ist doppelt, Aufgabe {n} bekommt eine neue ID")
        tasks.append(Task(id=tid, unit=t.unit, description=desc, subtasks=_gvpl_subtasks(t, n, tid, issues)))
    doc.gvpl = g.model_copy(update={"title": g.title.strip(), "as_of": g.as_of.strip(), "tasks": tasks})
    return doc


def _json_gvpl(raw: Any, issues: list[str]) -> Gvpl | None:
    """Liest den Block ``gvpl``; Eintraege mit falschem Typ fallen weg und werden gemeldet."""
    g = _as_dict(raw)
    if not g:
        return None
    raw_tasks = g.get("tasks") or []
    if not isinstance(raw_tasks, list):
        issues.append("GVPL: „tasks“ muss eine Liste sein, die Angabe fällt weg")
        raw_tasks = []
    tasks = []
    for n, t in enumerate(raw_tasks, 1):
        if not isinstance(t, dict):
            issues.append(f"GVPL: Eintrag {n} in „tasks“ ist kein Objekt und fällt weg")
            continue
        raw_subs = t.get("subtasks") or []
        if not isinstance(raw_subs, list):
            issues.append(f"GVPL: „subtasks“ von Eintrag {n} muss eine Liste sein, die Angabe fällt weg")
            raw_subs = []
        subs = []
        for k, sub in enumerate(raw_subs, 1):
            if not isinstance(sub, dict):
                issues.append(f"GVPL: Teilaufgabe {n}.{k} ist kein Objekt und fällt weg")
                continue
            subs.append(Subtask(id=_str(sub.get("id")).strip(), description=_str(sub.get("description"))))
        tasks.append(
            Task(
                id=_str(t.get("id")).strip(),
                unit=_pick(t, "unit", "unitId").strip(),
                description=_str(t.get("description")),
                subtasks=subs,
            )
        )
    return Gvpl(title=_str(g.get("title")), as_of=_pick(g, "asOf", "stand"), tasks=tasks)


def _ttl_gvpl(g: Graph, nodes: dict[str, Unit]) -> Gvpl | None:
    """``?p a orgt:Geschaeftsverteilungsplan; orgt:aufgabe ?a`` mit ``?a orgt:einheit ?u;
    rdfs:label "..."; orgt:teilaufgabe ?t``; Reihenfolge ueber ``orgt:reihenfolge``."""

    def val(node: Any, name: str) -> Any:
        return next((o for p, o in g.predicate_objects(node) if _local(p) == name), None)

    def order(node: Any) -> tuple[int, str]:
        o = val(node, "reihenfolge")
        try:
            return (int(str(o)), str(node)) if o is not None else (1 << 30, str(node))
        except ValueError:
            return (1 << 30, str(node))

    def kids(node: Any, name: str) -> list[Any]:
        return sorted((o for p, o in g.predicate_objects(node) if _local(p) == name), key=order)

    for s in _all_subjects(g):
        if not any(_local(t) == "Geschaeftsverteilungsplan" for t in g.objects(s, RDF.type)):
            continue
        tasks = []
        for a in kids(s, "aufgabe"):
            ref = val(a, "einheit")
            if ref is not None:
                unit = nodes[str(ref)].id if str(ref) in nodes else _local(ref)
            else:
                unit = str(val(a, "einheitKennung") or "").strip()
            subs = [
                Subtask(
                    id=str(val(t, "kennung") or "").strip(),
                    description=_label(g, t) if (t, RDFS.label, None) in g else "",
                )
                for t in kids(a, "teilaufgabe")
            ]
            tasks.append(
                Task(
                    id=str(val(a, "kennung") or "").strip(),
                    unit=unit,
                    description=_label(g, a) if (a, RDFS.label, None) in g else "",
                    subtasks=subs,
                )
            )
        stand = next((str(o) for o in g.objects(s, DCTERMS.issued)), "")
        return Gvpl(title=_label(g, s) if (s, RDFS.label, None) in g else "", as_of=stand, tasks=tasks)
    return None


def _derive_relations(doc: OrgDocument) -> OrgDocument:
    """D-54: "betreut" aus dem Namen einer Leitungsfunktion ableiten, markiert als abgeleitet;
    eine gleiche explizite Angabe der Quelle hat Vorrang."""
    from .orgmodell import abgeleitete_betreuung, schluessel

    vorhanden = {(schluessel(r.kind), r.source, r.target) for r in doc.relations}
    for source, target in abgeleitete_betreuung(doc):
        if ("betreut", source, target) not in vorhanden:
            doc.relations.append(Relation(kind="betreut", source=source, target=target, origin="abgeleitet"))
    return doc


def _parse_pdf(filename: str, raw: bytes) -> OrgDocument:
    """W14/UC10: PDF als Dokument (ohne Organigramm-Parser - der PDF-Import ist W13/UC9).
    Der Titel kommt aus den PDF-Metadaten, sonst aus dem Dateinamen."""
    try:
        title = pdf_title(raw)
    except ValueError as exc:
        public = exc.public if isinstance(exc, PdfRemediationError) else "keine gueltige PDF-Datei"
        raise ParseError(public) from None
    return OrgDocument(title=title or filename, source_format="pdf")


def _natural_key(s: str) -> tuple:
    """Natuerliche Sortierung: Zahlen als Zahlen ('DS I 2' < 'DS I 10'), Text case-insensitive."""
    return tuple((0, int(p)) if p.isdigit() else (1, p.lower()) for p in re.split(r"(\d+)", s or "") if p)


def _sibling_key(u: Unit) -> tuple:
    """D-73: manuelle Reihenfolge (layout.order / orgt:reihenfolge) zuerst, dann natuerlich."""
    return (u.sort_order is None, u.sort_order or 0, _natural_key(u.alt_name or u.name or u.uri or u.id))


def _order_unit(u: Unit) -> None:
    u.children.sort(key=_sibling_key)
    u.positions.sort(key=lambda p: _natural_key(f"{p.role} {p.person_name}".strip()))
    for c in u.children:
        _order_unit(c)


def order_document(doc: OrgDocument) -> OrgDocument:
    """Einheitliche Reihenfolge wie im Ziel-PDF: Untereinheiten natuerlich nach Kurzname/Code
    (altName, z. B. 'DS I 1' < 'DS I 2' < 'DS I 10'), sonst Name/URI; Posten nach Rolle/Person;
    Hauptorganisation bleibt erste Wurzel. Wirkt fuer JSON und TTL gleich (rdflib liefert
    Subjects in beliebiger Reihenfolge — ohne Sortierung landet z. B. 'DS I 1' an 3. Stelle).

    Ausserdem: Orientierung inferieren, wenn das Quellformat keine liefert (TTL): Sind
    mindestens 75 % der Kinder Blatt-Einheiten (keine eigenen Untereinheiten), stellen wir
    'vertical' ein — dann stapeln sich alle Kinder in einer Spalte wie im Ziel-PDF (sonst
    wuerden z. B. 7 Referate + 1 Unterabteilung als Zeile + Blatt-Spalte dargestellt)."""
    for u in doc.iter_units():
        if not u.orientation and len(u.children) >= 2:
            leaves = sum(1 for c in u.children if not c.children)
            u.orientation = "vertical" if leaves / len(u.children) >= 0.75 else "horizontal"
    for root in doc.organisations:
        _order_unit(root)
    for u in doc.iter_units():  # D-54: Statustext, der Rolle/Bemerkung ist, als Bemerkung erhalten
        for p in u.positions:
            if not p.remark and p.status_is_remark:
                p.remark = p.status.strip()
    doc.organisations.sort(
        key=lambda u: (not u.is_main, u.sort_order is None, u.sort_order or 0, _natural_key(u.name or u.uri or u.id))
    )
    return doc


# --- JSON -------------------------------------------------------------------------------------


def _str(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False)


def _flat(mapping: Any) -> dict[str, object]:
    if not isinstance(mapping, dict):
        return {}
    return {
        str(k): (v if isinstance(v, (str, int, float, bool)) else json.dumps(v, ensure_ascii=False))
        for k, v in mapping.items()
    }


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _pick(raw: dict[str, Any], *keys: str) -> str:
    """Erster nicht-leerer Wert; englische Export-Schluessel zuerst, deutsche aus dem
    Organisationsmodell (docs/08) als Alias."""
    for k in keys:
        v = raw.get(k)
        if v not in (None, ""):
            return _str(v)
    return ""


def _order_value(value: Any) -> int | None:
    """Reihenfolge als ganze Zahl (Zahl oder Ziffern-Text); alles andere ignorieren."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    text = _str(value).strip()
    return int(text) if re.fullmatch(r"-?\d{1,6}", text) else None


def _json_position(raw: dict[str, Any]) -> Position:
    person = _as_dict(raw.get("person"))
    person_name = _str(person.get("name") or person.get("label") or person.get("fn"))
    person_uri = _str(person.get("uri"))
    return Position(
        uri=_str(_as_dict(raw.get("uri")).get("uri") or raw.get("uri")),
        role=_str(raw.get("positionType")),
        status=_str(raw.get("positionStatus")),
        person_name=person_name,
        person_uri=person_uri,
        deputy=_pick(raw, "deputy", "vertretung"),
        remark=_pick(raw, "remark", "bemerkung"),
    )


def _json_unit(raw: dict[str, Any], index: int, is_main: bool = False) -> Unit:
    uri = _as_dict(raw.get("uri"))
    layout = _as_dict(raw.get("layout"))
    children: list[Unit] = []
    for key in ("departments", "organisations"):
        for i, child in enumerate(raw.get(key) or []):
            if isinstance(child, dict):
                children.append(_json_unit(child, i))
    unit_id = _str(raw.get("id")) or _local(uri.get("uri", "")) or f"unit-{index}"
    return Unit(
        id=unit_id,
        name=_str(raw.get("name")),
        alt_name=_str(raw.get("altName")),
        type=_str(raw.get("type")),
        uri=_str(uri.get("uri")),
        purpose=_str(raw.get("purpose")),
        is_main=bool(raw.get("isMainOrganisation")) or is_main,
        layout_style=_str(layout.get("style")),
        bg_color=_str(layout.get("bgColor")),
        sort_order=_order_value(layout.get("order")),
        orientation=_str(raw.get("suborganizationOrientation")),
        address=_flat(raw.get("address")),
        contact=_flat(raw.get("contact")),
        positions=[_json_position(p) for p in raw.get("positions") or [] if isinstance(p, dict)],
        children=children,
        carrier=_pick(raw, "carrier", "traeger"),
        authority_level=_pick(raw, "authorityLevel", "behoerdenstufe"),
        federal_state=_pick(raw, "federalState", "bundesland"),
        ags=_pick(raw, "ags"),
        legal_form=_pick(raw, "legalForm", "rechtsform"),
        level_label=_pick(raw, "levelLabel", "ebenenLabel", "ebene"),
        kgst_code=_pick(raw, "kgstCode", "kennziffer"),
    )


def _json_relations(data: dict[str, Any]) -> list[Relation]:
    out: list[Relation] = []
    for raw in data.get("relations") or data.get("relationen") or []:
        if not isinstance(raw, dict):
            continue
        kind = _pick(raw, "type", "kind", "art")
        source = _pick(raw, "from", "source", "von")
        target = _pick(raw, "to", "target", "zu")
        if not (kind and source and target):
            continue
        out.append(
            Relation(
                kind=kind,
                source=source,
                target=target,
                origin=_pick(raw, "origin", "herkunft") or "explizit",
                source_label=_pick(raw, "fromLabel", "sourceLabel", "vonLabel"),
                target_label=_pick(raw, "toLabel", "targetLabel", "zuLabel"),
            )
        )
    return out


def _parse_json(data: dict[str, Any], source_format: str) -> OrgDocument:
    doc = _as_dict(data.get("document"))
    uri = _as_dict(doc.get("uri"))
    roots = [
        _json_unit(o, i, is_main=bool(o.get("isMainOrganisation")))  # nur die Hauptorganisation ist main
        for i, o in enumerate(data.get("organisations") or [])
        if isinstance(o, dict)
    ]
    if not roots:
        raise ParseError("JSON enthaelt keine Organisationseinheiten")
    gvpl_issues: list[str] = (
        ["GVPL: die Angabe „gvpl“ muss ein Objekt mit „tasks“ sein"]
        if "gvpl" in data and data["gvpl"] is not None and not isinstance(data["gvpl"], dict)
        else []
    )
    levels, level_issues = pruefe_ebenen(doc.get("levels"))  # D-118: eigene Ebenen
    org_art, art_issues = pruefe_art(doc.get("orgArt"))  # D-119: Organisationsart aus dem Assistenten
    return OrgDocument(
        levels=levels,
        level_issues=level_issues + art_issues,
        org_art=org_art,
        title=_str(doc.get("title")),
        version=_str(doc.get("version")),
        uri=_str(uri.get("uri")),
        creator=_str(doc.get("creator")),
        note=_str(doc.get("note")),
        paper_size=_str(doc.get("paperSize")) or "A0",
        paper_orientation=_str(doc.get("paperOrientation")) or "landscape",
        schema_version=_str(doc.get("schemaVersion")),
        source_format=source_format,
        organisations=roots,
        relations=_json_relations(data),
        matrix=_json_matrix(data.get("matrix")),
        gvpl=_json_gvpl(data.get("gvpl"), gvpl_issues),
        gvpl_issues=gvpl_issues,
        matrix_issues=(
            ["Matrix: die Angabe „matrix“ muss ein Objekt mit „rows“ und „columns“ sein"]
            if "matrix" in data and data["matrix"] is not None and not isinstance(data["matrix"], dict)
            else []
        ),
    )


# --- TTL / RDF ----------------------------------------------------------------------------------


def _label(g: Graph, s: Any) -> str:
    for pred in (RDFS.label, SKOS.prefLabel):
        de = [str(o) for o in g.objects(s, pred) if getattr(o, "language", None) == "de"]
        if de:
            return de[0]
        vals = [str(o) for o in g.objects(s, pred)]
        if vals:
            return vals[0]
    return _local(s)


def _predicate(g: Graph, s: Any, local_name: str) -> list[Any]:
    out = []
    for p, o in g.predicate_objects(s):
        if _local(p) == local_name:
            out.append(o)
    return out


def _type_label(g: Graph, unit: Any) -> str:
    for t in g.objects(unit, RDF.type):
        if _local(t) not in _SKIP_CLASSES:
            return _label(g, t)
    return ""


def _status_label(g: Graph, post: Any) -> str:
    for st in _predicate(g, post, "positionsstatus"):
        return _label(g, st)
    return ""


def _all_subjects(g: Graph) -> list[Any]:
    seen: set[str] = set()
    out = []
    for s in g.subjects():
        if str(s) not in seen:
            seen.add(str(s))
            out.append(s)
    return out


def _value(g: Graph, o: Any) -> str:
    """Literal als Text, Ressource ueber ihr Label (z. B. bundorgs:Bund -> "Bund")."""
    return str(o) if isinstance(o, Literal) else _label(g, o)


def _first(g: Graph, s: Any, *local_names: str) -> str:
    for name in local_names:
        for o in _predicate(g, s, name):
            return _value(g, o)
    return ""


def _ttl_post(g: Graph, post: Any) -> Position:
    role = ""
    for r in g.objects(post, ORG.role):
        role = _label(g, r)
        break
    person_name = ""
    person_uri = ""
    for person in g.objects(post, ORG.heldBy):
        person_name = _label(g, person)
        person_uri = str(person)
        break
    return Position(
        uri=str(post),
        role=_label(g, post) or role,
        status=_status_label(g, post),
        person_name=person_name,
        person_uri=person_uri,
        deputy=_first(g, post, "vertretung", "deputy"),
        remark=_first(g, post, "bemerkung", "remark"),
    )


def _ttl_unit(g: Graph, s: Any) -> Unit:
    key = str(s)
    posts = [_ttl_post(g, post) for post in g.objects(s, ORG.hasPost)]
    alt = next((str(a) for a in g.objects(s, SKOS.altLabel)), "")
    address: dict[str, object] = {}
    for adr in list(g.objects(s, VCARD.adr)) + list(_predicate(g, s, "address")):
        address["adr" if isinstance(adr, str) else _local(adr)] = str(adr)
    contact: dict[str, object] = {}
    for pred in (VCARD.email, VCARD.tel, VCARD.url):
        for v in g.objects(s, pred):
            contact[_local(pred)] = str(v)
    purposes = [str(o) for o in g.objects(s, ORG.purpose)]
    return Unit(
        id=_local(s),
        name=_label(g, s),
        alt_name=alt,
        type=_type_label(g, s),
        uri=key,
        is_main=any(
            _local(t) == "Organization" for t in g.objects(s, RDF.type)
        ),  # org:Organization = Hauptorganisation
        purpose="; ".join(purposes),
        address=address,
        contact=contact,
        positions=posts,
        carrier=_first(g, s, "traeger", "carrier"),
        authority_level=_first(g, s, "behoerdenstufe", "authorityLevel"),
        federal_state=_first(g, s, "bundesland", "federalState"),
        ags=_first(g, s, "ags"),
        legal_form=_first(g, s, "rechtsform", "legalForm"),
        level_label=_first(g, s, "ebenenLabel", "levelLabel"),
        kgst_code=_first(g, s, "kgstKennziffer", "kgstCode"),
        bg_color=_first(g, s, "hintergrundfarbe", "bgColor"),
        sort_order=_order_value(_first(g, s, "reihenfolge")),
    )


def _choose_parent(g: Graph, s: Any, nodes: dict[str, Unit], inverse_all: list[str]) -> str | None:
    """Elternteil aus org:unitOf, sonst aus org:hasUnit; vermerkt Widerspruch bzw. fehlende
    Elterndaten an der Einheit. None = Einheit wird Wurzel."""
    key = str(s)
    declared = [str(p) for p in g.objects(s, ORG.unitOf)]
    known = [p for p in declared if p in nodes]
    inverse = [p for p in inverse_all if p in nodes]
    if known:
        other = next((p for p in inverse if p != known[0]), "")
        if other:
            nodes[key].parent_conflict = nodes[other].id
        return known[0]
    if inverse:
        return inverse[0]
    if declared:
        nodes[key].orphan_parent = declared[0]  # fehlende Elterndaten -> Report (UC2)
    return None


def _closes_cycle(parent_of: dict[str, str], key: str, parent: str) -> bool:
    """Fuehrt die Kette der bereits gesetzten Eltern von `parent` nach oben zu `key` zurueck?
    (auch Selbstbezug)"""
    cur, seen = parent, {key}
    while cur in parent_of and cur not in seen:
        seen.add(cur)
        cur = parent_of[cur]
    return cur == key


def _assemble_tree(g: Graph, unit_subjects: list[Any], organogram: Any, nodes: dict[str, Unit]) -> list[Unit]:
    """Baum aus org:unitOf (Kind -> Eltern) und org:hasUnit (Eltern -> Kind). Beide sind
    Inverse; fehlt eine Richtung, wird sie aus der anderen ergaenzt (D-54). Widersprechen sie
    sich, gewinnt org:unitOf und der Widerspruch landet im Bericht. Eine Elternangabe, die
    einen Zyklus schliessen wuerde, wird verworfen und die Einheit zur Wurzel (sonst waeren
    alle Einheiten im Zyklus unsichtbar)."""
    roots: list[Unit] = []
    top: set[str] = set()
    if organogram is not None:
        for c in _predicate(g, organogram, "contains"):
            if str(c) in nodes and str(c) not in top:
                roots.append(nodes[str(c)])
                top.add(str(c))
    has_unit: dict[str, list[str]] = {}
    for s in unit_subjects:
        for child in g.objects(s, ORG.hasUnit):
            has_unit.setdefault(str(child), []).append(str(s))
    parent_of: dict[str, str] = {}
    for s in unit_subjects:
        key = str(s)
        if key in top:
            continue
        parent = _choose_parent(g, s, nodes, has_unit.get(key, []))
        if parent is None:
            continue
        if _closes_cycle(parent_of, key, parent):
            nodes[key].cycle_parent = nodes[parent].id
            continue
        parent_of[key] = parent
    for s in unit_subjects:
        key = str(s)
        if key in top:
            continue
        if key in parent_of:
            nodes[parent_of[key]].children.append(nodes[key])
        else:
            roots.append(nodes[key])  # fehlende/unbekannte Elternangabe oder Zyklus -> Wurzel
    if not roots:
        raise ParseError("TTL enthaelt keine Wurzel-Einheit (bundorgs:contains fehlt?)")
    return roots


_RELATION_PREDICATES = RELATION_ARTEN


def _ttl_relations(g: Graph, nodes: dict[str, Unit]) -> list[Relation]:
    """Relationen per lokalem Praedikatsnamen; Subjekt oder Objekt darf eine Organisation
    ausserhalb des Dokuments sein (dann mit ihrem Label)."""
    out: list[Relation] = []

    def side(node: Any) -> tuple[str, str]:
        if str(node) in nodes:
            return nodes[str(node)].id, ""
        return _local(node), _value(g, node)

    for s, p, o in g:
        kind = _local(p)
        if kind not in _RELATION_PREDICATES:
            continue
        src, src_label = side(s)
        tgt, tgt_label = side(o)
        out.append(Relation(kind=kind, source=src, target=tgt, source_label=src_label, target_label=tgt_label))
    out.sort(key=lambda r: (r.kind, r.source, r.target))
    return out


def _parse_ttl(text: str, source_format: str) -> OrgDocument:
    g = Graph()
    try:
        g.parse(data=text, format="turtle")
    except Exception:  # noqa: BLE001 - rdflib wirft verschiedene Parser-Exceptions; Details nur ins Log (api.py)
        raise ParseError("Ungueltiges TTL/RDF (Syntaxfehler)") from None

    subjects = _all_subjects(g)
    organograms = [s for s in subjects if any(_local(t) == "Organogram" for t in g.objects(s, RDF.type))]
    organogram = organograms[0] if organograms else None
    unit_subjects = [s for s in subjects if any(_local(t) in _UNIT_CLASSES for t in g.objects(s, RDF.type))]
    if not unit_subjects and organogram is None:
        raise ParseError("TTL enthaelt weder bundorgs:Organogram noch org:OrganizationalUnit/org:Organization")

    nodes = {str(s): _ttl_unit(g, s) for s in unit_subjects}
    roots = _assemble_tree(g, unit_subjects, organogram, nodes)

    version = ""
    levels: list[str] = []
    level_issues: list[str] = []
    org_art = ""
    if organogram is not None:
        for p, o in g.predicate_objects(organogram):
            if _local(p) == "ebenen":  # D-118: orgt:ebenen ( "Ressort" "Arbeitskreis" )
                levels, level_issues = pruefe_ebenen([str(x) for x in Collection(g, o)])
        org_art, art_issues = pruefe_art(
            next((str(o) for p, o in g.predicate_objects(organogram) if _local(p) == "organisationsart"), None)
        )
        level_issues = level_issues + art_issues
        for pred in (DCTERMS.issued, DCTERMS.modified, DCTERMS.created):
            vals = [str(o) for o in g.objects(organogram, pred)]
            if vals:
                version = vals[0]
                break
        title = _label(g, organogram)
        uri = str(organogram)
    else:
        title = "Organigramm"
        uri = ""
    return OrgDocument(
        title=title,
        version=version,
        uri=uri,
        source_format=source_format,
        organisations=roots,
        relations=_ttl_relations(g, nodes),
        matrix=_ttl_matrix(g, nodes),
        gvpl=_ttl_gvpl(g, nodes),
        levels=levels,
        level_issues=level_issues,
        org_art=org_art,
    )


# --- Hilfen -------------------------------------------------------------------------------------


def slugify(name: str) -> str:
    s = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("_")
    return s or "dokument"
