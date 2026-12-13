"""Layouts fuer Organigramme: Tidy Tree (Klassik), Indented Tree (Zeilen),
Sunburst/Radial (polar) und Treemap (W23/D-19).

Ergebnis ist eine Map unit.id -> Box (x, y, w, h) in SVG-Einheiten plus die
Gesamtgroesse.
"""

import math
from dataclasses import dataclass, field

from reportlab.pdfbase import pdfmetrics

from .colors import is_staff, rank_map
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
    # Baum: Stab-ID -> Eltern-ID fuer Staebe, die seitlich neben ihrer Einheit stehen (D-30)
    staff: dict[str, str] = field(default_factory=dict)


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


def box_lines(unit: Unit, with_positions: bool = False) -> list[str]:
    """Textzeilen eines Kastens: Name, Typ und (mit_positions=True, z. B. PDF-Druck)
    bis zu zwei Posten als 'Person (Rolle)' — wie im Ziel-PDF inline im Kasten."""
    label = unit.name or unit.alt_name or unit.type or unit.id
    lines = wrap_text(label)
    if unit.type and unit.type != label:
        lines.append(wrap_text(unit.type, max_lines=1)[0])  # Typ als eigene Zeile (mit Ellipsis statt mitten im Wort)
    if with_positions:
        for pos in unit.positions[:2]:
            txt = pos.person_name or pos.role or ""
            if pos.role and pos.person_name:
                txt = f"{pos.person_name} ({pos.role})"
            if txt:
                lines.extend(wrap_text(txt, max_lines=1))
    return lines


def est_text_width(s: str, font_px: float = 13.0) -> float:
    """Konservative Schaetzung der Textbreite in px (fette 13px-Schrift): Grossbuchstaben
    und Ziffern sind breit, Kleinbuchstaben schmal — damit Text nie aus dem Kasten ragt."""
    w = 0.0
    for ch in s:
        if ch.isupper() or ch.isdigit():
            w += 0.70
        elif ch == " ":
            w += 0.30
        elif ch in "…-.,:;()/\\":
            w += 0.38
        else:
            w += 0.54
    return w * font_px * 1.05


def fit_text(text: str, font_px: float, max_w: float) -> str:
    """Text mit Ellipsis so kuerzen, dass er in max_w passt (z. B. Header-Titel im Sunburst)."""
    if est_text_width(text, font_px) <= max_w:
        return text
    out = text
    while out and est_text_width(out + "…", font_px) > max_w:
        out = out[:-1]
    return out + "…"


def type_width(text: str) -> float:
    """Breite der Typ-Zeile der Karte (Design D-63): Grossbuchstaben 10 px, 0,06 em Sperrung."""
    return est_text_width(text.upper(), 10.0) + 0.6 * len(text)


def head_width(unit: Unit) -> float:
    """Breite der Kopfzeile (Kuerzel-Chip + Typ) in der Bildschirm-Karte; 0 ohne Typzeile."""
    label = unit.name or unit.alt_name or unit.type or unit.id
    if not unit.type or unit.type == label:
        return 0.0
    chip = est_text_width(unit.alt_name, 11.0) + 18.0 if unit.alt_name and unit.alt_name != label else 14.0
    return chip + type_width(unit.type) + 4.0  # etwas Luft, die Schaetzung ist knapp


def node_size(unit: Unit, with_positions: bool = False) -> tuple[float, float]:
    lines = box_lines(unit, with_positions)
    text_w = max(est_text_width(line) for line in lines)
    if not with_positions:  # Bildschirm-Karte: Kopfzeile darf nicht gekuerzt werden, wenn Platz ist
        text_w = max(text_w, head_width(unit))
    w = max(140.0, min(float(NODE_MAX_W), text_w + 24.0))
    h = max(float(NODE_H), 16.0 + LINE_H * len(lines) + 6.0)
    return w, h


def _is_vertical(unit: Unit) -> bool:
    """suborganizationOrientation=vertical: Kinder werden untereinander statt nebeneinander gestapelt."""
    return unit.orientation.strip().lower() == "vertical"


def _split_subs(kids: list[_Sub]) -> tuple[list[_Sub], list[_Sub]]:
    """Kinder mit eigenen Untereinheiten vs. Blatt-Kaestchen (keine Zuweisung, z. B. Beauftragtenstelle ohne Untereinheiten).

    Blatt-Kaestchen werden platzsparender in einer Spalte untereinander gestapelt statt
    nebeneinander in die Breite zu ziehen. Seitliche Staebe zaehlen nicht als Kinder.
    """
    return [k for k in kids if k.kids], [k for k in kids if not k.kids]


SGAP = 24  # Abstand zwischen Einheit und seitlichem Stab


def staff_beside(doc: OrgDocument) -> dict[str, str]:
    """Stab-ID -> Eltern-ID: Staebe ohne eigene Untereinheiten stehen im Baum seitlich neben
    ihrer Einheit auf derselben Zeile (D-30). Staebe mit Untereinheiten und Staebe als
    Wurzel bleiben normale Einheiten."""
    out: dict[str, str] = {}
    for u in doc.iter_units():
        for c in u.children:
            if is_staff(c) and not c.children:
                out[c.id] = u.id
    return out


@dataclass
class _Sub:
    unit: Unit
    width: float
    cx_off: float  # Abstand linker Rand des Teilbaums -> Mittelachse des Eltern-Kastens
    kids: list[_Sub]
    right_staff: list[Unit] = field(default_factory=list)
    left_staff: list[Unit] = field(default_factory=list)
    box: Box | None = None


@dataclass
class _Ctx:
    staff: dict[str, str]
    row: dict[str, int]  # unit.id -> Zeile im Baum (Ebene, nie ueber dem Elternteil)
    row_top: list[float]
    with_positions: bool
    boxes: dict[str, Box] = field(default_factory=dict)


def _staff_sides(unit: Unit, ctx: _Ctx) -> tuple[list[Unit], list[Unit]]:
    """Staebe abwechselnd rechts/links (erster rechts). Einheiten ohne eigene Untereinheiten
    haengen alle Staebe rechts an (verkettet): Steht so eine Einheit in einer Blatt-Spalte,
    bleibt ihre linke Seite fuer den Zubringer von der Spine frei."""
    staffs = [c for c in unit.children if c.id in ctx.staff]
    if not any(c.id not in ctx.staff for c in unit.children):
        return staffs, []
    return staffs[0::2], staffs[1::2]


def _side_ext(staffs: list[Unit], ctx: _Ctx) -> float:
    return sum(node_size(s, ctx.with_positions)[0] + SGAP for s in staffs)


def _measure(unit: Unit, ctx: _Ctx) -> _Sub:
    w, _h = node_size(unit, ctx.with_positions)
    kids = [_measure(c, ctx) for c in unit.children if c.id not in ctx.staff]
    non_leaf, leaves = _split_subs(kids)
    right, left = _staff_sides(unit, ctx)
    head_l = w / 2 + _side_ext(left, ctx)
    head_r = w / 2 + _side_ext(right, ctx)
    if not kids:
        return _Sub(unit, head_l + head_r, head_l, kids, right, left)
    if _is_vertical(unit) or not non_leaf:
        # Spalte: Kaesten zentriert unter dem Elternteil (gerade Mittellinie)
        col_l = max(k.cx_off for k in kids)
        col_r = max(k.width - k.cx_off for k in kids)
        lft, rgt = max(head_l, col_l), max(head_r, col_r)
        return _Sub(unit, lft + rgt, lft, kids, right, left)
    _row_w, _col_l, block_w, c = _row_geometry(non_leaf, leaves)
    lft, rgt = max(head_l, c), max(head_r, block_w - c)
    return _Sub(unit, lft + rgt, lft, kids, right, left)


def _row_geometry(non_leaf: list[_Sub], leaves: list[_Sub]) -> tuple[float, float, float, float]:
    """Gemischter horizontaler Elternteil: (Breite der Nicht-Blatt-Zeile, linker Teil der
    Blatt-Spalte bis zur Achse, Blockbreite, Achse des Elternteils ab Blockanfang).
    Die Blatt-Spalte richtet die Kaesten auf einer Achse aus; Teilbaeume mit seitlichen
    Staeben sind asymmetrisch, deshalb linke/rechte Ausdehnung getrennt (D-30)."""
    row_w = sum(k.width for k in non_leaf) + HGAP * max(len(non_leaf) - 1, 0)
    col_l = max((k.cx_off for k in leaves), default=0.0)
    col_r = max((k.width - k.cx_off for k in leaves), default=0.0)
    block_w = row_w + (LGAP + col_l + col_r if leaves else 0.0)
    # Elternteil mittig ueber den Achsen des ersten und letzten Kindes der Zeile - auch wenn
    # er breiter ist (sonst kaeme sein Knie ueber der Blatt-Spalte heraus und kreuzte ein
    # hoeher stehendes Blatt); seine Breite deckt _measure ueber head_l/head_r ab
    first = non_leaf[0].cx_off
    last = row_w - non_leaf[-1].width + non_leaf[-1].cx_off
    c = (first + last) / 2
    return row_w, col_l, block_w, c


def _place(sub: _Sub, x: float, y_min: float, ctx: _Ctx) -> float:
    """Setzt den Teilbaum mit linkem Rand x; Kasten-Oberkante = max(y_min, Zeile der Ebene).
    Gibt die Unterkante des ganzen Teilbaums zurueck."""
    u = sub.unit
    w, h = node_size(u, ctx.with_positions)
    y = max(y_min, ctx.row_top[ctx.row[u.id]])
    cx = x + sub.cx_off
    box = Box(cx - w / 2, y, w, h)
    sub.box = box
    ctx.boxes[u.id] = box
    bottom = box.bottom
    sx = box.x + w + SGAP
    for s in sub.right_staff:
        sw, sh = node_size(s, ctx.with_positions)
        ctx.boxes[s.id] = Box(sx, y, sw, sh)
        sx += sw + SGAP
        bottom = max(bottom, y + sh)
    sx = box.x - SGAP
    for s in sub.left_staff:
        sw, sh = node_size(s, ctx.with_positions)
        sx -= sw
        ctx.boxes[s.id] = Box(sx, y, sw, sh)
        sx -= SGAP
        bottom = max(bottom, y + sh)
    if not sub.kids:
        return bottom
    child_min = bottom + VGAP
    non_leaf, leaves = _split_subs(sub.kids)
    if _is_vertical(u) or not non_leaf:
        nxt = child_min
        for k in sub.kids:
            nxt = _place(k, cx - k.cx_off, nxt, ctx) + VGAP
        return nxt - VGAP
    row_w, col_l, _block_w, c = _row_geometry(non_leaf, leaves)
    block_x = cx - c
    child_x = block_x
    for k in non_leaf:
        bottom = max(bottom, _place(k, child_x, child_min, ctx))
        child_x += k.width + HGAP
    col_cx = block_x + row_w + LGAP + col_l
    nxt = child_min
    # Blatt-Spalte von oben nach Ebene (z. B. PStS vor Referat), sonst Quellreihenfolge
    for k in sorted(leaves, key=lambda s: ctx.row[s.unit.id]):
        nxt = _place(k, col_cx - k.cx_off, nxt, ctx) + VGAP
        bottom = max(bottom, nxt - VGAP)
    return bottom


def _tree_rows(doc: OrgDocument, staff: dict[str, str], with_positions: bool) -> tuple[dict[str, int], list[float]]:
    """Zeile je Einheit = Ebene (rank_map), aber nie auf oder ueber der Zeile des Elternteils;
    seitliche Staebe stehen auf der Zeile ihrer Einheit. Zeilenhoehe = hoechster Kasten."""
    rank = rank_map(doc)
    row: dict[str, int] = {}

    def walk(u: Unit, parent_row: int | None) -> None:
        if parent_row is None:
            r = rank[u.id]
        elif u.id in staff:
            r = parent_row
        else:
            r = max(rank[u.id], parent_row + 1)
        row[u.id] = r
        for c in u.children:
            walk(c, r)

    for root in doc.organisations:
        walk(root, None)
    n = max(row.values(), default=0) + 1
    heights = [0.0] * n
    for u in doc.iter_units():
        heights[row[u.id]] = max(heights[row[u.id]], node_size(u, with_positions)[1])
    tops = [float(MARGIN)]
    for i in range(1, n):
        tops.append(tops[-1] + (heights[i - 1] or NODE_H) + VGAP)
    return row, tops


def _with_attached(doc: OrgDocument, attach: dict[str, str]) -> OrgDocument:
    """Nur fuers Platzieren: angebundene Wurzeln als erste Kinder ihres Ziels (direkt neben dem
    Ziel, Staebe weiter aussen). Das Dokument selbst bleibt unveraendert - keine Unterstellung."""
    lay = doc.model_copy(deep=True)
    moved = {r.id: r for r in lay.organisations if r.id in attach}
    lay.organisations = [r for r in lay.organisations if r.id not in attach]
    by_target: dict[str, list[Unit]] = {}
    for sid, tid in attach.items():
        by_target.setdefault(tid, []).append(moved[sid])
    for tid, units in by_target.items():
        target = lay.find(tid)
        if target is not None:
            target.children[0:0] = units
    return lay


def tree_layout(doc: OrgDocument, with_positions: bool = False) -> Layout:
    """Klassischer Organigramm-Baum.

    Jede Ebene (Leitung, StS/PStS, Abteilung, Unterabteilung/Referatsgruppe, Referat) hat
    eine feste Zeile (D-30): eine Abteilung direkt unter der Leitung steht auf derselben
    Zeile wie die Abteilungen unter dem Staatssekretaer, ihr Verbinder laeuft durch die
    freie Zeile darueber. Staebe ohne Untereinheiten stehen seitlich neben ihrer Einheit
    auf derselben Zeile. Wurzeln mit Untereinheiten stehen nebeneinander; **Blatt-Wurzeln**
    (Top-Level-Kaestchen ohne Zuweisung, im pseudonymisierten Beispiel z. B.
    Beauftragtenstelle B1, Beratungsgremium G1) stapeln sich in einer Spalte rechts daneben.
    Einheiten mit suborganizationOrientation=vertical stapeln ihre Kinder zentriert in einer
    Spalte unter sich (gerade Mittellinie durch die Luecken, wie im Ziel-PDF); Blatt-Kinder
    horizontaler Eltern stehen in einer Spalte rechts daneben -> schmaler statt breiter.
    with_positions=True (PDF-Druck) rendert Posten (Person, Rolle) inline im Kasten.
    """
    attach = doc.attached_map()
    lay = _with_attached(doc, attach) if attach else doc
    staff = staff_beside(lay)
    staff.update(attach)  # angebundene Einheiten stehen wie Staebe seitlich am Ziel (D-61)
    row, tops = _tree_rows(lay, staff, with_positions)
    ctx = _Ctx(staff=staff, row=row, row_top=tops, with_positions=with_positions)
    subs = [_measure(r, ctx) for r in lay.organisations]
    main = [s for s in subs if s.kids or s.left_staff or s.right_staff]
    leaf_roots = [s for s in subs if s not in main]
    x = float(MARGIN)
    for sub in main:
        _place(sub, x, float(MARGIN), ctx)
        x += sub.width + HGAP * 2
    if leaf_roots:
        col_w = max(s.width for s in leaf_roots)
        col_x = x + LGAP if main else float(MARGIN)
        y = float(MARGIN)
        for s in leaf_roots:
            y = _place(s, col_x + (col_w - s.width) / 2, y, ctx) + VGAP
    boxes = ctx.boxes
    width = max((b.x + b.w for b in boxes.values()), default=0.0) + MARGIN
    height = max((b.bottom for b in boxes.values()), default=0.0) + MARGIN
    return Layout(boxes=boxes, width=width, height=height, kind="tree", staff=staff)


def indented_layout(doc: OrgDocument, with_positions: bool = False) -> Layout:
    """Eingerueckte Baumansicht: eine Zeile pro Einheit, Tiefe = Einrueckung."""
    boxes: dict[str, Box] = {}
    y = float(MARGIN)
    indent = 220.0

    def walk(u: Unit, depth: int) -> float:
        nonlocal y
        w, h = node_size(u, with_positions)
        w = max(220.0, min(640.0, w))
        boxes[u.id] = Box(MARGIN + depth * indent, y, w, h)
        y += h + 18
        for c in u.children:
            walk(c, depth + 1)
        return y

    for root in doc.organisations:
        walk(root, 0)
    width = MARGIN + max((b.x + b.w for b in boxes.values()), default=0.0)
    return Layout(boxes=boxes, width=width + MARGIN, height=y + MARGIN, kind="indented")


def make_layout(doc: OrgDocument, kind: str = "tree", with_positions: bool = False) -> Layout | RadialLayout:
    if kind == "indented":
        return indented_layout(doc, with_positions)
    if kind == "sunburst":
        return sunburst_layout(doc)
    if kind == "radial":
        return radial_layout(doc)
    if kind == "treemap":
        return treemap_layout(doc, with_positions)
    if kind == "force":
        return force_layout(doc)
    if kind == "matrix" and doc.matrix is not None:
        return matrix_layout(doc, with_positions)
    return tree_layout(doc, with_positions)


# --- Matrix (D-75): Leitung oben, Raster Zeilen x Spalten, uebrige Einheiten seitlich --------

MX_ROW_HEAD_W = 250.0
MX_COL_W = 170.0
MX_MIN_H = 64.0
MX_GAP = 8.0
MX_SIDE_W = 250.0
MX_SIDE_GAP = 24.0
# D-83 (W38): Aufgabe und verantwortliche Person in der Zelle
CELL_FONT = 12.0
CELL_RESP_FONT = 11.0
CELL_LINE = 15.0
CELL_PAD = 10.0
CELL_MAX_LINES = 5


def cell_lines(text: str, max_w: float, font_px: float = CELL_FONT, max_lines: int = CELL_MAX_LINES) -> list[str]:
    """Aufgabentext wortweise auf die Zellbreite umbrechen, hoechstens ``max_lines`` Zeilen;
    ein abgeschnittener Rest endet mit Ellipsis. Ueberlange Woerter werden gekuerzt."""
    lines: list[str] = []
    cur = ""
    words = text.split()
    for i, w in enumerate(words):
        cand = f"{cur} {w}" if cur else w
        if est_text_width(cand, font_px) <= max_w:
            cur = cand
            continue
        if cur:
            lines.append(cur)
        cur = fit_text(w, font_px, max_w)
        if len(lines) == max_lines:
            break
        if len(lines) == max_lines - 1 and i < len(words) - 1:
            rest = " ".join([cur, *words[i + 1 :]])
            lines.append(fit_text(rest, font_px, max_w))
            return lines
    if cur and len(lines) < max_lines:
        lines.append(cur)
    return lines


@dataclass
class MatrixLayout(Layout):
    """Boxen fuer Leitung (``bars``), Kopfzeilen/-spalten und Seitenleiste stehen in ``boxes``
    (klickbar wie im Baum); ``cells`` sind die Kreuzungen (Zeile, Spalte, Kasten)."""

    bars: list[str] = field(default_factory=list)
    rows: list[str] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)
    side: list[tuple[str, int]] = field(default_factory=list)  # (ID, Tiefe) der Seitenleiste
    cells: list[tuple[str, str, Box]] = field(default_factory=list)
    # D-83 (W38): (Zeile, Spalte) -> (Textzeilen der Aufgabe, gekuerzter Name der Person)
    cell_text: dict[tuple[str, str], tuple[list[str], str]] = field(default_factory=dict)
    grid: Box = field(default_factory=lambda: Box(0.0, 0.0, 0.0, 0.0))


def _path_to(doc: OrgDocument, target: str) -> list[Unit]:
    def walk(u: Unit, trail: list[Unit]) -> list[Unit] | None:
        trail = [*trail, u]
        if u.id == target:
            return trail
        for c in u.children:
            found = walk(c, trail)
            if found:
                return found
        return None

    for r in doc.organisations:
        found = walk(r, [])
        if found:
            return found
    return []


def matrix_layout(doc: OrgDocument, with_positions: bool = False) -> MatrixLayout:
    m = doc.matrix
    if m is None:
        raise ValueError("Dokument hat keine Matrix")
    units = {u.id: u for u in doc.iter_units()}
    in_grid = set(m.rows) | set(m.columns)
    lay = MatrixLayout(kind="matrix", rows=list(m.rows), columns=list(m.columns))
    x0, y = float(MARGIN), float(MARGIN)
    grid_w = MX_ROW_HEAD_W + len(m.columns) * (MX_COL_W + MX_GAP)
    # Leitung: Pfad von der Wurzel bis zum Owner als volle Balken ueber dem Raster
    for u in _path_to(doc, m.owner):
        h = max(48.0, node_size(u, with_positions)[1])
        lay.boxes[u.id] = Box(x0, y, grid_w - MX_GAP, h)
        lay.bars.append(u.id)
        y += h + MX_GAP
    top_grid = y + MX_GAP
    # Spaltenkoepfe
    head_h = max([MX_MIN_H] + [node_size(units[c], with_positions)[1] for c in m.columns])
    for i, cid in enumerate(m.columns):
        lay.boxes[cid] = Box(x0 + MX_ROW_HEAD_W + i * (MX_COL_W + MX_GAP), top_grid, MX_COL_W, head_h)
    y = top_grid + head_h + MX_GAP
    inner = MX_COL_W - 2 * CELL_PAD
    for mc in m.cells:
        lines = cell_lines(mc.label, inner) if mc.label else []
        who = fit_text(mc.responsible, CELL_RESP_FONT, inner) if mc.responsible else ""
        if lines or who:
            lay.cell_text[(mc.row, mc.column)] = (lines, who)

    def cell_h(rid: str) -> float:
        hs = [
            2 * CELL_PAD + len(lines) * CELL_LINE + (CELL_LINE + 2 if who else 0)
            for (r, _c), (lines, who) in lay.cell_text.items()
            if r == rid
        ]
        return max(hs, default=0.0)

    for rid in m.rows:
        h = max(MX_MIN_H, node_size(units[rid], with_positions)[1], cell_h(rid))
        lay.boxes[rid] = Box(x0, y, MX_ROW_HEAD_W - MX_GAP, h)
        for i, cid in enumerate(m.columns):
            lay.cells.append((rid, cid, Box(x0 + MX_ROW_HEAD_W + i * (MX_COL_W + MX_GAP), y, MX_COL_W, h)))
        y += h + MX_GAP
    lay.grid = Box(x0, top_grid, grid_w - MX_GAP, y - MX_GAP - top_grid)
    bottom = y
    # Seitenleiste: uebrige Untereinheiten des Owners samt ihren Untereinheiten
    owner = units.get(m.owner)
    sx, sy = x0 + grid_w - MX_GAP + MX_SIDE_GAP, float(MARGIN)
    if owner is not None:

        def side(u: Unit, depth: int) -> None:
            nonlocal sy
            h = max(48.0, node_size(u, with_positions)[1])
            lay.boxes[u.id] = Box(sx + depth * 16.0, sy, MX_SIDE_W - depth * 16.0, h)
            lay.side.append((u.id, depth))
            sy += h + MX_GAP
            for c in u.children:
                if c.id not in in_grid:
                    side(c, depth + 1)

        for c in owner.children:
            if c.id not in in_grid:
                side(c, 0)
    has_side = bool(lay.side)
    lay.width = x0 + grid_w - MX_GAP + (MX_SIDE_GAP + MX_SIDE_W if has_side else 0.0) + MARGIN
    lay.height = max(bottom, sy) + MARGIN
    return lay


# --- Treemap (W23/D-19): Flaeche proportional zur Blattzahl, squarified rekursiv --------------

TM_PAD = 6.0  # Innenabstand Eltern-Kasten um die Kinder
TM_HEAD = 22.0  # Titelband des Eltern-Kastens
TM_GAP = 3.0  # Luecke zwischen Kacheln
TM_W = 1800.0  # Gesamtflaeche der Wurzeln


def _worst_aspect(row: list[float], side: float, scale: float) -> float:
    s = sum(row) * scale
    if s <= 0 or side <= 0:
        return float("inf")
    mx = max(row) * scale
    mn = min(row) * scale
    return max(side * side * mx / (s * s), s * s / (side * side * mn))


def _squarify(items: list[tuple[str, float]], x: float, y: float, w: float, h: float) -> dict[str, Box]:
    """Squarified Treemap (Bruls et al.): items = [(id, Flaeche)] absteigend sortiert."""
    total = sum(a for _, a in items)
    if total <= 0 or w <= 0 or h <= 0:
        return {}
    scale = (w * h) / total
    rects: dict[str, Box] = {}
    row: list[tuple[str, float]] = []
    cx, cy, cw, ch = x, y, w, h

    def lay_row() -> None:
        nonlocal cx, cy, cw, ch, row
        row_area = sum(a for _, a in row) * scale
        if cw >= ch:  # Spalte an der linken Kante, volle Resthoehe
            rw = row_area / ch
            yy = cy
            for key, a in row:
                rh = a * scale / rw
                rects[key] = Box(cx, yy, rw, rh)
                yy += rh
            cx += rw
            cw -= rw
        else:  # Zeile an der oberen Kante, volle Restbreite
            rh = row_area / cw
            xx = cx
            for key, a in row:
                rw = a * scale / rh
                rects[key] = Box(xx, cy, rw, rh)
                xx += rw
            cy += rh
            ch -= rh
        row = []

    for key, a in items:
        side = min(cw, ch)
        if row and _worst_aspect([r[1] for r in row] + [a], side, scale) > _worst_aspect(
            [r[1] for r in row], side, scale
        ):
            lay_row()
        row.append((key, a))
    if row:
        lay_row()
    return rects


def treemap_layout(doc: OrgDocument, with_positions: bool = False) -> Layout:
    """Treemap: Kachel-Flaeche proportional zur Blattzahl des Teilbaums (wie Sunburst),
    squarified rekursiv — Kinder liegen im Innenbereich des Eltern-Kastens unter dessen
    Titelband. with_positions=True (PDF) rendert Posten inline wie der Baum."""
    attach = doc.attached_map()
    lay = _with_attached(doc, attach) if attach else doc
    boxes: dict[str, Box] = {}
    h = TM_W * 0.75

    def place(unit: Unit, x: float, y: float, w: float, h: float) -> None:
        boxes[unit.id] = Box(x, y, w, h)
        if not unit.children:
            return
        ix, iy = x + TM_PAD, y + TM_HEAD + TM_PAD
        iw, ih = max(w - 2 * TM_PAD, 1.0), max(h - TM_HEAD - 2 * TM_PAD, 1.0)
        kids = sorted(unit.children, key=lambda c: (-_leaf_count(c), c.id))
        rects = _squarify([(c.id, float(max(_leaf_count(c), 1))) for c in kids], ix, iy, iw, ih)
        for c in kids:
            r = rects[c.id]
            place(c, r.x, r.y, max(r.w - TM_GAP, 1.0), max(r.h - TM_GAP, 1.0))

    roots = sorted(lay.organisations, key=lambda r: (-_leaf_count(r), r.id))
    root_rects = _squarify([(r.id, float(max(_leaf_count(r), 1))) for r in roots], MARGIN, MARGIN, TM_W, h)
    for r in roots:
        b = root_rects[r.id]
        place(r, b.x, b.y, max(b.w - TM_GAP, 1.0), max(b.h - TM_GAP, 1.0))
    width = max((b.x + b.w for b in boxes.values()), default=0.0) + MARGIN
    height = max((b.bottom for b in boxes.values()), default=0.0) + MARGIN
    return Layout(boxes=boxes, width=width, height=height, kind="treemap")


# --- Radiale Layouts: Sunburst (Ringe) und Radial (Node-Link im Kreis) ------------------------


@dataclass
class Arc:
    """Ein Ringsegment im Sunburst: Einheit unit_id zwischen r0..r1 und Winkeln a0..a1 (rad, 0 = oben)."""

    unit_id: str
    r0: float
    r1: float
    a0: float
    a1: float
    depth: int


@dataclass
class PolarNode:
    """Ein Knoten im radialen Node-Link-Baum."""

    unit_id: str
    x: float
    y: float
    r: float
    depth: int
    am: float  # Mittelwinkel (rad, 0 = oben)
    # Physik-Layout (W26, D-70): fertig platzierte Beschriftung (leer = wie Radial berechnen)
    label: str = ""
    lx: float = 0.0
    ly: float = 0.0
    anchor: str = "middle"


@dataclass
class RadialLayout:
    kind: str  # "sunburst" | "radial"
    width: float
    height: float
    cx: float
    cy: float
    arcs: list[Arc] = field(default_factory=list)  # sunburst
    nodes: list[PolarNode] = field(default_factory=list)  # radial
    edges: list[tuple[str, str]] = field(default_factory=list)  # radial: Eltern -> Kind
    links: list[tuple[str, str]] = field(default_factory=list)  # Physik: Anbindung Ziel -> Einheit (D-61)


def _leaf_count(u: Unit) -> int:
    return 1 if not u.children else sum(_leaf_count(c) for c in u.children)


def _max_depth(u: Unit) -> int:
    return 0 if not u.children else 1 + max(_max_depth(c) for c in u.children)


def _alloc_angles(roots: list[Unit]) -> dict[str, tuple[float, float]]:
    """Jede Einheit bekommt einen Winkelbereich; Blaetter gleiche Anteile, interne Knoten
    die Summe ihrer Kinder (a0..a1 in rad, 0 = oben, im Uhrzeigersinn)."""
    out: dict[str, tuple[float, float]] = {}

    def rec(u: Unit, a0: float, a1: float) -> None:
        out[u.id] = (a0, a1)
        if not u.children:
            return
        total = _leaf_count(u)
        cur = a0
        for c in u.children:
            span = (a1 - a0) * _leaf_count(c) / total
            rec(c, cur, cur + span)
            cur += span

    total = sum(_leaf_count(r) for r in roots) or 1
    cur = 0.0
    for r in roots:
        span = 2 * math.pi * _leaf_count(r) / total
        rec(r, cur, cur + span)
        cur += span
    return out


def polar(cx: float, cy: float, r: float, a: float) -> tuple[float, float]:
    """Winkel a (0 = oben, Uhrzeigersinn) -> kartesische Koordinate."""
    return cx + r * math.sin(a), cy - r * math.cos(a)


HEADER_H = 64.0  # Platz fuer Titel/Untertitel wie bei den kartesischen Layouts


SUN_FONT_MAX = 11.0  # Schriftgroesse der Sunburst-Labels (viewBox-Einheiten)
SUN_FONT_MIN = 7.0  # darunter kein Label (Details per Klick/Tastatur, aria-label bleibt)
SUN_PAD = 4.0  # Innenabstand des Labels zu den Segmentkanten
SUN_FILL = 0.7  # Anteil der Segmentdicke, den die Schrift hoechstens belegt
SUN_RING_MAX = 96.0  # Obergrenze der adaptiven Ringhoehe


def sun_label_text(unit: Unit) -> str:
    """Beschriftung eines Sunburst-Segments: Kurzname/Code bevorzugt (D-20), sonst Name."""
    return unit.alt_name or unit.name or unit.type or unit.id


@dataclass
class SunLabel:
    """Beschriftung eines Sunburst-Segments entlang seiner Laengsseite (D-23).

    mode "tangential": gebogen entlang des Bogens auf Radius r (flip = Pfad rueckwaerts,
    linke Seite). mode "radial": gerade entlang des Radius, Mittelpunkt (x, y), um rot Grad
    gedreht (SVG-Konvention, im Uhrzeigersinn ab +x, immer in [-90, 90] -> nie kopfueber)."""

    mode: str
    text: str
    font: float
    x: float
    y: float
    rot: float
    r: float
    a0: float
    a1: float
    flip: bool


def sun_text_width(s: str, font_px: float) -> float:
    """Sichere Breite eines Sunburst-Labels: Maximum aus der Schaetzung und der echten
    Helvetica-Bold-Metrik (PDF-Schrift, breiter als die meisten Sans-Semibold-Schriften im
    Browser) mit 5 % Reserve - damit der Text weder im SVG noch im PDF aus dem Segment ragt."""
    return max(est_text_width(s, font_px), float(pdfmetrics.stringWidth(s, "Helvetica-Bold", font_px)) * 1.05)


def fit_sun_text(text: str, font_px: float, max_w: float) -> str:
    """Wie fit_text, aber mit sun_text_width gemessen."""
    if sun_text_width(text, font_px) <= max_w:
        return text
    out = text
    while out and sun_text_width(out + "…", font_px) > max_w:
        out = out[:-1]
    return out + "…"


def sun_chord(r: float, span: float) -> float:
    """Breite eines Segments mit Winkel span auf Radius r (Sehne, fuer span > pi der Durchmesser)."""
    return 2 * r * math.sin(min(span, math.pi) / 2)


def sunburst_label(arc: Arc, unit: Unit, cx: float, cy: float) -> SunLabel | None:
    """Label so legen, dass es IN das Kaestchen passt - entlang der Laengsseite: breite
    Segmente (Bogenlaenge >= Ringhoehe) gebogen, schmale radial. Schrift wird auf die Dicke
    des Segments verkleinert, Text per fit_text auf die Laenge gekuerzt. None, wenn selbst
    die Mindestschrift nicht hineinpasst."""
    span = arc.a1 - arc.a0
    rm = (arc.r0 + arc.r1) / 2
    ring_h = arc.r1 - arc.r0
    arc_len = rm * span
    am = (arc.a0 + arc.a1) / 2
    deg = math.degrees(am) % 360
    room = (arc_len if arc_len >= ring_h else ring_h) - 2 * SUN_PAD
    label = sun_label_text(unit)
    tangential = arc_len >= ring_h
    mode = "tangential" if tangential else "radial"
    # Kandidaten: voller Text, dann immer kuerzere Praefixe mit "…". Gesucht wird die groesste
    # Schrift (0,1er Schritte abwaerts, nie aufgerundet), bei der ein Kandidat mit mindestens
    # 4 Zeichen (oder der volle Text) in Laenge UND Dicke passt; bei Mindestschrift reicht jeder
    # Kandidat ausser "…". radial: Dicke = Sehne am inneren Textende (engste belegte Stelle).
    cands = [label] + [label[:k].rstrip() + "…" for k in range(len(label) - 1, 0, -1)]
    f = math.floor(min(SUN_FONT_MAX, (ring_h if tangential else sun_chord(rm, span)) * SUN_FILL) * 10) / 10
    found: tuple[str, float] | None = None
    while found is None and f >= SUN_FONT_MIN - 1e-9:
        last = f - 0.1 < SUN_FONT_MIN - 1e-9
        for cand in cands:
            if not last and cand != label and len(cand) < 5:
                break
            w = sun_text_width(cand, f)
            if w > room or f > room:
                continue
            if tangential or f <= sun_chord(max(arc.r0, rm - w / 2), span) * SUN_FILL + 1e-9:
                found = (cand, f)
                break
        f = round(f - 0.1, 1)
    if found is None:
        return None
    text, font = found
    x, y = polar(cx, cy, rm, am)
    rot = deg - 90.0 if deg <= 180 else deg - 270.0  # rechts nach aussen, links nach innen lesen
    return SunLabel(mode, text, font, x, y, rot, rm, arc.a0, arc.a1, 90 < deg < 270)


def sunburst_layout(
    doc: OrgDocument, ring_h: float | None = None, r0: float = 78.0, gap: float = 0.006
) -> RadialLayout:
    """Sunburst: Einheit = Ringsegment, Ring pro Ebene, Winkelanteil nach Blattzahl.

    Die Ringhoehe ist adaptiv: so hoch, dass der laengste Code/Name radial in ein schmales
    Segment passt (mind. 46, hoechstens SUN_RING_MAX) - Labels stehen immer im Segment."""
    roots = doc.organisations
    alloc = _alloc_angles(roots)
    depth = max((_max_depth(r) for r in roots), default=0)
    if ring_h is None:
        need = max((sun_text_width(sun_label_text(u), SUN_FONT_MAX) for u in doc.iter_units()), default=0.0)
        ring_h = min(SUN_RING_MAX, max(46.0, need + 2 * SUN_PAD + 2))
    h = ring_h
    arcs: list[Arc] = []

    def rec(u: Unit, d: int) -> None:
        a0, a1 = alloc[u.id]
        pad = gap if (a1 - a0) > 2 * gap + 0.002 else 0.0
        arcs.append(Arc(u.id, r0 + d * h, r0 + (d + 1) * h, a0 + pad, a1 - pad, d))
        for c in u.children:
            rec(c, d + 1)

    for r in roots:
        rec(r, 0)
    radius = r0 + (depth + 1) * h
    size = 2 * radius + 2 * MARGIN  # Labels liegen im Ring -> kein Platz ausserhalb noetig
    return RadialLayout(
        kind="sunburst",
        width=size,
        height=size + HEADER_H,
        cx=size / 2,
        cy=HEADER_H + size / 2,
        arcs=arcs,
    )


def radial_layout(doc: OrgDocument, ring_gap: float = 120.0, r0: float = 80.0) -> RadialLayout:
    """Radialer Node-Link-Baum (wie das Referenzbild): Wurzel innen, eine Kreisbahn pro
    Ebene, Knotenwinkel = Mitte des Kind-Winkelbereichs, Kanten als gerade Linien.
    Knotenradius wird so gewaehlt, dass Geschwister auf einer Bahn sich nicht ueberlappen."""
    roots = doc.organisations
    alloc = _alloc_angles(roots)
    depth = max((_max_depth(r) for r in roots), default=0)
    depth_map: dict[str, int] = {}

    def _depths(u: Unit, d: int) -> None:
        depth_map[u.id] = d
        for c in u.children:
            _depths(c, d + 1)

    for r in roots:
        _depths(r, 0)
    # Wurzel-Ring so gross, dass sich die Wurzelknoten nicht ueberlappen
    root_spans = [alloc[r.id][1] - alloc[r.id][0] for r in roots]
    node_r = min(28.0, ring_gap * 0.28)
    if len(root_spans) > 1:
        r0 = max(r0, (2 * node_r + 6) / (2 * math.sin(min(root_spans) / 2)))
    # kleinster Abstand zweier Nachbarknoten: Bogenlaenge auf der Kind-Bahn ~ r * Winkeldifferenz
    min_dist = 2 * r0 * math.sin(min(root_spans) / 2) if len(root_spans) > 1 else ring_gap
    for u in doc.iter_units():
        if not u.children:
            continue
        ring_r = r0 + (depth_map[u.id] + 1) * ring_gap
        spans = [alloc[c.id][1] - alloc[c.id][0] for c in u.children]
        min_dist = min(min_dist, 2 * ring_r * math.sin(min(spans) / 2))
    node_r = max(7.0, min(node_r, min_dist / 2 - 2))
    label_room = 150.0  # Platz fuer Beschriftungen aussen
    radius = r0 + depth * ring_gap + node_r + label_room
    size = 2 * radius + 2 * MARGIN
    cx = size / 2
    cy = HEADER_H + size / 2
    nodes: list[PolarNode] = []
    edges: list[tuple[str, str]] = []

    def rec(u: Unit, d: int) -> None:
        a0, a1 = alloc[u.id]
        am = (a0 + a1) / 2
        r = r0 + d * ring_gap
        x, y = polar(cx, cy, r, am)
        nodes.append(PolarNode(u.id, x, y, node_r, d, am))
        for c in u.children:
            edges.append((u.id, c.id))
            rec(c, d + 1)

    for r in roots:
        rec(r, 0)
    return RadialLayout(
        kind="radial",
        width=size,
        height=size + HEADER_H,
        cx=cx,
        cy=cy,
        nodes=nodes,
        edges=edges,
    )


# --- Physik-Layout (W24/D-68, W26/D-70): Kraftmodell mit Baum-Start ------------------------
#
# W26: Start aus dem Radial-Baum (keine Verdrehungen, deterministisch), Federlaenge je Teilbaum,
# Abstossung nur in der Naehe (Raster, laeuft auch bei 300 Einheiten kurz), Kollision mit
# Knotenradius, eine schwache Kraft zur Mitte (freistehende Einheiten bleiben nah) und eine Feder
# von angebundenen Einheiten zu ihrem Ziel (D-61). Danach Beschriftung mit Kollisionspruefung.

FORCE_W = 1600.0  # nur noch Richtwert fuer Tests/Altcode; die Flaeche passt sich dem Inhalt an
FORCE_H = 1200.0
FORCE_ITER = 220
FORCE_K = 70.0  # Abstossungsreichweite (px)
FORCE_LABEL_PX = 11.0
FORCE_LABEL_MAX = 210.0


def _force_radius(u: Unit, depth: int) -> float:
    leaves = _leaf_count(u)
    r = 7.0 + 3.0 * math.sqrt(leaves) if u.children else 7.0
    return min(26.0 if depth == 0 else 22.0, r + (4.0 if depth == 0 else 0.0))


def _force_sim(
    ids: list[str],
    pos: dict[str, list[float]],
    radius: dict[str, float],
    springs: list[tuple[str, str, float, float]],
    iterations: int,
) -> int:
    """Kraftsimulation in place. springs: (a, b, Ruhelaenge, Staerke). Gibt die Zahl der
    berechneten Abstossungspaare zurueck (Test: Raster statt aller Paare)."""
    cell = FORCE_K * 3.0
    pairs = 0
    for it in range(iterations):
        cool = 1.0 - it / iterations  # lineares Auslaufen statt Einfrieren
        step = 0.08 + 0.5 * cool
        force = {uid: [0.0, 0.0] for uid in ids}
        grid: dict[tuple[int, int], list[str]] = {}
        for uid in ids:
            grid.setdefault((int(pos[uid][0] // cell), int(pos[uid][1] // cell)), []).append(uid)
        for (gx, gy), members in grid.items():
            near = [m for dx in (-1, 0, 1) for dy in (-1, 0, 1) for m in grid.get((gx + dx, gy + dy), ())]
            for a in members:
                pa, fa = pos[a], force[a]
                for b in near:
                    if b <= a:
                        continue
                    dx = pa[0] - pos[b][0]
                    dy = pa[1] - pos[b][1]
                    d2 = dx * dx + dy * dy
                    if d2 > cell * cell:
                        continue
                    pairs += 1
                    d = math.sqrt(d2) or 0.01
                    f = FORCE_K * FORCE_K / d * 0.12
                    gap = radius[a] + radius[b] + 10.0
                    if d < gap:  # Kollision: Kreise duerfen sich nicht beruehren
                        f += (gap - d) * 2.0
                    ux, uy = dx / d, dy / d
                    fa[0] += ux * f
                    fa[1] += uy * f
                    force[b][0] -= ux * f
                    force[b][1] -= uy * f
        for a, b, rest, k in springs:
            dx = pos[b][0] - pos[a][0]
            dy = pos[b][1] - pos[a][1]
            d = math.hypot(dx, dy) or 0.01
            f = (d - rest) * k
            ux, uy = dx / d, dy / d
            force[a][0] += ux * f
            force[a][1] += uy * f
            force[b][0] -= ux * f
            force[b][1] -= uy * f
        for uid in ids:  # Mitte: breiter als hoch, passend zum Kartenfenster
            force[uid][0] -= pos[uid][0] * 0.006
            force[uid][1] -= pos[uid][1] * 0.011
        limit = 40.0 * cool + 2.0
        for uid in ids:
            fx, fy = force[uid][0] * step, force[uid][1] * step
            m = math.hypot(fx, fy)
            if m > limit:
                fx, fy = fx / m * limit, fy / m * limit
            pos[uid][0] += fx
            pos[uid][1] += fy
    return pairs


def _resolve_overlaps(ids: list[str], pos: dict[str, list[float]], radius: dict[str, float]) -> None:
    """Letzter Schliff: verbleibende Ueberlappungen paarweise aufloesen (deterministisch)."""
    for _ in range(30):
        moved = False
        for i, a in enumerate(ids):
            for b in ids[i + 1 :]:
                dx = pos[b][0] - pos[a][0]
                dy = pos[b][1] - pos[a][1]
                d = math.hypot(dx, dy)
                gap = radius[a] + radius[b] + 6.0
                if d >= gap:
                    continue
                if d < 1e-6:
                    dx, dy, d = 1.0, 0.0, 1.0
                push = (gap - d) / 2 + 0.5
                pos[a][0] -= dx / d * push
                pos[a][1] -= dy / d * push
                pos[b][0] += dx / d * push
                pos[b][1] += dy / d * push
                moved = True
        if not moved:
            return


def _force_label_text(u: Unit) -> tuple[str, str]:
    """(volle Beschriftung, Kurzform). Kurzform = Kuerzel, sonst gekuerzter Name."""
    full = u.name or u.alt_name or u.type or u.id
    short = u.alt_name if u.alt_name and u.alt_name != full else fit_text(full, FORCE_LABEL_PX, 70.0)
    return fit_text(full, FORCE_LABEL_PX, FORCE_LABEL_MAX), short


def _seg_hits_box(p: list[float], q: list[float], b: tuple[float, float, float, float]) -> bool:
    """Schneidet die Strecke p-q das Rechteck b? (Liang-Barsky)"""
    x0, y0 = p
    dx, dy = q[0] - x0, q[1] - y0
    t0, t1 = 0.0, 1.0
    for pp, qq in ((-dx, x0 - b[0]), (dx, b[2] - x0), (-dy, y0 - b[1]), (dy, b[3] - y0)):
        if pp == 0:
            if qq < 0:
                return False
            continue
        r = qq / pp
        if pp < 0:
            t0 = max(t0, r)
        else:
            t1 = min(t1, r)
        if t0 > t1:
            return False
    return True


def _place_labels(
    units: list[Unit],
    pos: dict[str, list[float]],
    radius: dict[str, float],
    parent: dict[str, str],
    edge_list: list[tuple[str, str]] | None = None,
) -> dict[str, tuple[str, float, float, str]]:
    """Beschriftung je Knoten: bevorzugt auf der vom Elternknoten abgewandten Seite, dann
    reihum 8 Richtungen; kollidiert alles, die Kurzform (Kuerzel). Liefert (Text, x, y, anchor)
    mit (x, y) = Grundlinie."""
    boxes: list[tuple[float, float, float, float]] = [
        (
            pos[u.id][0] - radius[u.id],
            pos[u.id][1] - radius[u.id],
            pos[u.id][0] + radius[u.id],
            pos[u.id][1] + radius[u.id],
        )
        for u in units
    ]
    placed: dict[str, tuple[str, float, float, str]] = {}
    h = FORCE_LABEL_PX + 3

    segs = [(pos[a], pos[b]) for a, b in (edge_list or []) if a in pos and b in pos]

    def free(b: tuple[float, float, float, float], strict: bool) -> bool:
        if not all(b[2] <= o[0] or b[0] >= o[2] or b[3] <= o[1] or b[1] >= o[3] for o in boxes):
            return False
        return not strict or not any(_seg_hits_box(p, q, b) for p, q in segs)

    def candidate(
        uid: str, text: str, ang: float
    ) -> tuple[tuple[float, float, float, float], tuple[str, float, float, str]]:
        x, y = pos[uid]
        r = radius[uid] + 4.0
        w = est_text_width(text, FORCE_LABEL_PX)
        ux, uy = math.cos(ang), math.sin(ang)
        ax, ay = x + ux * r, y + uy * r
        if ux > 0.38:
            anchor, x0 = "start", ax
        elif ux < -0.38:
            anchor, x0 = "end", ax - w
        else:
            anchor, x0 = "middle", ax - w / 2
        top = ay - h / 2 if abs(uy) < 0.92 else (ay if uy > 0 else ay - h)
        box = (x0 - 1, top, x0 + w + 1, top + h)
        tx = {"start": x0, "end": x0 + w, "middle": x0 + w / 2}[anchor]
        return box, (text, tx, top + h - 4, anchor)

    order = sorted(units, key=lambda u: (-radius[u.id], u.id))  # grosse Knoten zuerst
    for u in order:
        x, y = pos[u.id]
        p = parent.get(u.id)
        base = math.atan2(y - pos[p][1], x - pos[p][0]) if p in pos else math.pi / 2
        full, short = _force_label_text(u)
        angles = [base + s * math.pi / 4 for s in (0, 1, -1, 2, -2, 3, -3, 4)]
        choice = None
        # erst frei von Knoten, Texten und Linien; dann nur frei von Knoten und Texten
        for strict in (True, False):
            for text in (full, short):
                for ang in angles:
                    box, lab = candidate(u.id, text, ang)
                    if free(box, strict):
                        choice = (box, lab)
                        break
                if choice:
                    break
            if choice:
                break
        if choice is None:
            choice = candidate(u.id, short, base)
        boxes.append(choice[0])
        placed[u.id] = choice[1]
    return placed


def force_layout(doc: OrgDocument, iterations: int = FORCE_ITER) -> RadialLayout:
    """Physik-Ansicht (W24/D-68, ueberarbeitet W26/D-70). Deterministisch: Start aus dem
    Radial-Baum, feste Iterationen, kein Zufall."""
    units = list(doc.iter_units())
    ids = [u.id for u in units]
    by_id = {u.id: u for u in units}
    parent = {c.id: u.id for u in units for c in u.children}
    edge_list = [(u.id, c.id) for u in units for c in u.children]
    depth_map: dict[str, int] = {}

    def _depths(u: Unit, d: int) -> None:
        depth_map[u.id] = d
        for c in u.children:
            _depths(c, d + 1)

    for root in doc.organisations:
        _depths(root, 0)
    radius = {u.id: _force_radius(u, depth_map.get(u.id, 0)) for u in units}
    if not units:
        return RadialLayout(kind="force", width=320.0, height=220.0, cx=160.0, cy=110.0)
    # Start: Radial-Baum, auf die Mitte geschoben und auf Federmass gestaucht
    seed = radial_layout(doc, ring_gap=90.0, r0=60.0)
    pos = {nd.unit_id: [(nd.x - seed.cx) * 0.9, (nd.y - seed.cy) * 0.9] for nd in seed.nodes}
    for uid in ids:  # Sicherheitsnetz, falls eine Einheit im Seed fehlt
        pos.setdefault(uid, [0.0, 0.0])
    springs: list[tuple[str, str, float, float]] = []
    for a, b in edge_list:
        leaves = _leaf_count(by_id[b])
        rest = radius[a] + radius[b] + 26.0 + 16.0 * math.sqrt(leaves)
        springs.append((a, b, rest, 0.06 if by_id[b].children else 0.1))
    mains = [r.id for r in doc.organisations if r.is_main] or [doc.organisations[0].id]
    for sid, tid in doc.attached_map().items():  # angebundene Einheit nah am Ziel (D-61)
        if sid in pos and tid in pos:
            springs.append((tid, sid, radius[tid] + radius[sid] + 90.0, 0.05))
    for r in doc.organisations:  # sonst freistehende Wurzeln: lose an die Hauptorganisation
        if r.id not in mains and r.id not in doc.attached_map():
            springs.append((mains[0], r.id, 260.0, 0.004))
    _force_sim(ids, pos, radius, springs, iterations)
    _resolve_overlaps(ids, pos, radius)
    attached = [(tid, sid) for sid, tid in doc.attached_map().items() if sid in pos and tid in pos]
    labels = _place_labels(units, pos, radius, parent, edge_list + attached)
    # enge Box um Knoten und Beschriftungen, Raender wie die anderen Layouts
    xs0 = [pos[u][0] - radius[u] for u in ids] + [
        labels[u][1] - est_text_width(labels[u][0], FORCE_LABEL_PX) for u in ids
    ]
    xs1 = [pos[u][0] + radius[u] for u in ids] + [
        labels[u][1] + est_text_width(labels[u][0], FORCE_LABEL_PX) for u in ids
    ]
    ys0 = [pos[u][1] - radius[u] for u in ids] + [labels[u][2] - FORCE_LABEL_PX for u in ids]
    ys1 = [pos[u][1] + radius[u] for u in ids] + [labels[u][2] + 4 for u in ids]
    ox = MARGIN - min(xs0)
    oy = HEADER_H + MARGIN - min(ys0)
    width = max(max(xs1) - min(xs0) + 2 * MARGIN, 320.0)
    height = max(max(ys1) - min(ys0) + 2 * MARGIN + HEADER_H, 220.0)
    nodes = []
    for u in units:
        x, y = pos[u.id][0] + ox, pos[u.id][1] + oy
        text, lx, ly, anchor = labels[u.id]
        nodes.append(
            PolarNode(
                unit_id=u.id,
                x=x,
                y=y,
                r=radius[u.id],
                depth=depth_map.get(u.id, 0),
                am=0.0,
                label=text,
                lx=lx + ox,
                ly=ly + oy,
                anchor=anchor,
            )
        )
    return RadialLayout(
        kind="force",
        width=width,
        height=height,
        cx=width / 2,
        cy=HEADER_H + (height - HEADER_H) / 2,
        nodes=nodes,
        edges=edge_list,
        links=[(tid, sid) for sid, tid in doc.attached_map().items() if sid in pos and tid in pos],
    )


def edges(doc: OrgDocument, layout: Layout) -> list[tuple[str, str]]:
    """Kanten (Eltern-ID -> Kind-ID) mit vorhandenen Boxen."""
    parents = doc.parent_map()
    return [(p, c) for c, p in parents.items() if p in layout.boxes and c in layout.boxes]


def _children_map(doc: OrgDocument, layout: Layout | None = None) -> dict[str, list[str]]:
    """Eltern-ID -> Kinder-IDs; seitliche Staebe des Baums zaehlen nicht als Kinder."""
    staff = layout.staff if layout is not None else {}
    m: dict[str, list[str]] = {}
    for c, p in doc.parent_map().items():
        if c not in staff:
            m.setdefault(p, []).append(c)
    return m


def column_parents(doc: OrgDocument, layout: Layout) -> set[str]:
    """Eltern, deren Kinder zentriert in einer Spalte direkt unter dem Elternteil stehen
    (suborganizationOrientation=vertical ODER nur Blatt-Kinder). Verbindung: gerade
    Mittellinie durch die Luecken zwischen den Kaesten (wie im Ziel-PDF), kein Saum."""
    if layout.kind == "indented":
        return set()
    by_id = {u.id: u for u in doc.iter_units()}
    kids = _children_map(doc, layout)
    out: set[str] = set()
    for parent, children in kids.items():
        if parent not in layout.boxes:
            continue
        pu = by_id.get(parent)
        if pu is None:
            continue
        if _is_vertical(pu) or all(not kids.get(c) for c in children if c in layout.boxes):
            out.add(parent)
    return out


def column_segments(doc: OrgDocument, layout: Layout) -> list[tuple[str, list[tuple[float, float, float]]]]:
    """Pro Spalten-Eltern: (Eltern-ID, [(x, y0, y1), ...]) — vertikale Segmente auf der
    Mittelachse des Elternteils, jeweils nur in der Luecke zwischen zwei Kaesten
    (y0 = Unterkante des Vorgaengers inkl. dessen Teilbaum, y1 = Oberkante des Kindes)."""
    if layout.kind == "indented":
        return []
    cols = column_parents(doc, layout)
    kids = _children_map(doc, layout)
    bottoms: dict[str, float] = {}

    def bottom_of(uid: str) -> float:
        if uid in bottoms:
            return bottoms[uid]
        b = layout.boxes.get(uid)
        bot = b.bottom if b else 0.0
        bot = max([bot] + [bottom_of(c) for c in kids.get(uid, [])])
        bottoms[uid] = bot
        return bot

    out: list[tuple[str, list[tuple[float, float, float]]]] = []
    # W11/R10: sorted() — Set-Iteration waere sonst vom PYTHONHASHSEED abhaengig (nicht reproduzierbar)
    for parent in sorted(cols):
        pb = layout.boxes[parent]
        segs: list[tuple[float, float, float]] = []
        prev_bottom = pb.bottom
        for k in sorted(kids.get(parent, []), key=lambda c: layout.boxes[c].y):
            if k not in layout.boxes:
                continue
            kb = layout.boxes[k]
            segs.append((pb.cx, prev_bottom, kb.y))
            prev_bottom = bottom_of(k)
        if segs:
            out.append((parent, segs))
    return out


def spine_edge_set(doc: OrgDocument, layout: Layout) -> set[tuple[str, str]]:
    """(Eltern, Kind)-Paare, die per Spine-Linie statt Knie/Mittellinie verbunden werden.

    Indented Tree: alle Kanten (Knie wuerden durch zwischenliegende Kaesten laufen).
    Baum: nur Blatt-Kinder GEMISCHTER horizontaler Eltern (Blatt-Spalte rechts) —
    Spalten-Eltern bekommen die Mittellinie (column_segments), reine Knie die uebrigen,
    seitliche Staebe eine eigene waagerechte Linie (staff_edges).
    """
    parents = doc.parent_map()
    if layout.kind == "indented":
        return {(p, c) for c, p in parents.items() if p in layout.boxes and c in layout.boxes}
    cols = column_parents(doc, layout)
    kids = _children_map(doc, layout)
    out: set[tuple[str, str]] = set()
    for child, parent in parents.items():
        if parent not in layout.boxes or child not in layout.boxes or child in layout.staff:
            continue
        if parent in cols:
            continue
        if not kids.get(child):
            out.add((parent, child))
    return out


def spine_parents(doc: OrgDocument, layout: Layout) -> set[str]:
    """Eltern-IDs mit mindestens einer Spine-Kante."""
    return {p for p, _c in spine_edge_set(doc, layout)}


def spine_groups(doc: OrgDocument, layout: Layout) -> list[tuple[str, list[str], float, str]]:
    """(Eltern-ID, Spine-Kinder nach y sortiert, spine_x, Seite 'links'/'rechts').

    Indented Tree: Spine links der Kinder-Kaesten. Baum: Blatt-Spalte rechts, spine_x
    im Spalt zwischen Nicht-Blatt-Zeile und Blatt-Spalte (schneidet kein Kaesten-Inneres).
    """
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
        else:
            # links an den Blatt-Kaesten UND ihren seitlichen Staeben vorbei (D-30)
            lefts = [layout.boxes[k].x for k in kids]
            lefts += [layout.boxes[s].x for s, p in layout.staff.items() if p in kids]
            out.append((parent, kids, min(lefts) - 12.0, "rechts"))
    return out


def knee_edges(doc: OrgDocument, layout: Layout) -> list[tuple[str, str]]:
    """Kanten mit Knie (senkrecht - waagerecht - senkrecht): alles ausser Spine, Spalte, Stab."""
    spine = spine_edge_set(doc, layout)
    cols = column_parents(doc, layout)
    return [(p, c) for p, c in edges(doc, layout) if (p, c) not in spine and p not in cols and c not in layout.staff]


def knee_bus_y(doc: OrgDocument, layout: Layout) -> dict[str, float]:
    """Eltern-ID -> y der waagerechten Sammelschiene: halber Abstand ueber dem hoechsten
    Knie-Kind. Kinder auf tieferen Ebenen (z. B. Abteilung direkt unter der Leitung) fallen
    von dort senkrecht durch die freie Zeile - in ihrem eigenen Teilbaum, ohne fremde Kaesten."""
    out: dict[str, float] = {}
    for p, c in knee_edges(doc, layout):
        y = layout.boxes[c].y - VGAP / 2
        out[p] = min(out.get(p, y), y)
    return out


def staff_edges(layout: Layout) -> list[tuple[str, str, float, float, float]]:
    """(Eltern-ID, Stab-ID, x0, x1, y): waagerechte Linie je Stab auf halber Hoehe der
    niedrigsten Kaesten. Mehrere Staebe auf einer Seite werden verkettet (Einheit - Stab 1 -
    Stab 2), damit keine Linie durch einen inneren Stab laeuft."""
    by_parent: dict[str, list[str]] = {}
    for sid, pid in layout.staff.items():
        if pid in layout.boxes and sid in layout.boxes:
            by_parent.setdefault(pid, []).append(sid)
    out: list[tuple[str, str, float, float, float]] = []
    for pid, sids in by_parent.items():
        pb = layout.boxes[pid]
        right = sorted((s for s in sids if layout.boxes[s].x >= pb.x + pb.w), key=lambda s: layout.boxes[s].x)
        left = sorted((s for s in sids if s not in right), key=lambda s: -layout.boxes[s].x)
        y = pb.y + min([pb.h] + [layout.boxes[s].h for s in sids]) / 2
        edge = pb.x + pb.w
        for s in right:
            sb = layout.boxes[s]
            out.append((pid, s, edge, sb.x, y))
            edge = sb.x + sb.w
        edge = pb.x
        for s in left:
            sb = layout.boxes[s]
            out.append((pid, s, sb.x + sb.w, edge, y))
            edge = sb.x
    return out


def spine_start(doc: OrgDocument, layout: Layout, parent: str, spine_x: float, side: str) -> list[tuple[float, float]]:
    """Zubringer Elternteil -> Spine als Punktfolge (endet bei (spine_x, y)). Normal: von der
    Seitenkante auf halber Hoehe. Steht rechts ein Stab oder liegt die Spine nicht rechts des
    Elternkastens (Elternteil breiter als seine Zeile), startet der Zubringer an der
    Unterkante: liegt die Spine unter dem Kasten, direkt senkrecht auf ihr; sonst mittig und
    waagerecht im halben Abstand unter dem Elternkopf (Kasten + Staebe) - dort liegt nie ein
    Kasten, denn alle Kinder beginnen erst einen vollen Abstand tiefer."""
    del doc
    pb = layout.boxes[parent]
    staffs = [layout.boxes[s] for s, p in layout.staff.items() if p == parent]
    right_staff = any(b.x >= pb.x + pb.w for b in staffs)
    if side == "rechts" and (right_staff or spine_x < pb.x + pb.w):
        if pb.x < spine_x < pb.x + pb.w:
            return [(spine_x, pb.bottom)]
        y = max([pb.bottom] + [b.bottom for b in staffs]) + VGAP / 2
        return [(pb.cx, pb.bottom), (pb.cx, y), (spine_x, y)]
    y = pb.y + pb.h / 2
    start_x = pb.x if side == "links" else pb.x + pb.w
    return [(start_x, y), (spine_x, y)]
