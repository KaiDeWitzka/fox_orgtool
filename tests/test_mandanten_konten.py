"""Mandantenfähigkeit Schritt 3: Konten und Verwaltung (D-100, docs/10-mandantenfaehigkeit.md).

Einmal-Link für den ersten Administrator, Betreiber- und Nutzungsprotokoll mit Hash-Kette,
Adressen ändern, Mandant löschen, Sitzungscookie mit Präfix __Host- bei HTTPS.
"""

import base64
import json
from datetime import UTC, datetime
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


def _token(link: str) -> str:
    return link.split("#", 1)[1]


def _auth(user: str, pw: str) -> dict[str, str]:
    return {"Authorization": "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode()}


def _konto(basis, kennung: str, user: str, role: str) -> dict[str, str]:
    v = mm.mandant_verzeichnis(basis.data_dir, kennung)
    users = load_users(v)
    salt, digest = hash_password(f"pw-{kennung}-{user}")
    users[user] = {"salt": salt, "hash": digest, "role": role}
    save_users(v, users)
    return _auth(user, f"pw-{kennung}-{user}")


@pytest.fixture()
def zwei(tmp_path: Path):
    basis = _basis(tmp_path)
    links = {k: mm.anlegen(basis, k, [h]) for k, h in (("amt-a", HOST_A), ("amt-b", HOST_B))}
    app = create_app(basis)
    with (
        TestClient(app, base_url=f"http://{HOST_A}") as a,
        TestClient(app, base_url=f"http://{HOST_B}") as b,
    ):
        yield basis, app, a, b, links


# --- Einmal-Link ---------------------------------------------------------------------------------


def test_erster_admin_nur_ueber_einmal_link(zwei) -> None:
    _basis, _app, a, _b, links = zwei
    assert links["amt-a"].startswith(f"https://{HOST_A}/einrichten#")
    # vorher: kein Passwort, keine Anmeldung moeglich
    assert a.post("/api/login", json={"username": "admin", "password": ""}).status_code in (401, 422)
    assert a.get("/einrichten").status_code == 200  # Seite ohne Anmeldung erreichbar
    r = a.post("/api/einrichten", json={"token": _token(links["amt-a"]), "password": "ein-langes-passwort"})
    assert r.status_code == 200, r.text
    assert a.post("/api/login", json={"username": "admin", "password": "ein-langes-passwort"}).status_code == 200
    # nur einmal nutzbar
    r = a.post("/api/einrichten", json={"token": _token(links["amt-a"]), "password": "noch-ein-passwort"})
    assert r.status_code == 404


def test_einmal_link_von_a_gilt_nicht_bei_b(zwei) -> None:
    _basis, _app, a, b, links = zwei
    r = b.post("/api/einrichten", json={"token": _token(links["amt-a"]), "password": "ein-langes-passwort"})
    assert r.status_code == 404
    # bei A weiter gueltig
    r = a.post("/api/einrichten", json={"token": _token(links["amt-a"]), "password": "ein-langes-passwort"})
    assert r.status_code == 200


def test_einmal_link_falsch_kurz_abgelaufen(zwei) -> None:
    basis, _app, a, _b, links = zwei
    assert a.post("/api/einrichten", json={"token": "x" * 43, "password": "ein-langes-passwort"}).status_code == 404
    assert a.post("/api/einrichten", json={"token": _token(links["amt-a"]), "password": "kurz"}).status_code == 400
    pfad = mm.mandant_verzeichnis(basis.data_dir, "amt-a") / mm.EINRICHTUNG_DATEI
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    daten["gueltig_bis"] = "2020-01-01T00:00:00Z"
    pfad.write_text(json.dumps(daten), encoding="utf-8")
    r = a.post("/api/einrichten", json={"token": _token(links["amt-a"]), "password": "ein-langes-passwort"})
    assert r.status_code == 404
    assert not pfad.exists()  # abgelaufener Link wird entfernt


def test_neuer_link_macht_alten_ungueltig(zwei) -> None:
    basis, _app, a, _b, links = zwei
    neu = mm.einladen(basis, "amt-a", "admin")
    r = a.post("/api/einrichten", json={"token": _token(links["amt-a"]), "password": "ein-langes-passwort"})
    assert r.status_code == 404
    assert a.post("/api/einrichten", json={"token": _token(neu), "password": "ein-langes-passwort"}).status_code == 200


def test_einladen_nur_fuer_admins(zwei) -> None:
    basis, *_ = zwei
    _konto(basis, "amt-a", "leser", "view")
    with pytest.raises(mm.MandantFehler):
        mm.einladen(basis, "amt-a", "leser")


def test_einrichten_wird_gedrosselt(zwei) -> None:
    _basis, _app, a, _b, links = zwei
    for _ in range(6):
        a.post("/api/einrichten", json={"token": "y" * 43, "password": "ein-langes-passwort"})
    r = a.post("/api/einrichten", json={"token": _token(links["amt-a"]), "password": "ein-langes-passwort"})
    assert r.status_code == 429


# --- Protokolle ----------------------------------------------------------------------------------


def test_hash_kette_erkennt_aenderung_loeschung_einfuegung(tmp_path: Path) -> None:
    pfad = tmp_path / "p.jsonl"
    for i in range(4):
        protokoll.anhaengen(pfad, {"aktion": f"a{i}"})
    assert protokoll.pruefen(pfad) == (True, 4, None)
    zeilen = pfad.read_text(encoding="utf-8").splitlines()
    for kaputt, erwartet in (
        ([zeilen[0], zeilen[1].replace('"a1"', '"x1"'), *zeilen[2:]], 2),  # geaendert
        ([zeilen[0], *zeilen[2:]], 2),  # geloescht
        ([zeilen[0], zeilen[0], *zeilen[1:]], 2),  # eingefuegt
        ([*zeilen[:3], "kein json"], 4),
    ):
        pfad.write_text("\n".join(kaputt) + "\n", encoding="utf-8")
        ok, _n, zeile = protokoll.pruefen(pfad)
        assert not ok and zeile == erwartet


def test_aufbewahrung_loescht_alte_monate(tmp_path: Path) -> None:
    d = protokoll.nutzung_verzeichnis(tmp_path)
    d.mkdir(parents=True)
    for name in ("nutzung-2026-01.jsonl", "nutzung-2026-09.jsonl", "nutzung-2026-12.jsonl", "fremd.txt"):
        (d / name).write_text("", encoding="utf-8")
    geloescht = protokoll.nutzung_aufraeumen(tmp_path, 90, heute=datetime(2026, 12, 18, tzinfo=UTC))
    assert geloescht == ["nutzung-2026-01.jsonl"]
    assert sorted(p.name for p in d.iterdir()) == ["fremd.txt", "nutzung-2026-09.jsonl", "nutzung-2026-12.jsonl"]


def test_nutzungsprotokoll_je_mandant(zwei) -> None:
    basis, _app, a, b, _links = zwei
    admin_a = _konto(basis, "amt-a", "chefin", "admin")
    _konto(basis, "amt-b", "chef", "admin")
    a.post("/api/login", json={"username": "chefin", "password": "pw-amt-a-chefin"})
    a.post("/api/login", json={"username": "chefin", "password": "falsch"})
    a.post("/api/login", json={"username": "geheim123!", "password": "x"})  # vertippt: Name nie protokollieren
    body = MINI_JSON.read_bytes()
    r = a.post("/api/documents", files=[("files", ("m.json", body, "application/json"))], headers=admin_a)
    assert r.status_code == 201
    a.post("/api/check", json={"filename": "m.json", "content": body.decode()}, headers=admin_a)  # speichert nichts
    a.patch("/api/settings?dry_run=1", json={"lang": "en"}, headers=admin_a)
    b.post("/api/login", json={"username": "chef", "password": "pw-amt-b-chef"})
    r = a.get("/api/protokoll", headers=admin_a)
    assert r.status_code == 200
    daten = r.json()
    assert daten["unversehrt"] is True
    aktionen = [(e["aktion"], e["benutzer"]) for e in reversed(daten["eintraege"])]
    assert aktionen == [
        ("anmeldung", "chefin"),
        ("anmeldung_fehlgeschlagen", "chefin"),
        ("anmeldung_fehlgeschlagen", "(unbekannt)"),
        ("aenderung", "chefin"),
    ]
    assert "geheim123!" not in r.text and 'chef"' not in r.text  # nichts aus Mandant B, kein vertippter Name
    assert daten["eintraege"][0]["pfad"] == "/api/documents"
    assert "hash" not in daten["eintraege"][0]
    jsonl = a.get("/api/protokoll?format=jsonl", headers=admin_a)
    assert jsonl.status_code == 200 and len(jsonl.text.splitlines()) == 4


def test_nutzungsprotokoll_nur_fuer_admins(zwei) -> None:
    basis, _app, a, _b, _links = zwei
    leser = _konto(basis, "amt-a", "leser", "view")
    assert a.get("/api/protokoll", headers=leser).status_code == 403
    admin_b = _konto(basis, "amt-b", "chef", "admin")
    assert a.get("/api/protokoll", headers=admin_b).status_code == 401


def test_nutzungsprotokoll_auch_im_modus_einzeln(tmp_path: Path) -> None:
    basis = _basis(tmp_path, mandanten_modus="einzeln")
    with TestClient(create_app(basis)) as c:
        c.post("/api/login", json={"username": "admin", "password": "env-geheim"})
        r = c.get("/api/protokoll", headers=_auth("admin", "env-geheim"))
        assert r.status_code == 200
        assert r.json()["eintraege"][0]["aktion"] == "anmeldung"
    assert protokoll.nutzung_dateien(basis.data_dir)


def test_betreiberprotokoll_ueber_kommandozeile(tmp_path: Path, capsys) -> None:
    basis = _basis(tmp_path)
    assert mm.cli(["anlegen", "amt-a", "--host", HOST_A], basis) == 0
    assert mm.cli(["adressen", "amt-a", "--host", "neu.example.org"], basis) == 0
    assert mm.cli(["sperren", "amt-a"], basis) == 0
    assert mm.cli(["loeschen", "amt-a", "--bestaetigen", "amt-a"], basis) == 0
    capsys.readouterr()
    assert mm.cli(["protokoll"], basis) == 0
    out = capsys.readouterr().out
    assert [z.split("\t")[1] for z in out.splitlines()[:-1]] == ["anlegen", "adressen", "sperren", "loeschen"]
    assert "Hash-Kette unversehrt" in out
    assert "/einrichten#" not in out  # der Einmal-Link steht nie im Protokoll
    pfad = protokoll.betreiber_pfad(basis.data_dir)
    pfad.write_text(pfad.read_text(encoding="utf-8").replace("loeschen", "sperren"), encoding="utf-8")
    assert mm.cli(["protokoll", "--pruefen"], basis) == 1


# --- Adressen, Loeschen --------------------------------------------------------------------------


def test_adressen_aendern_wirkt_ohne_neustart(zwei) -> None:
    basis, app, a, _b, _links = zwei
    admin = _konto(basis, "amt-a", "chefin", "admin")
    assert a.get("/api/meta", headers=admin).status_code == 200
    mm.adressen_setzen(basis, "amt-a", ["neu.example.org"])
    assert a.get("/api/meta", headers=admin).status_code == 404
    with TestClient(app, base_url="http://neu.example.org") as n:
        assert n.get("/api/meta", headers=admin).status_code == 200
    with pytest.raises(mm.MandantFehler):
        mm.adressen_setzen(basis, "amt-a", [HOST_B])  # gehoert B


def test_loeschen_nur_gesperrt_und_mit_bestaetigung(zwei, capsys) -> None:
    basis, _app, a, b, _links = zwei
    admin = _konto(basis, "amt-a", "chefin", "admin")
    admin_b = _konto(basis, "amt-b", "chef", "admin")
    a.post("/api/documents", files=[("files", ("m.json", MINI_JSON.read_bytes(), "application/json"))], headers=admin)
    assert mm.cli(["loeschen", "amt-a", "--bestaetigen", "amt-a"], basis) == 2  # nicht gesperrt
    mm.status_setzen(basis, "amt-a", "gesperrt")
    assert mm.cli(["loeschen", "amt-a", "--bestaetigen", "amt-b"], basis) == 2  # Tippfehler
    assert mm.cli(["loeschen", "amt-a", "--bestaetigen", "amt-a"], basis) == 0
    assert not mm.mandant_verzeichnis(basis.data_dir, "amt-a").exists()
    assert "amt-a" not in mm.lade_register(basis.data_dir)
    assert a.get("/api/meta", headers=admin).status_code == 404
    assert b.get("/api/meta", headers=admin_b).status_code == 200  # B unberuehrt


def test_kommandozeile_verwaltet_nur_im_modus_mehrere(tmp_path: Path) -> None:
    assert mm.cli(["anlegen", "amt-a", "--host", HOST_A], _basis(tmp_path, mandanten_modus="einzeln")) == 2


# --- Cookie -------------------------------------------------------------------------------------


def test_sitzungscookie_mit_host_praefix_bei_https(zwei) -> None:
    basis, app, _a, _b, _links = zwei
    _konto(basis, "amt-a", "chefin", "admin")
    with TestClient(app, base_url=f"https://{HOST_A}") as s:
        r = s.post("/api/login", json={"username": "chefin", "password": "pw-amt-a-chefin"})
        kopf = r.headers["set-cookie"]
        assert kopf.startswith("__Host-orgtool_session=")
        assert "Secure" in kopf and "Path=/" in kopf and "Domain" not in kopf
        token = r.cookies.get("__Host-orgtool_session")
        s.cookies.clear()
        assert s.get("/api/meta", cookies={"__Host-orgtool_session": token}).status_code == 200
        # unter HTTPS zaehlt nur das Cookie mit Praefix
        assert s.get("/api/meta", cookies={"orgtool_session": token}).status_code == 401
