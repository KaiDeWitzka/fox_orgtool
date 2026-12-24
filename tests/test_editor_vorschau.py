"""D-123 (Kai): Vorschau im Editor. POST /api/preview zeichnet das Organigramm aus dem Textfeld wie
die Karte, zaehlt Befunde und markiert Aenderungen gegenueber einem gespeicherten Stand. Speichert
nichts; Syntaxfehler kommen wie bei /api/check als {ok: false, errors}."""

import json

from conftest import MINI_JSON
from test_wizard import _basic, _client_with_users


def _payload(content: str, **extra: str) -> dict[str, str]:
    return {"filename": "mini.json", "content": content, **extra}


def _mini() -> dict:
    return json.loads(MINI_JSON.read_text(encoding="utf-8"))


def test_vorschau_liefert_svg_und_befunde_ohne_zu_speichern(client) -> None:
    r = client.post("/api/preview", json=_payload(MINI_JSON.read_text(encoding="utf-8")))
    assert r.status_code == 200, r.text
    res = r.json()
    assert res["ok"] is True and res["svg"].startswith("<svg") and res["unit_count"] == 3
    assert isinstance(res["finding_count"], int) and res["changes"] is None
    assert client.get("/api/documents").json()["documents"] == []


def test_vorschau_bei_syntaxfehler_mit_zeile(client) -> None:
    res = client.post("/api/preview", json=_payload('{\n  "organisations": [ {"id": } ]\n}')).json()
    assert res["ok"] is False and res["errors"][0]["line"] == 2
    assert "svg" not in res


def test_vorschau_layout_und_schema(client) -> None:
    text = MINI_JSON.read_text(encoding="utf-8")
    baum = client.post("/api/preview", json=_payload(text)).json()["svg"]
    sun = client.post("/api/preview", json=_payload(text, layout="sunburst", scheme="ebenen")).json()
    assert sun["ok"] and sun["layout"] == "sunburst" and sun["svg"] != baum
    assert client.post("/api/preview", json=_payload(text, layout="gibts")).status_code == 400
    assert client.post("/api/preview", json=_payload(text, scheme="gibts")).status_code == 400
    # Matrix ohne Matrix-Angabe: Vorschau faellt auf den Baum zurueck statt zu scheitern
    assert client.post("/api/preview", json=_payload(text, layout="matrix")).json()["layout"] == "tree"


def test_vorschau_markiert_aenderungen_zum_geladenen_stand(client) -> None:
    raw = MINI_JSON.read_bytes()
    up = client.post("/api/documents", files=[("files", ("mini.json", raw, "application/json"))])
    uuid = up.json()["created"][0]["uuid"]
    data = _mini()
    alt = data["organisations"][0]
    kinder = alt["departments"]
    assert kinder, "Fixture hat Untereinheiten"
    entfernt = kinder.pop()
    kinder.append({"id": "neu-1", "name": "Neue Abteilung", "type": "Abteilung"})
    res = client.post("/api/preview", json=_payload(json.dumps(data), compare=uuid)).json()
    assert res["ok"] is True
    assert res["changes"]["by_kind"].get("neu") == 1 and res["changes"]["by_kind"].get("entfernt", 0) >= 1
    assert entfernt["name"] in res["changes"]["entfernt"]
    assert "ot-mark-neu" in res["svg"]


def test_vorschau_vergleich_mit_unbekanntem_stand_404(client) -> None:
    r = client.post("/api/preview", json=_payload(MINI_JSON.read_text(encoding="utf-8"), compare="gibts-nicht"))
    assert r.status_code == 404


def test_vorschau_nur_ab_rolle_bearbeiten(tmp_path) -> None:
    c = _client_with_users(tmp_path, {"edi": ("pw-e", "editor"), "vie": ("pw-v", "view")})
    p = _payload(MINI_JSON.read_text(encoding="utf-8"))
    assert c.post("/api/preview", json=p, headers=_basic("vie", "pw-v")).status_code == 403
    assert c.post("/api/preview", json=p, headers=_basic("edi", "pw-e")).status_code == 200


def test_vorschau_groessenlimit(tmp_path) -> None:
    from conftest import make_client

    with make_client(tmp_path, max_upload_mb=1) as c:
        big = _payload('{"x": "' + "x" * (1024 * 1024 + 10) + '"}')
        assert c.post("/api/preview", json=big).status_code == 413
