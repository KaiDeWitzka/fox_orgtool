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
CHAR_W = 7.6  # etwas Puffer, damit 13px-Text sicher in das Kastenmass passt
LINE_H = 16
MAX_NAME_CHARS = 24
MAX_LINES = 2
NODE_MAX_W = 230  # schmalere Kaesten -> weniger horizontale Breite
VGUTTER = 24  # linker Saum fuer Spine-Verbinder (vertikale Spalte)
LGAP = 24  # Spalt zwischen Nicht-Blatt-Zeile und Blatt-Spalte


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
    """Wortbasiertes Umbrechen auf hoechstens max_lines Zeilen.

    Worte, die laenger als max_chars sind (z. B. lange IDs ohne Leerzeichen), werden
    hart getrennt, damit keine Zeile das Kastenmass ueberschreitet; abgeschnittener
    Text endet mit Ellipsis.
    """
    words = text.split()
    if not words:
        return [""]
    pieces: list[str] = []
    for w in words:
        while len(w) > max_chars:
            pieces.append(w[:max_chars])
            w = w[max_chars:]
        if w:
            pieces.append(w)
    lines: list[str] = []
    cur = ""
    truncated = False
    for p in pieces:
        if len(lines) >= max_lines:
            truncated = True
            break
        candidate = f"{cur} {p}".strip()
        if len(candidate) <= max_chars or not cur:
            cur = candidate
        else:
            lines.append(cur)
            cur = p
    if cur and len(lines) < max_lines:
        lines.append(cur)
    elif cur:
        truncated = True
    if truncated and lines:
        lines[-1] = lines[-1][: max_chars - 1] + "…"
    return lines[:max_lines]


def node_size(unit: Unit) -> tuple[float, float]:
    lines = wrap_text(unit.name or unit.alt_name or unit.type or unit.id)
    w = max(140.0, min(float(NODE_MAX_W), max(len(line) for line in lines) * CHAR_W + 24))
    return w, float(NODE_H)


def _is_vertical(unit: Unit) -> bool:
    """suborganizationOrientation=vertical: Kinder werden untereinander statt nebeneinander gestapelt."""
    return unit.orientation.strip().lower() == "vertical"


def _split_subs(kids: list["_Sub"]) -> tuple[list["_Sub"], list["_Sub"]]:
    """Kinder mit eigenen Untereinheiten vs. Blatt-Kaestchen (keine Zuweisung, z. B. Stabsstelle/Beauftragtenstelle ohne Untereinheiten).

    Blatt-Kaestchen werden platzsparender in einer Spalte untereinander gestapelt statt
    nebeneinander in die Breite zu ziehen.
    """
    return [k for k in kids if k.kids], [k for k in kids if not k.kids]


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
        return _Sub(unit, width, height, kids)
    non_leaf, leaves = _split_subs(kids)
    row_w = sum(k.width for k in non_leaf) + HGAP * max(len(non_leaf) - 1, 0)
    col_w = max((k.width for k in leaves), default=0.0)
    if non_leaf and leaves:
        width = max(w, row_w + LGAP + col_w)  # Zeile + Blatt-Spalte rechts
    elif non_leaf:
        width = max(w, row_w)
    else:
        width = max(w, col_w) + VGUTTER  # nur Blatt-Kinder: Spalte mittig mit Saum
    row_h = max((k.height for k in non_leaf), default=0.0)
    col_h = sum(k.height for k in leaves) + VGAP * max(len(leaves) - 1, 0)
    height = h + VGAP + max(row_h, col_h)
    return _Sub(unit, width, height, kids)


def _place(sub: _Sub, x: float, y: float) -> Box:
    w, h = node_size(sub.unit)
    non_leaf, leaves = _split_subs(sub.kids)
    if sub.kids and (_is_vertical(sub.unit) or not non_leaf):
        # Spalte unter dem Elternteil (vertikale Ausrichtung oder nur Blatt-Kinder)
        box = Box(x + VGUTTER + (sub.width - VGUTTER - w) / 2, y, w, h)
        sub.box = box
        col_w = sub.width - VGUTTER
        child_y = y + h + VGAP
        for k in sub.kids:
            _place(k, x + VGUTTER + (col_w - k.width) / 2, child_y)
            child_y += k.height + VGAP
        return box
    row_w = sum(k.width for k in non_leaf) + HGAP * max(len(non_leaf) - 1, 0)
    col_w = max((k.width for k in leaves), default=0.0)
    block_w = row_w + (LGAP + col_w if leaves else 0.0)
    block_x = x + (sub.width - block_w) / 2
    # Elternteil zentriert ueber der Nicht-Blatt-Zeile (damit Knie die Spine nicht kreuzen)
    box_x = block_x + (row_w - w) / 2 if w <= row_w else x + (sub.width - w) / 2
    box = Box(box_x, y, w, h)
    sub.box = box
    child_y = y + h + VGAP
    child_x = block_x
    for k in non_leaf:
        _place(k, child_x, child_y)
        child_x += k.width + HGAP
    leaf_y = child_y
    for k in leaves:
        _place(k, block_x + row_w + LGAP + (col_w - k.width) / 2, leaf_y)
        leaf_y += k.height + VGAP
    return box


def tree_layout(doc: OrgDocument) -> Layout:
    """Klassischer Organigramm-Baum.

    Wurzeln mit Untereinheiten stehen nebeneinander; **Blatt-Wurzeln** (Top-Level-
    Kaestchen ohne Zuweisung (im pseudonymisierten Beispiel z. B. Beauftragtenstelle B1,
    Beratungsgremium G1) stapeln sich in einer Spalte rechts daneben statt in eine breite
    Zeile gezogen zu werden. Einheiten mit suborganizationOrientation=vertical
    stapeln ihre Kinder in einer Spalte; Blatt-Kinder horizontaler Eltern in einer
    Spalte rechts daneben -> insgesamt schmaler statt breiter.
    """
    boxes: dict[str, Box] = {}
    subs = [_measure(r) for r in doc.organisations]
    main = [s for s in subs if s.kids]
    leaf_roots = [s for s in subs if not s.kids]
    x = float(MARGIN)
    for sub in main:
        _place(sub, x, float(MARGIN))
        _collect(sub, boxes)
        x += sub.width + HGAP * 2
    if leaf_roots:
        col_w = max(s.width for s in leaf_roots)
        col_x = x + LGAP if main else float(MARGIN)
        y = float(MARGIN)
        for s in leaf_roots:
            _place(s, col_x + (col_w - s.width) / 2, y)
            _collect(s, boxes)
            y += s.height + VGAP
    width = max((b.x + b.w for b in boxes.values()), default=0.0) + MARGIN
    height = max((b.bottom for b in boxes.values()), default=0.0) + MARGIN
    return Layout(boxes=boxes, width=width, height=height, kind="tree")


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


def spine_edge_set(doc: OrgDocument, layout: Layout) -> set[tuple[str, str]]:
    """(Eltern, Kind)-Paare, die per Spine-Linie statt Knie verbunden werden.

    Indented Tree: alle Kanten (Knie wuerden durch zwischenliegende Kaesten laufen).
    Baum: alle Kinder vertikaler Eltern sowie Blatt-Kinder horizontaler Eltern — die
    werden in einer Spalte gestapelt und brauchen ebenfalls eine Spine.
    """
    parents = doc.parent_map()
    if layout.kind == "indented":
        return {(p, c) for c, p in parents.items() if p in layout.boxes and c in layout.boxes}
    by_id = {u.id: u for u in doc.iter_units()}
    out: set[tuple[str, str]] = set()
    for child, parent in parents.items():
        if parent not in layout.boxes or child not in layout.boxes:
            continue
        pu = by_id.get(parent)
        cu = by_id.get(child)
        if pu is None or cu is None:
            continue
        if _is_vertical(pu) or not cu.children:
            out.add((parent, child))
    return out


def spine_parents(doc: OrgDocument, layout: Layout) -> set[str]:
    """Eltern-IDs mit mindestens einer Spine-Kante."""
    return {p for p, _c in spine_edge_set(doc, layout)}


def spine_groups(doc: OrgDocument, layout: Layout) -> list[tuple[str, list[str], float, str]]:
    """(Eltern-ID, Spine-Kinder nach y sortiert, spine_x, Seite 'links'/'rechts').

    spine_x liegt so, dass die Spine-Linie kein Kaesten-Inneres schneidet: bei Spalten
    mittig unter dem Elternteil links von ALLEN Teilbaum-Kaesten, bei der Blatt-Spalte
    rechts im Spalt zwischen Nicht-Blatt-Zeile und Blatt-Spalte.
    """
    by_id = {u.id: u for u in doc.iter_units()}
    parents = doc.parent_map()
    spine = spine_edge_set(doc, layout)
    groups: dict[str, list[str]] = {}
    for child, parent in parents.items():
        if (parent, child) in spine:
            groups.setdefault(parent, []).append(child)
    out: list[tuple[str, list[str], float, str]] = []
    for parent, kids in groups.items():
        kids.sort(key=lambda k: layout.boxes[k].y)
        pb = layout.boxes[parent]
        if layout.kind == "indented":
            out.append((parent, kids, pb.x - 24.0, "links"))
            continue
        pu = by_id[parent]
        children = [c for c, p in parents.items() if p == parent]
        if _is_vertical(pu) or all(not by_id[c].children for c in children):
            sub_boxes = [layout.boxes[u.id] for u in pu.iter_units() if u.id in layout.boxes]
            out.append((parent, kids, min(b.x for b in sub_boxes) - 12.0, "links"))
        else:
            out.append((parent, kids, min(layout.boxes[k].x for k in kids) - 12.0, "rechts"))
    return out
