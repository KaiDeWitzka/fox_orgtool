"""D-48 (Kai, Mittelweg): Der jeweils neueste freigegebene Stand je Organigramm (gleicher Titel)
bleibt von der Auto-Loeschung (Retention + Cap) verschont; alles andere faellt automatisch raus —
aeltere freigegebene Staende, Entwuerfe, Staende in Pruefung. Vorschau (dry_run) und Loeschung
zaehlen dieselben Staende."""

import json
from datetime import UTC, datetime, timedelta

from conftest import MINI_JSON, make_client

from app import db


def _upload(client, title: str = "Mini-Behoerde <Test>", version: str = "2026-01-01") -> str:
    data = json.loads(MINI_JSON.read_text(encoding="utf-8"))
    data["document"]["title"] = title
    data["document"]["version"] = version
    body = json.dumps(data).encode()
    r = client.post("/api/documents", files=[("files", (f"{version}.json", body, "application/json"))])
    assert r.status_code == 201, r.text
    return r.json()["created"][0]["uuid"]


def _freigeben(client, uuid: str) -> None:
    for status in ("in_pruefung", "freigegeben"):
        r = client.post(f"/api/documents/{uuid}/status", json={"status": status})
        assert r.status_code == 200, r.text


def _uuids(client) -> set[str]:
    return {d["uuid"] for d in client.get("/api/documents").json()["documents"]}


def _age(client, uuid: str, days: int) -> None:
    """Upload-Zeitpunkt zuruecksetzen (Retention-Test ohne Warten)."""
    conn = client.app.state.mandanten.fuer_host(None).conn
    ts = (datetime.now(UTC) - timedelta(days=days)).isoformat(timespec="microseconds")
    with db._lock:
        conn.execute("UPDATE documents SET uploaded_at = ? WHERE uuid = ?", (ts, uuid))
        conn.commit()


def test_cap_verschont_nur_den_neuesten_freigegebenen_stand(tmp_path) -> None:
    c = make_client(tmp_path)
    alt_frei = _upload(c, version="2026-01-01")
    _freigeben(c, alt_frei)
    neu_frei = _upload(c, version="2026-02-01")
    _freigeben(c, neu_frei)
    entwurf = _upload(c, version="2026-03-01")
    assert c.patch("/api/settings", json={"max_documents": 1}).status_code == 200
    anderes = _upload(c, title="Anderes Organigramm", version="2026-04-01")  # triggert Cleanup
    left = _uuids(c)
    assert neu_frei in left  # aktueller freigegebener Stand bleibt
    assert anderes in left  # der neue Upload bleibt (Cap gilt nur fuer nicht geschuetzte)
    assert alt_frei not in left  # aelterer freigegebener Stand faellt raus
    assert entwurf not in left  # Entwurf faellt raus, auch wenn juenger


def test_retention_verschont_den_aktuellen_stand_auch_wenn_abgelaufen(tmp_path) -> None:
    c = make_client(tmp_path)
    frei = _upload(c, version="2026-01-01")
    _freigeben(c, frei)
    entwurf = _upload(c, version="2026-02-01")
    _age(c, frei, 400)
    _age(c, entwurf, 400)
    _upload(c, title="Anderes Organigramm")  # triggert Cleanup (Retention 90 Tage)
    left = _uuids(c)
    assert frei in left  # aktuell freigegeben: bleibt trotz abgelaufener Frist
    assert entwurf not in left  # abgelaufener Entwurf: raus


def test_jedes_organigramm_hat_seinen_eigenen_aktuellen_stand(tmp_path) -> None:
    c = make_client(tmp_path)
    a = _upload(c, title="Organigramm A")
    _freigeben(c, a)
    b = _upload(c, title="Organigramm B")
    _freigeben(c, b)
    # gleicher Titel mit anderer Schreibweise/Leerraum zaehlt als dasselbe Organigramm
    b2 = _upload(c, title="  organigramm   b ", version="2026-05-01")
    _freigeben(c, b2)
    assert c.patch("/api/settings", json={"max_documents": 1}).status_code == 200
    neu_c = _upload(c, title="Organigramm C")
    left = _uuids(c)
    assert {a, b2, neu_c} <= left  # je Organigramm der neueste freigegebene Stand + neuer Upload
    assert b not in left


def test_ohne_freigabe_ist_nichts_geschuetzt(tmp_path) -> None:
    c = make_client(tmp_path)
    pruef = _upload(c, version="2026-01-01")
    r = c.post(f"/api/documents/{pruef}/status", json={"status": "in_pruefung"})
    assert r.status_code == 200
    assert c.patch("/api/settings", json={"max_documents": 1}).status_code == 200
    _upload(c, version="2026-02-01")
    assert pruef not in _uuids(c)  # in Pruefung ist kein aktueller Stand


def test_vorschau_zaehlt_wie_die_loeschung(tmp_path) -> None:
    c = make_client(tmp_path)
    frei = _upload(c, version="2026-01-01")
    _freigeben(c, frei)
    for i in range(3):
        _upload(c, version=f"2026-02-0{i + 1}")
    before = _uuids(c)
    r = c.patch("/api/settings?dry_run=1", json={"max_documents": 1})
    assert r.status_code == 200
    would = r.json()["would_delete"]
    assert would == 2  # 3 Entwuerfe, Cap 1 fuer die nicht geschuetzten; der aktuelle Stand zaehlt nicht
    assert c.patch("/api/settings", json={"max_documents": 1}).status_code == 200
    from app.api import cleanup_storage_conn

    deleted = cleanup_storage_conn(
        c.app.state.mandanten.fuer_host(None).conn, c.app.state.mandanten.fuer_host(None).settings
    )
    assert len(deleted) == would
    assert _uuids(c) == before - set(deleted) and frei in _uuids(c)


def test_neuer_upload_bleibt_wenn_cap_mit_geschuetzten_voll_ist(tmp_path) -> None:
    """Advisor-Fund: Sind so viele Organigramme geschuetzt wie der Cap erlaubt, darf das
    Aufraeumen den gerade hochgeladenen Stand nicht sofort wieder loeschen — sonst koennte nie
    ein neuer Stand freigegeben werden und den aktuellen abloesen."""
    c = make_client(tmp_path)
    frei = _upload(c, version="2026-01-01")
    _freigeben(c, frei)
    assert c.patch("/api/settings", json={"max_documents": 1}).status_code == 200
    neu = _upload(c, version="2026-02-01")  # Cleanup laeuft in diesem Request
    assert neu in _uuids(c)
    _freigeben(c, neu)  # der neue Stand loest den alten ab
    _upload(c, version="2026-03-01")
    left = _uuids(c)
    assert neu in left and frei not in left


def test_historie_zeigt_beim_aktuellen_stand_kein_loeschdatum(tmp_path) -> None:
    c = make_client(tmp_path)
    frei = _upload(c, version="2026-01-01")
    _freigeben(c, frei)
    entwurf = _upload(c, version="2026-02-01")
    docs = {d["uuid"]: d for d in c.get("/api/documents").json()["documents"]}
    assert docs[frei]["expires_at"] is None
    assert docs[entwurf]["expires_at"]


def test_max_documents_null_per_umgebung_abgelehnt(monkeypatch) -> None:
    """Advisor-Fund: ORGT_MAX_DOCUMENTS=0 umging das Minimum 1 aus dem Settings-Tab; jeder
    Upload waere sofort wieder geloescht worden."""
    import pytest
    from pydantic import ValidationError

    from app.config import Settings

    monkeypatch.setenv("ORGT_MAX_DOCUMENTS", "0")
    with pytest.raises(ValidationError):
        Settings()
    monkeypatch.setenv("ORGT_MAX_DOCUMENTS", "1")
    assert Settings().max_documents == 1
