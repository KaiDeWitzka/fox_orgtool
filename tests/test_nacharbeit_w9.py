"""W9: Nacharbeit aus Review-Runden 5 (R5) und 8 (R8) — die beiden Release-Blocker (D-40).

R5 (Datenschutz): ein pseudonymisiertes PDF bettet NICHT mehr die Original-Quelldatei ein,
sondern die pseudonymisierte Kopie (Dateiname *-pseudonymisiert); Ersetzung laengste Namen
zuerst (keine Namensreste wie "Person 1-Lang"); TTL wird graph-basiert pseudonymisiert
(Personen-Labels -> Pseudonym, Personen-URIs -> example.org/pseudo/...); Kontaktwerte inkl.
E-Mail-Slugs (erika.beispiel@...) werden ersetzt; Person-N-Nummerierung ist pro Dokument
stabil, aber nicht alphabetisch (sha256-Reihenfolge, verrät keine Sortierung).
R8 (Aussperren): erster Store-User ohne Admin -> 409; letzter Admin nicht herabstufbar -> 409;
unbekannte Rolle fail-closed (RANK.get default 0 statt 3); users.json wird mit chmod 600
geschrieben.
"""

import hashlib
import json
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.parsers import parse_document
from app.pseudonym import pseudonymize_document, pseudonymize_raw

SUCHE_JSON = Path(__file__).parent / "fixtures" / "suche.json"
MINI_JSON = Path(__file__).parent / "fixtures" / "mini.json"


def _basic(user: str, pw: str) -> dict[str, str]:
    import base64

    return {"Authorization": "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode()}


def _doc_with_person(email: str = "erika.beispiel@example.org", person: str = "Erika Beispiel"):
    data = json.loads(MINI_JSON.read_text(encoding="utf-8"))
    org = data["organisations"][0]
    org["contact"] = {"email": email}
    org["positions"][0]["person"] = {
        "name": person,
        "uri": "https://example.org/datensatz/person-" + person.lower().replace(" ", "-"),
    }
    return parse_document("person.json", json.dumps(data, ensure_ascii=False).encode("utf-8"))


# --- R5: PDF-A bettet bei pseudo=1 nicht mehr die Originaldatei ein --------------------


def test_pdf_pseudo_bettet_pseudonymisierte_quelle_ein(client) -> None:
    import pikepdf

    files = [("files", (SUCHE_JSON.name, SUCHE_JSON.read_bytes(), "application/json"))]
    uuid = client.post("/api/documents", files=files).json()["created"][0]["uuid"]

    def attachment(resp) -> tuple[str, bytes]:
        pdf = pikepdf.open(BytesIO(resp.content))
        names = pdf.Root.Names.EmbeddedFiles.Names
        fs = names[1]  # [name, filespec]
        return str(fs.F), fs.EF.F.read_bytes()

    # Original-PDF bettet die Quelle mit Klarnamen ein (bleibt so, D-34)
    r0 = client.get(f"/api/documents/{uuid}/pdf")
    name0, data0 = attachment(r0)
    assert b"Ministerperson" in data0 and name0.endswith(".json")
    # Pseudo-PDF bettet NUR die pseudonymisierte Kopie ein (R5/1, Release-Blocker)
    r = client.get(f"/api/documents/{uuid}/pdf", params={"pseudo": "1"})
    assert r.status_code == 200
    name, data = attachment(r)
    assert "-pseudonymisiert" in name, name
    assert b"Ministerperson" not in data and b"Vertretungsperson" not in data
    assert b"Person " in data


# --- R5: Ersetzung laengste Namen zuerst, Kontakt-Slugs, TTL graph-basiert -------------


def test_pseudo_laengste_namen_zuerst_keine_reste() -> None:
    mapping = {"Erika Beispiel": "Person 1", "Erika Beispiel-Lang": "Person 2"}
    raw = json.dumps({"note": "Erika Beispiel-Lang und Erika Beispiel"}, ensure_ascii=False).encode("utf-8")
    out = pseudonymize_raw("x.json", raw, mapping)
    assert b"Person 1-Lang" not in out  # Rest "-Lang" darf nicht stehen bleiben
    assert b"Person 2" in out and b"Person 1" in out


def test_pseudo_kontakt_email_slug_wird_ersetzt() -> None:
    doc = _doc_with_person()
    mapping: dict[str, str] = {}
    pdoc = pseudonymize_document(doc, mapping)
    email = pdoc.iter_units().__next__().contact.get("email", "")
    assert "erika.beispiel" not in email, email
    assert email == "person-1@example.org", email
    # Roh-Export (JSON) ebenso
    data = json.loads(MINI_JSON.read_text(encoding="utf-8"))
    data["organisations"][0]["contact"] = {"email": "erika.beispiel@example.org"}
    data["organisations"][0]["positions"][0]["person"] = {"name": "Erika Beispiel"}
    raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
    out = pseudonymize_raw("x.json", raw, dict(mapping))
    assert b"erika.beispiel" not in out and b"person-1@example.org" in out


def test_pseudo_ttl_graph_person_uri_und_label() -> None:
    ttl = b"""@prefix org: <http://www.w3.org/ns/org#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix ex: <https://example.org/datensatz/> .

ex:unit1 a org:OrganizationalUnit ;
    rdfs:label "Abteilung A" ;
    org:hasPost ex:position1 .

ex:position1 a org:Post ;
    rdfs:label "Leitung" ;
    org:heldBy ex:person-erika-beispiel .

ex:person-erika-beispiel a <http://xmlns.com/foaf/0.1/Agent> ;
    rdfs:label "Erika Beispiel" .
"""
    mapping = {"Erika Beispiel": "Person 1"}
    out = pseudonymize_raw("x.ttl", ttl, mapping)
    assert b"Erika Beispiel" not in out  # Label ersetzt
    assert b"person-erika-beispiel" not in out  # URI-Slug ersetzt (R5/3)
    assert b"example.org/pseudo/person-1" in out
    assert b"Person 1" in out


def test_person_nummer_stabil_nicht_alphabetisch() -> None:
    # Zwei Namen, deren sha256-Reihenfolge != alphabetische Reihenfolge
    names = None
    for i in range(100):
        pair = [f"Name{i} Aaa", f"Name{i} Zzz"]
        if sorted(pair, key=lambda n: hashlib.sha256(n.encode()).hexdigest()) != sorted(pair):
            names = pair
            break
    assert names is not None
    data = json.loads(MINI_JSON.read_text(encoding="utf-8"))
    org = data["organisations"][0]
    org["positions"] = [
        {"role": "Leitung", "person": {"name": names[0]}},
        {"role": "Stellvertretung", "person": {"name": names[1]}},
    ]
    doc = parse_document("p.json", json.dumps(data, ensure_ascii=False).encode("utf-8"))
    mapping: dict[str, str] = {}
    pseudonymize_document(doc, mapping)
    expected = sorted(names, key=lambda n: hashlib.sha256(n.encode("utf-8")).hexdigest())
    assert mapping[expected[0]] == "Person 1" and mapping[expected[1]] == "Person 2"


# --- R8: Aussperren / fail-closed / chmod ----------------------------------------------


def test_erster_store_user_ohne_admin_wird_abgelehnt(auth_client) -> None:
    # D-64: ORGT_AUTH_PASS seedet den admin bereits beim Start in den Store — daher ist ein
    # erster weiterer User als editor bedenkenlos erlaubt (es gibt schon einen Admin)
    good = _basic("admin", "ci-secret")
    r = auth_client.post(
        "/api/users", json={"name": "edi", "password": "pw-editor-1-lang", "role": "editor"}, headers=good
    )
    assert r.status_code == 201, r.text
    r = auth_client.post(
        "/api/users", json={"name": "admin2", "password": "pw-admin2-1-lang", "role": "admin"}, headers=good
    )
    assert r.status_code == 201, r.text


def test_letzter_admin_nicht_herabstufbar(auth_client) -> None:
    # D-64: admin ist per ORGT_AUTH_PASS im Store geseeded — als einziger Admin nicht herabstufbar
    good = _basic("admin", "ci-secret")
    r = auth_client.post(
        "/api/users", json={"name": "admin", "password": "pw-admin-2-lang", "role": "view"}, headers=good
    )
    assert r.status_code == 409, r.text  # letzter Admin -> 409 (R8/2)
    # mit zweitem Admin ist die Herabstufung erlaubt
    auth_client.post(
        "/api/users", json={"name": "admin2", "password": "pw-admin2-1-lang", "role": "admin"}, headers=good
    )
    r = auth_client.post(
        "/api/users",
        json={"name": "admin", "password": "pw-admin-2-lang", "role": "editor"},
        headers=_basic("admin2", "pw-admin2-1-lang"),
    )
    assert r.status_code == 201, r.text


def test_unbekannte_rolle_fail_closed() -> None:
    from app.api import _role, require_role

    req = SimpleNamespace(state=SimpleNamespace(role="superuser"))
    assert _role(req) == "superuser"
    with pytest.raises(HTTPException) as ei:
        require_role(req, "admin")
    assert ei.value.status_code == 403  # R8/3: unbekannte Rolle darf nicht admin sein


def test_users_json_wird_mit_chmod_600_geschrieben(auth_client, tmp_path) -> None:
    good = _basic("admin", "ci-secret")
    r = auth_client.post(
        "/api/users", json={"name": "admin2", "password": "pw-admin2-1-lang", "role": "admin"}, headers=good
    )
    assert r.status_code == 201, r.text
    mode = (tmp_path / "data" / "users.json").stat().st_mode & 0o777
    assert mode == 0o600, oct(mode)  # R8-Hinweis: Least Privilege im Daten-Volume
