"""Layouts fuer Organigramme: Tidy Tree (Klassik) und Indented Tree (Zeilen).

Ergebnis ist eine Map unit.id -> Box (x, y, w, h) in SVG-Einheiten plus die
Gesamtgroesse. Sunburst/Treemap/Poster folgen in spaeteren Wellen.
"""

from dataclasses import dataclass, field

from .models import OrgDocument, Unit

NODE_H = 60
VGAP = 34  # kompakter: mehr Ebenen passen auf den Bildschirm
HGAP = 12
MARGIN = 24
CHAR_W = 7.2
LINE_H = 16
MAX_NAME_CHARS = 24
MAX_LINES = 2
NODE_MAX_W = 230  # schmalere Kaesten -> weniger horizontale Breite
VGUTTER = 24  # linker Saum fuer Spine-Verbinder bei vertikaler Ausrichtung


@dataclass
class Box:
    x: float
    y: float
    w: float
    h: float

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def bottom(self) -> float:
        return self.y + self.h


@dataclass
class Layout:
    boxes: dict[str, Box] = field(default_factory=dict)
    width: float = 0.0
    height: float = 0.0
    kind: str = "tree"


def wrap_text(text: str, max_chars: int = MAX_NAME_CHARS, max_lines: int = MAX_LINES) -> list[str]:
    """Wortbasiertes Umbrechen auf hoechstens max_lines Zeilen."""
    words = text.split()
    if not words:
        return [""]
    lines: list[str] = []
    cur = ""
    for w in words:
        candidate = f"{cur} {w}".strip()
        if len(candidate) <= max_chars or not cur:
            cur = candidate
        else:
            lines.append(cur)
            cur = w
            if len(lines) == max_lines:
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    if len(lines) == max_lines and cur and lines[-1] != cur:
        lines[-1] = (lines[-1] + " " + cur)[: max_chars - 1] + "…"
    return lines[:max_lines]


def node_size(unit: Unit) -> tuple[float, float]:
    lines = wrap_text(unit.name or unit.alt_name or unit.type or unit.id)
    w = max(140.0, min(float(NODE_MAX_W), max(len(line) for line in lines) * CHAR_W + 24))
    return w, float(NODE_H)


def _is_vertical(unit: Unit) -> bool:
    """suborganizationOrientation=vertical: Kinder werden untereinander statt nebeneinander gestapelt."""
    return unit.orientation.strip().lower() == "vertical"


@dataclass
class _Sub:
    unit: Unit
    width: float
    height: float
    kids: list["_Sub"]
    box: Box | None = None


def _measure(unit: Unit) -> _Sub:
    w, h = node_size(unit)
    kids = [_measure(c) for c in unit.children]
    if not kids:
        return _Sub(unit, w, h, kids)
    if _is_vertical(unit):
        col_w = max(k.width for k in kids)
        width = max(w, col_w) + VGUTTER  # linker Saum fuer die Spine-Linie
        height = h + VGAP + sum(k.height for k in kids) + VGAP * (len(kids) - 1)
    else:
        width = max(w, sum(k.width for k in kids) + HGAP * (len(kids) - 1))
        height = h + VGAP + max(k.height for k in kids)
    return _Sub(unit, width, height, kids)


def _place(sub: _Sub, x: float, y: float) -> Box:
    w, h = node_size(sub.unit)
    if sub.kids and _is_vertical(sub.unit):
        box = Box(x + VGUTTER + (sub.width - VGUTTER - w) / 2, y, w, h)
        sub.box = box
        col_w = sub.width - VGUTTER
        child_y = y + h + VGAP
        for k in sub.kids:
            _place(k, x + VGUTTER + (col_w - k.width) / 2, child_y)
            child_y += k.height + VGAP
        return box
    box = Box(x + (sub.width - w) / 2, y, w, h)
    sub.box = box
    if sub.kids:
        total = sum(k.width for k in sub.kids) + HGAP * (len(sub.kids) - 1)
        child_x = box.cx - total / 2
        for k in sub.kids:
            _place(k, child_x, y + h + VGAP)
            child_x += k.width + HGAP
    return box


def tree_layout(doc: OrgDocument) -> Layout:
    """Klassischer Organigramm-Baum, Wurzeln nebeneinander.

    Einheiten mit suborganizationOrientation=vertical stapeln ihre Kinder in einer
    Spalte (statt nebeneinander) -> der Baum wird schmaler und tiefer.
    """
    boxes: dict[str, Box] = {}
    x = float(MARGIN)
    max_bottom = 0.0
    subs = [_measure(r) for r in doc.organisations]
    for sub in subs:
        _place(sub, x, float(MARGIN))
        _collect(sub, boxes)
        x += sub.width + HGAP * 2
        max_bottom = max(max_bottom, float(MARGIN) + sub.height)
    return Layout(boxes=boxes, width=x - HGAP + MARGIN, height=max_bottom + MARGIN, kind="tree")


def _collect(sub: _Sub, out: dict[str, Box]) -> None:
    if sub.box is not None:
        out[sub.unit.id] = sub.box
    for k in sub.kids:
        _collect(k, out)


def indented_layout(doc: OrgDocument) -> Layout:
    """Eingerueckte Baumansicht: eine Zeile pro Einheit, Tiefe = Einrueckung."""
    boxes: dict[str, Box] = {}
    row = 0
    indent = 220.0

    def walk(u: Unit, depth: int) -> None:
        nonlocal row
        w = max(220.0, min(640.0, len(u.name) * CHAR_W + 200))
        boxes[u.id] = Box(MARGIN + depth * indent, MARGIN + row * (NODE_H + 18), w, float(NODE_H))
        row += 1
        for c in u.children:
            walk(c, depth + 1)

    for root in doc.organisations:
        walk(root, 0)
    width = MARGIN + max((b.x + b.w for b in boxes.values()), default=0.0)
    height = MARGIN + row * (NODE_H + 18)
    return Layout(boxes=boxes, width=width + MARGIN, height=height, kind="indented")


def make_layout(doc: OrgDocument, kind: str = "tree") -> Layout:
    if kind == "indented":
        return indented_layout(doc)
    return tree_layout(doc)


def edges(doc: OrgDocument, layout: Layout) -> list[tuple[str, str]]:
    """Kanten (Eltern-ID -> Kind-ID) mit vorhandenen Boxen."""
    parents = doc.parent_map()
    return [(p, c) for c, p in parents.items() if p in layout.boxes and c in layout.boxes]


def spine_parents(doc: OrgDocument, layout: Layout) -> set[str]:
    """Eltern-IDs, deren Kinder per Spine-Linie statt Knie verbunden werden.

    Im Indented Tree werden alle Kanten als Spine gefuehrt (Knie wuerden durch die
    dazwischenliegenden Kaesten laufen); im Baum nur bei vertikaler Ausrichtung.
    """
    valid = {p for _c, p in doc.parent_map().items() if p in layout.boxes and _c in layout.boxes}
    if layout.kind == "indented":
        return valid
    by_id = {u.id: u for u in doc.iter_units()}
    return {p for p in valid if (u := by_id.get(p)) is not None and _is_vertical(u)}


def spine_groups(doc: OrgDocument, layout: Layout) -> list[tuple[str, list[str], float]]:
    """(Eltern-ID, Kinder nach y sortiert, spine_x) je Spine-Gruppe.

    spine_x liegt links von ALLEN Kaesten des Teilbaums (bei vertikaler Ausrichtung kann
    ein Kind-Kasten zentriert in seinem breiteren Teilbaum liegen und sonst links ueber
    die Spalte hinausragen), damit die Spine-Linie kein Kaesten-Inneres schneidet.
    """
    spines = spine_parents(doc, layout)
    groups: dict[str, list[str]] = {}
    for child, parent in doc.parent_map().items():
        if parent in spines and parent in layout.boxes and child in layout.boxes:
            groups.setdefault(parent, []).append(child)
    by_id = {u.id: u for u in doc.iter_units()}
    out: list[tuple[str, list[str], float]] = []
    for parent, kids in groups.items():
        kids.sort(key=lambda k: layout.boxes[k].y)
        pb = layout.boxes[parent]
        if layout.kind == "indented":
            spine_x = pb.x - 24.0
        else:
            sub_boxes = [layout.boxes[u.id] for u in by_id[parent].iter_units() if u.id in layout.boxes]
            spine_x = min(b.x for b in sub_boxes) - 12.0
        out.append((parent, kids, spine_x))
    return out
