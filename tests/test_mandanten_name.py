"""D-115: feste ID je Mandant, Anzeigename nach aussen (Grossbuchstaben, umbenennbar nach einer Wahl)."""

import base64
import json
import re
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import mandanten as mm
from app import protokoll
from app.config import effective_settings
from app.users import hash_password, save_users
from app.web import create_app

HOST_A = "a.example.org"
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")


def _basis(tmp_path: Path):
    return effective_settings(
        data_dir=str(tmp_path / "data"),
        auth_enabled=True,
        auth_user="admin",
        auth_pass="env-geheim",
        mandanten_modus="mehrere",
    )


def _auth(kennung: str) -> dict[str, str]:
    return {"Authorization": "Basic " + base64.b64encode(f"admin:pw-{kennung}".encode()).decode()}


def _passwort(basis, kennung: str) -> None:
    salt, digest = hash_password(f"pw-{kennung}")
    save_users(
        mm.mandant_verzeichnis(basis.data_dir, kennung), {"admin": {"salt": salt, "hash": digest, "role": "admin"}}
    )


def protokoll_pfad(basis) -> Path:
    return protokoll.betreiber_pfad(basis.data_dir)


def _register_roh(basis) -> dict:
    return json.loads(mm.register_pfad(basis.data_dir).read_text(encoding="utf-8"))["mandanten"]


def test_anlegen_ohne_kennung_vergibt_uuid_mit_anzeigename(tmp_path: Path, capsys) -> None:
    basis = _basis(tmp_path)
    assert mm.cli(["anlegen", "--name", "Bundesministerium für Digitales (BMDS)", "--host", HOST_A], basis) == 0
    out = capsys.readouterr().out
    (kennung,) = _register_roh(basis)
    assert UUID_RE.fullmatch(kennung)
    assert _register_roh(basis)[kennung]["name"] == "Bundesministerium für Digitales (BMDS)"
    assert kennung in out and "Bundesministerium für Digitales (BMDS)" in out
    assert mm.mandant_verzeichnis(basis.data_dir, kennung).is_dir()


def test_anlegen_ohne_kennung_braucht_namen(tmp_path: Path) -> None:
    assert mm.cli(["anlegen", "--host", HOST_A], _basis(tmp_path)) == 2


def test_bestehende_kennung_bleibt_gueltig_name_optional(tmp_path: Path) -> None:
    basis = _basis(tmp_path)
    assert mm.cli(["anlegen", "bmds", "--host", HOST_A], basis) == 0
    assert "name" not in _register_roh(basis)["bmds"]
    assert mm.anzeigename("bmds", mm.lade_register(basis.data_dir)["bmds"]) == "bmds"


def test_umbenennen_aendert_nur_den_namen(tmp_path: Path) -> None:
    basis = _basis(tmp_path)
    mm.anlegen(basis, "bmds", [HOST_A], name="BMDS")
    vorher = mm.lade_register(basis.data_dir)["bmds"]
    assert mm.cli(["umbenennen", "bmds", "--name", "BMDV \u2013 nach der Wahl"], basis) == 0
    nachher = mm.lade_register(basis.data_dir)["bmds"]
    assert nachher["name"] == "BMDV \u2013 nach der Wahl"
    assert {k: v for k, v in nachher.items() if k != "name"} == {k: v for k, v in vorher.items() if k != "name"}
    eintraege = protokoll_pfad(basis).read_text(encoding="utf-8")
    assert '"umbenennen"' in eintraege and "BMDV" in eintraege


@pytest.mark.parametrize("name", ["", "   ", "a\nb", "x\u0000y", "x" * 121])
def test_ungueltige_namen(tmp_path: Path, name: str) -> None:
    basis = _basis(tmp_path)
    mm.anlegen(basis, "bmds", [HOST_A])
    assert mm.cli(["umbenennen", "bmds", "--name", name], basis) == 2


def test_name_nur_einmal_vergeben_gross_klein_egal(tmp_path: Path) -> None:
    basis = _basis(tmp_path)
    mm.anlegen(basis, "bmds", [HOST_A], name="BMDS")
    assert mm.cli(["anlegen", "--name", "bmds", "--host", "b.example.org"], basis) == 2
    mm.anlegen(basis, "bva", ["b.example.org"], name="BVA")
    assert mm.cli(["umbenennen", "bva", "--name", "BmDs"], basis) == 2
    assert mm.cli(["umbenennen", "bmds", "--name", "bmds"], basis) == 0  # eigener Name, andere Schreibweise


def test_liste_zeigt_id_und_namen(tmp_path: Path, capsys, monkeypatch) -> None:
    basis = _basis(tmp_path)
    mm.anlegen(basis, "bmds", [HOST_A], name="BMDS")
    capsys.readouterr()
    # in Skripten (keine Konsole): nur Daten, Spalte 1 ist die ID (deploy/kubernetes/sicherung.yaml)
    assert mm.cli(["liste"], basis) == 0
    assert capsys.readouterr().out.strip().splitlines() == [f"bmds\tBMDS\taktiv\t{HOST_A}"]
    # an der Konsole: Kopfzeile, damit die ID als solche erkennbar ist (Frage von Kai beim Test)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    assert mm.cli(["liste"], basis) == 0
    assert capsys.readouterr().out.strip().splitlines() == [
        "ID\tName\tStatus\tAdressen",
        f"bmds\tBMDS\taktiv\t{HOST_A}",
    ]


def test_uebernehmen_mit_namen(tmp_path: Path) -> None:
    einzeln = effective_settings(data_dir=str(tmp_path / "data"), auth_enabled=True, auth_user="admin", auth_pass="x")
    with TestClient(create_app(einzeln)):
        pass  # legt orgtool.db im Einzelbetrieb an
    basis = _basis(tmp_path)
    assert mm.cli(["uebernehmen", "--name", "BMDS", "--host", HOST_A], basis) == 0
    (kennung,) = _register_roh(basis)
    assert UUID_RE.fullmatch(kennung) and _register_roh(basis)[kennung]["name"] == "BMDS"


def test_meta_zeigt_anzeigenamen_auch_nach_umbenennen_ohne_neustart(tmp_path: Path) -> None:
    basis = _basis(tmp_path)
    mm.anlegen(basis, "bmds", [HOST_A], name="BMDS")
    _passwort(basis, "bmds")
    with TestClient(create_app(basis), base_url=f"http://{HOST_A}") as c:
        assert c.get("/api/meta", headers=_auth("bmds")).json()["mandant"] == "BMDS"
        mm.umbenennen(basis, "bmds", "BMDV")
        assert c.get("/api/meta", headers=_auth("bmds")).json()["mandant"] == "BMDV"


def test_register_mit_ungueltigem_namen_faellt_auf_kennung_zurueck(tmp_path: Path) -> None:
    basis = _basis(tmp_path)
    mm.anlegen(basis, "bmds", [HOST_A])
    p = mm.register_pfad(basis.data_dir)
    roh = json.loads(p.read_text(encoding="utf-8"))
    roh["mandanten"]["bmds"]["name"] = "a\nb"
    p.write_text(json.dumps(roh), encoding="utf-8")
    rec = mm.lade_register(basis.data_dir)["bmds"]  # Eintrag bleibt, nur der Name faellt weg
    assert mm.anzeigename("bmds", rec) == "bmds"
