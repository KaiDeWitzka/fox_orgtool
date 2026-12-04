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
    """Alle fuenf Layouts (tree/indented/sunburst/radial/treemap) lassen sich als Vektor-PDF exportieren
    (Export nutzt immer das gewaehlte Layout)."""
    doc = parse_document(EXAMPLE_JSON.name, EXAMPLE_JSON.read_bytes())
    for kind in ("tree", "indented", "sunburst", "radial", "treemap", "force"):
        pdf = render_pdf(doc, paper="A3", scheme="ebenen", layout=kind)
        assert pdf.startswith(b"%PDF-"), kind
        assert len(re.findall(rb"/Type\s*/Page[^s]", pdf)) >= 1, kind


def test_pdf_fit_scale_fills_page() -> None:
    """fit-to-page nutzt die ganze verfuegbare Flaeche: auf A0 wird HOCHskaliert (>1),
    auf A4 herunter; der Massstab ist die begrenzende Seite (Breite oder Hoehe)."""
    from app.pdf import _fit_scale

    a0 = _fit_scale(2421, 1200, 3370 - 57, 2384 - 64 - 57)  # A0 Quer, ~10mm Rand, Kopf/Fuss
    assert a0 > 1.0  # Posterpapier: Layout waechst mit
    a4w = _fit_scale(2421, 1200, 842 - 57, 595 - 64 - 57)  # A4 Quer: Breite begrenzt
    assert a4w == pytest.approx((842 - 57) / 2421)
    a4h = _fit_scale(800, 3000, 842 - 57, 595 - 64 - 57)  # A4 Quer, hochkantiges Layout: Hoehe begrenzt
    assert a4h == pytest.approx((595 - 64 - 57) / 3000)
    assert a4w < 1.0 and a4h < 1.0


def test_pdf_paper_a0_vs_a4_mediabox() -> None:
    """Papierformat landet wirklich in der PDF-Datei (MediaBox), Querformat getauscht."""
    doc = parse_document(MINI_JSON.name, MINI_JSON.read_bytes())
    for paper, wmm, hmm in (("A0", 1189, 841), ("A4", 297, 210)):
        pdf = render_pdf(doc, paper=paper, orientation="landscape")
        m = re.search(rb"MediaBox \[ ([^\]]+) \]", pdf)
        w, h = (float(x) for x in m.group(1).split()[2:])
        assert abs(w - wmm * 72 / 25.4) < 1 and abs(h - hmm * 72 / 25.4) < 1, paper


def test_pdf_unknown_paper_falls_back() -> None:
    doc = parse_document(MINI_JSON.name, MINI_JSON.read_bytes())
    pdf = render_pdf(doc, paper="A99")
    m = re.search(rb"MediaBox \[ ([^\]]+) \]", pdf)
    assert m is not None
    w, _h = (float(x) for x in m.group(1).split()[2:])
    assert abs(w - 1189 * 72 / 25.4) < 1  # Fallback A0 Querformat
    assert paper_size("A3", "landscape") == pytest.approx((420 * 72 / 25.4, 297 * 72 / 25.4))  # A3 Querformat 420x297mm


def test_radial_pdf_centered_horizontally() -> None:
    """Sunburst/Radial im Querformat: Kreis steht waagerecht mittig, nicht am linken Rand."""
    from app.layout import sunburst_layout
    from app.pdf import _fit_scale, _radial_origin, paper_size

    doc = parse_document(EXAMPLE_JSON.name, EXAMPLE_JSON.read_bytes())
    lay = sunburst_layout(doc)
    pw, ph = paper_size("A3", "landscape")
    scale = _fit_scale(lay.width, lay.height, pw - 60, ph - 120)
    x, _ = _radial_origin(lay, pw, ph, scale, 40.0)
    assert abs((x + lay.width * scale / 2) - pw / 2) < 0.5
