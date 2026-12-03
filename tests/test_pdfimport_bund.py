"""PDF-Import fuer Organigramme im Bundesschema (D-60, Folge zu W13/D-58).

Das Test-PDF bildet den Aufbau typischer Bundes-Organigramme nach (Kopf fett, Name normal, Person
fett; unsichtbare Textebene wie beim Export aus Office; gestrichelt geteilter Kasten; freie Bloecke
fuer Personalrat, Gleichstellung und Beauftragte; Fussnote mit Stern). Alle Namen sind erfunden.
"""

from io import BytesIO
from typing import Any

import pytest
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas

from app.parsers import parse_document
from app.pdfimport import _head, _join_name, _persons, analyse_pdf, build_document
from app.writer import serialize

Line = tuple[str, bool, float]  # (Text, fett, Schriftgroesse)


def _box(c: canvas.Canvas, x: float, y: float, w: float, h: float, lines: list[Line], dash_after: int = -1) -> None:
    c.setLineWidth(0.8)
    c.setDash()
    c.rect(x, y, w, h)
    ty = y + h - 9
    for i, (text, bold, size) in enumerate(lines):
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.drawCentredString(x + w / 2, ty, text)
        ty -= size + 2.5
        if i == dash_after:
            c.setDash(2, 2)
            c.line(x, ty + size * 0.4, x + w, ty + size * 0.4)
            c.setDash()
            ty -= 4
    # unsichtbare Textebene: der ganze Kasten noch einmal als eine Zeile (Darstellungsmodus 3)
    t = c.beginText(x + 2, y + 3)
    t.setTextRenderMode(3)
    t.setFont("Helvetica", 5)
    t.textLine(" ".join(text for text, _, _ in lines))
    t.setTextRenderMode(0)  # sonst bliebe aller folgende Text unsichtbar
    c.drawText(t)


def _free(c: canvas.Canvas, x_right: float, y: float, lines: list[Line]) -> None:
    for text, bold, size in lines:
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.drawRightString(x_right, y, text)
        y -= size + 2


def _line(c: canvas.Canvas, x0: float, y0: float, x1: float, y1: float) -> None:
    c.setDash()
    c.line(x0, y0, x1, y1)


def bund_pdf() -> bytes:
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=landscape(A4))
    c.setFont("Helvetica", 8)
    c.drawString(20, 578, "Organisationsplan Beispielministerium")
    c.drawString(20, 568, "Stand: 15.08.2026")
    _free(
        c, 820, 578, [("Personalrat", True, 7), ("ORR Muster (Vors.)", False, 6), ("TBe Beispiel (Stellv.)", False, 6)]
    )
    _free(
        c,
        820,
        545,
        [("Gleichstellungsbeauftragte", True, 7), ("OARn Beispiel", False, 6), ("ORRn Muster (Stellv.)", False, 6)],
    )
    _free(
        c,
        820,
        120,
        [
            ("Beauftragte im Haus", True, 7),
            ("Beauftragter für den Datenschutz - RD Dr. Beispiel", False, 6),
            ("IT-Sicherheitsbeauftragte - TBe Muster", False, 6),
        ],
    )
    c.setFont("Helvetica", 6)
    c.drawString(20, 40, "Hinweis: interner Entwurf")
    c.drawRightString(820, 30, "* Ansprechperson bis auf Weiteres")
    # Leitung (oberste Ebene ohne Verbindungslinien wie im Original)
    _box(
        c,
        330,
        495,
        150,
        65,
        [
            ("Bundesminister für Beispiele und", True, 8),
            ("Musterangelegenheiten", True, 8),
            ("Dr. Erika Beispiel", True, 10),
            ("Pers. Ref.: TB Muster", False, 6),
        ],
    )
    _box(
        c,
        510,
        500,
        100,
        62,
        [
            ("Stabstelle", True, 6),
            ("Ziel und Wirkung", False, 6),
            ("RD\u2018n Dr. Beispiel", True, 6),
            ("Planung", False, 6),
            ("TB Dr. Muster", True, 6),
        ],
        dash_after=2,
    )
    _line(c, 480, 540, 510, 540)
    _box(
        c,
        40,
        470,
        130,
        55,
        [
            ("Parlamentarische Staatssekretärin", False, 6),
            ("Beauftragte für den Mittelstand", False, 6),
            ("Muster", True, 8),
            ("(Abteilungen Z)", False, 5),
            ("Pers. Ref.: RR Beispiel", False, 5),
        ],
    )
    _box(
        c,
        340,
        415,
        130,
        55,
        [
            ("Staatssekretär", False, 6),
            ("Dr. Muster", True, 8),
            ("(Abteilungen Z, Y)", False, 5),
            ("Pers. Ref.: ORR Muster", False, 5),
        ],
    )
    _box(c, 230, 425, 90, 35, [("Stabstelle", True, 6), ("Interne Revision", False, 6), ("RD\u2018n Muster*", True, 6)])
    _line(c, 320, 442, 340, 442)
    # Abteilung Z mit Staendiger Vertretung und zwei Referaten (Linie durch die Spalte)
    _box(
        c,
        60,
        360,
        110,
        38,
        [("Abteilung Z", True, 6), ("Zentrale Dienste", False, 6), ("MinDir\u2018n Dr. Beispiel", True, 6)],
    )
    _box(
        c,
        60,
        310,
        110,
        42,
        [
            ("Ständige Vertretung der", True, 6),
            ("Abteilungsleitung", True, 6),
            ("Zentrale Dienste", False, 6),
            ("MinDirig Muster", True, 6),
        ],
    )
    _box(
        c,
        60,
        262,
        110,
        42,
        [
            ("Z 1", True, 6),
            ("Kabinett- und Parlaments-", False, 6),
            ("angelegenheiten", False, 6),
            ("RD\u2018n Dr. Beispiel*, MinR Muster", True, 6),
        ],
    )
    _box(
        c,
        60,
        214,
        110,
        42,
        [("Z 2", True, 6), ("Haushalt", False, 6), ("RD Muster", True, 6), ("Beauftragter für den Haushalt", False, 5)],
    )
    _line(c, 115, 360, 115, 352)
    _line(c, 115, 310, 115, 304)
    _line(c, 115, 262, 115, 256)
    # Abteilung Y mit Unterabteilung, Referat und Projektgruppe
    _box(c, 300, 360, 110, 38, [("Abteilung Y", True, 6), ("Modernisierung", False, 6), ("MinDir Muster", True, 6)])
    _box(
        c,
        300,
        310,
        110,
        42,
        [
            ("Unterabteilung Y I", True, 6),
            ("Verwaltung, IT-", False, 6),
            ("Planungsrat", False, 6),
            ("MinDirig\u2018n Beispiel", True, 6),
        ],
    )
    _box(c, 300, 262, 110, 38, [("Y I 1", True, 6), ("Grundsatz", False, 6), ("N.N.", True, 6)])
    _box(c, 300, 214, 110, 38, [("Projektgruppe", True, 6), ("PG Beispiel", False, 6), ("RR Muster", True, 6)])
    _line(c, 355, 360, 355, 352)
    _line(c, 355, 310, 355, 300)
    _line(c, 355, 262, 355, 252)
    c.showPage()
    c.save()
    return buf.getvalue()


@pytest.fixture(scope="module")
def result() -> dict[str, Any]:
    return analyse_pdf(bund_pdf())


def _u(result: dict[str, Any], name: str) -> dict[str, Any]:
    hits = [u for u in result["units"] if u["name"] == name]
    assert len(hits) == 1, (name, [u["name"] for u in result["units"]])
    return hits[0]


def _key(result: dict[str, Any], name: str) -> str:
    return str(_u(result, name)["key"])


def _posts(u: dict[str, Any]) -> list[tuple[str, str, str, str]]:
    return [(p["role"], p.get("person", ""), p.get("status", ""), p.get("remark", "")) for p in u["positions"]]


def test_hilfsfunktionen() -> None:
    assert _join_name(["Kabinett- und Parlaments-", "angelegenheiten"]) == "Kabinett- und Parlamentsangelegenheiten"
    assert _join_name(["Verwaltung, IT-", "Planungsrat"]) == "Verwaltung, IT-Planungsrat"
    assert (
        _join_name(["Verwaltungs-, Prozess- und", "Projektmanagement"])
        == "Verwaltungs-, Prozess- und Projektmanagement"
    )
    assert _head("Abteilung Z") == ("Abteilung", "Z")
    assert _head("Unterabteilung Y I") == ("Unterabteilung", "Y I")
    assert _head("Y I 1") == ("Referat", "Y I 1")
    assert _head("DI 4 - TK") == ("Referat", "DI 4 - TK")
    assert _head("Stabstelle") == ("Stabsstelle", "")
    assert _head("Zentrale Dienste") == ("", "")
    assert _persons("RD\u2018n Dr. A*, MinR B") == ["RD\u2018n Dr. A*", "MinR B"]
    assert _persons("Müller, Lüdenscheid") == ["Müller, Lüdenscheid"]  # keine Amtsbezeichnungen: nicht trennen


def test_titel_version_und_keine_dubletten(result: dict[str, Any]) -> None:
    assert result["strategy"] == "layout"
    assert result["title"] == "Organisationsplan Beispielministerium"
    assert result["version"] == "2026-08-15"
    texts = [p["role"] + " " + p.get("person", "") for u in result["units"] for p in u["positions"]]
    # die unsichtbare Textebene ("Z 1 Kabinett- und ...") taucht nirgends auf
    assert not [t for t in texts if "Kabinett" in t or t.startswith(("Z 1", "Abteilung Z"))]
    assert "Hinweis: interner Entwurf" not in [u["name"] for u in result["units"]]


def test_kastenschema_referat(result: dict[str, Any]) -> None:
    z1 = _u(result, "Kabinett- und Parlamentsangelegenheiten")
    assert (z1["alt_name"], z1["type"], z1["confidence"]) == ("Z 1", "Referat", "sicher")
    assert z1["parent"] == _key(result, "Zentrale Dienste")
    assert _posts(z1) == [
        ("Referatsleitung", "RD\u2018n Dr. Beispiel", "", "Ansprechperson bis auf Weiteres"),
        ("Referatsleitung", "MinR Muster", "", ""),
    ]
    z2 = _u(result, "Haushalt")
    assert _posts(z2) == [
        ("Referatsleitung", "RD Muster", "", ""),
        ("Beauftragter für den Haushalt", "RD Muster", "", ""),
    ]
    y11 = _u(result, "Grundsatz")
    assert _posts(y11) == [("Referatsleitung", "", "unbesetzt", "")]


def test_staendige_vertretung_wird_posten(result: dict[str, Any]) -> None:
    assert not [u for u in result["units"] if u["name"].startswith("Ständige Vertretung")]
    abt = _u(result, "Zentrale Dienste")
    assert (abt["alt_name"], abt["type"]) == ("Z", "Abteilung")
    assert ("Ständige:r Vertreter:in", "MinDirig Muster", "", "") in _posts(abt)
    assert _posts(abt)[0] == ("Abteilungsleitung", "MinDir\u2018n Dr. Beispiel", "", "")


def test_unterabteilung_und_projektgruppe(result: dict[str, Any]) -> None:
    ua = _u(result, "Verwaltung, IT-Planungsrat")
    assert (ua["alt_name"], ua["type"], ua["parent"], ua["confidence"]) == (
        "Y I",
        "Unterabteilung",
        _key(result, "Modernisierung"),
        "sicher",
    )
    assert _u(result, "Grundsatz")["parent"] == ua["key"]
    pg = _u(result, "PG Beispiel")
    assert (pg["type"], pg["parent"]) == ("Projektgruppe", ua["key"])
    assert _posts(pg) == [("Leitung der Organisationseinheit", "RR Muster", "", "")]


def test_leitung_und_zustaendigkeit(result: dict[str, Any]) -> None:
    mini = _u(result, "Bundesminister für Beispiele und Musterangelegenheiten")
    assert (mini["type"], mini["main"], mini["confidence"]) == ("Bundesministerium", True, "sicher")
    assert _posts(mini) == [
        ("Bundesminister:in", "Dr. Erika Beispiel", "", ""),
        ("Persönliche:r Referent:in", "TB Muster", "", ""),
    ]
    sts = _u(result, "Staatssekretär")
    assert sts["type"] == "Staatssekretär"
    assert _posts(sts)[0] == ("Staatssekretär:in", "Dr. Muster", "", "zuständig für Abteilungen Z, Y")
    for name in ("Zentrale Dienste", "Modernisierung"):  # Abteilungen aus der Zustaendigkeit, sicher
        u = _u(result, name)
        assert (u["parent"], u["confidence"]) == (sts["key"], "sicher")
        assert any("Zuständigkeit" in r for r in u["reasons"])
    psts = _u(result, "Parlamentarische Staatssekretärin")
    assert psts["parent"] == "" and psts["confidence"] == "unsicher"  # Anbindung, keine Unterstellung
    assert _posts(psts)[:2] == [
        ("Parlamentarische:r Staatssekretär:in", "Muster", "", "zuständig für Abteilungen Z"),
        ("Beauftragte für den Mittelstand", "Muster", "", ""),
    ]


def test_stabsstellen_mit_typ_und_geteilter_kasten(result: dict[str, Any]) -> None:
    oben, unten = _u(result, "Ziel und Wirkung"), _u(result, "Planung")
    assert oben["type"] == unten["type"] == "Stabsstelle"  # "Stabstelle" mit einem s
    assert unten["parent"] == oben["parent"]
    assert any("gestrichelt" in r for r in unten["reasons"])
    assert _posts(oben) == [("Leitung", "RD\u2018n Dr. Beispiel", "", "")]
    assert _posts(unten) == [("Leitung", "TB Dr. Muster", "", "")]
    rev = _u(result, "Interne Revision")
    assert (rev["type"], rev["parent"], rev["confidence"]) == ("Stabsstelle", _key(result, "Staatssekretär"), "sicher")
    assert _posts(rev) == [("Leitung", "RD\u2018n Muster", "", "Ansprechperson bis auf Weiteres")]


def test_zusatzinformationen_aus_freiem_text(result: dict[str, Any]) -> None:
    extras = {u["name"]: u for u in result["units"] if u.get("extra")}
    assert set(extras) == {"Personalrat", "Gleichstellungsbeauftragte", "Beauftragte im Haus"}
    for u in extras.values():
        assert (u["confidence"], u["parent"]) == ("unsicher", "")
        assert any("freiem Text" in r for r in u["reasons"])
    assert extras["Personalrat"]["type"] == "Personalrat"
    assert _posts(extras["Personalrat"]) == [
        ("Vorsitz", "ORR Muster", "", ""),
        ("Stellvertretung", "TBe Beispiel", "", ""),
    ]
    assert _posts(extras["Gleichstellungsbeauftragte"]) == [
        ("Gleichstellungsbeauftragte", "OARn Beispiel", "", ""),
        ("Stellvertretung", "ORRn Muster", "", ""),
    ]
    assert _posts(extras["Beauftragte im Haus"]) == [
        ("Beauftragter für den Datenschutz", "RD Dr. Beispiel", "", ""),
        ("IT-Sicherheitsbeauftragte", "TBe Muster", "", ""),
    ]


def test_nie_falsch_sicher(result: dict[str, Any]) -> None:
    """Jede sichere Zuordnung stimmt mit dem nachgebauten Original ueberein."""
    erwartet = {
        "Kabinett- und Parlamentsangelegenheiten": "Zentrale Dienste",
        "Haushalt": "Zentrale Dienste",
        "Verwaltung, IT-Planungsrat": "Modernisierung",
        "Grundsatz": "Verwaltung, IT-Planungsrat",
        "PG Beispiel": "Verwaltung, IT-Planungsrat",
        "Zentrale Dienste": "Staatssekretär",
        "Modernisierung": "Staatssekretär",
        "Interne Revision": "Staatssekretär",
        "Ziel und Wirkung": "Bundesminister für Beispiele und Musterangelegenheiten",  # waagerechte Linie
        "Planung": "Bundesminister für Beispiele und Musterangelegenheiten",  # selber Kasten
        "Bundesminister für Beispiele und Musterangelegenheiten": "",
    }
    names = {u["key"]: u["name"] for u in result["units"]}
    for u in result["units"]:
        if u["confidence"] == "sicher":
            assert u["name"] in erwartet, u["name"]
            assert names.get(u["parent"], "") == erwartet[u["name"]], u["name"]


def test_speichern_mit_personen_round_trip(result: dict[str, Any]) -> None:
    units = [dict(u, confirmed=True) for u in result["units"]]
    doc = build_document({"title": result["title"], "version": result["version"], "units": units})
    for fmt in ("json", "ttl"):
        back = parse_document(f"x.{fmt}", serialize(doc, fmt))
        z1 = next(u for u in back.iter_units() if u.alt_name == "Z 1")
        assert sorted((p.role, p.person_name, p.remark) for p in z1.positions) == [
            ("Referatsleitung", "MinR Muster", ""),
            ("Referatsleitung", "RD\u2018n Dr. Beispiel", "Ansprechperson bis auf Weiteres"),
        ]
        y11 = next(u for u in back.iter_units() if u.alt_name == "Y I 1")
        assert y11.positions[0].status == "unbesetzt"
        assert back.version == "2026-08-15"
    bad = [dict(u, confirmed=True) for u in result["units"]]
    bad[0]["positions"] = [{"role": "Leitung", "status": "irgendwie"}]
    with pytest.raises(ValueError, match="Status"):
        build_document({"units": bad})
