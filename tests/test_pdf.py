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


def test_pdf_unknown_paper_falls_back() -> None:
    doc = parse_document(MINI_JSON.name, MINI_JSON.read_bytes())
    pdf = render_pdf(doc, paper="A99")
    m = re.search(rb"MediaBox \[ ([^\]]+) \]", pdf)
    assert m is not None
    w, _h = (float(x) for x in m.group(1).split()[2:])
    assert abs(w - 1189 * 72 / 25.4) < 1  # Fallback A0 Querformat
    assert paper_size("A3", "landscape") == pytest.approx((420 * 72 / 25.4, 297 * 72 / 25.4))  # A3 Querformat 420x297mm
