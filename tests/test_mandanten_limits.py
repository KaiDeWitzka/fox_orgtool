"""Mandantenfähigkeit Schritt 4: Limits, Sicherung und Wiederherstellung (D-101).

Obergrenzen des Betreibers je Mandant und als Standard, Speicherplatz und Anfragen je Minute,
Sicherung als Archiv mit Prüfsummen und Wiederherstellung nur in denselben, gesperrten Mandanten.
"""

import base64
import io
import json
import stat
import tarfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import mandanten as mm
from app import protokoll
from app.config import effective_settings
from app.users import hash_password, load_users, save_users
from app.web import create_app

REPO = Path(__file__).resolve().parents[1]
MINI_JSON = REPO / "tests" / "fixtures" / "mini.json"
HOST_A, HOST_B = "a.example.org", "b.example.org"


def _basis(tmp_path: Path, **over: object):
    werte: dict[str, object] = {
        "data_dir": str(tmp_path / "data"),
        "auth_enabled": True,
        "auth_user": "admin",
        "auth_pass": "env-geheim",
        "mandanten_modus": "mehrere",
    }
    return effective_settings(**{**werte, **over})


def _admin(basis, kennung: str) -> dict[str, str]:
    v = mm.mandant_verzeichnis(basis.data_dir, kennung)
    users = load_users(v)
    salt, digest = hash_password(f"pw-{kennung}")
    users["admin"] = {"salt": salt, "hash": digest, "role": "admin"}
    save_users(v, users)
    return {"Authorization": "Basic " + base64.b64encode(f"admin:pw-{kennung}".encode()).decode()}


def _upload(c: TestClient, auth: dict[str, str], title: str = "Mini") -> str:
    data = json.loads(MINI_JSON.read_text(encoding="utf-8"))
    data["document"]["title"] = title
    r = c.post(
        "/api/documents", files=[("files", ("m.json", json.dumps(data).encode(), "application/json"))], headers=auth
    )
    assert r.status_code == 201, r.text
    assert r.json()["created"], r.text
    return r.json()["created"][0]["uuid"]


@pytest.fixture()
def zwei(tmp_path: Path):
    basis = _basis(tmp_path)
    mm.anlegen(basis, "amt-a", [HOST_A])
    mm.anlegen(basis, "amt-b", [HOST_B])
    auth = {"amt-a": _admin(basis, "amt-a"), "amt-b": _admin(basis, "amt-b")}
    app = create_app(basis)
    with (
        TestClient(app, base_url=f"http://{HOST_A}") as a,
        TestClient(app, base_url=f"http://{HOST_B}") as b,
    ):
        yield basis, app, a, b, auth


# --- Limits ----------------------------------------------------------------------------------------


def test_limits_mandant_vor_standard_und_null_entfernt(tmp_path: Path) -> None:
    basis = _basis(tmp_path)
    mm.anlegen(basis, "amt-a", [HOST_A])
    mm.limits_setzen(basis, None, {"speicher_mb": 100, "anfragen_pro_minute": 600})
    mm.limits_setzen(basis, "amt-a", {"speicher_mb": 20})
    rec = mm.lade_register(basis.data_dir)["amt-a"]
    assert mm.wirksame_limits(basis.data_dir, rec) == {"speicher_mb": 20, "anfragen_pro_minute": 600}
    mm.limits_setzen(basis, "amt-a", {"speicher_mb": 0})
    rec = mm.lade_register(basis.data_dir)["amt-a"]
    assert mm.wirksame_limits(basis.data_dir, rec)["speicher_mb"] == 100
    with pytest.raises(mm.MandantFehler):
        mm.limits_setzen(basis, "amt-a", {"unbekannt": 1})
    with pytest.raises(mm.MandantFehler):
        mm.limits_setzen(basis, "amt-a", {"speicher_mb": -1})
    # ein spaeteres Speichern des Registers verliert die Standard-Limits nicht
    mm.status_setzen(basis, "amt-a", "gesperrt")
    assert mm.lade_standard_limits(basis.data_dir) == {"speicher_mb": 100, "anfragen_pro_minute": 600}


def test_obergrenze_begrenzt_einstellungen_ohne_neustart(zwei) -> None:
    basis, _app, a, b, auth = zwei
    assert a.patch("/api/settings", json={"max_documents": 100}, headers=auth["amt-a"]).status_code == 200
    mm.limits_setzen(basis, "amt-a", {"max_documents": 10, "max_upload_mb": 5})
    s = a.get("/api/settings", headers=auth["amt-a"]).json()
    assert s["max_documents"] == 10 and s["max_upload_mb"] == 5
    assert s["obergrenzen"] == {"max_documents": 10, "max_upload_mb": 5}
    r = a.patch("/api/settings", json={"max_documents": 11}, headers=auth["amt-a"])
    assert r.status_code == 422 and "Obergrenze" in r.text
    assert a.patch("/api/settings", json={"max_documents": 8}, headers=auth["amt-a"]).status_code == 200
    # B bleibt unberuehrt
    assert b.get("/api/settings", headers=auth["amt-b"]).json()["obergrenzen"] == {}
    # Obergrenze anheben: der gespeicherte Wert des Mandanten gilt wieder
    mm.limits_setzen(basis, "amt-a", {"max_documents": 0})
    assert a.get("/api/settings", headers=auth["amt-a"]).json()["max_documents"] == 8


def test_upload_groesse_folgt_der_obergrenze(zwei) -> None:
    basis, _app, a, _b, auth = zwei
    mm.limits_setzen(basis, "amt-a", {"max_upload_mb": 1})
    gross = b"{" + b" " * (1024 * 1024 + 10) + b"}"
    r = a.post("/api/documents", files=[("files", ("g.json", gross, "application/json"))], headers=auth["amt-a"])
    assert r.status_code == 201
    assert r.json()["created"] == [] and "1 MB" in r.json()["errors"][0]["error"]


def test_speicherlimit_je_mandant(zwei) -> None:
    basis, _app, a, b, auth = zwei
    uuid = _upload(a, auth["amt-a"])
    mm.limits_setzen(basis, "amt-a", {"speicher_mb": 1})
    fueller = mm.mandant_verzeichnis(basis.data_dir, "amt-a") / "branding" / "fueller.bin"
    fueller.parent.mkdir(exist_ok=True)
    fueller.write_bytes(b"0" * (1024 * 1024))
    r = a.post(
        "/api/documents",
        files=[("files", ("m.json", MINI_JSON.read_bytes(), "application/json"))],
        headers=auth["amt-a"],
    )
    assert r.json()["created"] == [] and "Speicher voll" in r.json()["errors"][0]["error"]
    r = a.post(f"/api/documents/{uuid}/pseudonymize", headers=auth["amt-a"])
    assert r.status_code == 507
    _upload(b, auth["amt-b"])  # B hat kein Limit und merkt nichts


def test_anfragen_je_minute_je_mandant(zwei) -> None:
    basis, _app, a, b, auth = zwei
    mm.limits_setzen(basis, "amt-a", {"anfragen_pro_minute": 3})
    codes = [a.get("/api/meta", headers=auth["amt-a"]).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    r = a.get("/api/meta", headers=auth["amt-a"])
    assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1
    assert a.get("/").status_code == 200  # Seiten zaehlen nicht
    assert a.get("/api/health").status_code == 200
    assert b.get("/api/meta", headers=auth["amt-b"]).status_code == 200


def test_anfragefenster_beginnt_jede_minute_neu(tmp_path: Path) -> None:
    basis = _basis(tmp_path)
    mm.anlegen(basis, "amt-a", [HOST_A])
    mm.limits_setzen(basis, "amt-a", {"anfragen_pro_minute": 2})
    reg = mm.Mandanten(basis)
    m = reg.fuer_host(HOST_A)
    assert m is not None
    assert [reg.anfrage_zulassen(m, jetzt=t) for t in (60.0, 61.0)] == [None, None]
    assert reg.anfrage_zulassen(m, jetzt=90.0) == 30
    assert reg.anfrage_zulassen(m, jetzt=120.0) is None
    reg.schliessen()


# --- Sicherung und Wiederherstellung ---------------------------------------------------------------


def test_sicherung_und_wiederherstellung_im_laufenden_betrieb(zwei, tmp_path: Path) -> None:
    basis, _app, a, _b, auth = zwei
    uuid = _upload(a, auth["amt-a"], "Vor der Sicherung")
    archiv = tmp_path / "sicherungen" / "amt-a.tar.gz"
    info = mm.sicherung(basis, "amt-a", archiv)
    assert info["dateien"] >= 3
    assert stat.S_IMODE(archiv.stat().st_mode) == 0o600
    with tarfile.open(archiv) as tar:
        namen = tar.getnames()
    assert "manifest.json" in namen and "daten/orgtool.db" in namen and "daten/users.json" in namen
    # nach der Sicherung: Dokument loeschen, ein neues anlegen
    assert a.delete(f"/api/documents/{uuid}", headers=auth["amt-a"]).status_code == 200
    _upload(a, auth["amt-a"], "Nach der Sicherung")
    # sperren, wiederherstellen, entsperren - ohne Anfrage dazwischen: der Prozess darf nicht
    # die alte, offene Datenbank weiterbenutzen
    mm.status_setzen(basis, "amt-a", "gesperrt")
    mm.wiederherstellen(basis, "amt-a", archiv)
    mm.status_setzen(basis, "amt-a", "aktiv")
    titel = [d["title"] for d in a.get("/api/documents", headers=auth["amt-a"]).json()["documents"]]
    assert titel == ["Vor der Sicherung"]
    assert mm.lade_register(basis.data_dir)["amt-a"]["generation"] == 1


def test_wiederherstellen_nur_gesperrt_und_nur_derselbe_mandant(zwei, tmp_path: Path) -> None:
    basis, *_ = zwei
    archiv = tmp_path / "a.tar.gz"
    mm.sicherung(basis, "amt-a", archiv)
    with pytest.raises(mm.MandantFehler, match="erst sperren"):
        mm.wiederherstellen(basis, "amt-a", archiv)
    mm.status_setzen(basis, "amt-b", "gesperrt")
    with pytest.raises(mm.MandantFehler, match="gehoert zu Mandant 'amt-a'"):
        mm.wiederherstellen(basis, "amt-b", archiv)


def _archiv(tmp_path: Path, kennung: str, dateien: dict[str, bytes], extra=None, manifest_dateien=None) -> Path:
    import hashlib

    pfad = tmp_path / f"boese-{len(list(tmp_path.glob('boese-*')))}.tar.gz"
    manifest = {
        "format": mm.SICHERUNG_FORMAT,
        "version": 1,
        "kennung": kennung,
        "erstellt": "2026-12-18T00:00:00Z",
        "dateien": manifest_dateien
        if manifest_dateien is not None
        else {n: hashlib.sha256(b).hexdigest() for n, b in dateien.items()},
    }
    with tarfile.open(pfad, "w:gz") as tar:
        roh = json.dumps(manifest).encode()
        ti = tarfile.TarInfo("manifest.json")
        ti.size = len(roh)
        tar.addfile(ti, io.BytesIO(roh))
        for name, inhalt in dateien.items():
            ti = tarfile.TarInfo(f"daten/{name}")
            ti.size = len(inhalt)
            tar.addfile(ti, io.BytesIO(inhalt))
        if extra:
            extra(tar)
    return pfad


def test_wiederherstellen_lehnt_manipulierte_archive_ab(zwei, tmp_path: Path) -> None:
    import hashlib

    basis, *_ = zwei
    mm.status_setzen(basis, "amt-a", "gesperrt")
    vorher = sorted(p.name for p in mm.mandant_verzeichnis(basis.data_dir, "amt-a").iterdir())

    def symlink(tar):
        ti = tarfile.TarInfo("daten/link")
        ti.type = tarfile.SYMTYPE
        ti.linkname = "/etc/passwd"
        tar.addfile(ti)

    def ausbruch(tar):
        ti = tarfile.TarInfo("daten/../../ausbruch.txt")
        ti.size = 1
        tar.addfile(ti, io.BytesIO(b"x"))

    faelle = [
        _archiv(tmp_path, "amt-a", {"users.json": b"{}"}, manifest_dateien={"users.json": "0" * 64}),  # Hash
        _archiv(tmp_path, "amt-a", {"users.json": b"{}"}, extra=symlink),
        _archiv(tmp_path, "amt-a", {"users.json": b"{}"}, extra=ausbruch),
        _archiv(
            tmp_path,
            "amt-a",
            {"users.json": b"{}"},
            manifest_dateien={"users.json": hashlib.sha256(b"{}").hexdigest(), "fehlt.txt": "0" * 64},
        ),
    ]
    for archiv in faelle:
        with pytest.raises(mm.MandantFehler):
            mm.wiederherstellen(basis, "amt-a", archiv)
        archiv.unlink()
    kaputt = tmp_path / "kaputt.tar.gz"
    kaputt.write_bytes(b"kein archiv")
    with pytest.raises(mm.MandantFehler, match="keine lesbare Sicherung"):
        mm.wiederherstellen(basis, "amt-a", kaputt)
    # nichts veraendert, keine Arbeitsverzeichnisse liegen geblieben, nichts ausserhalb geschrieben
    assert sorted(p.name for p in mm.mandant_verzeichnis(basis.data_dir, "amt-a").iterdir()) == vorher
    assert not [p for p in (Path(basis.data_dir) / mm.MANDANTEN_VERZEICHNIS).iterdir() if p.name.startswith(".")]
    assert not (Path(basis.data_dir) / "ausbruch.txt").exists()


def test_sicherung_nicht_ueberschreiben_und_nicht_ins_datenverzeichnis(zwei, tmp_path: Path) -> None:
    basis, *_ = zwei
    ziel = tmp_path / "x.tar.gz"
    ziel.write_bytes(b"alt")
    with pytest.raises(mm.MandantFehler, match="gibt es schon"):
        mm.sicherung(basis, "amt-a", ziel)
    with pytest.raises(mm.MandantFehler, match="Datenverzeichnis"):
        mm.sicherung(basis, "amt-a", Path(basis.data_dir) / "x.tar.gz")


def test_geloescht_und_neu_angelegt_ohne_anfrage_dazwischen(zwei) -> None:
    """Gleiche Kennung neu angelegt: der Prozess oeffnet die neue Datenbank, nicht die alte."""
    basis, _app, a, _b, auth = zwei
    _upload(a, auth["amt-a"], "Alt")
    mm.status_setzen(basis, "amt-a", "gesperrt")
    mm.loeschen(basis, "amt-a")
    mm.anlegen(basis, "amt-a", [HOST_A])
    neu = _admin(basis, "amt-a")
    assert a.get("/api/documents", headers=neu).json()["documents"] == []


# --- Kommandozeile ----------------------------------------------------------------------------------


def test_cli_limits_sicherung_wiederherstellen(zwei, tmp_path: Path, capsys) -> None:
    basis, *_ = zwei
    assert mm.cli(["limits", "--standard", "--speicher-mb", "500"], basis) == 0
    assert mm.cli(["limits", "amt-a", "--max-dokumente", "30", "--anfragen-pro-minute", "120"], basis) == 0
    assert "loescht der naechste Upload" in capsys.readouterr().out
    assert mm.cli(["limits", "amt-a"], basis) == 0
    assert capsys.readouterr().out.strip() == "anfragen_pro_minute=120 max_documents=30 speicher_mb=500"
    assert mm.cli(["limits", "amt-a", "--standard"], basis) == 2
    assert mm.cli(["liste"], basis) == 0
    assert "max_documents=30" in capsys.readouterr().out
    archiv = tmp_path / "s.tar.gz"
    assert mm.cli(["sicherung", "amt-a", "--ziel", str(archiv)], basis) == 0
    assert mm.cli(["wiederherstellen", "amt-a", "--quelle", str(archiv), "--bestaetigen", "amt-a"], basis) == 2
    mm.status_setzen(basis, "amt-a", "gesperrt")
    assert mm.cli(["wiederherstellen", "amt-a", "--quelle", str(archiv), "--bestaetigen", "amt-b"], basis) == 2
    assert mm.cli(["wiederherstellen", "amt-a", "--quelle", str(archiv), "--bestaetigen", "amt-a"], basis) == 0
    aktionen = [e["aktion"] for e in protokoll.lesen(protokoll.betreiber_pfad(basis.data_dir))]
    assert aktionen[-4:] == ["limits", "limits", "sicherung", "wiederherstellen"]
    assert protokoll.pruefen(protokoll.betreiber_pfad(basis.data_dir))[0]
