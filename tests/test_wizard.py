"""W15 (UC 11): Assistent "Daten -> Orga".

Ein gefuehrter Durchlauf erzeugt valides JSON/TTL, das der Parser liest und das sich rendern laesst.
Die Regeln werden serverseitig erzwungen. Alle Namen sind erfunden (example.org, D-3).
"""

import copy
from typing import Any

import pytest
from test_freigabe import _basic, _client_with_users

from app.layout import make_layout
from app.models import OrgDocument
from app.orgmodell import traeger_von
from app.parsers import parse_document
from app.report import build_report
from app.svg import render_svg
from app.wizard import VORLAGEN, WizardError, build_wizard_document, vorlagen
from app.writer import serialize


def _durchlauf_bund() -> dict[str, Any]:
    """So schickt die Oberflaeche die Antworten nach Schritt 5 (Bund, vier Ebenen)."""
    units: list[dict[str, Any]] = [
        {
            "key": "sts",
            "name": "Staatssekretär Beispiel",
            "type": "Staatssekretär",
            "level_label": "Leitungsfunktion",
            "positions": [{"role": "Staatssekretär:in", "status": "besetzt"}],
        },
        {
            "key": "a1",
            "name": "Abteilung Z",
            "alt_name": "Z",
            "type": "Abteilung",
            "parent": "sts",
            "positions": [{"role": "Abteilungsleitung", "status": "vertreten", "deputy": "Ständige Vertretung"}],
        },
        {
            "key": "s1",
            "name": "Stabsstelle Presse",
            "type": "Stabsstelle",
            "positions": [{"role": "Leitung"}],
            "contact": {"email": "presse@example.org"},
        },
    ]
    for i in range(1, 6):
        units.append(
            {
                "key": f"r{i}",
                "name": f"Referat Z {i}",
                "alt_name": f"Z {i}",
                "type": "Referat",
                "parent": "a1",
                "positions": [{"role": "Referatsleitung", "status": "unbesetzt" if i == 5 else ""}],
            }
        )
    return {
        "title": "Organigramm Beispielministerium",
        "version": "2026-12-02",
        "org": {
            "name": "Bundesministerium für Beispiele",
            "alt_name": "BMB",
            "carrier": "bund",
            "authority_level": "oberste",
            "type": "Bundesministerium",
            "contact": {
                "url": "https://example.org",
                "tel": "+49 30 000000",
                "adr": "Beispielweg 1, 00000 Beispielstadt",
            },
            "positions": [{"role": "Bundesminister:in", "person": "Erika Beispiel", "status": "besetzt"}],
        },
        "units": units,
    }


def _sig(doc: OrgDocument) -> list[tuple[Any, ...]]:
    return sorted(
        (
            u.id if u.id == "org" else u.name,
            u.name,
            u.type,
            u.alt_name,
            u.carrier,
            u.authority_level,
            u.ags,
            u.level_label,
            tuple(sorted(u.contact.items())),
            tuple(sorted(u.address.items())),
            tuple(sorted(c.name for c in u.children)),
            tuple((p.role, p.person_name, p.status, p.deputy, p.remark) for p in u.positions),
        )
        for u in doc.iter_units()
    )


@pytest.mark.parametrize("fmt", ["json", "ttl"])
def test_durchlauf_ergibt_valides_dokument(fmt: str) -> None:
    built = build_wizard_document(_durchlauf_bund())
    back = parse_document(f"assistent.{fmt}", serialize(built, fmt))
    assert [_x[1:] for _x in _sig(back)] == [_x[1:] for _x in _sig(built)]
    assert back.unit_count == 9 and back.position_count == 9
    assert traeger_von(back) == "bund"
    root = back.organisations[0]
    assert root.is_main and root.positions[0].person_name == "Erika Beispiel"
    assert render_svg(back, make_layout(back, "tree")).startswith("<svg")
    # Abteilung mit 5 Referaten: keine GGO-Warnung zur Referatszahl
    assert not [f for f in build_report(back).findings if f.severity == "warnung"]


def test_kommune_mit_ags_und_ebenen_label() -> None:
    payload = {
        "org": {
            "name": "Stadtverwaltung Beispielstadt",
            "carrier": "kommune",
            "ags": "01234567",
            "federal_state": "Beispielland",
        },
        "units": [
            {"key": "d1", "name": "Dezernat I", "type": "Dezernat", "level_label": "Dezernat"},
            {"key": "a10", "name": "Hauptamt", "alt_name": "10", "type": "Amt", "parent": "d1", "level_label": "Amt"},
            {"key": "sg", "name": "Sachgebiet Personal", "type": "Sachgebiet", "parent": "a10"},
        ],
    }
    for fmt in ("json", "ttl"):
        back = parse_document(f"k.{fmt}", serialize(build_wizard_document(payload), fmt))
        root = back.organisations[0]
        assert (root.carrier, root.ags, root.type) == ("kommune", "01234567", "Stadtverwaltung")
        assert back.title == "Organigramm Stadtverwaltung Beispielstadt"


def _fehler(payload: dict[str, Any]) -> str:
    with pytest.raises(WizardError) as exc:
        build_wizard_document(payload)
    return exc.value.public


def test_regeln_werden_erzwungen() -> None:
    base = _durchlauf_bund()

    def mit(path: str, value: Any) -> dict[str, Any]:
        p = copy.deepcopy(base)
        target: Any = p
        *head, last = path.split(".")
        for part in head:
            target = target[int(part)] if part.isdigit() else target[part]
        if isinstance(target, list):
            target[int(last)] = value
        else:
            target[last] = value
        return p

    assert "Name der Organisation fehlt" in _fehler(mit("org.name", " "))
    assert "Träger" in _fehler(mit("org.carrier", "planet"))
    assert "Behördenstufe muss" in _fehler(mit("org.authority_level", "ganz oben"))
    assert "Gemeindeschlüssel" in _fehler(mit("org.ags", "123"))  # AGS nur bei Kommune
    assert "Typ bei" in _fehler(mit("units.1.type", ""))
    assert "übergeordnete Einheit" in _fehler(mit("units.1.parent", "fehlt"))
    assert "Schlüssel doppelt" in _fehler(mit("units.2.key", "a1"))
    assert "gültigen Schlüssel" in _fehler(mit("units.0.key", "../x"))
    assert "Kürzel" in _fehler(mit("units.4.alt_name", "Z 1"))
    assert "Status bei" in _fehler(mit("units.3.positions", [{"role": "Referatsleitung", "status": "N.N."}]))
    assert "keine Rolle" in _fehler(mit("units.3.positions", [{"role": "", "person": "Max Muster"}]))
    assert "E-Mail" in _fehler(mit("units.2.contact", {"email": "keine-mail"}))
    assert "http" in _fehler(mit("org.contact", {"url": "javascript:alert(1)"}))
    assert "zu lang" in _fehler(mit("units.0.name", "x" * 400))
    zyklus = mit("units.0.parent", "a1")  # sts -> a1 -> sts
    assert "Zyklus" in _fehler(zyklus)
    stufe_kommune = mit("org.carrier", "kommune")
    assert "nur bei Bund und Land" in _fehler(stufe_kommune)


def test_leere_postenzeile_wird_ignoriert_und_nichts_ergaenzt() -> None:
    p = _durchlauf_bund()
    p["units"][2]["positions"] = [{"role": ""}, {"role": "Leitung"}]
    doc = build_wizard_document(p)
    stab = doc.organisations[0].find("s1")
    assert stab is not None and [x.role for x in stab.positions] == ["Leitung"]
    assert all(not x.person_name for u in doc.iter_units() if u.id != "org" for x in u.positions)


def test_vorlagen_folgen_dem_organisationsmodell() -> None:
    v = vorlagen()
    assert v["carriers"] == ["bund", "land", "kommune", "mittelbar"]
    assert v["status"] == ["besetzt", "unbesetzt", "vertreten"]
    assert [lv["id"] for lv in VORLAGEN["bund"]["levels"]] == [
        "leitungsfunktion",
        "abteilung",
        "unterabteilung",
        "referat",
    ]
    assert [lv["id"] for lv in VORLAGEN["kommune"]["levels"]] == ["dezernat", "amt", "sachgebiet"]
    assert "Abteilung" in VORLAGEN["kommune"]["levels"][2]["types"]  # Kommune: Abteilung unter dem Amt
    assert {s["type"] for s in v["special"]} >= {"Stabsstelle", "Projektgruppe", "Personalrat"}


def test_api_pruefen_und_speichern(client) -> None:
    assert client.get("/api/create/vorlagen").json()["templates"]["bund"]["root_role"] == "Bundesminister:in"
    p = _durchlauf_bund()
    res = client.post("/api/create/check", json=p)
    assert res.status_code == 200 and res.json()["ok"] and "svg" not in res.json()
    assert res.json()["report"]["unit_count"] == 9
    res = client.post("/api/create/check", json={**p, "preview": True})
    assert res.json()["svg"].startswith("<svg")
    bad = copy.deepcopy(p)
    bad["org"]["name"] = ""
    res = client.post("/api/create/check", json=bad)
    assert res.status_code == 422 and "Name der Organisation" in res.json()["detail"]
    assert (
        client.post("/api/create/check", content=b"[1,2]", headers={"content-type": "application/json"}).status_code
        == 400
    )
    assert (
        client.post("/api/create/check", content=b"{kaputt", headers={"content-type": "application/json"}).status_code
        == 400
    )
    assert client.post("/api/create/save", json={**p, "format": "xml"}).status_code == 422

    for fmt in ("json", "ttl"):
        res = client.post("/api/create/save", json={**p, "format": fmt})
        assert res.status_code == 201, res.text
        created = res.json()["created"][0]
        assert created["filename"] == f"Organigramm_Beispielministerium.{fmt}"
        assert (created["format"], created["unit_count"], created["status"]) == (fmt, 9, "entwurf")
        assert client.get(f"/api/documents/{created['uuid']}/svg").status_code == 200


def test_api_groessenlimit(tmp_path) -> None:
    from conftest import make_client

    with make_client(tmp_path, max_upload_mb=1) as c:
        big = b'{"org": {"name": "' + b"x" * (1024 * 1024 + 10) + b'"}}'
        res = c.post("/api/create/check", content=big, headers={"content-type": "application/json"})
        assert res.status_code == 413


def test_api_nur_ab_rolle_editor(tmp_path) -> None:
    c = _client_with_users(tmp_path, {"edi": ("pw-e", "editor"), "vie": ("pw-v", "view")})
    viewer, editor = _basic("vie", "pw-v"), _basic("edi", "pw-e")
    p = _durchlauf_bund()
    assert c.get("/api/create/vorlagen", headers=viewer).status_code == 403
    assert c.post("/api/create/check", json=p, headers=viewer).status_code == 403
    assert c.post("/api/create/save", json=p, headers=viewer).status_code == 403
    assert c.post("/api/create/save", json=p, headers=editor).status_code == 201


def test_email_pruefung_ohne_redos() -> None:
    """Regression (D-59, CodeQL py/polynomial-redos): die Pruefung laeuft linear."""
    import time

    from app.wizard import valid_email

    assert valid_email("presse@example.org") and valid_email("a.b@sub.example.org")
    for bad in ("keine-mail", "a@b", "@example.org", "a@.org", "a@example.", "a b@example.org", "a@@example.org"):
        assert not valid_email(bad), bad
    start = time.perf_counter()
    assert not valid_email("!@!." + "!." * 20000 + "@")
    assert time.perf_counter() - start < 0.05


# --- W33/D-78: Assistent kann Matrix-Organisationen erstellen (Schritt 1: ja/nein) ---------


def _matrix_payload() -> dict[str, Any]:
    p = _durchlauf_bund()
    p["matrix"] = True
    p["matrix_title"] = "Streams x Schichten"
    p["matrix_owner"] = "a1"
    p["matrix_rows"] = ["a1", "s1"]
    p["matrix_columns"] = "a1, r1"
    return p


def test_matrix_durchlauf_erzeugt_matrix_im_dokument() -> None:
    doc = build_wizard_document(_matrix_payload())
    assert doc.matrix is not None
    assert doc.matrix.owner == "a1"
    assert doc.matrix.rows == ["a1", "s1"]
    assert doc.matrix.columns == ["a1", "r1"]
    assert doc.matrix.cells == []
    # Round-Trip: serialisieren + parsen behaelt die Matrix (JSON und TTL)
    for fmt in ("json", "ttl"):
        back = parse_document(f"m.{fmt}", serialize(doc, fmt))
        assert back.matrix is not None and back.matrix.owner == "a1"
        assert back.matrix.rows == ["a1", "s1"] and back.matrix.columns == ["a1", "r1"]


def test_ohne_matrix_flag_kein_matrix() -> None:
    doc = build_wizard_document(_durchlauf_bund())
    assert doc.matrix is None


def test_matrix_regeln_werden_erzwungen() -> None:
    p = _matrix_payload()
    p["matrix_rows"] = ["a1", "unbekannt"]
    with pytest.raises(WizardError):
        build_wizard_document(p)
    p = _matrix_payload()
    p["matrix_columns"] = ["a1", "a1"]
    with pytest.raises(WizardError):
        build_wizard_document(p)
    p = _matrix_payload()
    p["matrix_owner"] = "gibtsnicht"
    with pytest.raises(WizardError):
        build_wizard_document(p)
    p = _matrix_payload()
    p["matrix_rows"] = []
    with pytest.raises(WizardError):
        build_wizard_document(p)
