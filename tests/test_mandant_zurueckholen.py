"""D-122 (Kai): vom Mandantenbetrieb zurueck in den Einzelbetrieb. Vorher startete das orgtool im
Modus einzeln leer, die Daten lagen unsichtbar unter mandanten/<kennung>/; einen Befehl zum
Zurueckholen gab es nicht. ``mandant zurueckholen`` ist das Gegenstueck zu ``uebernehmen``."""

import base64
import json
from pathlib import Path

from conftest import MINI_JSON
from fastapi.testclient import TestClient

from app import mandanten as mm
from app import protokoll
from app.config import effective_settings
from app.web import create_app

HOST = "a.example.org"
ENV = {"Authorization": "Basic " + base64.b64encode(b"admin:env-geheim-123").decode()}


def _settings(tmp_path: Path, modus: str):
    return effective_settings(
        data_dir=str(tmp_path / "data"),
        auth_enabled=True,
        auth_user="admin",
        auth_pass="env-geheim-123",
        mandanten_modus=modus,
    )


def _hochladen(c: TestClient, titel: str) -> str:
    data = json.loads(MINI_JSON.read_text(encoding="utf-8"))
    data["document"]["title"] = titel
    r = c.post(
        "/api/documents",
        files=[("files", (f"{titel}.json", json.dumps(data).encode(), "application/json"))],
        headers=ENV,
    )
    assert r.status_code == 201, r.text
    return r.json()["created"][0]["uuid"]


def _hin(tmp_path: Path) -> tuple[str, str]:
    """Einzelbetrieb mit einem Stand, uebernehmen, im Mandantenbetrieb einen zweiten hochladen."""
    with TestClient(create_app(_settings(tmp_path, "einzeln"))) as c:
        alt = _hochladen(c, "Altbestand")
    mehrere = _settings(tmp_path, "mehrere")
    assert mm.cli(["uebernehmen", "amt", "--host", HOST], mehrere) == 0
    with TestClient(create_app(mehrere), base_url=f"http://{HOST}") as c:
        neu = _hochladen(c, "Neu im Mandantenbetrieb")
    return alt, neu


def test_hin_und_zurueck_behaelt_alle_staende(tmp_path: Path) -> None:
    alt, neu = _hin(tmp_path)
    mehrere = _settings(tmp_path, "mehrere")
    assert mm.cli(["zurueckholen", "amt", "--bestaetigen", "amt"], mehrere) == 0
    data = Path(mehrere.data_dir)
    assert (data / "orgtool.db").exists()
    assert not (data / "mandanten" / "amt").exists()
    assert "amt" not in mm.lade_register(data)
    with TestClient(create_app(_settings(tmp_path, "einzeln"))) as c:
        titel = {d["uuid"]: d["title"] for d in c.get("/api/documents", headers=ENV).json()["documents"]}
    assert titel == {alt: "Altbestand", neu: "Neu im Mandantenbetrieb"}


def test_altes_nutzungsprotokoll_bleibt_erhalten(tmp_path: Path) -> None:
    _hin(tmp_path)
    data = tmp_path / "data"
    vorher = sorted(p.name for p in (data / protokoll.NUTZUNG_VERZEICHNIS).iterdir())
    assert vorher, "Einzelbetrieb hat ein Nutzungsprotokoll geschrieben"
    assert mm.cli(["zurueckholen", "amt", "--bestaetigen", "amt"], _settings(tmp_path, "mehrere")) == 0
    alt = [p for p in data.iterdir() if p.name.startswith(protokoll.NUTZUNG_VERZEICHNIS + "-bis-")]
    assert len(alt) == 1 and sorted(p.name for p in alt[0].iterdir()) == vorher
    assert (data / protokoll.NUTZUNG_VERZEICHNIS).is_dir()


def test_ueberschreibt_keine_daten_im_einzelbetrieb(tmp_path: Path) -> None:
    _hin(tmp_path)
    data = tmp_path / "data"
    (data / "users.json").write_text("{}", encoding="utf-8")  # Rest aus einem neuen Einzelbetrieb
    assert mm.cli(["zurueckholen", "amt", "--bestaetigen", "amt"], _settings(tmp_path, "mehrere")) == 2
    assert (data / "mandanten" / "amt" / "orgtool.db").exists()
    assert "amt" in mm.lade_register(data)


def test_braucht_bestaetigung_und_bekannten_mandanten(tmp_path: Path) -> None:
    _hin(tmp_path)
    mehrere = _settings(tmp_path, "mehrere")
    assert mm.cli(["zurueckholen", "amt", "--bestaetigen", "falsch"], mehrere) == 2
    assert mm.cli(["zurueckholen", "gibts-nicht", "--bestaetigen", "gibts-nicht"], mehrere) == 2
    assert (tmp_path / "data" / "mandanten" / "amt" / "orgtool.db").exists()


def test_andere_mandanten_bleiben_und_werden_genannt(tmp_path: Path, capsys) -> None:
    _hin(tmp_path)
    mehrere = _settings(tmp_path, "mehrere")
    assert mm.cli(["anlegen", "amt-b", "--host", "b.example.org"], mehrere) == 0
    capsys.readouterr()
    assert mm.cli(["zurueckholen", "amt", "--bestaetigen", "amt"], mehrere) == 0
    out = capsys.readouterr().out
    assert "amt-b" in out and "ORGT_MANDANTEN_MODUS=einzeln" in out
    assert (tmp_path / "data" / "mandanten" / "amt-b").is_dir()
    assert list(mm.lade_register(tmp_path / "data")) == ["amt-b"]


def test_auch_mit_modus_einzeln_aufrufbar_und_protokolliert(tmp_path: Path) -> None:
    _hin(tmp_path)
    einzeln = _settings(tmp_path, "einzeln")  # Betreiber hat die Variable schon umgestellt
    assert mm.cli(["zurueckholen", "amt", "--bestaetigen", "amt"], einzeln) == 0
    eintraege = protokoll.lesen(protokoll.betreiber_pfad(einzeln.data_dir))
    assert eintraege[-1]["aktion"] == "zurueckholen" and eintraege[-1]["mandant"] == "amt"
    assert protokoll.pruefen(protokoll.betreiber_pfad(einzeln.data_dir))[0]
