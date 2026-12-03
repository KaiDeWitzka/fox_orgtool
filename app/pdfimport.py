"""W13 / UC 9: Organigramm aus einem PDF auslesen (D-58, Konzept D-57).

Zwei Wege, in dieser Reihenfolge:

1. **Eingebettete Quelldatei.** PDFs aus fox_orgtool (PDF/A-3b, D-6) tragen die JSON-/TTL-Quelle
   als Anhang. Sie wird unveraendert uebernommen - kein Raten, alles "sicher".
2. **Layout-Analyse.** Text wird dem umgebenden Kasten zugeordnet (unsichtbarer Text, wie ihn
   Office beim PDF-Export zusaetzlich ablegt, wird ignoriert). Zwei Kastenformen:

   - *Bundesschema* (D-60): Kopf fett ("Abteilung S", "SB I 2", "Stabstelle"), Name normal,
     Person fett mit Amtsbezeichnung; Leitungskaesten mit Titel, Person, "(Abteilungen ...)" und
     "Pers. Ref.: ...". Der Typ kommt aus dem Kopfwort oder dem Kuerzelmuster, Personen nur aus
     diesen festen Stellen im Kasten. Eine gestrichelte Linie teilt einen Kasten in zwei Einheiten;
     "Staendige Vertretung der Abteilungsleitung" wird Posten der Abteilung.
   - *fox_orgtool-Stil*: erste Zeile = Name, ein bekannter Typ = Typ, weitere Zeilen = Posten.

   Die Hierarchie kommt bevorzugt aus den Kuerzeln ("DS I 5" unter "DS I" unter "DS"), der
   Zustaendigkeit eines Staatssekretaers und den Verbindungslinien. Nur wenn das nicht geht, aus
   der Lage auf der Seite - dann ist die Einheit "unsicher" und muss im Pruefschritt bestaetigt
   werden (Regel "nie raten", docs/08-organisationsmodell.md 8). Freie Textbloecke zu
   Beauftragten, Personalrat oder Gleichstellung kommen als unsichere Zusatzinformation dazu.
"""

import re
from dataclasses import dataclass, field
from io import BytesIO
from itertools import pairwise
from typing import Any

import pikepdf
from pdfminer.converter import PDFPageAggregator
from pdfminer.layout import LAParams, LTChar, LTCurve, LTPage, LTRect, LTTextBox, LTTextLine
from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
from pdfminer.pdfpage import PDFPage

from .colors import RANK_REFERAT, type_rank
from .models import STATUS_WERTE, OrgDocument, Position, Relation, Unit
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
_STAND = re.compile(r"\bStand:?\s*(\d{1,2})\.(\d{1,2})\.(\d{4})\b")
# Freie Textbloecke mit diesen Woertern sind Zusatzinformationen (Beauftragte, Mitbestimmung)
_ZUSATZ = (
    "beauftragt",
    "personalrat",
    "gleichstell",
    "schwerbehindert",
    "vertrauensperson",
    "datenschutz",
    "korruption",
    "ombuds",
    "auszubildendenvertretung",
    "richterrat",
    "frauenvertret",
)


class PdfImportError(ParseError):
    """Bereinigte Meldung fuer den Client (kein Dateiinhalt, kein Stacktrace)."""


@dataclass
class _Line:
    page: int
    cx: float
    cy: float
    h: float
    text: str
    bold: bool = False
    x0: float = 0.0
    x1: float = 0.0


@dataclass
class _Box:
    x0: float
    y0: float
    x1: float
    y1: float
    page: int
    lines: list[_Line] = field(default_factory=list)
    split_from: "_Box | None" = None  # untere Haelfte eines gestrichelt geteilten Kastens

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
    positions: list[dict[str, str]]
    box: _Box
    reasons: list[str] = field(default_factory=list)
    parent: str = ""
    parent_sure: bool = False
    rank: int | None = None
    deputy: bool = False  # Kasten "Staendige Vertretung der Abteilungsleitung" (ein Posten, keine Einheit)
    zust: tuple[str, ...] = ()  # Kuerzel aus "(Abteilungen S, SB, ...)" in einem Staatssekretaers-Kasten
    free: bool = False  # Zusatzinformation aus freiem Text (kein Kasten)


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
                "positions": [
                    {"role": p.role, "person": p.person_name, "status": p.status, "remark": p.remark}
                    for p in u.positions
                ],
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


class _VisibleAggregator(PDFPageAggregator):
    """Wie PDFPageAggregator, aber ohne unsichtbaren Text (Darstellungsmodus 3). PowerPoint und
    Office legen beim PDF-Export jeden Kasten zusaetzlich als unsichtbare Textzeile ab
    (Barrierefreiheit); mitgelesen ergibt das Dubletten in jedem Kasten."""

    def render_string(self, textstate: Any, seq: Any, ncs: Any, graphicstate: Any) -> None:
        if getattr(textstate, "render", 0) == 3:
            return
        super().render_string(textstate, seq, ncs, graphicstate)


def _pages(raw: bytes) -> list[LTPage]:
    rsrc = PDFResourceManager()
    device = _VisibleAggregator(rsrc, laparams=LAParams(line_margin=0.3))
    interpreter = PDFPageInterpreter(rsrc, device)
    out = []
    for page in PDFPage.get_pages(BytesIO(raw), maxpages=MAX_PAGES):
        interpreter.process_page(page)
        result = device.get_result()
        if isinstance(result, LTPage):
            out.append(result)
    return out


def _is_bold(line: LTTextLine) -> bool:
    chars = [c for c in line if isinstance(c, LTChar) and not c.get_text().isspace()]
    if not chars:
        return False
    fat = sum(1 for c in chars if any(w in c.fontname.lower() for w in ("bold", "black", "heavy", "semibold")))
    return fat * 2 > len(chars)


def _dashed(el: LTCurve) -> bool:
    """Linie mit echtem Strichmuster (ein leeres Muster "[] 0 d" ist durchgezogen)."""
    style = getattr(el, "dashing_style", None)
    if not style:
        return False
    pattern = style[0] if isinstance(style, tuple | list) else style
    return bool(pattern) and any(float(x) > 0 for x in pattern)


# Gestrichelte waagerechte Linie in einem Kasten: (Seite, x0, x1, y)
Dash = tuple[int, float, float, float]


def _boxes_and_lines(raw: bytes) -> tuple[list[_Box], list[_Line], list[Seg], list[Dash]]:
    boxes: list[_Box] = []
    segs: list[Seg] = []
    dashes: list[Dash] = []
    lines: list[_Line] = []
    try:
        for pno, page in enumerate(_pages(raw)):
            pw = page.width or 1
            ph = page.height or 1
            for el in page:
                if isinstance(el, LTRect | LTCurve):
                    w, h = el.x1 - el.x0, el.y1 - el.y0
                    pts = list(getattr(el, "pts", []) or [])
                    is_box = isinstance(el, LTRect) or _closed(pts)
                    if is_box and 20 < w < pw * 0.6 and 10 < h < ph * 0.5:
                        boxes.append(_Box(el.x0, el.y0, el.x1, el.y1, pno))
                    elif not is_box and _dashed(el) and h < 1.5:
                        dashes.append((pno, el.x0, el.x1, (el.y0 + el.y1) / 2))
                    elif not is_box and len(pts) >= 2:  # Linie oder offener Linienzug = Verbinder
                        for (ax, ay), (bx, by) in pairwise(pts):
                            segs.append((pno, ax, ay, bx, by))
                elif isinstance(el, LTTextBox):
                    for line in el:
                        if isinstance(line, LTTextLine):
                            text = " ".join(line.get_text().split())
                            if text:
                                lines.append(
                                    _Line(
                                        page=pno,
                                        cx=(line.x0 + line.x1) / 2,
                                        cy=(line.y0 + line.y1) / 2,
                                        h=line.y1 - line.y0,
                                        text=text,
                                        bold=_is_bold(line),
                                        x0=line.x0,
                                        x1=line.x1,
                                    )
                                )
    except Exception as exc:  # pdfminer wirft sehr unterschiedliche Fehler
        raise PdfImportError("PDF konnte nicht gelesen werden") from exc
    return boxes, lines, segs, dashes


def _assign(boxes: list[_Box], lines: list[_Line]) -> list[_Line]:
    """Zeilen dem kleinsten umgebenden Kasten zuordnen; Rest zurueckgeben (Titel usw.)."""
    free = []
    for ln in lines:
        inside = [b for b in boxes if b.page == ln.page and b.contains(ln.cx, ln.cy)]
        if inside:
            box = min(inside, key=lambda b: (b.x1 - b.x0) * (b.y1 - b.y0))
            box.lines.append(ln)
        else:
            free.append(ln)
    return free


# --- Kastenschema von Bundes-Organigrammen (fett / normal / fett) --------------------------------
# Kopf fett ("Abteilung S", "Unterabteilung SB I", "S 1", "Stabstelle"), Name normal (mehrzeilig),
# Person fett mit Amtsbezeichnung, danach ggf. normal eine Zusatzfunktion der Person. Leitungskaesten
# ("Parlamentarischer Staatssekretaer", "Bundesminister fuer ...") tragen Titel, Person,
# Zustaendigkeit "(Abteilungen ...)" und "Pers. Ref.: ...".

_HEAD_WORDS = {
    "unterabteilung": "Unterabteilung",
    "referatsgruppe": "Referatsgruppe",
    "projektgruppe": "Projektgruppe",
    "arbeitsgruppe": "Arbeitsgruppe",
    "sonderaufgabe": "Sonderaufgabe",
    "stabsstelle": "Stabsstelle",
    "stabstelle": "Stabsstelle",  # haeufige Schreibweise mit einem s
    "abteilung": "Abteilung",
    "referat": "Referat",
    "gruppe": "Gruppe",
}
_BUND_CODE = re.compile(r"^[A-ZÄÖÜ]{1,4}(?: [IVX]{1,4})?(?: \d{1,2})?(?: ?[-\u2013] ?[A-ZÄÖÜ]{1,4})?$")
_ROMAN = re.compile(r"\b[IVX]{1,4}\b")
_AMT = re.compile(r"^(?:MinDirig|MinDir|MinR|RD|ORR|OAR|AR|RR|TBe|TB|Präs|VPräs)(?:[\u2018'\u2019]?n)?\s|^N\.\s?N\.")
_LEAD = (  # (Schluessel-Anfang, Typ, Rolle); Typ None = erste Zeile unveraendert
    ("parlamentarischestaatssekretaer", None, "Parlamentarische:r Staatssekretär:in"),
    ("parlamentarischerstaatssekretaer", None, "Parlamentarische:r Staatssekretär:in"),
    ("staatssekretaer", "Staatssekretär", "Staatssekretär:in"),
    ("bundesminister", "Bundesministerium", "Bundesminister:in"),
    ("minister", "Ministerium", "Minister:in"),
)
_LEAD_ROLE = {  # uebliche Leitungsrolle der Person im Kasten (wie im Organisationsmodell)
    "Abteilung": "Abteilungsleitung",
    "Unterabteilung": "Unterabteilungsleitung",
    "Referatsgruppe": "Leitung",
    "Gruppe": "Leitung",
    "Referat": "Referatsleitung",
    "Stabsstelle": "Leitung",
}
_CONT_END = ("und", "für", "der", "des", "die", "sowie", ",", "-", "\u2013")


def _join_name(parts: list[str]) -> str:
    """Umbrochene Zeilen zusammensetzen: "Parlaments-" + "angelegenheiten" ->
    "Parlamentsangelegenheiten", "IT-" + "Planungsrat" -> "IT-Planungsrat"."""
    out = ""
    for part in parts:
        if not out:
            out = part
        elif (
            out.endswith("-")
            and not out.endswith(" -")
            and part[:1].islower()
            and part.split()[0] not in ("und", "oder")
        ):
            out = out[:-1] + part
        elif out.endswith("-") and not out.endswith(" -"):
            out += part
        else:
            out += " " + part
    return out


def _groups(lines: list[_Line]) -> list[tuple[bool, list[_Line]]]:
    out: list[tuple[bool, list[_Line]]] = []
    for ln in lines:
        if out and out[-1][0] == ln.bold:
            out[-1][1].append(ln)
        else:
            out.append((ln.bold, [ln]))
    return out


def _head(text: str) -> tuple[str, str]:
    """Kopfzeile -> (Typ, Kuerzel): "Abteilung S" -> ("Abteilung", "S"), "SB I 2" -> ("Referat",
    "SB I 2"), "Stabstelle" -> ("Stabsstelle", ""). Sonst ("", "")."""
    t = text.strip()
    first, _, rest = t.partition(" ")
    word = _HEAD_WORDS.get(schluessel(first))
    if word:
        rest = rest.strip()
        if not rest:
            return word, ""
        return (word, rest) if _BUND_CODE.match(rest) else ("", "")
    if _BUND_CODE.match(t) and (any(ch.isdigit() for ch in t) or _ROMAN.search(t)):
        return ("Referat" if any(ch.isdigit() for ch in t) else "Unterabteilung"), t
    return "", ""


def _persons(text: str) -> list[str]:
    """Personenzeile, ggf. mehrere: "RD'n Dr. A*, MinR B" -> ["RD'n Dr. A*", "MinR B"]."""
    parts = [p.strip() for p in text.split(",") if p.strip()]
    if len(parts) > 1 and all(_AMT.match(p + " ") for p in parts):
        return parts
    return [text.strip()]


def _post(role: str, person: str, remark: str = "") -> dict[str, str]:
    if re.fullmatch(r"N\.\s?N\.\*?", person.strip()):
        return {"role": role, "person": "", "status": "unbesetzt", "remark": remark}
    return {"role": role, "person": person, "status": "", "remark": remark}


def _parse_lead(lines: list[_Line]) -> dict[str, Any] | None:
    """Leitungskasten: Titel (ggf. umbrochen), fette Person, "(Abteilungen ...)", "Pers. Ref.: ..."."""
    first = lines[0]
    key = schluessel(first.text)
    hit = next((x for x in _LEAD if key.startswith(x[0])), None)
    if hit is None or not any(ln.bold and (not first.bold or ln.h > first.h * 1.05) for ln in lines[1:]):
        return None
    name, i = [first.text], 1
    while i < len(lines) and not (lines[i].bold and (not first.bold or lines[i].h > first.h * 1.05)):
        nxt = lines[i].text
        if name[-1].endswith(_CONT_END) or name[-1].split()[-1] in _CONT_END or nxt[:1].islower():
            name.append(nxt)
            i += 1
        else:
            break
    person, zust, extras, refs = "", "", [], []
    for ln in lines[i:]:
        t = ln.text
        if t.startswith("(") and t.endswith(")"):
            zust = t[1:-1].strip()
        elif schluessel(t).startswith("persref"):
            refs.append(_post("Persönliche:r Referent:in", t.split(":", 1)[-1].strip()))
        elif ln.bold and not person:
            person = t
        else:
            extras.append(t)
    full = _join_name(name)
    typ = hit[1] or first.text
    posts = [_post(hit[2], person, f"zuständig für {zust}" if zust else "")]
    posts += [_post(e, person) for e in extras] + refs
    codes: tuple[str, ...] = ()
    if zust and schluessel(zust).startswith("abteilung"):
        codes = tuple(c.strip() for c in zust.split(" ", 1)[-1].split(",") if c.strip())
    return {
        "name": full,
        "type": typ,
        "code": "",
        "positions": posts,
        "zust": codes if not hit[0].startswith("parlamentar") else (),
        "reasons": ["Leitungskasten: Titel, Person und Zuständigkeit aus dem Kasten gelesen"],
    }


def _parse_bund(box: _Box, inherit: str = "") -> dict[str, Any] | None:
    """Kasten nach dem Bundesschema lesen; None, wenn er nicht so aussieht (dann alte Regeln)."""
    lines = sorted(box.lines, key=lambda ln: -ln.cy)
    lead = _parse_lead(lines)
    if lead is not None:
        return lead
    g = _groups(lines)
    if inherit and not g[0][0] and len(g) >= 2:  # untere Haelfte ohne eigenen Kopf
        g = [(True, []), *g]
        head_text = ""
    else:
        head_text = _join_name([ln.text for ln in g[0][1]]) if g[0][0] else ""
    if len(g) < 3 or g[1][0]:  # Bundesschema hat immer fett/normal/fett (Kopf, Name, Person)
        return None
    deputy = schluessel(head_text).startswith("staendigevertretung")
    typ, code = ("", "") if deputy else _head(head_text) if head_text else (inherit, "")
    names = [ln.text for ln in g[1][1]]
    if not deputy and not typ:
        # Kasten ohne Kopfwort mit Paaren normal/fett (Rolle/Person), z. B. Gremien
        if not head_text or len(g) < 3:
            return None
        posts = []
        for (b1, l1), (b2, l2) in pairwise(g[1:]):
            if not b1 and b2:
                role = _join_name([ln.text for ln in l1])
                posts += [_post(role, pn) for ln in l2 for pn in _persons(ln.text)]
        return {"name": head_text, "type": "", "code": "", "positions": posts, "reasons": ["Typ nicht erkannt"]}
    persons = [pn for ln in (g[2][1] if len(g) > 2 and g[2][0] else []) for pn in _persons(ln.text)]
    extras = [ln.text for _, grp in g[3:] for ln in grp]
    role = "Ständige:r Vertreter:in" if deputy else _LEAD_ROLE.get(typ, "Leitung der Organisationseinheit")
    posts = [_post(role, pn) for pn in persons] or ([_post(role, "")] if deputy else [])
    if persons:
        posts += [_post(e, persons[0]) for e in extras]
    reasons = []
    if typ and code and not head_text.lower().startswith(typ.lower()[:5]):
        reasons.append(f"Typ aus dem Kürzel abgeleitet ({typ})")
    return {
        "name": head_text if deputy else _join_name(names),
        "type": typ,
        "code": code,
        "positions": posts,
        "deputy": deputy,
        "reasons": reasons,
    }


def _parse_plain(box: _Box) -> dict[str, Any]:
    """Kasten im fox_orgtool-Stil: erste Zeile(n) in groesster Schrift = Name, dann Typ, Rollen."""
    ordered = sorted(box.lines, key=lambda ln: -ln.cy)
    texts = [ln.text for ln in ordered]
    top_h = max(ln.h for ln in ordered)
    n_name = 1
    while n_name < len(ordered) and ordered[n_name].h >= 0.9 * top_h:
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
    return {"name": name, "type": typ, "code": code, "positions": [{"role": r} for r in rest], "reasons": reasons}


def _candidates(boxes: list[_Box]) -> list[_Cand]:
    out: list[_Cand] = []
    keys: set[str] = set()
    parsed_of: dict[int, dict[str, Any]] = {}
    for box in boxes:
        if not box.lines:
            continue
        inherit = ""
        if box.split_from is not None and id(box.split_from) in parsed_of:
            up = parsed_of[id(box.split_from)]
            inherit = up["type"] if not up.get("code") else ""
        parsed = _parse_bund(box, inherit) or _parse_plain(box)
        parsed_of[id(box)] = parsed
        reasons = list(parsed.get("reasons") or [])
        texts = [ln.text for ln in box.lines]
        if any(t.endswith("…") or t.endswith("...") for t in texts):
            reasons.append("Text im PDF gekürzt")
        name, code = parsed["name"], parsed.get("code", "")
        key = _slug(code or name)
        base, n = key, 2
        while key in keys:
            key, n = f"{base}-{n}", n + 1
        keys.add(key)
        typ = parsed["type"]
        cand = _Cand(
            key=key,
            name=name,
            type=typ,
            alt_name=code,
            positions=parsed["positions"],
            box=box,
            reasons=reasons,
            deputy=bool(parsed.get("deputy")),
            zust=tuple(parsed.get("zust") or ()),
        )
        cand.rank = type_rank(Unit(id="", name=name, type=typ)) if typ else None
        out.append(cand)
        if len(out) > MAX_UNITS:
            raise PdfImportError(f"mehr als {MAX_UNITS} Einheiten: PDF zu gross für den Import")
    return out


def _split_dashed(boxes: list[_Box], dashes: list[Dash]) -> list[_Box]:
    """Gestrichelte waagerechte Linie quer durch einen Kasten: zwei Einheiten in einem Kasten."""
    out = list(boxes)
    for page, x0, x1, y in dashes:
        for b in list(out):
            inside = b.page == page and b.y0 + 3 < y < b.y1 - 3
            if inside and min(x1, b.x1) - max(x0, b.x0) >= 0.7 * (b.x1 - b.x0):
                upper = _Box(b.x0, y, b.x1, b.y1, b.page)
                lower = _Box(b.x0, b.y0, b.x1, y, b.page, split_from=upper)
                out[out.index(b)] = upper
                out.insert(out.index(upper) + 1, lower)
                break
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
        if c.parent or c.free:
            continue
        b = c.box
        same_page = [p for p in cands if p is not c and p.box.page == b.page and p.rank is not None and not p.free]
        best: tuple[float, _Cand] | None = None
        side_kinds = ("stab", "projektgruppe", "arbeitsgruppe", "sonderaufgabe")
        if c.rank is None and kategorie(Unit(id="", name="", type=c.type)) in side_kinds:
            # Stab o. ae.: Nachbar in derselben Zeile (Stab steht seitlich, D-30)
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


def _title_version(free: list[_Line]) -> tuple[str, str]:
    title, version = "", ""
    first = sorted((x for x in free if x.page == 0), key=lambda x: (-x.cy, x.cx))
    for ln in first:
        m = _VERSION.search(ln.text)
        st = _STAND.search(ln.text)
        if st and not version:
            version = f"{st.group(3)}-{int(st.group(2)):02d}-{int(st.group(1)):02d}"
            rest = _STAND.sub("", ln.text).strip(" ,;·-")
            if rest and not title:
                title = rest
        elif m and not version:
            version = m.group(1)
        elif not title and not m:
            title = ln.text
    return title, version


def _free_blocks(free: list[_Line]) -> list[list[_Line]]:
    """Freie Zeilen zu Bloecken: gleiche Spalte (x ueberlappt), kleiner Abstand; eine fette Zeile
    nach normalen beginnt einen neuen Block (Ueberschrift)."""
    blocks: list[list[_Line]] = []
    for ln in sorted(free, key=lambda x: (x.page, -x.cy)):
        for blk in blocks:
            last = blk[-1]
            overlap = min(ln.x1, max(b.x1 for b in blk)) - max(ln.x0, min(b.x0 for b in blk))
            if (
                last.page == ln.page
                and overlap > 0
                and 0 <= last.cy - ln.cy <= 2.2 * max(ln.h, last.h, 1.0)
                and not (ln.bold and not last.bold)
            ):
                blk.append(ln)
                break
        else:
            blocks.append([ln])
    return blocks


def _zusatz(block: list[_Line], key: str) -> _Cand | None:
    """Block wie "Personalrat / ORR A (Vors.) / TBe B (Stellv.)" oder "Beauftragte im Haus /
    Beauftragter fuer den Datenschutz - RD C" als unsichere Einheit fuer den Pruefschritt."""
    text = schluessel(" ".join(ln.text for ln in block))
    if not any(w in text for w in _ZUSATZ):
        return None
    head, entries = block[0].text, [ln.text for ln in block[1:]]
    typ = "Personalrat" if "personalrat" in schluessel(head) else "Beauftragte"
    posts = []
    for e in entries:
        role, sep, person = e.partition(" - ")
        if not sep:
            role, sep, person = e.partition(" \u2013 ")
        if sep:
            posts.append(_post(role.strip(), person.strip()))
            continue
        m = re.match(r"^(.*?)\s*\((Vors|Vorsitz|Stellv|stellv)\.?\)\s*$", e)
        if m:
            posts.append(_post("Vorsitz" if m.group(2).lower().startswith("vors") else "Stellvertretung", m.group(1)))
        else:
            posts.append(_post(head if typ == "Beauftragte" else "Mitglied", e))
    b = _Box(
        min(x.x0 for x in block),
        min(x.cy for x in block),
        max(x.x1 for x in block),
        max(x.cy for x in block),
        block[0].page,
    )
    return _Cand(
        key=key,
        name=head,
        type=typ,
        alt_name="",
        positions=posts,
        box=b,
        reasons=["Zusatzinformation aus freiem Text (ohne Kasten): bitte prüfen"],
        free=True,
    )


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


def _parents_from_zust(cands: list[_Cand]) -> None:
    """Staatssekretaer mit "(Abteilungen S, SB, ...)": die genannten Abteilungen stehen unter ihm
    (Linie). Bei Parlamentarischen Staatssekretaeren ist das nur Zustaendigkeit (kein Elternteil)."""
    for lead in (c for c in cands if c.zust):
        for c in cands:
            if c.alt_name in lead.zust and c.type == "Abteilung" and not c.parent_sure:
                c.parent, c.parent_sure = lead.key, True
                c.reasons.append(f"übergeordnet nach Zuständigkeit im Kasten ({lead.name})")


def _copy_split_parents(cands: list[_Cand]) -> None:
    by_box = {id(c.box): c for c in cands}
    for c in cands:
        up = by_box.get(id(c.box.split_from)) if c.box.split_from is not None else None
        if up is not None:
            # Die untere Haelfte haengt immer wie die obere; eigene Funde dazu sind ueberholt
            c.parent, c.parent_sure = up.parent, up.parent_sure
            c.reasons = [
                r for r in c.reasons if not r.startswith(("übergeordnet", "mehrere Verbindungen", "Kürzel und"))
            ]
            c.reasons.append(f"im selben Kasten wie {up.name} (gestrichelt getrennt)")


def _fold_deputies(cands: list[_Cand]) -> list[_Cand]:
    """Kasten "Staendige Vertretung der Abteilungsleitung" = Posten der Abteilung, keine Einheit."""
    by_key = {c.key: c for c in cands}
    out = []
    for c in cands:
        p = by_key.get(c.parent)
        if c.deputy and p is not None and c.parent_sure:
            p.positions.extend(c.positions)
            p.reasons.append("Ständige Vertretung aus eigenem Kasten als Posten übernommen")
            for o in cands:
                if o.parent == c.key:
                    o.parent = p.key
            continue
        if c.deputy:
            c.reasons.append("Ständige Vertretung: zugehörige Abteilung nicht sicher erkannt")
        out.append(c)
    return out


def _apply_legend(cands: list[_Cand], free: list[_Line]) -> list[_Line]:
    """Fussnote "* Ansprechperson bis auf Weiteres": Stern an der Person -> Bemerkung am Posten."""
    legend = next((ln for ln in free if ln.text.startswith("*") and len(ln.text) > 2), None)
    if legend is None:
        return free
    note = legend.text.lstrip("* ").strip()
    for c in cands:
        for p in c.positions:
            person = p.get("person", "")
            if person.endswith("*"):
                p["person"] = person.rstrip("*").strip()
                p["remark"] = "; ".join(x for x in (p.get("remark", ""), note) if x)
    return [ln for ln in free if ln is not legend]


def analyse_layout(raw: bytes) -> dict[str, Any]:
    boxes, lines, segs, dashes = _boxes_and_lines(raw)
    boxes = _split_dashed(boxes, dashes)
    free = _assign(boxes, lines)
    cands = _candidates(boxes)
    if not cands:
        raise PdfImportError("im PDF wurden keine Kästen mit Text gefunden: kein Organigramm erkannt")
    _parents_from_codes(cands)
    _parents_from_zust(cands)
    _parents_from_lines(cands, segs)
    _parents_from_layout(cands)
    _copy_split_parents(cands)
    _break_cycles(cands)
    cands = _fold_deputies(cands)
    # Zusatzinformationen aus freiem Text (Beauftragte, Personalrat, Gleichstellung)
    rest: list[_Line] = []
    keys = {c.key for c in cands}
    for block in _free_blocks(free):
        key, n = "zusatz-" + _slug(block[0].text), 2
        while key in keys:
            key, n = f"zusatz-{_slug(block[0].text)}-{n}", n + 1
        z = _zusatz(block, key)
        if z is None:
            rest.extend(block)
        else:
            keys.add(key)
            cands.append(z)
    rest = _apply_legend(cands, rest)
    ranked = [c for c in cands if c.rank is not None and not c.parent]
    main = min(ranked, key=lambda c: (c.rank, -c.box.y1)) if ranked else None
    title, version = _title_version(rest)
    units = []
    for c in cands:
        sure_parent = c.parent_sure or (c is main)
        if not c.parent and c is not main and not c.free:
            c.reasons.append("keine übergeordnete Einheit gefunden: steht als eigene Wurzel")
        unsure = (
            not sure_parent or c.free or c.deputy or any(r.startswith(("Typ nicht", "Text im PDF")) for r in c.reasons)
        )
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
                "positions": c.positions,
                "page": c.box.page + 1,
                "extra": c.free,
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


def _build_positions(raw: Any) -> list[Position]:
    out = []
    for p in raw if isinstance(raw, list) else []:
        if not isinstance(p, dict) or not str(p.get("role") or "").strip():
            continue
        status = " ".join(str(p.get("status") or "").split())
        if status and status not in STATUS_WERTE:
            raise PdfImportError("Status eines Postens muss besetzt, unbesetzt oder vertreten sein")
        out.append(
            Position(
                role=" ".join(str(p.get("role")).split())[:300],
                person_name=" ".join(str(p.get("person") or "").split())[:300],
                status=status,
                remark=" ".join(str(p.get("remark") or "").split())[:300],
            )
        )
    return out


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
            positions=_build_positions(u.get("positions")),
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
