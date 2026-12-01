"""W12: Pseudonymisierungs-Prozess (D-44, Kai: 1a editor / 2a Mapping pro Dokument) + DSGVO-Fix.

- Das Pseudonym-Mapping ({data_dir}/pseudonym/<uuid>.json) wird mit dem Dokument geloescht —
  manuell (DELETE) und bei Auto-Loeschung (Retention/Cap). Verwaiste Mappings waeren sonst
  eine Re-Identifikationsquelle (DSGVO).
- Mapping-Datei wird mit chmod 600 geschrieben, das pseudonym/-Verzeichnis mit 700.
- Prozess-Entscheidung (D-44): editor darf pseudonymisieren (Status quo), Mapping pro Dokument,
  kein Vier-Augen-Schritt noetig — seit W9 enthalten pseudonymisierte Exporte keine Klarnamen mehr.
"""

from pathlib import Path

from conftest import MINI_JSON, make_client


def _upload(client, name="mini.json") -> str:
    files = [("files", (name, MINI_JSON.read_bytes(), "application/json"))]
    r = client.post("/api/documents", files=files)
    assert r.status_code == 201, r.text
    return r.json()["created"][0]["uuid"]


def _mapping_file(tmp_path, uuid: str) -> Path:
    return tmp_path / "data" / "pseudonym" / f"{uuid}.json"


def test_mapping_wird_beim_manuellen_loeschen_entfernt(client, tmp_path) -> None:
    uuid = _upload(client)
    r = client.get(f"/api/documents/{uuid}/file", params={"pseudo": "1"})
    assert r.status_code == 200
    assert _mapping_file(tmp_path, uuid).exists()  # Mapping liegt vor
    r = client.delete(f"/api/documents/{uuid}")
    assert r.status_code == 200
    assert not _mapping_file(tmp_path, uuid).exists()  # DSGVO: kein verwahrtes Mapping


def test_mapping_wird_bei_auto_loeschung_entfernt(tmp_path) -> None:
    c = make_client(tmp_path)
    u1 = _upload(c)
    _upload(c)
    c.get(f"/api/documents/{u1}/file", params={"pseudo": "1"})  # Mapping fuer u1
    assert _mapping_file(tmp_path, u1).exists()
    c.patch("/api/settings", json={"max_documents": 1})
    _upload(c)  # triggert Cleanup -> u1 (aeltestes) faellt raus
    assert not _mapping_file(tmp_path, u1).exists(), "Auto-Loeschung muss das Mapping mit entfernen"


def test_mapping_datei_chmod_600_dir_700(client, tmp_path) -> None:
    uuid = _upload(client)
    client.get(f"/api/documents/{uuid}/file", params={"pseudo": "1"})
    f = _mapping_file(tmp_path, uuid)
    assert f.exists()
    assert f.stat().st_mode & 0o777 == 0o600, oct(f.stat().st_mode & 0o777)
    assert f.parent.stat().st_mode & 0o777 == 0o700, oct(f.parent.stat().st_mode & 0o777)
