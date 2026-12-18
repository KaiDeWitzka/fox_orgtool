"""Anmeldung über SAML 2.0 (D-103). Antworten werden im Test mit einem eigenen Schlüssel und
Zertifikat signiert (signxml); es gibt keine echte Gegenstelle.
"""

import base64
import datetime as dt
import urllib.parse
import zlib
from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from fastapi.testclient import TestClient
from lxml import etree
from signxml import XMLSigner, methods

from app import anmeldedienst as ad
from app.config import effective_settings
from app.web import create_app

BASIS = "https://orgtool.example.org"
ACS = BASIS + "/api/anmeldung/saml"
SP = BASIS + "/api/anmeldung/saml/metadata"
IDP = "https://idp.example.org/saml"
SSO = "https://idp.example.org/saml/sso"
NS_P = "urn:oasis:names:tc:SAML:2.0:protocol"
NS_A = "urn:oasis:names:tc:SAML:2.0:assertion"


def _schluessel(cn: str = "idp.example.org") -> tuple[bytes, bytes]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)])
    jetzt = dt.datetime.now(dt.UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(jetzt - dt.timedelta(days=1))
        .not_valid_after(jetzt + dt.timedelta(days=30))
        .sign(key, hashes.SHA256())
    )
    key_pem = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )
    return key_pem, cert.public_bytes(serialization.Encoding.PEM)


KEY, CERT = _schluessel()
KEY2, CERT2 = _schluessel("boese.example.org")


def _t(delta_min: int = 0) -> str:
    return (dt.datetime.now(dt.UTC) + dt.timedelta(minutes=delta_min)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _assertion(anfrage_id: str, name: str = "erika", gruppen=("orga-admin",), **x) -> str:
    werte = "".join(f"<saml:AttributeValue>{g}</saml:AttributeValue>" for g in gruppen)
    return (
        f'<saml:Assertion xmlns:saml="{NS_A}" ID="{x.get("aid", "_a1")}" Version="2.0" IssueInstant="{_t()}">'
        f"<saml:Issuer>{x.get('issuer', IDP)}</saml:Issuer>"
        "<saml:Subject><saml:NameID>u-1</saml:NameID>"
        '<saml:SubjectConfirmation Method="urn:oasis:names:tc:SAML:2.0:cm:bearer">'
        f'<saml:SubjectConfirmationData Recipient="{x.get("recipient", ACS)}" InResponseTo="{anfrage_id}"'
        f' NotOnOrAfter="{_t(x.get("sc_bis", 5))}"/></saml:SubjectConfirmation></saml:Subject>'
        f'<saml:Conditions NotBefore="{_t(-1)}" NotOnOrAfter="{_t(x.get("bis", 5))}">'
        f"<saml:AudienceRestriction><saml:Audience>{x.get('audience', SP)}</saml:Audience></saml:AudienceRestriction>"
        "</saml:Conditions><saml:AttributeStatement>"
        f'<saml:Attribute Name="uid"><saml:AttributeValue>{name}</saml:AttributeValue></saml:Attribute>'
        f'<saml:Attribute Name="groups">{werte}</saml:Attribute>'
        "</saml:AttributeStatement></saml:Assertion>"
    )


def _signieren(xml: str, key: bytes = KEY, cert: bytes = CERT) -> etree._Element:
    signer = XMLSigner(
        method=methods.enveloped,
        signature_algorithm="rsa-sha256",
        digest_algorithm="sha256",
        c14n_algorithm="http://www.w3.org/2001/10/xml-exc-c14n#",  # wie echte IdPs: Assertion wird eingebettet
    )
    return signer.sign(etree.fromstring(xml.encode()), key=key, cert=cert)


def _response(innen: str, anfrage_id: str, status: str = "urn:oasis:names:tc:SAML:2.0:status:Success") -> str:
    return (
        f'<samlp:Response xmlns:samlp="{NS_P}" xmlns:saml="{NS_A}" ID="_r1" Version="2.0"'
        f' IssueInstant="{_t()}" Destination="{ACS}" InResponseTo="{anfrage_id}">'
        f'<saml:Issuer>{IDP}</saml:Issuer><samlp:Status><samlp:StatusCode Value="{status}"/></samlp:Status>'
        f"{innen}</samlp:Response>"
    )


def _b64(xml: str | bytes) -> str:
    return base64.b64encode(xml if isinstance(xml, bytes) else xml.encode()).decode()


def _signierte_antwort(anfrage_id: str, **x) -> str:
    a = etree.tostring(_signieren(_assertion(anfrage_id, **x), x.get("key", KEY), x.get("cert", CERT))).decode()
    return _b64(_response(a, anfrage_id))


CONF = {
    "aktiv": True,
    "art": "saml",
    "name": "Landes-IdP",
    "saml_sso_url": SSO,
    "saml_idp_entity_id": IDP,
    "saml_zertifikat": CERT.decode(),
    "claim_name": "uid",
    "claim_gruppen": "groups",
    "rollen": {"admin": ["orga-admin"], "editor": ["redaktion"], "view": []},
}
ENV = {"Authorization": "Basic " + base64.b64encode(b"admin:env-geheim").decode()}


@pytest.fixture()
def client(tmp_path: Path):
    basis = effective_settings(data_dir=str(tmp_path / "data"), auth_enabled=True, auth_pass="env-geheim")
    with TestClient(create_app(basis), base_url=BASIS) as c:
        r = c.put("/api/anmeldedienst", json=CONF, headers=ENV)
        assert r.status_code == 200, r.text
        yield c


def _start(c: TestClient) -> tuple[str, str]:
    """(state, ID der AuthnRequest) aus der Weiterleitung."""
    r = c.get("/api/anmeldung/start", follow_redirects=False)
    assert r.status_code == 303
    assert "SameSite=none" in r.headers["set-cookie"] and "Secure" in r.headers["set-cookie"]
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(r.headers["location"]).query))
    assert r.headers["location"].startswith(SSO + "?")
    xml = zlib.decompress(base64.b64decode(q["SAMLRequest"]), -15)
    anfrage = etree.fromstring(xml)
    assert anfrage.get("AssertionConsumerServiceURL") == ACS
    return q["RelayState"], anfrage.get("ID")


def _acs(c: TestClient, antwort: str, state: str):
    # vom Anmeldedienst: andere Herkunft, Formular-POST
    return c.post(
        "/api/anmeldung/saml",
        data={"SAMLResponse": antwort, "RelayState": state},
        headers={"Origin": "https://idp.example.org"},
        follow_redirects=False,
    )


def test_saml_anmeldung(client) -> None:
    state, aid = _start(client)
    r = _acs(client, _signierte_antwort(aid), state)
    assert r.status_code == 303 and r.headers["location"] == "/", r.headers.get("location")
    meta = client.get("/api/meta").json()
    assert meta["user"] == "erika" and meta["role"] == "admin"


def test_signierte_response_statt_assertion(client) -> None:
    state, aid = _start(client)
    signiert = _signieren(_response(_assertion(aid), aid))
    r = _acs(client, _b64(etree.tostring(signiert)), state)
    assert r.headers["location"] == "/"


def _abgelehnt(client, antwort_fn, code: str = "token") -> None:
    state, aid = _start(client)
    r = _acs(client, antwort_fn(aid), state)
    assert r.headers["location"] == f"/login?fehler={code}", r.headers["location"]
    client.cookies.clear()
    assert client.get("/api/meta").status_code == 401


@pytest.mark.parametrize(
    "aenderung",
    [
        {"key": KEY2, "cert": CERT2},  # anderer Schluessel
        {"issuer": "https://boese.example.org"},
        {"audience": "https://anderes-tool.example.org"},
        {"recipient": "https://anderes-tool.example.org/acs"},
        {"bis": -10},
        {"sc_bis": -10},
    ],
)
def test_ungueltige_assertion(client, aenderung) -> None:
    _abgelehnt(client, lambda aid: _signierte_antwort(aid, **aenderung))


def test_falsche_anfrage_id(client) -> None:
    _abgelehnt(client, lambda aid: _signierte_antwort("_fremd"))


def test_nachtraeglich_veraendert(client) -> None:
    def fn(aid):
        a = etree.tostring(_signieren(_assertion(aid, name="erika", gruppen=("redaktion",)))).decode()
        return _b64(_response(a.replace(">redaktion<", ">orga-admin<"), aid))

    _abgelehnt(client, fn)


def test_unsigniert(client) -> None:
    _abgelehnt(client, lambda aid: _b64(_response(_assertion(aid), aid)))


def test_signature_wrapping(client) -> None:
    """Signierte Assertion (Rolle editor) versteckt, daneben eine unsignierte fuer 'chef' als admin."""

    def fn(aid):
        echt = etree.tostring(_signieren(_assertion(aid, name="erika", gruppen=("redaktion",)))).decode()
        boese = _assertion(aid, name="chef", gruppen=("orga-admin",), aid="_boese")
        return _b64(_response(f"<samlp:Extensions>{echt}</samlp:Extensions>{boese}", aid))

    _abgelehnt(client, fn)


def test_wrapping_in_signierter_response_mit_zweiter_assertion(client) -> None:
    def fn(aid):
        signiert = etree.tostring(_signieren(_response(_assertion(aid), aid))).decode()
        boese = _assertion(aid, name="chef", aid="_boese")
        return _b64(signiert.replace("</samlp:Response>", boese + "</samlp:Response>"))

    _abgelehnt(client, fn)


def test_doctype_und_entitaeten(client) -> None:
    def fn(aid):
        return _b64(f'<!DOCTYPE r [<!ENTITY x SYSTEM "file:///etc/passwd">]>{_response("&x;", aid)}')

    _abgelehnt(client, fn)


def test_kein_erfolg_vom_dienst(client) -> None:
    _abgelehnt(
        client,
        lambda aid: _b64(_response("", aid, status="urn:oasis:names:tc:SAML:2.0:status:Requester")),
        "abgelehnt",
    )


def test_ohne_gruppe_kein_zugang(client) -> None:
    _abgelehnt(client, lambda aid: _signierte_antwort(aid, gruppen=("andere",)), "rolle")


def test_wiedereinspielen_und_fremder_browser(client, tmp_path) -> None:
    state, aid = _start(client)
    antwort = _signierte_antwort(aid)
    assert _acs(client, antwort, state).headers["location"] == "/"
    client.cookies.clear()
    client.cookies.set("orgtool_anmeldung", state, domain="orgtool.example.org", path="/api/anmeldung")
    assert _acs(client, antwort, state).headers["location"] == "/login?fehler=state"  # verbraucht
    # Antwort im Browser ohne state-Cookie (Login-CSRF): abgelehnt
    state2, aid2 = _start(client)
    client.cookies.clear()
    assert _acs(client, _signierte_antwort(aid2), state2).headers["location"] == "/login?fehler=state"


def test_metadaten_und_konfiguration(client) -> None:
    r = client.get("/api/anmeldung/saml/metadata")
    assert r.status_code == 200
    md = etree.fromstring(r.content)
    assert md.get("entityID") == SP
    acs = md.find(".//{urn:oasis:names:tc:SAML:2.0:metadata}AssertionConsumerService")
    assert acs.get("Location") == ACS
    r = client.put("/api/anmeldedienst", json={**CONF, "saml_zertifikat": "kein pem"}, headers=ENV)
    assert r.status_code == 422
    r = client.put("/api/anmeldedienst", json={**CONF, "saml_sso_url": "http://idp.example.org/sso"}, headers=ENV)
    assert r.status_code == 422


def test_oidc_state_gilt_nicht_fuer_saml(client) -> None:
    """Ein state aus einem OIDC-Ablauf laesst sich nicht als SAML-RelayState einloesen und umgekehrt."""
    state, _aid = _start(client)
    with pytest.raises(ad.DienstFehler):
        ad.rueckruf(
            ad.laden(Path(client.app.state.mandanten.fuer_host(None).settings.data_dir)),
            "standard",
            state,
            state,
            "c",
            None,
        )
