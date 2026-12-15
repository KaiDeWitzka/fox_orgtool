"""D-83 (W38): Aufgaben in Matrix-Zellen - je Zelle Text und verantwortliche Person.

Kai, 2026-12-13: "Text und verantwortlicher in die Zelle. Gerne in allen drei pflegen"
(Datei, Assistent, Karte). Namen sind fiktiv.
"""

import json
from io import BytesIO
from typing import Any

from pdfminer.high_level import extract_text
from test_freigabe import _basic, _client_with_users
from test_matrix import MATRIX, _data

from app import darstellung
from app.layout import matrix_layout
from app.parsers import parse_document
from app.pdf import render_pdf
from app.pseudonym import pseudonymize_document, pseudonymize_raw
from app.report import build_report
from app.svg import render_svg
from app.wizard import build_wizard_document
from app.writer import serialize

CELLS = [
    {
        "row": "sc-a",
        "column": "st-ki",
        "label": "Schnittstellen für KI-Dienste bereitstellen",
        "responsible": "Erika Muster",
    },
    {"row": "sc-b", "column": "st-bes", "label": "Rahmenvertrag", "responsible": ""},
]


def _raw(cells: list[dict[str, Any]] | None = None) -> bytes:
    return json.dumps(_data({**MATRIX, "cells": CELLS if cells is None else cells}), ensure_ascii=False).encode()


def _doc(cells: list[dict[str, Any]] | None = None) -> Any:
    return parse_document("m.json", _raw(cells))


def _cell(doc: Any, row: str, col: str) -> Any:
    return next(c for c in doc.matrix.cells if (c.row, c.column) == (row, col))


# --- Datei: JSON und TTL -------------------------------------------------------------------------


def test_json_liest_text_und_verantwortliche() -> None:
    c = _cell(_doc(), "sc-a", "st-ki")
    assert (c.label, c.responsible) == ("Schnittstellen für KI-Dienste bereitstellen", "Erika Muster")


def test_export_json_und_ttl_behalten_die_aufgaben() -> None:
    doc = _doc()
    for fmt in ("json", "ttl"):
        again = parse_document(f"x.{fmt}", serialize(doc, fmt))
        assert again.matrix is not None, fmt
        got = {(c.row, c.column): (c.label, c.responsible) for c in again.matrix.cells}
        assert got == {
            ("sc-a", "st-ki"): ("Schnittstellen für KI-Dienste bereitstellen", "Erika Muster"),
            ("sc-b", "st-bes"): ("Rahmenvertrag", ""),
        }, fmt


def test_ttl_handgeschrieben() -> None:
    ttl = """
@prefix org: <http://www.w3.org/ns/org#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix orgt: <https://example.org/orgtool#> .
@prefix ex: <https://example.org/org/> .
ex:o a org:Organization ; rdfs:label "Programm" ; org:hasSubOrganization ex:z1, ex:s1 .
ex:z1 a org:OrganizationalUnit ; rdfs:label "Schicht A" ; orgt:typ "Schicht" .
ex:s1 a org:OrganizationalUnit ; rdfs:label "Stream B" ; orgt:typ "Stream" .
ex:m a orgt:Matrix ; rdfs:label "Raster" ; orgt:zeilen ( ex:z1 ) ; orgt:spalten ( ex:s1 ) ;
  orgt:zelle [ orgt:zeile ex:z1 ; orgt:spalte ex:s1 ; rdfs:label "Aufgabe X" ; orgt:zustaendig "Max Beispiel" ] .
"""
    doc = parse_document("m.ttl", ttl.encode())
    assert doc.matrix is not None
    assert [(c.label, c.responsible) for c in doc.matrix.cells] == [("Aufgabe X", "Max Beispiel")]


def test_doppelte_zelle_wird_gemeldet_erste_gilt() -> None:
    doc = _doc([*CELLS, {"row": "sc-a", "column": "st-ki", "label": "Zweite Angabe"}])
    assert _cell(doc, "sc-a", "st-ki").label.startswith("Schnittstellen")
    assert len(doc.matrix.cells) == 2
    texte = [f.detail for f in build_report(doc).findings if f.kind == "matrix"]
    assert any("doppelt" in t and "Zelle" in t for t in texte), texte


# --- Anzeige ---------------------------------------------------------------------------------------


def test_svg_zeigt_aufgabe_und_person_in_der_zelle() -> None:
    """Regression: die Zelle war ein leeres Rechteck, ``label`` wurde nie gezeigt."""
    doc = _doc()
    svg = render_svg(doc, matrix_layout(doc))
    assert "Schnittstellen" in svg and "Erika Muster" in svg and "Rahmenvertrag" in svg
    cell = (
        svg.split('data-row="sc-a" data-col="st-ki"')[0].rsplit("<g ", 1)[1]
        + svg.split('data-row="sc-a" data-col="st-ki"')[1][:20]
    )
    assert 'tabindex="0"' in cell and "ot-cellg" in cell
    aria = svg.split('data-row="sc-a" data-col="st-ki"')[0].rsplit("aria-label=", 1)[1]
    assert "Erika Muster" in aria and "Schnittstellen" in aria


def test_zeile_wird_hoch_genug_fuer_langen_text() -> None:
    kurz = matrix_layout(_doc([]))
    lang = matrix_layout(
        _doc(
            [
                {
                    "row": "sc-a",
                    "column": "st-ki",
                    "label": "sehr langer Aufgabentext " * 6,
                    "responsible": "Erika Muster",
                }
            ]
        )
    )
    h = {rid: b.h for rid, _c, b in kurz.cells}
    h2 = {rid: b.h for rid, _c, b in lang.cells}
    assert h2["sc-a"] > h["sc-a"] and h2["sc-b"] == h["sc-b"]


def test_pdf_zeigt_aufgabe_und_person() -> None:
    doc = _doc()
    text = extract_text(BytesIO(render_pdf(doc, layout="matrix")))
    assert "Rahmenvertrag" in text and "Erika Muster" in text


# --- Datenschutz -----------------------------------------------------------------------------------


def test_verantwortliche_werden_pseudonymisiert() -> None:
    doc = _doc()
    mapping: dict[str, str] = {}
    p = pseudonymize_document(doc, mapping)
    assert "Erika Muster" in mapping
    assert _cell(p, "sc-a", "st-ki").responsible == mapping["Erika Muster"]
    for name, raw in (("m.json", _raw()), ("m.ttl", serialize(doc, "ttl"))):
        out = pseudonymize_raw(name, raw, mapping).decode()
        assert "Erika Muster" not in out and mapping["Erika Muster"] in out, name
    svg = render_svg(p, matrix_layout(p))
    assert "Erika Muster" not in svg


# --- Assistent -------------------------------------------------------------------------------------


def _wizard(cells: Any) -> dict[str, Any]:
    return {
        "org": {"name": "Programmamt", "carrier": "bund"},
        "units": [
            {"key": "u1", "name": "Stream Daten", "type": "Abteilung"},
            {"key": "u2", "name": "Schicht Technik", "type": "Abteilung"},
        ],
        "matrix": True,
        "matrix_rows": ["u2"],
        "matrix_columns": ["u1"],
        "matrix_cells": cells,
    }


def test_assistent_uebernimmt_aufgaben() -> None:
    doc = build_wizard_document(
        _wizard([{"row": "u2", "column": "u1", "label": "Datenkatalog", "responsible": "Erika Muster"}])
    )
    assert doc.matrix is not None
    assert [(c.row, c.column, c.label, c.responsible) for c in doc.matrix.cells] == [
        ("u2", "u1", "Datenkatalog", "Erika Muster")
    ]


def test_assistent_leere_und_fremde_zellen() -> None:
    import pytest

    from app.wizard import WizardError

    doc = build_wizard_document(_wizard([{"row": "u2", "column": "u1", "label": " ", "responsible": ""}]))
    assert doc.matrix is not None and doc.matrix.cells == []
    with pytest.raises(WizardError, match="Zelle"):
        build_wizard_document(_wizard([{"row": "u1", "column": "u1", "label": "x"}]))


# --- Karte: Aenderung als neue Version ------------------------------------------------------------


def test_darstellung_aendert_zellen_in_json_und_ttl() -> None:
    doc = _doc()
    changes = darstellung.parse_changes(
        doc,
        {
            "cells": [
                {"row": "sc-a", "column": "st-ki", "label": "Neue Aufgabe", "responsible": "Max Beispiel"},
                {"row": "sc-b", "column": "st-bes", "label": "", "responsible": ""},
                {"row": "sc-b", "column": "st-ki", "label": "Zusatz", "responsible": ""},
            ]
        },
    )
    assert not changes.empty
    ttl = serialize(doc, "ttl")
    for fmt, raw, src in (("json", _raw(), doc), ("ttl", ttl, parse_document("m.ttl", ttl))):
        new = parse_document(f"m.{fmt}", darstellung.apply_raw(fmt, raw, changes, src))
        got = {(c.row, c.column): (c.label, c.responsible) for c in new.matrix.cells}
        assert got == {("sc-a", "st-ki"): ("Neue Aufgabe", "Max Beispiel"), ("sc-b", "st-ki"): ("Zusatz", "")}, fmt


def test_darstellung_lehnt_zelle_ausserhalb_ab() -> None:
    import pytest

    doc = _doc()
    for bad in (
        {"cells": [{"row": "pb", "column": "st-ki", "label": "x"}]},
        {"cells": [{"row": "sc-a", "column": "st-ki", "label": "x" * 501}]},
        {"cells": "nein"},
    ):
        with pytest.raises(darstellung.DarstellungError):
            darstellung.parse_changes(doc, bad)


def test_api_speichert_zelle_als_neue_version(tmp_path) -> None:
    client = _client_with_users(tmp_path, {"ed": ("editor-pass-1", "editor"), "viewer": ("viewer-pass-1", "view")})
    up = client.post(
        "/api/documents", files={"files": ("m.json", _raw(), "application/json")}, headers=_basic("ed", "editor-pass-1")
    )
    uuid = up.json()["created"][0]["uuid"]
    body = {
        "changes": {"cells": [{"row": "sc-a", "column": "st-ki", "label": "Geändert", "responsible": "Max Beispiel"}]}
    }
    assert (
        client.post(
            f"/api/documents/{uuid}/darstellung", json=body, headers=_basic("viewer", "viewer-pass-1")
        ).status_code
        == 403
    )
    prev = client.post(
        f"/api/documents/{uuid}/darstellung/vorschau",
        json={**body, "layout": "matrix"},
        headers=_basic("ed", "editor-pass-1"),
    )
    assert prev.status_code == 200 and "Geändert" in prev.text
    r = client.post(f"/api/documents/{uuid}/darstellung", json=body, headers=_basic("ed", "editor-pass-1"))
    assert r.status_code == 201
    new = client.get(f"/api/documents/{r.json()['created'][0]['uuid']}", headers=_basic("ed", "editor-pass-1")).json()
    cell = next(c for c in new["matrix"]["cells"] if c["row"] == "sc-a")
    assert (cell["label"], cell["responsible"]) == ("Geändert", "Max Beispiel")
    old = client.get(f"/api/documents/{uuid}", headers=_basic("ed", "editor-pass-1")).json()
    assert next(c for c in old["matrix"]["cells"] if c["row"] == "sc-a")["label"].startswith("Schnittstellen")


def test_matrix_doppelte_ids_linear() -> None:
    """Advisor W45: _finish_matrix zaehlte doppelte IDs quadratisch (20 000 Einheiten: 3,2 s)."""
    import json as _json
    import time

    from app.parsers import parse_document as _parse

    kids = [{"id": f"u{i}", "name": "x"} for i in range(40000)] + [{"id": "u0", "name": "dup"}]
    data = {
        "organisations": [{"id": "r", "isMainOrganisation": True, "name": "R", "departments": kids}],
        "matrix": {"owner": "r", "rows": ["u1"], "columns": ["u2"]},
    }
    raw = _json.dumps(data).encode()
    t0 = time.perf_counter()
    _parse("x.json", raw)
    assert time.perf_counter() - t0 < 6.0
