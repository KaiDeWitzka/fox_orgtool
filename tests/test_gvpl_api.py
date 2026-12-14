"""D-87: Geschaeftsverteilungsplan lesend ueber /api und /api/v1 (letzte Welle der GVPL-Kampagne).

Aufgaben kommen mit aktuellem Namen und Pfad ihrer Einheit; der Filter ``unit`` liefert die
Aufgaben einer Einheit. Texte sind fiktiv.
"""

import json
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parent.parent
BEISPIEL = ROOT / "examples" / "gvpl-beispiel.json"


def _upload(client, data: dict[str, Any] | None = None, base: str = "/api") -> str:
    raw = BEISPIEL.read_bytes() if data is None else json.dumps(data, ensure_ascii=False).encode()
    r = client.post(f"{base}/documents", files={"files": ("g.json", raw, "application/json")})
    assert r.status_code == 201, r.text
    return r.json()["created"][0]["uuid"]


@pytest.mark.parametrize("base", ["/api", "/api/v1"])
def test_aufgaben_mit_name_und_pfad(client, base: str) -> None:
    uuid = _upload(client)
    r = client.get(f"{base}/documents/{uuid}/gvpl")
    assert r.status_code == 200
    data = r.json()
    assert data["present"] is True and data["as_of"] == "2026-12-01" and data["task_count"] == 4
    first = data["tasks"][0]
    assert first == {
        "id": "a-1",
        "unit": "org-1-11-1",
        "unit_name": "Referat R1",
        "unit_path": ["Beispielministerium", "Staatssekretariat STS1", "Abteilung A1", "Referat R1"],
        "orphan": False,
        "description": "Grundsatzangelegenheiten der Abteilung",
        "subtasks": [
            {"id": "a-1.1", "description": "Strategische Planung"},
            {"id": "a-1.2", "description": "Koordinierung von Kabinettvorlagen"},
        ],
    }
    assert data["orphan_count"] == 0 and data["issues"] == []


def test_filter_auf_eine_einheit(client) -> None:
    uuid = _upload(client)
    data = client.get(f"/api/v1/documents/{uuid}/gvpl", params={"unit": "org-1-12-1-1"}).json()
    assert [t["id"] for t in data["tasks"]] == ["a-3"] and data["task_count"] == 1
    leer = client.get(f"/api/v1/documents/{uuid}/gvpl", params={"unit": "org-1-12"}).json()
    assert leer["tasks"] == []  # nur eigene Aufgaben, nicht die der Untereinheiten
    assert client.get(f"/api/v1/documents/{uuid}/gvpl", params={"unit": "gibt-es-nicht"}).status_code == 404


def test_umbenennung_sofort_sichtbar(client) -> None:
    data = json.loads(BEISPIEL.read_text(encoding="utf-8"))
    raw = json.dumps(data, ensure_ascii=False).replace('"Referat R1"', '"Referat Grundsatz"')
    uuid = _upload(client, json.loads(raw))
    first = client.get(f"/api/v1/documents/{uuid}/gvpl").json()["tasks"][0]
    assert first["unit_name"] == "Referat Grundsatz" and first["unit_path"][-1] == "Referat Grundsatz"


def test_verwaiste_aufgabe_gekennzeichnet(client) -> None:
    data = json.loads(BEISPIEL.read_text(encoding="utf-8"))
    data["gvpl"]["tasks"].append({"id": "a-x", "unit": "weg", "description": "Alte Aufgabe"})
    uuid = _upload(client, data)
    out = client.get(f"/api/v1/documents/{uuid}/gvpl").json()
    orphan = out["tasks"][-1]
    assert (orphan["orphan"], orphan["unit_name"], orphan["unit_path"]) == (True, None, [])
    assert out["orphan_count"] == 1 and any("verwaist" in i for i in out["issues"])


def test_ohne_gvpl(client) -> None:
    uuid = _upload(client, json.loads((ROOT / "examples" / "organigramm-beispiel.json").read_text(encoding="utf-8")))
    out = client.get(f"/api/v1/documents/{uuid}/gvpl").json()
    assert (out["present"], out["tasks"], out["task_count"]) == (False, [], 0)


def test_pseudonymisiert(client) -> None:
    data = json.loads(BEISPIEL.read_text(encoding="utf-8"))
    data["organisations"][0]["positions"][0]["person"] = {"name": "Erika Muster"}
    data["gvpl"]["tasks"][0]["description"] = "Zuarbeit für Erika Muster"
    uuid = _upload(client, data)
    assert "Erika Muster" in client.get(f"/api/v1/documents/{uuid}/gvpl").text
    r = client.get(f"/api/v1/documents/{uuid}/gvpl", params={"pseudo": "1"})
    assert r.status_code == 200 and "Erika Muster" not in r.text


def test_unbekanntes_dokument_404(client) -> None:
    assert client.get("/api/v1/documents/00000000-0000-0000-0000-000000000000/gvpl").status_code == 404


def test_v1_bleibt_lesend_fuer_gvpl(client) -> None:
    uuid = _upload(client)
    for method in ("post", "put", "patch", "delete"):
        assert getattr(client, method)(f"/api/v1/documents/{uuid}/gvpl").status_code in (404, 405)


def test_openapi_beschreibt_gvpl(client) -> None:
    op = client.get("/api/v1/openapi.json").json()["paths"]["/documents/{uuid}/gvpl"]["get"]
    names = {p["name"] for p in op["parameters"]}
    assert {"uuid", "unit", "pseudo"} <= names


def test_pseudonymisiert_auch_die_hinweise(client) -> None:
    """Mit pseudo=1 duerfen auch in den Hinweisen keine Klarnamen stehen (Advisor W42: sie zitieren
    deshalb keinen Aufgabentext mehr)."""
    data = json.loads(BEISPIEL.read_text(encoding="utf-8"))
    data["organisations"][0]["positions"][0]["person"] = {"name": "Erika Muster"}
    data["gvpl"]["tasks"].append({"description": "Ablage für Erika Muster"})  # ohne Einheit -> Hinweis
    uuid = _upload(client, data)
    plain = client.get(f"/api/v1/documents/{uuid}/gvpl").json()
    assert any("nennt keine Einheit" in i for i in plain["issues"])
    assert not any("Erika" in i for i in plain["issues"])  # Hinweise zitieren keinen Aufgabentext
    r = client.get(f"/api/v1/documents/{uuid}/gvpl", params={"pseudo": "1"})
    assert "Erika Muster" not in r.text


# --- Nacharbeit Advisor W42 ---------------------------------------------------------------------


def _doppelt() -> dict[str, Any]:
    return {
        "organisations": [
            {
                "id": "h",
                "isMainOrganisation": True,
                "name": "Haupt",
                "departments": [
                    {"id": "d", "name": "D-erst", "departments": [{"id": "k", "name": "K"}]},
                    {"id": "d", "name": "D-zweit"},
                    {"id": "h", "name": "Kind wie Wurzel"},
                ],
            }
        ],
        "gvpl": {
            "tasks": [
                {"id": "1", "unit": "k", "description": "T"},
                {"id": "2", "unit": "d", "description": "U"},
                {"id": "3", "unit": "h", "description": "V"},
            ]
        },
    }


def test_doppelte_ids_ohne_endlosschleife_und_erste_fundstelle(client) -> None:
    from app.gvpl import gvpl_view
    from app.parsers import parse_document

    doc = parse_document("x.json", json.dumps(_doppelt()).encode())
    import threading

    out: dict[str, Any] = {}
    th = threading.Thread(target=lambda: out.update(gvpl_view(doc)), daemon=True)
    th.start()
    th.join(timeout=5)
    assert not th.is_alive(), "gvpl_view haengt bei doppelten IDs"
    paths = {t["id"]: (t["unit_name"], t["unit_path"]) for t in out["tasks"]}
    assert paths["1"] == ("K", ["Haupt", "D-erst", "K"])
    assert paths["2"] == ("D-erst", ["Haupt", "D-erst"])  # wie doc.find: erste Fundstelle
    assert paths["3"] == ("Haupt", ["Haupt"])


def test_hinweise_ohne_abgeschnittene_namen_bei_pseudo(client) -> None:
    data = json.loads(BEISPIEL.read_text(encoding="utf-8"))
    data["organisations"][0]["positions"][0]["person"] = {"name": "Erika Mustermann-Schulze"}
    data["gvpl"]["tasks"].append({"description": "Zuarbeit und Vorlagen für Erika Mustermann-Schulze"})
    uuid = _upload(client, data)
    r = client.get(f"/api/v1/documents/{uuid}/gvpl", params={"pseudo": "1"})
    assert "Erika" not in r.text and "Musterma" not in r.text
    report = client.get(f"/api/documents/{uuid}/report", params={"pseudo": "1"})
    assert "Musterma" not in report.text


def test_hinweise_nur_ohne_filter(client) -> None:
    data = json.loads(BEISPIEL.read_text(encoding="utf-8"))
    data["gvpl"]["tasks"].append({"id": "a-x", "unit": "weg", "description": "Alte Aufgabe"})
    uuid = _upload(client, data)
    assert client.get(f"/api/v1/documents/{uuid}/gvpl").json()["issues"]
    gefiltert = client.get(f"/api/v1/documents/{uuid}/gvpl", params={"unit": "org-1-11-1"}).json()
    assert gefiltert["issues"] == []


def test_pseudonymisierung_ersetzt_namen_in_matrix_hinweisen() -> None:
    from app.models import OrgDocument, Position, Unit
    from app.pseudonym import pseudonymize_document

    root = Unit(id="r", name="R", positions=[Position(role="Leitung", person_name="Erika Muster")])
    doc = OrgDocument(organisations=[root], matrix_issues=["Matrix: Zeile „Erika Muster“ gibt es nicht"])
    out = pseudonymize_document(doc, {})
    assert "Erika Muster" not in out.matrix_issues[0] and "Erika Muster" in doc.matrix_issues[0]
