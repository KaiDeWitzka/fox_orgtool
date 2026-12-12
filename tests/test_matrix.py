"""Matrix-Organisation (D-75): Schichten (Zeilen) quer zu Streams (Spalten), erst nur das Raster.

Anlass: Beispiel einer Programmorganisation von Kai (2026-12-11), hier mit erfundenen Namen.
"""

import json
from typing import Any

import pytest

from app.layout import MatrixLayout, make_layout, matrix_layout
from app.parsers import parse_document
from app.pdf import render_pdf
from app.svg import render_svg
from app.writer import serialize


def _u(uid: str, typ: str, name: str, *kids: dict[str, Any], person: str = "") -> dict[str, Any]:
    u: dict[str, Any] = {"id": uid, "type": typ, "name": name}
    if person:
        u["positions"] = [{"positionType": "Leitung", "person": {"name": person}}]
    if kids:
        u["organisations"] = list(kids)
    return u


def _data(matrix: dict[str, Any] | None = None) -> dict[str, Any]:
    data: dict[str, Any] = {
        "document": {"title": "Programm", "version": "2026-12-11"},
        "organisations": [
            _u(
                "prog",
                "Programm",
                "Beispielprogramm",
                _u(
                    "opl",
                    "Programmleitung",
                    "Operative Programmleitung",
                    _u("pb", "Stabsstelle", "Programmbüro", _u("ar", "Arbeitsgruppe", "Architektur")),
                    _u("sc-b", "Schicht", "Basiskomponenten", person="Person 2"),
                    _u("st-ki", "Stream", "Stream KI", person="Person 3"),
                    _u("sc-a", "Schicht", "Integrationsschicht", person="Person 4"),
                    _u("st-bes", "Stream", "Stream Beschaffung"),
                ),
                person="Person 1",
            )
        ],
    }
    data["organisations"][0]["isMainOrganisation"] = True
    if matrix is not None:
        data["matrix"] = matrix
    return data


MATRIX = {"title": "Streams x Schichten", "owner": "opl", "rows": ["sc-a", "sc-b"], "columns": ["st-bes", "st-ki"]}


def _doc(matrix: dict[str, Any] | None = MATRIX) -> Any:
    return parse_document("m.json", json.dumps(_data(matrix)).encode())


# --- Datenformat --------------------------------------------------------------------------------


def test_ohne_matrix_wie_bisher() -> None:
    assert _doc(None).matrix is None


def test_matrix_wird_gelesen_und_ordnet_den_baum() -> None:
    """Regression: vorher ignoriert; Streams und Schichten standen gemischt unter der Leitung."""
    doc = _doc()
    assert doc.matrix is not None
    assert (doc.matrix.rows, doc.matrix.columns, doc.matrix.owner) == (["sc-a", "sc-b"], ["st-bes", "st-ki"], "opl")
    assert [c.id for c in doc.find("opl").children] == ["pb", "st-bes", "st-ki", "sc-a", "sc-b"]


def test_manuelle_reihenfolge_hat_vorrang() -> None:
    data = _data(MATRIX)
    for i, kid in enumerate(reversed(data["organisations"][0]["organisations"][0]["organisations"])):
        kid["layout"] = {"order": i + 1}
    doc = parse_document("m.json", json.dumps(data).encode())
    assert [c.id for c in doc.find("opl").children] == ["st-bes", "sc-a", "st-ki", "sc-b", "pb"]


def test_reihenfolge_aus_der_detailansicht_gilt_im_raster() -> None:
    data = _data(MATRIX)
    kids = {k["id"]: k for k in data["organisations"][0]["organisations"][0]["organisations"]}
    kids["st-ki"]["layout"] = {"order": 1}
    kids["st-bes"]["layout"] = {"order": 2}
    doc = parse_document("m.json", json.dumps(data).encode())
    assert doc.matrix is not None and doc.matrix.columns == ["st-ki", "st-bes"]
    assert doc.matrix.rows == ["sc-a", "sc-b"]


def test_unbekannte_und_doppelte_ids_fallen_weg() -> None:
    doc = _doc({"rows": ["sc-a", "gibtsnicht", "sc-a"], "columns": ["st-ki", "sc-a"]})
    assert doc.matrix is not None
    # W33: doppelt nur innerhalb derselben Liste; dieselbe ID darf zugleich Zeile und Spalte sein
    assert (doc.matrix.rows, doc.matrix.columns) == (["sc-a"], ["st-ki", "sc-a"])
    assert doc.matrix.owner == "opl"  # ohne Angabe: Elterneinheit der ersten Zeile


@pytest.mark.parametrize(
    "m",
    [
        {"rows": ["sc-a"], "columns": []},
        {"rows": [], "columns": ["st-ki"]},
        {"rows": ["x"], "columns": ["y"]},
        "kaputt",
    ],
)
def test_ohne_zeilen_oder_spalten_keine_matrix(m: Any) -> None:
    assert _doc(m).matrix is None


def test_zellen_werden_fuer_spaeter_mitgefuehrt() -> None:
    doc = _doc(
        {**MATRIX, "cells": [{"row": "sc-a", "column": "st-ki", "label": "Paket 1"}, {"row": "x", "column": "st-ki"}]}
    )
    assert doc.matrix is not None
    assert [(c.row, c.column, c.label) for c in doc.matrix.cells] == [("sc-a", "st-ki", "Paket 1")]


@pytest.mark.parametrize("fmt", ["json", "ttl"])
def test_export_und_wieder_einlesen(fmt: str) -> None:
    doc = _doc()
    back = parse_document(f"m.{fmt}", serialize(doc, fmt))
    assert back.matrix is not None
    assert back.matrix.rows == doc.matrix.rows and back.matrix.columns == doc.matrix.columns
    assert back.matrix.owner == "opl" and back.matrix.title == "Streams x Schichten"


# --- Layout und Ausgabe -------------------------------------------------------------------------


def test_layout_raster() -> None:
    lay = matrix_layout(_doc())
    assert isinstance(lay, MatrixLayout)
    assert lay.bars == ["prog", "opl"]
    assert [uid for uid, _d in lay.side] == ["pb", "ar"]
    assert len(lay.cells) == 4
    # Zellen liegen rechts vom Zeilenkopf und unter dem Spaltenkopf
    for rid, cid, box in lay.cells:
        assert box.x == lay.boxes[cid].x and box.y == lay.boxes[rid].y
        assert box.y > lay.boxes[cid].bottom and box.x > lay.boxes[rid].x + lay.boxes[rid].w
    side_x = min(lay.boxes[uid].x for uid, _d in lay.side)
    assert side_x > lay.grid.x + lay.grid.w


def test_make_layout_ohne_matrix_faellt_auf_baum_zurueck() -> None:
    assert make_layout(_doc(None), "matrix").kind == "tree"
    with pytest.raises(ValueError):
        matrix_layout(_doc(None))


def test_svg_raster_als_tabelle() -> None:
    doc = _doc()
    svg = render_svg(doc, make_layout(doc, "matrix"))
    assert 'data-kind="matrix"' in svg and 'role="table"' in svg
    assert svg.count('role="columnheader"') == 3  # Ecke + 2 Spalten
    assert svg.count('role="rowheader"') == 2 and svg.count('role="cell"') == 4
    assert 'aria-label="Integrationsschicht \u00d7 Stream KI"' in svg
    assert 'data-id="st-ki"' in svg and 'data-id="pb"' in svg  # Koepfe und Seitenleiste klickbar


def test_pdf_matrix_eine_seite() -> None:
    pdf = render_pdf(_doc(), layout="matrix")
    assert (
        pdf.startswith(b"%PDF") and pdf.count(b"/Type /Page\n") + pdf.count(b"/Type /Page ") <= 1
    ) or b"/Count 1" in pdf


# --- API ----------------------------------------------------------------------------------------


def _upload(client: Any, data: dict[str, Any]) -> str:
    r = client.post("/api/documents", files=[("files", ("m.json", json.dumps(data).encode(), "application/json"))])
    assert r.status_code == 201, r.text
    return r.json()["created"][0]["uuid"]


def test_api_matrix(client: Any) -> None:
    uuid = _upload(client, _data(MATRIX))
    assert client.get(f"/api/documents/{uuid}").json()["matrix"]["rows"] == ["sc-a", "sc-b"]
    r = client.get(f"/api/documents/{uuid}/svg?layout=matrix")
    assert r.status_code == 200 and 'data-kind="matrix"' in r.text
    assert client.get(f"/api/documents/{uuid}/pdf?layout=matrix").status_code == 200
    pseudo = client.get(f"/api/documents/{uuid}/svg?layout=matrix&pseudo=1")
    assert pseudo.status_code == 200 and 'data-kind="matrix"' in pseudo.text


def test_api_ohne_matrix_400(client: Any) -> None:
    uuid = _upload(client, _data(None))
    r = client.get(f"/api/documents/{uuid}/svg?layout=matrix")
    assert r.status_code == 400 and "Matrix" in r.json()["detail"]
    assert client.get(f"/api/documents/{uuid}/pdf?layout=matrix").status_code == 400
