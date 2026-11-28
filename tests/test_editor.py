"""UC 8 Editor: Syntax-Check & Formatieren (app/editor.py + /api/check, /api/format).

Check speichert nichts; Fehlermeldungen enthalten nur feste Texte + Zeile/Spalte."""

import json

from conftest import EXAMPLE_TTL, MINI_JSON, MINI_TTL, make_client

from app.editor import check_content, format_content


def test_check_json_ok() -> None:
    res = check_content(MINI_JSON.name, MINI_JSON.read_bytes())
    assert res["ok"] is True and res["format"] == "json" and res["errors"] == []
    assert res["unit_count"] == 3 and res["position_count"] == 4


def test_check_json_broken_line_col() -> None:
    res = check_content("kaputt.json", b'{"organisations": [ {"id": } ]}')
    assert res["ok"] is False and res["format"] == "json"
    assert res["errors"][0]["line"] >= 1 and res["errors"][0]["col"] >= 1
    assert "Ungueltiges JSON" in res["errors"][0]["message"]
    assert b"organisations" not in json.dumps(res).encode()  # kein Dateiinhalt in der Meldung


def test_check_ttl_ok_and_broken() -> None:
    ok = check_content(EXAMPLE_TTL.name, EXAMPLE_TTL.read_bytes())
    assert ok["ok"] is True and ok["format"] == "ttl" and ok["unit_count"] > 50
    bad = check_content("kaputt.ttl", b"@prefix org: <http://x/> .\norg:A org:child org:B .\n<<< kaputt")
    assert bad["ok"] is False and bad["format"] == "ttl" and bad["errors"]
    assert b"kaputt" not in json.dumps(bad["errors"]).encode()  # kein Dateiinhalt im Fehler


def test_check_semantic_error_is_public_only() -> None:
    res = check_content("leer.json", b'{"foo": 1}')
    assert res["ok"] is False
    assert "organisations" in res["errors"][0]["message"]  # sanitizierter ParseError.public


def test_check_empty_and_non_utf8() -> None:
    assert check_content("leer.json", b"   ")["ok"] is False
    assert check_content("bin.json", b"\xff\xfe{}")["ok"] is False


def test_format_json_pretty() -> None:
    raw = b'{"organisations":[{"id":"r","name":"Root"}]}'
    res = format_content("a.json", raw)
    assert res["ok"] is True and res["format"] == "json"
    assert '\n  "organisations"' in res["content"]  # eingerueckt
    assert json.loads(res["content"]) == json.loads(raw)


def test_format_ttl_canonical() -> None:
    res = format_content(MINI_TTL.name, MINI_TTL.read_bytes())
    assert res["ok"] is True and res["format"] == "ttl"
    assert "@prefix" in res["content"]
    assert check_content(MINI_TTL.name, res["content"].encode())["ok"] is True  # bleibt parsebar


def test_format_broken_returns_errors() -> None:
    res = format_content("kaputt.json", b"{{{")
    assert res["ok"] is False and res["content"] == "" and res["errors"]


def test_api_check_and_format(client) -> None:
    payload = {"filename": MINI_JSON.name, "content": MINI_JSON.read_text(encoding="utf-8")}
    r = client.post("/api/check", json=payload)
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["unit_count"] == 3
    # Check speichert NICHTS in der History
    assert client.get("/api/documents").json()["documents"] == []
    bad = client.post("/api/check", json={"filename": "x.json", "content": "{ kaputt"})
    assert bad.status_code == 200 and bad.json()["ok"] is False and bad.json()["errors"][0]["line"] == 1
    assert client.post("/api/check", json={"filename": 1, "content": "x"}).status_code == 400
    assert (
        client.post("/api/check", content=b"kein json", headers={"Content-Type": "application/json"}).status_code == 400
    )
    rf = client.post("/api/format", json=payload)
    assert rf.status_code == 200 and rf.json()["ok"] is True and "\n  " in rf.json()["content"]
    # Editor-Inhalt laden: Datei eines Dokuments per /file, dann /api/documents-Upload des Edits
    up = client.post("/api/documents", files=[("files", (MINI_JSON.name, MINI_JSON.read_bytes(), "application/json"))])
    uuid = up.json()["created"][0]["uuid"]
    f = client.get(f"/api/documents/{uuid}/file")
    assert f.status_code == 200 and f.content == MINI_JSON.read_bytes()
    edited = MINI_JSON.read_text(encoding="utf-8").replace('"Root"', '"Root bearbeitet"')
    up2 = client.post(
        "/api/documents",
        files=[("files", (MINI_JSON.name, edited.encode("utf-8"), "application/json"))],
    )
    assert up2.status_code == 201 and len(up2.json()["created"]) == 1
    assert len(client.get("/api/documents").json()["documents"]) == 2  # neue Version in der History


def test_api_check_size_limit(tmp_path) -> None:
    with make_client(tmp_path, max_upload_mb=0) as c:  # 0 MB -> alles zu gross
        r = c.post("/api/check", json={"filename": "gross.json", "content": "{}"})
        assert r.status_code == 413
