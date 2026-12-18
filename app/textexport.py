"""Organigramm und Bericht als Text (D-97): Wiki-Text fuer MediaWiki/BlueSpice und Markdown.

Kai, 2026-12-18: Organigramm und Bericht sollen als Text exportierbar sein; Zielsystem ist
BlueSpice (MediaWiki-basiert, Wiki des Bundes). Markdown fuer alles andere (GitLab, Obsidian,
E-Mail, Vergleich zweier Staende). Beide Formate entstehen aus denselben Bausteinen, damit sie
inhaltlich gleich bleiben.

Sicherheit: Jeder Text aus dem Dokument wird so maskiert, dass er im Ziel nur Text bleibt -
keine Links, Vorlagen, Signaturen, Zauberwoerter oder HTML (Wiki) bzw. keine Hervorhebung, Links
oder HTML (Markdown). Ein Rueckweg (Text einlesen) ist nicht vorgesehen.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field

from .metrics import compute_metrics, metrics_rows
from .models import OrgDocument, Position, Task, Unit
from .report import build_report

TEXT_FORMATS = {"wiki": "text/plain; charset=utf-8", "md": "text/markdown; charset=utf-8"}
TEXT_EXT = {"wiki": "wiki", "md": "md"}

DASH = "\u2013"  # Halbgeviertstrich als Trenner im Text (benannt, RUF001)

STATUS_LABELS = {"entwurf": "Entwurf", "in_pruefung": "In Prüfung", "freigegeben": "Freigegeben"}
REL_LABELS = {
    "betreut": "betreut",
    "dienstaufsicht": "Dienstaufsicht über",
    "fachaufsicht": "Fachaufsicht über",
    "rechtsaufsicht": "Rechtsaufsicht über",
    "angebunden": "angebunden an",
}


# --- Bausteine ------------------------------------------------------------------------------------


@dataclass
class Heading:
    level: int
    text: str


@dataclass
class Para:
    text: str


@dataclass
class Item:
    """Listenpunkt; ``strong`` wird hervorgehoben (Name einer Einheit), ``rest`` folgt normal."""

    depth: int
    strong: str
    rest: str = ""


@dataclass
class Table:
    header: list[str]
    rows: list[list[str]]
    caption: str = ""
    row_headers: bool = False  # erste Spalte als Kopf (Matrix: Zeilen)


@dataclass
class Doc:
    blocks: list[Heading | Para | Item | Table] = field(default_factory=list)

    def add(self, block: Heading | Para | Item | Table) -> None:
        self.blocks.append(block)


def _clean(text: str) -> str:
    """Eine Zeile Text: Zeilenumbrueche und Mehrfach-Leerzeichen werden zu einem Leerzeichen."""
    return " ".join(str(text).split())


# --- Maskierung ------------------------------------------------------------------------------------

# Wiki: Zeichen, die ueberall Markup ausloesen koennen, als numerische Zeichenreferenz. MediaWiki
# zeigt sie als das Zeichen an, wertet sie aber nicht als Markup aus: Links und Vorlagen ([ ] { }),
# Tabellen (|, !), Fett/Kursiv ('), Signaturen (~), HTML (< > &), Ueberschriften (=).
_WIKI_ESCAPE = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    "[": "&#91;",
    "]": "&#93;",
    "{": "&#123;",
    "}": "&#125;",
    "|": "&#124;",
    "!": "&#33;",
    "'": "&#39;",
    "~": "&#126;",
    "=": "&#61;",
}
# Am Zeilenanfang zusaetzlich: Listen, Einrueckung, Definitionen, Linie, vorformatiert
_WIKI_LINE_START = {"*": "&#42;", "#": "&#35;", ":": "&#58;", ";": "&#59;", "-": "&#45;", " ": "&#32;"}


def wiki_escape(text: str) -> str:
    s = "".join(_WIKI_ESCAPE.get(ch, ch) for ch in _clean(text))
    s = s.replace("__", "&#95;_")  # __ZAUBERWORTE__ wie __NOTOC__
    # freie Links brauchen "Protokoll:" direkt vor Text (http://, mailto:x); "Version: 1" bleibt lesbar
    s = re.sub(r":(?=\S)", "&#58;", s)
    if s[:1] in _WIKI_LINE_START:
        s = _WIKI_LINE_START[s[0]] + s[1:]
    return s


# Markdown (CommonMark): jedes ASCII-Satzzeichen darf mit "\" maskiert werden. Maskiert wird,
# was Hervorhebung, Links, Code, HTML, Tabellen oder Ueberschriften ausloesen kann; ein Punkt
# oder eine Klammer nach Ziffern am Anfang (Aufzaehlung) und "-"/"+" am Anfang ebenfalls.
_MD_SPECIAL = set("\\`*_{}[]<>|#~!&")


def md_escape(text: str) -> str:
    s = "".join("\\" + ch if ch in _MD_SPECIAL else ch for ch in _clean(text))
    s = re.sub(r"^(\d+)([.)])", r"\1\\\2", s)
    if s[:1] in ("-", "+", "="):
        s = "\\" + s
    return s


# --- Ausgabe ---------------------------------------------------------------------------------------


def _render_wiki(d: Doc) -> str:
    out: list[str] = []
    for b in d.blocks:
        if isinstance(b, Heading):
            marks = "=" * b.level
            out += ["", f"{marks} {wiki_escape(b.text)} {marks}"] if out else [f"{marks} {wiki_escape(b.text)} {marks}"]
        elif isinstance(b, Para):
            out += ["", wiki_escape(b.text)]
        elif isinstance(b, Item):
            text = f"'''{wiki_escape(b.strong)}'''" if b.strong else ""
            if b.rest:
                text = f"{text} {wiki_escape(b.rest)}" if text else wiki_escape(b.rest)
            out.append(f"{'*' * b.depth} {text}")
        else:
            out += ["", '{| class="wikitable"']
            if b.caption:
                out.append(f"|+ {wiki_escape(b.caption)}")
            out.append("! " + " !! ".join(wiki_escape(h) or "&#160;" for h in b.header))
            for row in b.rows:
                out.append("|-")
                if b.row_headers:
                    out.append(f'! scope="row" | {wiki_escape(row[0])}')
                    rest = row[1:]
                else:
                    rest = row
                if rest:
                    out.append("| " + " || ".join(wiki_escape(c) for c in rest))
            out.append("|}")
    return _join(out)


def _render_md(d: Doc) -> str:
    out: list[str] = []
    in_list = False
    for b in d.blocks:
        if isinstance(b, Item):
            if not in_list and out:
                out.append("")
            in_list = True
            text = f"**{md_escape(b.strong)}**" if b.strong else ""
            if b.rest:
                text = f"{text} {md_escape(b.rest)}" if text else md_escape(b.rest)
            out.append(f"{'  ' * (b.depth - 1)}- {text}")
            continue
        in_list = False
        if isinstance(b, Heading):
            out += (["", ""] if out else []) + [f"{'#' * b.level} {md_escape(b.text)}"]
            if out[0] == "":
                out = out[1:]
        elif isinstance(b, Para):
            out += ["", md_escape(b.text)]
        else:
            out.append("")
            if b.caption:
                out += [md_escape(b.caption), ""]
            cells = [md_escape(h) or " " for h in b.header]
            out.append("| " + " | ".join(cells) + " |")
            out.append("| " + " | ".join("---" for _ in cells) + " |")
            for row in b.rows:
                out.append("| " + " | ".join(md_escape(c) or " " for c in row) + " |")
    return _join(out)


def _join(lines: list[str]) -> str:
    text = "\n".join(lines).strip("\n")
    return re.sub(r"\n{3,}", "\n\n", text) + "\n"


def _render(d: Doc, fmt: str) -> str:
    if fmt == "wiki":
        return _render_wiki(d)
    if fmt == "md":
        return _render_md(d)
    raise ValueError(f"unbekanntes Textformat '{fmt}'")


# --- Inhalt: Organigramm ---------------------------------------------------------------------------


def _meta(doc: OrgDocument, status: str) -> list[Para]:
    parts = []
    if doc.version:
        parts.append(f"Version: {doc.version}")
    if status:
        parts.append(f"Status: {STATUS_LABELS.get(status, status)}")
    if doc.creator:
        parts.append(f"Erstellt von: {doc.creator}")
    out = [Para(" · ".join(parts))] if parts else []
    if doc.note.strip():
        out.append(Para(doc.note))
    return out


def _unit_label(u: Unit) -> tuple[str, str]:
    rest = []
    if u.alt_name:
        rest.append(f"({u.alt_name})")
    if u.type:
        rest.append(f"{DASH} {u.type}")
    return u.name or u.id, " ".join(rest)


def _position_text(p: Position) -> str:
    role = p.role or "Posten"
    who = p.person_name or ("unbesetzt" if p.status_norm == "unbesetzt" else "N. N.")
    text = f"{role}: {who}"
    extra = []
    if p.status and p.status_norm != "besetzt" and p.status.strip().lower() != who.strip().lower():
        extra.append(p.status)
    if p.deputy:
        extra.append(f"Vertretung: {p.deputy}")
    if extra:
        text += " (" + ", ".join(extra) + ")"
    return text


def _details(u: Unit) -> Iterator[str]:
    if u.purpose:
        yield f"Zweck: {u.purpose}"
    labels = {"phone": "Telefon", "email": "E-Mail", "fax": "Fax", "web": "Web", "url": "Web"}
    for k, v in u.contact.items():
        if str(v).strip():
            yield f"{labels.get(k, k)}: {v}"
    addr = ", ".join(str(v) for v in u.address.values() if str(v).strip())
    if addr:
        yield f"Anschrift: {addr}"


def _tree(d: Doc, u: Unit, depth: int, details: bool) -> None:
    name, rest = _unit_label(u)
    d.add(Item(depth, name, rest))
    for p in u.positions:
        d.add(Item(depth + 1, "", _position_text(p)))
        if details and p.remark:
            d.add(Item(depth + 2, "", f"Bemerkung: {p.remark}"))
    if details:
        for line in _details(u):
            d.add(Item(depth + 1, "", line))
    for c in u.children:
        _tree(d, c, depth + 1, details)


def _name(doc: OrgDocument, uid: str, label: str = "") -> str:
    u = doc.find(uid)
    if u is not None:
        return f"{u.name} ({u.alt_name})" if u.alt_name else u.name
    return label or uid


def _organigramm(doc: OrgDocument, status: str, details: bool) -> Doc:
    d = Doc()
    d.add(Heading(1, doc.title or "Organigramm"))
    for p in _meta(doc, status):
        d.add(p)
    d.add(Heading(2, "Gliederung"))
    for root in doc.organisations:
        _tree(d, root, 1, details)
    if doc.relations:
        d.add(Heading(2, "Beziehungen"))
        for r in doc.relations:
            kind = REL_LABELS.get(r.kind.strip().lower(), r.kind)
            src, dst = _name(doc, r.source, r.source_label), _name(doc, r.target, r.target_label)
            d.add(Item(1, "", f"{src} {DASH} {kind} {DASH} {dst}"))
    _matrix(d, doc)
    _gvpl(d, doc)
    return d


def _matrix(d: Doc, doc: OrgDocument) -> None:
    m = doc.matrix
    if m is None or not m.rows or not m.columns:
        return
    d.add(Heading(2, "Matrix" + (f": {m.title}" if m.title else "")))
    if m.owner:
        d.add(Para(f"Verantwortlich: {_name(doc, m.owner)}"))
    cells = {(c.row, c.column): c for c in m.cells}
    rows = []
    for r in m.rows:
        row = [_name(doc, r)]
        for c in m.columns:
            cell = cells.get((r, c))
            if cell is None:
                row.append("")
            else:
                row.append(cell.label + (f" (verantwortlich: {cell.responsible})" if cell.responsible else ""))
        rows.append(row)
    d.add(Table(header=["", *(_name(doc, c) for c in m.columns)], rows=rows, row_headers=True))


def _gvpl(d: Doc, doc: OrgDocument) -> None:
    g = doc.gvpl
    if g is None or not g.tasks:
        return
    d.add(Heading(2, "Geschäftsverteilungsplan" + (f": {g.title}" if g.title else "")))
    if g.as_of:
        d.add(Para(f"Stand: {g.as_of}"))
    by_unit: dict[str, list[Task]] = {}
    for t in g.tasks:
        by_unit.setdefault(t.unit, []).append(t)
    order = [u.id for u in doc.iter_units() if u.id in by_unit]
    order += [uid for uid in by_unit if uid not in order]
    for uid in order:
        d.add(Heading(3, _name(doc, uid) if doc.find(uid) else f"Ohne Einheit ({uid or '-'})"))
        for t in by_unit[uid]:
            d.add(Item(1, t.id, t.description))
            for st in t.subtasks:
                d.add(Item(2, st.id, st.description))


def render_organigramm(doc: OrgDocument, fmt: str, *, status: str = "", details: bool = False) -> str:
    """Organigramm als Wiki-Text oder Markdown. ``details`` fuegt Zweck, Kontakt, Anschrift und
    Bemerkungen hinzu (Kai: nur auf Wunsch)."""
    return _render(_organigramm(doc, status, details), fmt)


# --- Inhalt: Bericht -------------------------------------------------------------------------------


def render_report(doc: OrgDocument, fmt: str, *, status: str = "") -> str:
    """Bericht (Befunde und Kennzahlen) als Wiki-Text oder Markdown."""
    d = Doc()
    d.add(Heading(1, f"Bericht: {doc.title or 'Organigramm'}"))
    for p in _meta(doc, status):
        d.add(p)
    d.add(Heading(2, "Kennzahlen"))
    d.add(Table(header=["Kennzahl", "Wert"], rows=[[a, b] for a, b in metrics_rows(compute_metrics(doc))]))
    report = build_report(doc)
    warn = [f for f in report.findings if f.severity == "warnung"]
    hint = [f for f in report.findings if f.severity != "warnung"]
    d.add(Heading(2, "Befunde"))
    d.add(Para(f"{len(warn)} Warnungen, {len(hint)} Hinweise." if report.findings else "Keine Befunde."))
    for title, items in (("Warnungen", warn), ("Hinweise", hint)):
        if not items:
            continue
        d.add(Heading(3, title))
        for f in items:
            who = f.unit_name + (f" ({f.unit_code})" if f.unit_code else "") if f.unit_name else ""
            d.add(Item(1, f"{who}:", f.detail) if who else Item(1, "", f.detail))
    return _render(d, fmt)
