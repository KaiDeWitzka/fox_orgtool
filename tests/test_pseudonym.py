"""UC5 / Welle 6: deterministische Pseudonymisierung.

Mapping real -> pseudo liegt serverseitig im Daten-Volume ({data_dir}/pseudonym/<uuid>.json),
nie im Repo. Pseudonyme sind stabil; Personen-Namen und deren Vorkommen in Kontakt-/Adresswerten
werden ersetzt, Personen-URIs auf example.org-Pseudonyme abgebildet.
"""

import json
from pathlib import Path

import pytest

from app.parsers import parse_document
from app.pseudonym import load_mapping, mapping_path, pseudonymize_document, pseudonymize_raw, save_mapping

SUCHE_JSON = Path(__file__).parent / "fixtures" / "suche.json"


def _doc():
    return parse_document(SUCHE_JSON.name, SUCHE_JSON.read_bytes())


def _names(doc) -> list[str]:
    return [p.person_name for u in doc.iter_units() for p in u.positions]


def test_pseudonymize_document_deterministisch_und_stabil(tmp_path) -> None:
    doc = _doc()
    uuid = "0123456789ab"
    mapping = load_mapping(str(tmp_path), uuid)
    assert mapping == {}
    pdoc = pseudonymize_document(doc, mapping)
    names = _names(pdoc)
    assert "Ministerperson" not in names and "Vertretungsperson" not in names
    assert all(n.startswith("Person ") for n in names if n)
    assert mapping["Ministerperson"].startswith("Person ")
    save_mapping(str(tmp_path), uuid, mapping)
    # Mapping liegt im Daten-Volume, nicht im Repo
    assert mapping_path(str(tmp_path), uuid).exists()
    # zweite Runde mit geladenem Mapping: identische Pseudonyme
    mapping2 = load_mapping(str(tmp_path), uuid)
    assert _names(pseudonymize_document(doc, mapping2)) == names
    # Originaldokument bleibt unveraendert
    assert "Ministerperson" in _names(doc)


def test_mapping_path_rejects_traversal(tmp_path) -> None:
    # CodeQL py/path-injection: UUID aus dem URL-Pfad darf nie ungeprueft in einen Pfad
    for bad in ("../../etc", "..%2F..", "abc", "", "a" * 13):
        with pytest.raises(ValueError):
            mapping_path(tmp_path, bad)
    assert mapping_path(tmp_path, "0123456789ab").name == "0123456789ab.json"


def test_pseudonymize_raw_json_und_ttl() -> None:
    raw = SUCHE_JSON.read_bytes()
    mapping = {"Ministerperson": "Person 1", "Vertretungsperson": "Person 2"}
    out = pseudonymize_raw(SUCHE_JSON.name, raw, mapping)
    data = json.loads(out.decode("utf-8"))
    text = json.dumps(data, ensure_ascii=False)
    assert "Vertretungsperson" not in text and "Ministerperson" not in text
    assert "Person 2" in text
    ttl = b'<https://example.org/p1> <http://xmlns.com/foaf/0.1/name> "Test Person" .'
    out_ttl = pseudonymize_raw("x.ttl", ttl, {"Test Person": "Person 1"})
    assert b"Test Person" not in out_ttl and b"Person 1" in out_ttl


def test_api_pseudo_exporte_und_history(client, tmp_path) -> None:
    files = [("files", (SUCHE_JSON.name, SUCHE_JSON.read_bytes(), "application/json"))]
    uuid = client.post("/api/documents", files=files).json()["created"][0]["uuid"]
    f = client.get(f"/api/documents/{uuid}/file", params={"pseudo": "1"})
    assert f.status_code == 200 and b"Vertretungsperson" not in f.content
    # Export im Format der Quelldatei, mit eindeutigem Pseudonymisierungs-Namen
    cd = f.headers["content-disposition"]
    assert "-pseudonymisiert" in cd and cd.split("; filename*")[0].endswith('.json"')
    s = client.get(f"/api/documents/{uuid}/svg", params={"pseudo": "1"})
    assert s.status_code == 200 and b"Vertretungsperson" not in s.content
    p = client.get(f"/api/documents/{uuid}/pdf", params={"pseudo": "1"})
    assert p.status_code == 200 and p.content.startswith(b"%PDF")
    r = client.post(f"/api/documents/{uuid}/pseudonymize")
    assert r.status_code == 201
    new_uuid = r.json()["created"][0]["uuid"]
    assert new_uuid != uuid
    f2 = client.get(f"/api/documents/{new_uuid}/file")
    assert f2.status_code == 200 and b"Vertretungsperson" not in f2.content
    # Mapping-Datei im Daten-Volume (tmp_path/data), nie im Repo
    assert (tmp_path / "data" / "pseudonym" / f"{uuid}.json").exists()
    assert client.get("/api/documents/nein/file", params={"pseudo": "1"}).status_code == 404
