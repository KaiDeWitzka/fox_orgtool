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
from typing import Any

from rdflib import Graph, Namespace
from rdflib.namespace import DCTERMS, ORG, RDF, RDFS, SKOS

from .models import OrgDocument, Position, Unit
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
        except (ValueError, UnicodeDecodeError):
            return "ttl"
    try:
        json.loads(raw.decode("utf-8"))
        return "json"
    except (ValueError, UnicodeDecodeError):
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
        if not isinstance(data, dict) or "organisations" not in data:
            raise ParseError("JSON enthaelt kein 'organisations'-Array (kein Organigramm-Export?)")
        return order_document(_parse_json(data, source_format="json"))
    return order_document(_parse_ttl(text, source_format="ttl"))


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


def _order_unit(u: Unit) -> None:
    u.children.sort(key=lambda c: _natural_key(c.alt_name or c.name or c.uri or c.id))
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
    doc.organisations.sort(key=lambda u: (not u.is_main, _natural_key(u.name or u.uri or u.id)))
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
        orientation=_str(raw.get("suborganizationOrientation")),
        address=_flat(raw.get("address")),
        contact=_flat(raw.get("contact")),
        positions=[_json_position(p) for p in raw.get("positions") or [] if isinstance(p, dict)],
        children=children,
    )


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
    return OrgDocument(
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
    )


def _assemble_tree(g: Graph, unit_subjects: list[Any], organogram: Any, nodes: dict[str, Unit]) -> list[Unit]:
    roots: list[Unit] = []
    seen_children: set[str] = set()
    if organogram is not None:
        for c in _predicate(g, organogram, "contains"):
            if str(c) in nodes:
                roots.append(nodes[str(c)])
                seen_children.add(str(c))
    for s in unit_subjects:
        key = str(s)
        if key in seen_children:
            continue
        parents = list(g.objects(s, ORG.unitOf))
        parent = str(parents[0]) if parents else None
        if parent is not None and parent in nodes:
            nodes[parent].children.append(nodes[key])
            seen_children.add(key)
        else:
            if parent is not None:
                nodes[key].orphan_parent = parent  # fehlende Elterndaten -> Report (UC2)
            roots.append(nodes[key])  # fehlende/unbekannte Elternangabe -> eigene Wurzel
    if not roots:
        raise ParseError("TTL enthaelt keine Wurzel-Einheit (bundorgs:contains fehlt?)")
    return roots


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
    if organogram is not None:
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
    )


# --- Hilfen -------------------------------------------------------------------------------------


def slugify(name: str) -> str:
    s = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("_")
    return s or "dokument"
