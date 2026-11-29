"""D-30: Ebenen (Leitung, StS/PStS, Abteilung, Unterabteilung/Referatsgruppe, Referat) -
gleiche Ebene = gleiche Farbe (Schema 'ebenen') und im Baum dieselbe Zeile; Staebe stehen
auf der Ebene ihrer Einheit seitlich daneben."""

from conftest import EXAMPLE_JSON

from app.colors import scheme_fill_class
from app.layout import tree_layout
from app.models import OrgDocument, Position, Unit
from app.parsers import parse_document
from app.svg import render_svg


def _example() -> OrgDocument:
    return parse_document(EXAMPLE_JSON.name, EXAMPLE_JSON.read_bytes())


def _by_alt(doc: OrgDocument) -> dict[str, Unit]:
    return {u.alt_name: u for u in doc.iter_units()}


def _mini() -> OrgDocument:
    """Leitung mit Abteilung direkt darunter, StS mit Abteilung, Stab je Ebene."""
    ref = Unit(id="ref", name="Referat 1", type="Referat")
    uab = Unit(id="uab", name="Unterabteilung 1", type="Unterabteilung", children=[ref])
    rg = Unit(id="rg", name="Referatsgruppe 1", type="Referatsgruppe")
    abt_sts = Unit(
        id="abt_sts",
        name="Abteilung 1",
        type="Abteilung",
        children=[uab, rg, Unit(id="stab_abt", name="Stab A", type="Stabsstelle")],
    )
    abt_min = Unit(
        id="abt_min",
        name="Abteilung Z",
        type="Abteilung",
        children=[Unit(id="ref_z", name="Referat Z", type="Referat")],
    )
    sts = Unit(
        id="sts",
        name="StS",
        type="Staatssekretär",
        children=[abt_sts, Unit(id="stab_sts", name="Stab StS", type="Stabsstelle")],
    )
    psts = Unit(id="psts", name="PStS", type="Parlamentarische Staatssekretärin")
    root = Unit(
        id="min",
        name="Ministerium",
        type="Bundesministerium",
        children=[abt_min, psts, sts, Unit(id="stab_min", name="Leitungsstab", type="Stab")],
    )
    return OrgDocument(title="t", organisations=[root])


def test_ebenen_farben_nach_kategorie_und_stab_wie_einheit() -> None:
    doc = _mini()
    cls = {u.id: scheme_fill_class("ebenen", u, doc) for u in doc.iter_units()}
    assert cls["sts"] == cls["psts"]  # StS und PStS: eine Ebene
    assert cls["uab"] == cls["rg"]  # Unterabteilung und Referatsgruppe: eine Ebene
    assert cls["abt_sts"] == cls["abt_min"]  # Abteilung unter StS wie direkt unter Leitung
    assert cls["ref"] == cls["ref_z"]
    levels = [cls["min"], cls["sts"], cls["abt_sts"], cls["uab"], cls["ref"]]
    assert len(set(levels)) == 5  # fuenf Ebenen, fuenf Farben
    # Stab traegt die Farbe der Einheit, der er zugeordnet ist
    assert cls["stab_min"] == cls["min"]
    assert cls["stab_sts"] == cls["sts"]
    assert cls["stab_abt"] == cls["abt_sts"]


def test_baum_gleiche_ebene_gleiche_zeile() -> None:
    doc = _mini()
    lay = tree_layout(doc)
    y = {k: b.y for k, b in lay.boxes.items()}
    assert y["sts"] == y["psts"]
    assert y["abt_min"] == y["abt_sts"]  # Abteilung direkt unter der Leitung NICHT auf StS-Zeile
    assert y["abt_min"] > y["sts"]
    assert y["ref_z"] == y["ref"]  # Referat NICHT auf Unterabteilungs-Zeile
    assert y["ref"] > y["uab"] == y["rg"]


def test_beispiel_referate_nie_auf_abteilungs_oder_uab_zeile() -> None:
    doc = _example()
    lay = tree_layout(doc)
    units = list(doc.iter_units())
    ys = {
        t: {lay.boxes[u.id].y for u in units if u.type == t}
        for t in ("Abteilung", "Unterabteilung", "Referat", "Staatssekretär")
    }
    assert len(ys["Abteilung"]) == 1  # alle Abteilungen (auch A6 direkt unter BM) auf einer Zeile
    assert len(ys["Unterabteilung"]) == 1
    assert min(ys["Referat"]) > max(ys["Unterabteilung"]) > max(ys["Abteilung"]) > max(ys["Staatssekretär"])
    a = _by_alt(doc)
    assert lay.boxes[a["PStS1"].id].y == lay.boxes[a["STS1"].id].y


def test_staebe_seitlich_auf_der_ebene_ihrer_einheit() -> None:
    doc = _mini()
    lay = tree_layout(doc)
    for stab, parent in (("stab_min", "min"), ("stab_sts", "sts"), ("stab_abt", "abt_sts")):
        sb, pb = lay.boxes[stab], lay.boxes[parent]
        assert sb.y == pb.y, stab  # gleiche Zeile
        assert sb.x >= pb.x + pb.w or sb.x + sb.w <= pb.x, stab  # seitlich, nicht darunter
        assert lay.staff[stab] == parent
    svg = render_svg(doc, lay)
    assert svg.count('class="ot-edge ot-staff"') == 3


def test_beispiel_staebe_seitlich() -> None:
    doc = _example()
    lay = tree_layout(doc)
    a = _by_alt(doc)
    for stab, parent in (("S1", "A3"), ("S2", "STS1"), ("S3", "BM"), ("S4", "BM")):
        sb, pb = lay.boxes[a[stab].id], lay.boxes[a[parent].id]
        assert sb.y == pb.y, stab
        assert sb.x >= pb.x + pb.w or sb.x + sb.w <= pb.x, stab
    # zwei Staebe an einer Einheit: einer rechts, einer links
    bm = lay.boxes[a["BM"].id]
    sides = {lay.boxes[a[s].id].x > bm.x for s in ("S3", "S4")}
    assert sides == {True, False}


def test_schema_gewinnt_vor_dokumentfarbe() -> None:
    """Im Beispiel (wie in echten Daten) tragen fast alle Einheiten dieselbe Dokumentfarbe;
    das Schema 'ebenen' muss trotzdem jede Ebene einfaerben, auch im PDF."""
    from app.pdf import _unit_fill

    doc = _example()
    colored = [u for u in doc.iter_units() if u.bg_color]
    assert len(colored) > 50
    lay = tree_layout(doc)
    svg = render_svg(doc, lay, scheme="ebenen")
    assert svg.count('class="ot-node ot-fill-') == doc.unit_count
    assert 'fill="#E3E6F2"' not in svg
    a = _by_alt(doc)
    abt = _unit_fill(a["A1"], doc, "ebenen")
    ref = _unit_fill(a["R1"], doc, "ebenen")
    assert abt != ref  # PDF: Abteilung und Referat unterscheidbar trotz gleicher Dokumentfarbe
    assert _unit_fill(a["A1"], doc, "aus") == _unit_fill(a["R1"], doc, "aus")  # 'aus' = Dokumentfarbe


# --- Geometrie unter Last: konstruierte Grenzfaelle + Zufallsdokumente (Advisor-Funde) ---

_TYPES = [
    "Ministerium",
    "Staatssekretär",
    "Abteilung",
    "Unterabteilung",
    "Referatsgruppe",
    "Referat",
    "Stab",
    "Stabsstelle",
    "Projektgruppe",
    "Beauftragte",
]


def _u(counter: list[int], typ: str, kids: list[Unit] | None = None, name: str = "", ori: str = "") -> Unit:
    counter[0] += 1
    uid = f"u{counter[0]}"
    return Unit(id=uid, name=name or f"{typ} {uid}", type=typ, children=kids or [], orientation=ori)


def _geometry_errors(doc: OrgDocument, with_positions: bool = False) -> list[str]:
    from itertools import combinations

    from test_layout_svg import _seg_hits_box, _svg_segments

    from app.layout import Box

    lay = tree_layout(doc, with_positions)
    errs = []
    boxes = list(lay.boxes.items())
    for (a, x), (b, y) in combinations(boxes, 2):
        if x.x < y.x + y.w - 0.01 and y.x < x.x + x.w - 0.01 and x.y < y.y + y.h - 0.01 and y.y < x.y + x.h - 0.01:
            errs.append(f"Ueberlappung {a}/{b}")
    for seg in _svg_segments(render_svg(doc, lay)):
        for uid, bx in boxes:
            if _seg_hits_box(*seg, Box(bx.x, bx.y + 64.0, bx.w, bx.h)):
                errs.append(f"Verbinder {seg} kreuzt {uid}")
    return errs


def test_grenzfaelle_ohne_ueberlappung_und_kreuzung() -> None:
    n = [0]
    r = lambda: _u(n, "Referat")  # noqa: E731
    cases = {
        # Einheit, deren einzige Kinder Staebe sind, in der Blatt-Spalte (Ueberlappung)
        "nur-stab-kind": [
            _u(
                n,
                "Ministerium",
                [
                    _u(
                        n,
                        "Staatssekretär",
                        [
                            _u(n, "Abteilung", [r()]),
                            _u(n, "Abteilung", [r()]),
                            _u(n, "Unterabteilung", [_u(n, "Stab")]),
                        ],
                    ),
                    _u(n, "Staatssekretär", [_u(n, "Abteilung", [_u(n, "Unterabteilung", [r()])])]),
                ],
            )
        ],
        # drei und mehr Staebe an einer Einheit (Linie durch den inneren Stab)
        "viele-staebe": [_u(n, "Abteilung", [r(), r(), *[_u(n, "Stab") for _ in range(5)]])],
        # Blatt mit Stab in der Blatt-Spalte (Spine/Zubringer durch den Stab)
        "blatt-mit-stab": [
            _u(
                n,
                "Abteilung",
                [_u(n, "Unterabteilung", [r()]), _u(n, "Projektgruppe", [_u(n, "Stab"), _u(n, "Stab")]), r()],
            )
        ],
        # Elternteil breiter als seine Zeile, Blatt-Spalte mit hoeherer Ebene (StS ueber Abteilung)
        "breiter-elternteil": [
            _u(
                n,
                "Ministerium",
                [_u(n, "Abteilung", [r()]), r(), _u(n, "Staatssekretär"), _u(n, "Beauftragte")],
                name="Ein sehr langer Name " * 4,
            )
        ],
        "stab-mit-untereinheiten": [_u(n, "Ministerium", [_u(n, "Stab", [r(), r()]), _u(n, "Abteilung", [r(), r()])])],
        "vertikal-mit-stab": [_u(n, "Abteilung", [r(), r(), _u(n, "Stab"), r()], ori="vertical")],
    }
    for label, roots in cases.items():
        doc = OrgDocument(title="t", organisations=roots)
        for wp in (False, True):
            assert _geometry_errors(doc, wp) == [], (label, wp)


def test_zufallsdokumente_ohne_ueberlappung_und_kreuzung() -> None:
    import random

    rnd = random.Random(20261129)  # noqa: S311 - reproduzierbare Testdaten, keine Kryptografie
    n = [0]

    def rand_unit(depth: int) -> Unit:
        k = rnd.choice([0, 0, 1, 2, 3, 4]) if depth < 4 else 0
        typ = rnd.choice(_TYPES)
        name = rnd.choice(["", "", f"{typ} mit einem ausgesprochen langen Namen " * rnd.choice([1, 3])])
        u = _u(n, typ, [rand_unit(depth + 1) for _ in range(k)], name=name, ori=rnd.choice(["", "", "vertical"]))
        u.positions = [Position(role=f"Rolle {j}", person_name=f"Person {j}") for j in range(rnd.choice([0, 0, 3]))]
        return u

    for i in range(120):
        doc = OrgDocument(title="t", organisations=[rand_unit(0) for _ in range(rnd.choice([1, 1, 2]))])
        assert _geometry_errors(doc, i % 2 == 1) == [], i
