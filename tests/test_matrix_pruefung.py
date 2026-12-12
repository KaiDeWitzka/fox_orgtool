"""Matrix-Angabe pruefen (D-75): Korrekturen beim Einlesen werden gemeldet statt still verworfen.

Kai, 2026-12-11: eine falsch geschriebene ID fiel einfach weg, die Ansicht "Matrix" blieb
ohne Begruendung gesperrt. Jetzt zeigen Bericht und Editor-Pruefung, was nicht stimmt.
"""

import json
from typing import Any

import pytest
from rdflib import Graph, URIRef
from rdflib.collection import Collection
from test_matrix import MATRIX, _data

from app.editor import check_content
from app.parsers import parse_document
from app.report import build_report
from app.writer import serialize


def _doc(matrix: Any, data: dict[str, Any] | None = None) -> Any:
    d = data or _data(matrix)
    if data is not None:
        d["matrix"] = matrix
    return parse_document("m.json", json.dumps(d).encode())


def test_gueltige_matrix_ohne_meldungen() -> None:
    assert _doc(MATRIX).matrix_issues == []


@pytest.mark.parametrize(
    ("matrix", "teil"),
    [
        ({**MATRIX, "rows": ["sc-a", "sc-xyz"]}, "Zeile „sc-xyz“ gibt es im Dokument nicht"),
        ({**MATRIX, "columns": ["st-ki", "st-tippfehler"]}, "Spalte „st-tippfehler“ gibt es im Dokument nicht"),
        # W33: Zeile+Spalte zugleich ist erlaubt; doppelt erst innerhalb derselben Liste
        ({**MATRIX, "columns": ["st-ki", "st-ki"]}, "„st-ki“ steht mehrfach in den Spalten"),
        ({**MATRIX, "owner": "chef"}, "verantwortliche Einheit „chef“ gibt es nicht, verwendet wird „opl“"),
        ({**MATRIX, "cells": [{"row": "sc-a", "column": "pb"}]}, "Zelle (sc-a, pb) liegt außerhalb"),
    ],
)
def test_korrektur_wird_gemeldet(matrix: dict[str, Any], teil: str) -> None:
    """Regression: vorher fiel die Angabe still weg."""
    doc = _doc(matrix)
    assert doc.matrix is not None
    assert any(teil in m for m in doc.matrix_issues), doc.matrix_issues


def test_ohne_gueltige_zeile_keine_matrix_mit_begruendung() -> None:
    doc = _doc({**MATRIX, "rows": ["tippfehler"]})
    assert doc.matrix is None
    assert any("keine gültige Zeile" in m and "nicht verfügbar" in m for m in doc.matrix_issues)


def test_kein_objekt() -> None:
    doc = _doc("rows: a, b")
    assert doc.matrix is None
    assert doc.matrix_issues == ["Matrix: die Angabe „matrix“ muss ein Objekt mit „rows“ und „columns“ sein"]


def test_mehrfach_vergebene_id() -> None:
    data = _data(None)
    kids = data["organisations"][0]["organisations"][0]["organisations"]
    kids[0]["organisations"][0]["id"] = "sc-b"  # Architektur bekommt dieselbe ID wie eine Zeile
    doc = _doc({**MATRIX, "rows": ["sc-a", "sc-b"]}, data)
    assert any("„sc-b“ ist nicht eindeutig" in m for m in doc.matrix_issues)
    assert doc.matrix is not None and doc.matrix.rows == ["sc-a"]


def test_ttl_unbekannte_einheit_wird_gemeldet() -> None:
    g = Graph()
    g.parse(data=serialize(_doc(MATRIX), "ttl").decode(), format="turtle")
    zeilen = next(o for s, p, o in g if str(p).endswith("zeilen"))
    items = list(Collection(g, zeilen))
    Collection(g, zeilen).clear()
    Collection(g, zeilen, [items[0], URIRef("https://example.org/einheit/sc-weg")])
    doc = parse_document("m.ttl", g.serialize(format="turtle").encode())
    assert any("Zeile „sc-weg“ gibt es im Dokument nicht" in m for m in doc.matrix_issues), doc.matrix_issues
    assert doc.matrix is not None and len(doc.matrix.rows) == 1


def test_bericht_zeigt_meldungen() -> None:
    rep = build_report(_doc({**MATRIX, "rows": ["sc-a", "sc-xyz"]})).as_dict()
    found = [f for f in rep["findings"] if f["kind"] == "matrix"]
    assert len(found) == 1 and found[0]["severity"] == "warnung" and found[0]["unit_id"] == ""
    assert found[0]["detail"].startswith("Zeile „sc-xyz“")


def test_editor_pruefung_warnt() -> None:
    raw = json.dumps(_data({**MATRIX, "rows": ["sc-a", "sc-xyz"]})).encode()
    res = check_content("m.json", raw)
    assert res["ok"] is True and len(res["warnings"]) == 1 and "sc-xyz" in res["warnings"][0]
    assert check_content("m.json", json.dumps(_data(MATRIX)).encode())["warnings"] == []


def test_export_schreibt_keine_meldungen() -> None:
    out = json.loads(serialize(_doc({**MATRIX, "rows": ["sc-a", "sc-xyz"]}), "json"))
    assert "matrix_issues" not in out and out["matrix"]["rows"] == ["sc-a"]
