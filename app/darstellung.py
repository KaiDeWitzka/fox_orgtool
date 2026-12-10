"""Darstellung anpassen (D-73): Reihenfolge und Farbe je Kaestchen, Querbeziehungen.

Aenderungen kommen als ``{"order": {<eltern-id>: [<kind-ids>]}, "colors": {<id>: "#rrggbb"}}``.
``""`` als Eltern-ID steht fuer die obersten Einheiten, ``""`` als Farbe entfernt die Farbe.
Die Aenderungen werden in die Quelldatei geschrieben (JSON ``layout.order``/``layout.bgColor``,
TTL ``orgt:reihenfolge``/``orgt:hintergrundfarbe``), alle anderen Angaben bleiben unberuehrt.
Gespeichert wird immer als neues Dokument im Verlauf, das Original bleibt erhalten.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from typing import Any

from rdflib import Graph, Literal, URIRef

from .branding import contrast
from .layout import Box
from .models import OrgDocument, Relation, Unit
from .writer import ORGT

INK_DARK = "#14181f"  # wie --ot-fg hell
INK_LIGHT = "#ffffff"
MIN_CONTRAST = 4.5  # WCAG 2.1 AA, normaler Text
MAX_ENTRIES = 5000

_HEX = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
_COLOR_PREDICATES = ("hintergrundfarbe", "bgColor")
_ORDER_PREDICATES = ("reihenfolge",)

# Querbeziehungen, die als eigene Linie gezeichnet werden ("angebunden" hat schon eine, D-61)
REL_LABELS = {
    "betreut": "betreut",
    "dienstaufsicht": "Dienstaufsicht",
    "fachaufsicht": "Fachaufsicht",
    "rechtsaufsicht": "Rechtsaufsicht",
}


class DarstellungError(ValueError):
    """Ungueltige Aenderung; ``public`` ist die deutsche Meldung fuer die Oberflaeche."""

    def __init__(self, public: str) -> None:
        super().__init__(public)
        self.public = public


@dataclass
class Changes:
    order: dict[str, list[str]] = field(default_factory=dict)
    colors: dict[str, str] = field(default_factory=dict)

    @property
    def empty(self) -> bool:
        return not self.order and not self.colors

    def positions(self) -> dict[str, int]:
        """Einheit -> neue Reihenfolge (1-basiert)."""
        return {uid: i + 1 for ids in self.order.values() for i, uid in enumerate(ids)}


def normalize_color(value: str) -> str | None:
    """``#rgb``, ``#rrggbb`` oder ``#rrggbbaa`` -> ``#rrggbb`` (klein); sonst None."""
    m = _HEX.match((value or "").strip())
    if not m:
        return None
    h = m.group(1)
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return "#" + h[:6].lower()


def ink_for(bg: str) -> tuple[str, float] | None:
    """Schriftfarbe mit dem hoeheren Kontrast auf ``bg`` und das Verhaeltnis; None bei
    ungueltiger Farbe."""
    color = normalize_color(bg)
    if color is None:
        return None
    dark, light = contrast(INK_DARK, color), contrast(INK_LIGHT, color)
    return (INK_DARK, dark) if dark >= light else (INK_LIGHT, light)


def check_color(value: str) -> dict[str, Any]:
    """Pruefergebnis fuer die Oberflaeche: Farbe, gewaehlte Schrift, Verhaeltnis, ok."""
    color = normalize_color(value)
    res = ink_for(value)
    if color is None or res is None:
        return {"color": value, "ok": False, "ratio": 0.0, "ink": ""}
    ink, ratio = res
    return {"color": color, "ink": ink, "ratio": round(ratio, 2), "ok": ratio >= MIN_CONTRAST}


def _children_of(doc: OrgDocument) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {"": [u.id for u in doc.organisations]}
    for u in doc.iter_units():
        out[u.id] = [c.id for c in u.children]
    return out


def parse_changes(doc: OrgDocument, payload: Any) -> Changes:
    """Aenderungen gegen das aktuelle Dokument pruefen (IDs, Vollstaendigkeit, Kontrast)."""
    if not isinstance(payload, dict):
        raise DarstellungError("Aenderungen muessen ein Objekt {order, colors} sein")
    order_raw = payload.get("order")
    colors_raw = payload.get("colors")
    order_raw = {} if order_raw is None else order_raw
    colors_raw = {} if colors_raw is None else colors_raw
    if not isinstance(order_raw, dict) or not isinstance(colors_raw, dict):
        raise DarstellungError("order und colors muessen Objekte sein")
    count = len(colors_raw) + sum(len(v) for v in order_raw.values() if isinstance(v, list))
    if count > MAX_ENTRIES:
        raise DarstellungError(f"zu viele Aenderungen (max. {MAX_ENTRIES})")
    ids = [u.id for u in doc.iter_units()]
    dupes = {i for i in ids if ids.count(i) > 1} if len(set(ids)) != len(ids) else set()
    kids = _children_of(doc)
    return Changes(order=_parse_order(order_raw, kids, dupes), colors=_parse_colors(colors_raw, kids, dupes))


def _parse_order(order_raw: dict[Any, Any], kids: dict[str, list[str]], dupes: set[str]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for parent, new in order_raw.items():
        if not isinstance(parent, str) or parent not in kids:
            raise DarstellungError("unbekannte Einheit in der Reihenfolge")
        if not isinstance(new, list) or not all(isinstance(x, str) for x in new):
            raise DarstellungError("Reihenfolge muss eine Liste von Einheiten-IDs sein")
        if sorted(new) != sorted(kids[parent]) or len(set(new)) != len(new):
            raise DarstellungError("Reihenfolge muss genau die Untereinheiten enthalten")
        if dupes & set(new) or parent in dupes:
            raise DarstellungError("Einheiten-ID ist im Dokument nicht eindeutig")
        if new:
            out[parent] = list(new)
    return out


def _parse_colors(colors_raw: dict[Any, Any], kids: dict[str, list[str]], dupes: set[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for uid, value in colors_raw.items():
        if not isinstance(uid, str) or not uid or uid not in kids:
            raise DarstellungError("unbekannte Einheit bei den Farben")
        if uid in dupes:
            raise DarstellungError("Einheiten-ID ist im Dokument nicht eindeutig")
        if not isinstance(value, str):
            raise DarstellungError("Farbe muss als Text (#rrggbb) angegeben werden")
        if value == "":
            out[uid] = ""
            continue
        check = check_color(value)
        if not check["ink"]:
            raise DarstellungError("Farbe muss als #rrggbb angegeben werden")
        if not check["ok"]:
            raise DarstellungError(
                f"Farbe {check['color']} erreicht mit keiner Schriftfarbe {MIN_CONTRAST:g}:1 (WCAG 2.1 AA)"
            )
        out[uid] = check["color"]
    return out


# --- Quelldatei anpassen ------------------------------------------------------------------------


def apply_raw(fmt: str, raw: bytes, changes: Changes, doc: OrgDocument) -> bytes:
    """Aenderungen in die Quelldatei schreiben (JSON oder TTL)."""
    if fmt == "json":
        return _apply_json(raw, changes)
    if fmt == "ttl":
        return _apply_ttl(raw, changes, doc)
    raise DarstellungError("Darstellung anpassen geht nur fuer JSON und TTL")


def _json_id(raw: dict[str, Any], index: int) -> str:
    """Gleiche ID-Ableitung wie parsers._json_unit."""
    value = raw.get("id")
    uid = value if isinstance(value, str) else "" if value is None else json.dumps(value, ensure_ascii=False)
    if uid:
        return uid
    uri = raw.get("uri")
    local = _local(uri.get("uri", "")) if isinstance(uri, dict) else ""
    return local or f"unit-{index}"


def _apply_json(raw: bytes, changes: Changes) -> bytes:
    data = json.loads(raw.decode("utf-8-sig"))
    pos = changes.positions()

    def visit(unit: dict[str, Any], index: int) -> None:
        uid = _json_id(unit, index)
        if uid in pos or uid in changes.colors:
            current = unit.get("layout")
            layout: dict[str, Any] = current if isinstance(current, dict) else {}
            if uid in pos:
                layout["order"] = pos[uid]
            if uid in changes.colors:
                if changes.colors[uid]:
                    layout["bgColor"] = changes.colors[uid]
                else:
                    layout.pop("bgColor", None)
            if layout:
                unit["layout"] = layout
            else:
                unit.pop("layout", None)
        for key in ("departments", "organisations"):
            for i, child in enumerate(unit.get(key) or []):
                if isinstance(child, dict):
                    visit(child, i)

    for i, root in enumerate(data.get("organisations") or []):
        if isinstance(root, dict):
            visit(root, i)
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _local(uri: object) -> str:
    """Wie parsers._local."""
    s = str(uri)
    return s.rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def _apply_ttl(raw: bytes, changes: Changes, doc: OrgDocument) -> bytes:
    g = Graph()
    g.parse(data=raw.decode("utf-8-sig"), format="turtle")
    if "orgt" not in {p for p, _ns in g.namespaces()}:
        g.bind("orgt", ORGT)
    pos = changes.positions()
    by_id: dict[str, Unit] = {u.id: u for u in doc.iter_units()}

    def replace(s: URIRef, names: tuple[str, ...], value: Literal | None) -> None:
        for p, o in list(g.predicate_objects(s)):
            if _local(p) in names:
                g.remove((s, p, o))
        if value is not None:
            g.add((s, ORGT[names[0]], value))

    for uid in set(pos) | set(changes.colors):
        unit = by_id.get(uid)
        if unit is None or not unit.uri:
            raise DarstellungError("Einheit ohne URI kann nicht angepasst werden")
        s = URIRef(unit.uri)
        if uid in pos:
            replace(s, _ORDER_PREDICATES, Literal(pos[uid]))
        if uid in changes.colors:
            color = changes.colors[uid]
            replace(s, _COLOR_PREDICATES, Literal(color) if color else None)
    return g.serialize(format="turtle").encode("utf-8")


# --- Querbeziehungen ------------------------------------------------------------------------------


def cross_relations(doc: OrgDocument) -> list[Relation]:
    """Beziehungen, die als eigene Linie in die Karte kommen: beide Enden im Dokument,
    nicht "angebunden" (eigene Darstellung), keine Doppelten."""
    ids = {u.id for u in doc.iter_units()}
    seen: set[tuple[str, str, str]] = set()
    out: list[Relation] = []
    for r in doc.relations:
        kind = r.kind.strip().lower()
        if kind == "angebunden" or r.source == r.target or r.source not in ids or r.target not in ids:
            continue
        key = (kind, r.source, r.target)
        if key in seen:
            continue
        seen.add(key)
        out.append(r)
    return out


def rel_label(kind: str) -> str:
    k = kind.strip().lower()
    return REL_LABELS.get(k, kind)


def rel_class(kind: str) -> str:
    k = kind.strip().lower()
    return k if k in REL_LABELS else "sonstige"


def _border_point(box: Box, tx: float, ty: float, offset_y: float) -> tuple[float, float]:
    """Schnittpunkt der Linie Kastenmitte -> (tx, ty) mit dem Kastenrand."""
    cx, cy = box.cx, box.y + offset_y + box.h / 2
    dx, dy = tx - cx, ty - cy
    if dx == 0 and dy == 0:
        return cx, cy
    sx = (box.w / 2) / abs(dx) if dx else math.inf
    sy = (box.h / 2) / abs(dy) if dy else math.inf
    t = min(sx, sy)
    return cx + dx * t, cy + dy * t


def rel_curve(a: Box, b: Box, offset_y: float = 0.0) -> tuple[float, float, float, float, float, float]:
    """Quadratische Kurve von Rand zu Rand, seitlich gebogen (damit sie nicht auf den
    senkrechten Unterstellungslinien liegt): (x0, y0, Kontrollpunkt mx, my, x1, y1)."""
    acx, acy = a.cx, a.y + offset_y + a.h / 2
    bcx, bcy = b.cx, b.y + offset_y + b.h / 2
    x0, y0 = _border_point(a, bcx, bcy, offset_y)
    x1, y1 = _border_point(b, acx, acy, offset_y)
    dist = math.hypot(x1 - x0, y1 - y0) or 1.0
    bend = min(80.0, 0.2 * dist)
    mx = (x0 + x1) / 2 - (y1 - y0) / dist * bend
    my = (y0 + y1) / 2 + (x1 - x0) / dist * bend
    return x0, y0, mx, my, x1, y1
