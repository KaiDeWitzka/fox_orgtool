"""UC3 / Welle 4: serverseitige Volltextsuche + Erreichbarkeitsfinder (Stellvertretungs-Kette)."""

from pathlib import Path

from app.parsers import parse_document
from app.search import reachability, search_document

SUCHE_JSON = Path(__file__).parent / "fixtures" / "suche.json"


def _doc():
    return parse_document(SUCHE_JSON.name, SUCHE_JSON.read_bytes())


def test_search_name_role_purpose() -> None:
    doc = _doc()
    r = search_document(doc, "presse")
    assert r["hit_count"] == 1
    assert r["hits"][0]["unit_id"] == "ref1"
    assert "name" in r["hits"][0]["matches"]
    r = search_document(doc, "leitung")
    ids = {h["unit_id"] for h in r["hits"]}
    assert {"root", "abt", "ref1"} <= ids  # Rollen matchen ueber alle Ebenen
    assert all("role" in h["matches"] for h in r["hits"])
    r = search_document(doc, "OEFFENTLICHKEITSARBEIT")  # Zweck, case-insensitive
    assert r["hit_count"] == 1 and r["hits"][0]["unit_id"] == "ref1"
    assert "purpose" in r["hits"][0]["matches"]


def test_search_contact_address_person() -> None:
    doc = _doc()
    r = search_document(doc, "poststelle@example.org")
    assert [h["unit_id"] for h in r["hits"]] == ["abt"]
    assert "contact" in r["hits"][0]["matches"]
    r = search_document(doc, "beispielstadt")
    assert r["hit_count"] == 1 and r["hits"][0]["unit_id"] == "abt"
    assert "address" in r["hits"][0]["matches"]
    r = search_document(doc, "vertretungsperson")
    assert r["hit_count"] == 1 and r["hits"][0]["unit_id"] == "ref1"
    assert "person" in r["hits"][0]["matches"]


def test_search_empty_query_and_no_hit() -> None:
    doc = _doc()
    assert search_document(doc, "   ")["hit_count"] == 0
    assert search_document(doc, "")["hits"] == []
    assert search_document(doc, "gibts-nicht")["hit_count"] == 0


def test_search_path_enthält_vorfahren() -> None:
    doc = _doc()
    r = search_document(doc, "presse")
    assert r["hits"][0]["path"] == ["Suchministerium", "Abteilung Kommunikation", "Referat Presse"]


def test_reachability_deputy_chain() -> None:
    doc = _doc()
    r = reachability(doc, "ref1")
    assert r is not None
    assert r["unit_id"] == "ref1"
    assert r["contact"] == {"email": "presse@example.org"}
    chain = r["deputy_chain"]
    # ref1 (Stellvertretung) -> abt (N.N., keine echte Leitung) -> root (echte Leitung, Kette endet)
    assert [c["unit_id"] for c in chain] == ["ref1", "abt", "root"]
    assert chain[0]["deputies"][0]["person_name"] == "Vertretungsperson"
    assert chain[1]["vacant"] == ["Abteilungsleitung"]
    assert chain[2]["deputies"] == []
    assert reachability(doc, "nein") is None


def test_api_search_und_reachability(client) -> None:
    files = [("files", (SUCHE_JSON.name, SUCHE_JSON.read_bytes(), "application/json"))]
    resp = client.post("/api/documents", files=files)
    uuid = resp.json()["created"][0]["uuid"]
    r = client.get(f"/api/documents/{uuid}/search", params={"q": "presse"})
    assert r.status_code == 200
    body = r.json()
    assert body["hit_count"] == 1 and body["hits"][0]["unit_id"] == "ref1"
    assert client.get(f"/api/documents/{uuid}/search", params={"q": ""}).json()["hit_count"] == 0
    assert client.get("/api/documents/nein/search", params={"q": "x"}).status_code == 404
    r = client.get(f"/api/documents/{uuid}/reachability", params={"unit": "ref1"})
    assert r.status_code == 200
    assert r.json()["deputy_chain"][0]["unit_id"] == "ref1"
    assert client.get(f"/api/documents/{uuid}/reachability", params={"unit": "nein"}).status_code == 404
    assert client.get("/api/documents/nein/reachability", params={"unit": "ref1"}).status_code == 404
