"""Bedienung Teil 2: "Beispiel ansehen" fuer den ersten Aufruf."""

from pathlib import Path

from app import api

REPO = Path(__file__).resolve().parents[1]


def test_meta_nennt_vorhandene_beispiele(client) -> None:
    assert (
        client.get("/api/meta").json()["examples"] == "bund,kommune,unternehmen,vhs"
    )  # D-117: Unternehmen und Volkshochschule


def test_beispiel_laden_legt_entwurf_im_verlauf_an(client) -> None:
    resp = client.post("/api/examples/kommune")
    assert resp.status_code == 201
    created = resp.json()["created"][0]
    assert created["title"].startswith("Beispielstadt")
    assert created["status"] == "entwurf"
    docs = client.get("/api/documents").json()["documents"]
    assert [d["uuid"] for d in docs] == [created["uuid"]]
    assert client.get(f"/api/documents/{created['uuid']}/svg").status_code == 200


def test_unbekanntes_beispiel_und_pfad_werden_abgelehnt(client) -> None:
    for name in ("gibts-nicht", "..%2F..%2Fetc%2Fpasswd", "organigramm-beispiel.json"):
        assert client.post(f"/api/examples/{name}").status_code == 404
    assert client.get("/api/documents").json()["documents"] == []


def test_ohne_beispieldateien_keine_beispiele(client, monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(api, "EXAMPLES_DIR", tmp_path / "fehlt")
    assert client.get("/api/meta").json()["examples"] == ""
    assert client.post("/api/examples/bund").status_code == 404


def test_beispiele_kommen_ins_image() -> None:
    """Die Beispiele liegen ausserhalb von app/; ohne COPY und Ausnahme in .dockerignore
    fehlten sie im Container, und "Beispiel ansehen" waere dort immer leer."""
    dockerfile = (REPO / "Dockerfile").read_text(encoding="utf-8")
    ignore = (REPO / ".dockerignore").read_text(encoding="utf-8").splitlines()
    for fname in api.EXAMPLES.values():
        assert (REPO / "examples" / fname).is_file()
        assert f"examples/{fname}" in dockerfile
        assert f"!examples/{fname}" in ignore
    assert "examples" not in ignore  # ganzes Verzeichnis darf nicht mehr ausgeschlossen sein
    assert api.EXAMPLES_DIR == REPO / "examples"
