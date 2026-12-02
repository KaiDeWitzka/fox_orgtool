"""UC4 / Welle 5: Kennzahlen pro Organigramm (Einheiten pro Ebene, Ø Referate pro Abteilung,
Vakanzquote, Tiefe/Breite) + CSV/Excel-Export + Integration in den Konsistenz-Report."""

from pathlib import Path

from conftest import MINI_JSON

from app.metrics import compute_metrics, metrics_csv
from app.parsers import parse_document

BERICHT_JSON = Path(__file__).parent / "fixtures" / "bericht.json"


def _doc(path: Path):
    return parse_document(path.name, path.read_bytes())


def test_metrics_bericht_fixture() -> None:
    m = compute_metrics(_doc(BERICHT_JSON))
    assert m["unit_count"] == 5
    assert m["position_count"] == 6
    assert m["tiefe"] == 3
    assert m["breite"] == 3
    # W10/R4: Ebenen nach D-30-Rang (rank_map), nicht nach Baumtiefe
    assert m["pro_ebene"] == [
        {"ebene": 0, "name": "Leitung", "einheiten": 1},
        {"ebene": 2, "name": "Abteilung", "einheiten": 1},
        {"ebene": 4, "name": "Referat", "einheiten": 3},
    ]
    assert m["abteilungen"] == 1  # "Abteilung", aber keine "Unterabteilung"
    assert m["referate"] == 3
    assert m["referate_pro_abteilung"] == 3.0
    assert m["posten_vakant"] == 1  # abt position-abt2 (N.N.)
    assert abs(m["vakanz_quote"] - 1 / 6) < 1e-4


def test_metrics_mini_fixture() -> None:
    m = compute_metrics(_doc(MINI_JSON))
    assert m["unit_count"] == 3
    assert m["position_count"] == 4
    assert m["tiefe"] == 3
    assert m["breite"] == 1
    assert m["referate_pro_abteilung"] == 1.0
    assert m["posten_vakant"] == 1
    assert abs(m["vakanz_quote"] - 0.25) < 1e-4


def test_metrics_csv_export() -> None:
    m = compute_metrics(_doc(BERICHT_JSON))
    csv_text = metrics_csv(m)
    assert csv_text.startswith("﻿")  # UTF-8-BOM fuer Excel
    assert "Kennzahl;Wert" in csv_text  # Semikolon = de-Excel-Default
    assert "Vakanzquote;16,7 %" in csv_text
    assert "Ø Referate pro Abteilung;3,00" in csv_text
    assert "Einheiten in Ebene 4 (Referat);3" in csv_text  # W10/R4: Rang + Name in der CSV
    csv_comma = metrics_csv(m, sep=",")
    assert "Kennzahl,Wert" in csv_comma


def test_api_metrics_csv_und_report(client) -> None:
    files = [("files", (BERICHT_JSON.name, BERICHT_JSON.read_bytes(), "application/json"))]
    uuid = client.post("/api/documents", files=files).json()["created"][0]["uuid"]
    r = client.get(f"/api/documents/{uuid}/metrics")
    assert r.status_code == 200
    assert r.json()["unit_count"] == 5
    assert r.json()["vakanz_quote"] == round(1 / 6, 4)
    assert client.get("/api/documents/nein/metrics").status_code == 404
    c = client.get(f"/api/documents/{uuid}/metrics.csv")
    assert c.status_code == 200
    assert c.headers["content-type"].startswith("text/csv")
    assert "attachment" in c.headers["content-disposition"]
    assert c.text.startswith("﻿") and "Kennzahl;Wert" in c.text
    c2 = client.get(f"/api/documents/{uuid}/metrics.csv", params={"sep": "comma"})
    assert "Kennzahl,Wert" in c2.text
    rep = client.get(f"/api/documents/{uuid}/report").json()
    assert rep["metrics"]["unit_count"] == 5  # Kennzahlen auch im Report


def test_ebene_unter_referat_ist_benannt() -> None:
    """Regression: Einheiten unterhalb des Referats erschienen als nacktes "Ebene 5"."""
    from conftest import EXAMPLE_JSON

    from app.metrics import compute_metrics
    from app.parsers import parse_document

    m = compute_metrics(parse_document(EXAMPLE_JSON.name, EXAMPLE_JSON.read_bytes()))
    namen = [row["name"] for row in m["pro_ebene"]]
    assert "unter Referat" in namen
    assert not any(n.startswith("Ebene ") for n in namen)
