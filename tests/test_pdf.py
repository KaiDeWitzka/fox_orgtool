"""PDF-Export-Tests: Bytes, Metadaten, Papierformat."""

import re

import pytest
from conftest import EXAMPLE_JSON, MINI_JSON

from app.parsers import parse_document
from app.pdf import paper_size, render_pdf


def test_pdf_bytes_and_metadata() -> None:
    doc = parse_document(EXAMPLE_JSON.name, EXAMPLE_JSON.read_bytes())
    pdf = render_pdf(doc, paper="A0")
    assert pdf.startswith(b"%PDF-")
    assert b"/Title" in pdf
    assert b"fox_orgtool" in pdf  # Creator
    m = re.search(rb"MediaBox \[ ([^\]]+) \]", pdf)
    assert m is not None
    w, h = (float(x) for x in m.group(1).split()[2:])
    assert abs(w - 1189 * 72 / 25.4) < 1  # A0 Querformat: 1189mm breit
    assert abs(h - 841 * 72 / 25.4) < 1  # 841mm hoch


def test_pdf_paper_override() -> None:
    doc = parse_document(MINI_JSON.name, MINI_JSON.read_bytes())
    pdf = render_pdf(doc, paper="A4", orientation="portrait")
    m = re.search(rb"MediaBox \[ ([^\]]+) \]", pdf)
    assert m is not None
    w, h = (float(x) for x in m.group(1).split()[2:])
    assert abs(w - 210 * 72 / 25.4) < 1 and abs(h - 297 * 72 / 25.4) < 1  # A4 Hochformat


def test_pdf_example_single_page() -> None:
    """Beispieldokument (<=160 Einheiten) landet auf EINER Seite — Blatt-Wurzeln stapeln
    sich im Layout, statt je Wurzel eine (halb leere) Seite zu erzeugen."""
    doc = parse_document(EXAMPLE_JSON.name, EXAMPLE_JSON.read_bytes())
    pdf = render_pdf(doc, paper="A0")
    pages = len(re.findall(rb"/Type\s*/Page[^s]", pdf))
    assert pages == 1


def test_pdf_huge_doc_paginates() -> None:
    """Grosses Dokument (>160 Einheiten, mehrere Haupt-Wurzeln): je Haupt-Wurzel eine Seite,
    Blatt-Wurzeln auf der ersten Seite."""
    from app.models import OrgDocument, Unit

    def abt(i: int) -> Unit:
        return Unit(
            id=f"a{i}", name=f"Abteilung {i}", children=[Unit(id=f"r{i}{j}", name=f"Referat {j}") for j in range(10)]
        )

    main1 = Unit(id="m1", name="Ministerium Eins", children=[abt(i) for i in range(10)])
    main2 = Unit(id="m2", name="Ministerium Zwei", children=[abt(100 + i) for i in range(10)])
    leaf = Unit(id="leaf1", name="Beauftragtenstelle B1")
    doc = OrgDocument(title="gross", organisations=[main1, main2, leaf])
    assert doc.unit_count > 160
    pdf = render_pdf(doc, paper="A0")
    pages = len(re.findall(rb"/Type\s*/Page[^s]", pdf))
    assert pages == 2  # 2 Haupt-Wurzeln -> 2 Seiten (Blatt-Wurzel auf Seite 1)


def test_pdf_all_layouts_render() -> None:
    """Alle vier Layouts (tree/indented/sunburst/radial) lassen sich als Vektor-PDF exportieren
    (Export nutzt immer das gewaehlte Layout)."""
    doc = parse_document(EXAMPLE_JSON.name, EXAMPLE_JSON.read_bytes())
    for kind in ("tree", "indented", "sunburst", "radial"):
        pdf = render_pdf(doc, paper="A3", scheme="ebenen", layout=kind)
        assert pdf.startswith(b"%PDF-"), kind
        assert len(re.findall(rb"/Type\s*/Page[^s]", pdf)) >= 1, kind


def test_pdf_unknown_paper_falls_back() -> None:
    doc = parse_document(MINI_JSON.name, MINI_JSON.read_bytes())
    pdf = render_pdf(doc, paper="A99")
    m = re.search(rb"MediaBox \[ ([^\]]+) \]", pdf)
    assert m is not None
    w, _h = (float(x) for x in m.group(1).split()[2:])
    assert abs(w - 1189 * 72 / 25.4) < 1  # Fallback A0 Querformat
    assert paper_size("A3", "landscape") == pytest.approx((420 * 72 / 25.4, 297 * 72 / 25.4))  # A3 Querformat 420x297mm
