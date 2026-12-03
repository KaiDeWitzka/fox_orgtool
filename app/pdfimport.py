"""W13 / UC 9: Organigramm aus einem PDF auslesen (D-58, Konzept D-57).

Zwei Wege, in dieser Reihenfolge:

1. **Eingebettete Quelldatei.** PDFs aus fox_orgtool (PDF/A-3b, D-6) tragen die JSON-/TTL-Quelle
   als Anhang. Sie wird unveraendert uebernommen - kein Raten, alles "sicher".
2. **Layout-Analyse.** Text wird dem umgebenden Kasten zugeordnet; erste Zeile = Name, ein
   bekannter Typ (zweite Zeile oder Namensanfang) = Typ, ein Kuerzel im Namen = Kuerzel, weitere
   Zeilen = Posten. Die Hierarchie kommt bevorzugt aus den Kuerzeln ("DS I 5" unter "DS I" unter
   "DS"). Nur wenn das nicht geht, aus der Lage auf der Seite - dann ist die Einheit "unsicher" und
   muss im Pruefschritt bestaetigt werden (Regel "nie raten", docs/08-organisationsmodell.md 8).

Personen werden nicht erkannt: Was nicht sicher eine Rolle ist, landet als Posten-Text, nie als
Personenname.
"""

import re
from dataclasses import dataclass, field
from io import BytesIO
from itertools import pairwise
from typing import Any

import pikepdf
from pdfminer.high_level import extract_pages
from pdfminer.layout import LAParams, LTCurve, LTRect, LTTextBox, LTTextLine

from .colors import RANK_REFERAT, type_rank
from .models import OrgDocument, Position, Relation, Unit
from .orgmodell import kategorie, schluessel
from .parsers import ParseError, parse_document

MAX_PAGES = 20  # Grenze gegen sehr grosse PDFs (Laufzeit, Speicher)
MAX_UNITS = 2000

# Typ-Woerter, mit denen ein Name beginnen kann ("Referat DS I 5"); laengste zuerst pruefen
_TYPE_WORDS = (
    "Unterabteilung",
    "Referatsgruppe",
    "Projektgruppe",
    "Arbeitsgruppe",
    "Stabsstelle",
    "Abteilung",
    "Fachbereich",
    "Fachdienst",
    "Sachgebiet",
    "Dezernat",
    "Referat",
    "Gruppe",
    "Stab",
    "Amt",
)
_CODE = re.compile(r"^[A-ZÄÖÜ0-9][A-Za-zÄÖÜäöü0-9 .\-/]{0,14}$")
_VERSION = re.compile(r"\bVersion\s+([0-9][0-9.\-]*)")


class PdfImportError(ParseError):
    """Bereinigte Meldung fuer den Client (kein Dateiinhalt, kein Stacktrace)."""


@dataclass
class _Box:
    x0: float
    y0: float
    x1: float
    y1: float
    page: int
    lines: list[tuple[float, str, float]] = field(default_factory=list)  # (y, text, Zeilenhoehe)

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2

    def contains(self, x: float, y: float) -> bool:
        return self.x0 - 1 <= x <= self.x1 + 1 and self.y0 - 1 <= y <= self.y1 + 1


@dataclass
class _Cand:
    key: str
    name: str
    type: str
    alt_name: str
    roles: list[str]
    box: _Box
    reasons: list[str] = field(default_factory=list)
    parent: str = ""
    parent_sure: bool = False
    rank: int | None = None


# --- 1. Eingebettete Quelle ---------------------------------------------------------------------


def embedded_source(raw: bytes) -> tuple[str, bytes] | None:
    """(Dateiname, Inhalt) der eingebetteten JSON-/TTL-Quelle oder None."""
    try:
        with pikepdf.open(BytesIO(raw)) as pdf:
            for name, spec in pdf.attachments.items():
                if str(name).lower().endswith((".json", ".ttl")):
                    data = spec.get_file().read_bytes()
                    return str(name), bytes(data)
    except (pikepdf.PdfError, ValueError, KeyError):
        return None
    return None


def _from_document(doc: OrgDocument, reason: str) -> list[dict[str, Any]]:
    parents = doc.parent_map()
    out = []
    for u in doc.iter_units():
        out.append(
            {
                "key": u.id,
                "name": u.name,
                "type": u.type,
                "alt_name": u.alt_name,
                "parent": parents.get(u.id) or "",
                "main": u.is_main,
                "confidence": "sicher",
                "reasons": [reason],
                "positions": [{"role": p.role} for p in u.positions],
            }
        )
    return out


# --- 2. Layout-Analyse ----------------------------------------------------------------------------


def _is_type(text: str) -> bool:
    """Zeile ist ein bekannter Einheitentyp (und keine Rolle wie "Abteilungsleitung")."""
    t = text.strip()
    k = schluessel(t)
    if (
        not k
        or ":" in t
        or any(ch.isdigit() for ch in t)
        or (k.endswith(("leitung", "leiter", "leiterin", "in")) and k not in ("staatssekretaerin",))
    ):
        return False
    u = Unit(id="", name="", type=t)
    return type_rank(u) is not None or kategorie(u) not in ("sonstige",)


def _is_name_tail(text: str) -> bool:
    t = text.strip()
    if _is_type(t) or ":" in t or t.endswith(("…", "...")) or schluessel(t).endswith(("leitung", "leiter")):
        return False
    words = t.split()
    return 1 <= len(words) <= 4 and any(ch.isdigit() for ch in words[-1])


def _split_name(name: str) -> tuple[str, str]:
    """("Referat DS I 5") -> ("Referat", "DS I 5"); sonst ("", "")."""
    for word in _TYPE_WORDS:
        if name == word:
            return word, ""
        if name.startswith(word + " "):
            rest = name[len(word) + 1 :].strip()
            code = rest if _CODE.match(rest) and (any(c.isdigit() for c in rest) or rest.isupper()) else ""
            return word, code
    return "", ""


def _code_tokens(code: str) -> tuple[str, ...]:
    return tuple(re.findall(r"[A-Za-zÄÖÜäöü]+|\d+", code))


def _slug(text: str) -> str:
    t = schluessel(text)
    return t[:40] or "einheit"


Seg = tuple[int, float, float, float, float]  # (Seite, x0, y0, x1, y1)


def _closed(pts: list[tuple[float, float]]) -> bool:
    return len(pts) >= 4 and abs(pts[0][0] - pts[-1][0]) < 1 and abs(pts[0][1] - pts[-1][1]) < 1


def _boxes_and_lines(raw: bytes) -> tuple[list[_Box], list[tuple[int, float, float, float, str]], list[Seg]]:
    boxes: list[_Box] = []
    segs: list[Seg] = []
    lines: list[tuple[int, float, float, float, str]] = []  # (page, x_center, y_center, height, text)
    try:
        pages = extract_pages(BytesIO(raw), maxpages=MAX_PAGES, laparams=LAParams(line_margin=0.3))
        for pno, page in enumerate(pages):
            pw = page.width or 1
            ph = page.height or 1
            for el in page:
                if isinstance(el, LTRect | LTCurve):
                    w, h = el.x1 - el.x0, el.y1 - el.y0
                    pts = list(getattr(el, "pts", []) or [])
                    is_box = isinstance(el, LTRect) or _closed(pts)
                    if is_box and 20 < w < pw * 0.6 and 10 < h < ph * 0.5:
                        boxes.append(_Box(el.x0, el.y0, el.x1, el.y1, pno))
                    elif not is_box and len(pts) >= 2:  # Linie oder offener Linienzug = Verbinder
                        for (ax, ay), (bx, by) in pairwise(pts):
                            segs.append((pno, ax, ay, bx, by))
                elif isinstance(el, LTTextBox):
                    for line in el:
                        if isinstance(line, LTTextLine):
                            text = " ".join(line.get_text().split())
                            if text:
                                cx = (line.x0 + line.x1) / 2
                                cy = (line.y0 + line.y1) / 2
                                lines.append((pno, cx, cy, line.y1 - line.y0, text))
    except Exception as exc:  # pdfminer wirft sehr unterschiedliche Fehler
        raise PdfImportError("PDF konnte nicht gelesen werden") from exc
    return boxes, lines, segs


def _assign(
    boxes: list[_Box], lines: list[tuple[int, float, float, float, str]]
) -> list[tuple[int, float, float, float, str]]:
    """Zeilen dem kleinsten umgebenden Kasten zuordnen; Rest zurueckgeben (Titel usw.)."""
    free = []
    for pno, cx, cy, h, text in lines:
        inside = [b for b in boxes if b.page == pno and b.contains(cx, cy)]
        if inside:
            box = min(inside, key=lambda b: (b.x1 - b.x0) * (b.y1 - b.y0))
            box.lines.append((cy, text, h))
        else:
            free.append((pno, cx, cy, h, text))
    return free


def _candidates(boxes: list[_Box]) -> list[_Cand]:
    out: list[_Cand] = []
    keys: set[str] = set()
    for box in boxes:
        if not box.lines:
            continue
        ordered = sorted(box.lines, key=lambda x: -x[0])
        texts = [t for _, t, _ in ordered]
        # Name = fuehrende Zeilen in der groessten Schrift (umbrochene Namen wieder zusammensetzen)
        top_h = max(h for _, _, h in ordered)
        n_name = 1
        while n_name < len(ordered) and ordered[n_name][2] >= 0.9 * top_h:
            n_name += 1
        # Fortsetzung eines umbrochenen Namens: kein Typ, keine Rolle, endet auf ein Kuerzel mit Ziffer
        while n_name < len(texts) and _is_name_tail(texts[n_name]):
            n_name += 1
        name = " ".join(texts[:n_name])
        rest = texts[n_name:]
        reasons: list[str] = []
        word, code = _split_name(name)
        if rest and _is_type(rest[0]):
            typ, rest = rest[0], rest[1:]
        elif word:
            typ = word
        else:
            typ = ""
            reasons.append("Typ nicht erkannt")
        if any(t.endswith("…") or t.endswith("...") for t in texts):
            reasons.append("Text im PDF gekürzt")
        key = _slug(code or name)
        base, n = key, 2
        while key in keys:
            key, n = f"{base}-{n}", n + 1
        keys.add(key)
        cand = _Cand(key=key, name=name, type=typ, alt_name=code, roles=rest, box=box, reasons=reasons)
        cand.rank = type_rank(Unit(id="", name=name, type=typ)) if typ else None
        out.append(cand)
        if len(out) > MAX_UNITS:
            raise PdfImportError(f"mehr als {MAX_UNITS} Einheiten: PDF zu gross für den Import")
    return out


def _parents_from_codes(cands: list[_Cand]) -> None:
    by_tokens = {_code_tokens(c.alt_name): c for c in cands if c.alt_name}
    for c in cands:
        toks = _code_tokens(c.alt_name)
        for n in range(len(toks) - 1, 0, -1):
            p = by_tokens.get(toks[:n])
            if p is not None and p is not c:
                c.parent, c.parent_sure = p.key, True
                c.reasons.append(f"übergeordnet nach Kürzel ({p.alt_name})")
                break


def _on_segment(px: float, py: float, s: Seg, tol: float = 1.6) -> bool:
    _, x0, y0, x1, y1 = s
    dx, dy = x1 - x0, y1 - y0
    ll = dx * dx + dy * dy
    t = 0.0 if ll == 0 else max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / ll))
    qx, qy = x0 + t * dx, y0 + t * dy
    return (px - qx) ** 2 + (py - qy) ** 2 <= tol * tol


def _components(segs: list[Seg]) -> list[int]:
    """Union-Find: Segmente, die sich an Enden oder T-Stoessen beruehren, gehoeren zusammen."""
    parent = list(range(len(segs)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, a in enumerate(segs):
        for j in range(i + 1, len(segs)):
            b = segs[j]
            if a[0] != b[0]:
                continue
            if (
                _on_segment(a[1], a[2], b)
                or _on_segment(a[3], a[4], b)
                or _on_segment(b[1], b[2], a)
                or _on_segment(b[3], b[4], a)
            ):
                parent[find(i)] = find(j)
    return [find(i) for i in range(len(segs))]


def _touch(box: _Box, s: Seg, tol: float = 2.0) -> str:
    """Kante, an der ein Segment-Ende den Kasten beruehrt ("top"/"bottom"/"left"/"right"/"")."""
    if s[0] != box.page:
        return ""
    for px, py in ((s[1], s[2]), (s[3], s[4])):
        if box.x0 - tol <= px <= box.x1 + tol and box.y0 - tol <= py <= box.y1 + tol:
            d = {
                "top": abs(py - box.y1),
                "bottom": abs(py - box.y0),
                "left": abs(px - box.x0),
                "right": abs(px - box.x1),
            }
            edge = min(d, key=lambda k: d[k])
            if d[edge] <= tol:
                return edge
    return ""


def _touch_map(cands: list[_Cand], segs: list[Seg]) -> list[list[tuple[_Cand, str]]]:
    """Je zusammenhaengender Linie: welche Kaesten sie an welcher Kante beruehrt."""
    comp = _components(segs)
    touches: dict[int, list[tuple[_Cand, str]]] = {}
    for c in cands:
        for i, s in enumerate(segs):
            edge = _touch(c.box, s)
            if edge:
                touches.setdefault(comp[i], []).append((c, edge))
    return list(touches.values())


def _relation(c: _Cand, p: _Cand, edge: str, mine: list[str]) -> str:
    """Wie steht p zu c ueber dieselbe Linie: "parent", "sibling" oder ""."""
    b = c.box
    above = p.box.y0 >= b.y1 - 2 and edge == "bottom" and any(e in ("top", "left", "right") for e in mine)
    if above:
        if c.rank is not None and p.rank is not None and p.rank >= c.rank:
            # gleiche oder tiefere Ebene darueber: Nachbar in einer gestapelten Liste
            return "sibling" if p.rank == c.rank else ""
        if p.rank is None or p.rank == RANK_REFERAT:
            # Eine Linieneinheit haengt nie unter einer Einheit ausserhalb der Linie, und unter
            # einem Referat (unterste Ebene) haengt nichts: ebenfalls Nachbar in der Liste
            return "sibling"
        return "parent"
    beside = (
        edge in ("left", "right")
        and any(e in ("left", "right") for e in mine)
        and p.box.y0 <= (b.y0 + b.y1) / 2 <= p.box.y1
        and p.rank is not None
        and (c.rank is None or kategorie(Unit(id="", name="", type=c.type)) == "stab")
    )
    return "parent" if beside else ""


def _resolve_siblings(cands: list[_Cand], sibling: dict[str, _Cand]) -> None:
    by_key = {c.key: c for c in cands}
    for c in cands:  # Nachbarn in gestapelten Listen: Elternteil des obersten Listeneintrags
        if c.parent or c.key not in sibling:
            continue
        cur, seen = sibling[c.key], {c.key}
        while not cur.parent and cur.key in sibling and cur.key not in seen:
            seen.add(cur.key)
            cur = sibling[cur.key]
        if cur.parent and cur.parent in by_key:
            c.parent, c.parent_sure = cur.parent, cur.parent_sure
            c.reasons.append(f"übergeordnet wie die Einheit darüber in derselben Liste ({cur.name})")


def _apply_found(c: _Cand, found: dict[str, _Cand]) -> None:
    if c.parent:
        if c.parent not in found:
            c.parent_sure = False
            c.reasons.append("Kürzel und Verbindungslinie widersprechen sich")
        return
    if len(found) == 1:
        p = next(iter(found.values()))
        c.parent, c.parent_sure = p.key, True
        c.reasons.append(f"übergeordnet nach Verbindungslinie ({p.name})")
    else:
        p = min(found.values(), key=lambda q: q.box.y0 - c.box.y1)
        c.parent = p.key
        c.reasons.append(f"mehrere Verbindungen möglich, nächstgelegene gewählt ({p.name})")


def _parents_from_lines(cands: list[_Cand], segs: list[Seg]) -> None:
    """Elternteil ueber die gezeichneten Verbinder: das Kind beruehrt eine Linie oben oder seitlich,
    der Elternteil dieselbe zusammenhaengende Linie unten (bzw. seitlich bei Staeben) und steht
    hoeher (bzw. in derselben Zeile). Genau ein Kandidat = sicher; mehrere = unsicher."""
    if not segs:
        return
    groups = _touch_map(cands, segs)
    sibling: dict[str, _Cand] = {}
    for c in cands:
        found: dict[str, _Cand] = {}
        for members in groups:
            mine = [e for m, e in members if m is c]
            if not mine:
                continue
            for p, edge in members:
                if p is c:
                    continue
                rel = _relation(c, p, edge, mine)
                if rel == "sibling":
                    sibling[c.key] = p
                elif rel == "parent":
                    found[p.key] = p
        if found:
            _apply_found(c, found)
    _resolve_siblings(cands, sibling)


def _parents_from_layout(cands: list[_Cand]) -> None:
    for c in cands:
        if c.parent:
            continue
        b = c.box
        same_page = [p for p in cands if p is not c and p.box.page == b.page and p.rank is not None]
        best: tuple[float, _Cand] | None = None
        if c.rank is None:  # Stab o. ae.: Nachbar in derselben Zeile (Stab steht seitlich, D-30)
            for p in same_page:
                if p.box.y0 <= (b.y0 + b.y1) / 2 <= p.box.y1:
                    d = abs(p.box.cx - b.cx)
                    if best is None or d < best[0]:
                        best = (d, p)
        if best is None:
            for p in same_page:
                if p.box.y0 < b.y1 - 1 or (c.rank is not None and p.rank is not None and p.rank >= c.rank):
                    continue
                dx = 0.0 if p.box.x0 <= b.cx <= p.box.x1 else min(abs(p.box.x0 - b.cx), abs(p.box.x1 - b.cx))
                score = (p.box.y0 - b.y1) + 1.5 * dx
                if best is None or score < best[0]:
                    best = (score, p)
        if best is not None:
            c.parent = best[1].key
            c.reasons.append(f"übergeordnet nach Lage im PDF ({best[1].name})")


def _title_version(free: list[tuple[int, float, float, float, str]]) -> tuple[str, str]:
    title, version = "", ""
    first = sorted((x for x in free if x[0] == 0), key=lambda x: (-x[2], x[1]))
    for _, _, _, _, text in first:
        m = _VERSION.search(text)
        if m and not version:
            version = m.group(1)
        elif not title and not m:
            title = text
    return title, version


def _break_cycles(cands: list[_Cand]) -> None:
    by_key = {c.key: c for c in cands}
    for c in cands:
        seen = {c.key}
        cur = by_key.get(c.parent)
        while cur is not None:
            if cur.key in seen:
                c.parent, c.parent_sure = "", False
                c.reasons.append("Zyklus aufgelöst: übergeordnete Einheit fehlt")
                break
            seen.add(cur.key)
            cur = by_key.get(cur.parent)


def analyse_layout(raw: bytes) -> dict[str, Any]:
    boxes, lines, segs = _boxes_and_lines(raw)
    free = _assign(boxes, lines)
    cands = _candidates(boxes)
    if not cands:
        raise PdfImportError("im PDF wurden keine Kästen mit Text gefunden: kein Organigramm erkannt")
    _parents_from_codes(cands)
    _parents_from_lines(cands, segs)
    _parents_from_layout(cands)
    _break_cycles(cands)
    ranked = [c for c in cands if c.rank is not None and not c.parent]
    main = min(ranked, key=lambda c: (c.rank, -c.box.y1)) if ranked else None
    title, version = _title_version(free)
    units = []
    for c in cands:
        sure_parent = c.parent_sure or (c is main)
        if not c.parent and c is not main:
            c.reasons.append("keine übergeordnete Einheit gefunden: steht als eigene Wurzel")
        unsure = not sure_parent or any(r.startswith(("Typ nicht", "Text im PDF")) for r in c.reasons)
        if c is main:
            c.reasons.append("oberste Einheit (höchste Ebene, oben auf der Seite)")
        units.append(
            {
                "key": c.key,
                "name": c.name,
                "type": c.type,
                "alt_name": c.alt_name,
                "parent": c.parent,
                "main": c is main,
                "confidence": "unsicher" if unsure else "sicher",
                "reasons": c.reasons,
                "positions": [{"role": r} for r in c.roles],
                "page": c.box.page + 1,
            }
        )
    return {"strategy": "layout", "title": title, "version": version, "units": units}


def analyse_pdf(raw: bytes) -> dict[str, Any]:
    """Vorschlag fuer den Pruefschritt. Wirft PdfImportError mit bereinigter Meldung."""
    emb = embedded_source(raw)
    if emb is not None:
        name, data = emb
        try:
            doc = parse_document(name, data)
        except ValueError:
            doc = None
        if doc is not None:
            return {
                "strategy": "eingebettet",
                "embedded_name": name,
                "title": doc.title,
                "version": doc.version,
                "units": _from_document(doc, "aus der eingebetteten Quelldatei"),
            }
    out = analyse_layout(raw)
    out["embedded_name"] = ""
    return out


# --- Speichern ------------------------------------------------------------------------------------


def _attachments(
    units_in: list[dict[str, Any]], known: set[str], parent_of: dict[str, str], nodes: dict[str, Unit]
) -> list[Relation]:
    """Spalte "Angebunden an" (D-61): Beziehung "angebunden", keine Unterstellung."""
    out = []
    for u in units_in:
        key, target = str(u["key"]), str(u.get("attached") or "")
        if not target:
            continue
        if target not in known or target == key:
            raise PdfImportError(f"Anbindung: Ziel fehlt oder ist ausgeschlossen bei „{nodes[key].name}“")
        if parent_of.get(key) or nodes[key].is_main:
            raise PdfImportError(f"Anbindung nur ohne übergeordnete Einheit möglich: „{nodes[key].name}“")
        out.append(Relation(kind="angebunden", source=key, target=target))
    return out


def build_document(payload: dict[str, Any]) -> OrgDocument:
    """Bestaetigten Vorschlag in ein Organigramm uebersetzen. Prueft serverseitig die Regel
    "nie raten": eine unsichere Einheit muss bestaetigt sein, sonst wird nichts gespeichert."""
    units_in = [u for u in payload.get("units") or [] if isinstance(u, dict) and u.get("include", True)]
    if not units_in:
        raise PdfImportError("keine Einheit zum Übernehmen ausgewählt")
    keys = [str(u.get("key") or "") for u in units_in]
    if "" in keys or len(set(keys)) != len(keys):
        raise PdfImportError("jede Einheit braucht einen eindeutigen Schlüssel")
    offen = [
        str(u.get("name") or u["key"]) for u in units_in if u.get("confidence") == "unsicher" and not u.get("confirmed")
    ]
    if offen:
        raise PdfImportError("unsichere Einheiten sind noch nicht bestätigt: " + ", ".join(offen[:10]))
    known = set(keys)
    fehlend = [str(u.get("name")) for u in units_in if u.get("parent") and u.get("parent") not in known]
    if fehlend:
        raise PdfImportError("übergeordnete Einheit fehlt oder ist ausgeschlossen bei: " + ", ".join(fehlend[:10]))
    nodes: dict[str, Unit] = {}
    for u in units_in:
        nodes[str(u["key"])] = Unit(
            id=str(u["key"]),
            name=str(u.get("name") or "").strip() or str(u["key"]),
            type=str(u.get("type") or "").strip(),
            alt_name=str(u.get("alt_name") or "").strip(),
            is_main=bool(u.get("main")),
            positions=[
                Position(role=str(p.get("role") or ""))
                for p in u.get("positions") or []
                if isinstance(p, dict) and str(p.get("role") or "").strip()
            ],
        )
    parent_of = {str(u["key"]): str(u.get("parent") or "") for u in units_in}
    for key in parent_of:  # Zyklen ablehnen
        seen, cur = {key}, parent_of[key]
        while cur:
            if cur in seen:
                raise PdfImportError(f"Zyklus in der Hierarchie bei „{nodes[key].name}“")
            seen.add(cur)
            cur = parent_of.get(cur, "")
    roots = []
    for key in keys:
        p = parent_of[key]
        if p:
            nodes[p].children.append(nodes[key])
        else:
            roots.append(nodes[key])
    if not any(r.is_main for r in roots):
        roots[0].is_main = True
    relations = _attachments(units_in, known, parent_of, nodes)
    return OrgDocument(
        relations=relations,
        title=str(payload.get("title") or "").strip() or "Organigramm aus PDF",
        version=str(payload.get("version") or "").strip(),
        note="Aus PDF ausgelesen und im Prüfschritt bestätigt (W13)",
        organisations=roots,
    )
