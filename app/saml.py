"""SAML 2.0 als Service Provider (D-103, Teil des Anmeldedienstes, app/anmeldedienst.py).

- AuthnRequest über HTTP-Redirect (unsigniert), Antwort über HTTP-POST an
  ``/api/anmeldung/saml`` (Assertion Consumer Service).
- Die Signatur prüft ``signxml`` mit dem hinterlegten Zertifikat des Anmeldedienstes. Gelesen wird
  danach **nur** aus dem Teil, den ``signxml`` als signiert zurückgibt. Das schützt gegen
  XML-Signature-Wrapping (eine zweite, unsignierte Assertion neben der signierten).
- Geprüft werden Status, Aussteller, Gültigkeit (``NotBefore``/``NotOnOrAfter``), Zielgruppe
  (``Audience`` = Entity-ID des Tools), Empfänger (``Recipient`` = Rückruf-Adresse) und
  ``InResponseTo`` (= ID der eigenen Anfrage, einmal nutzbar). Genau eine Assertion,
  verschlüsselte Assertions werden nicht unterstützt.
- Das XML wird ohne DTD, ohne Entitäten und ohne Netzzugriff gelesen.
"""

from __future__ import annotations

import base64
import secrets
import zlib
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode
from xml.sax.saxutils import escape, quoteattr

from lxml import etree

from .anmeldedienst import DienstFehler

NS = {
    "samlp": "urn:oasis:names:tc:SAML:2.0:protocol",
    "saml": "urn:oasis:names:tc:SAML:2.0:assertion",
    "ds": "http://www.w3.org/2000/09/xmldsig#",
}
ERFOLG = "urn:oasis:names:tc:SAML:2.0:status:Success"
BEARER = "urn:oasis:names:tc:SAML:2.0:cm:bearer"
MAX_ANTWORT = 256 * 1024
SPIELRAUM = timedelta(minutes=2)


def _zeit(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def anfrage_url(sso_url: str, sp_entity_id: str, acs_url: str, relay_state: str) -> tuple[str, str]:
    """(Weiterleitungsadresse, ID der Anfrage) fuer HTTP-Redirect."""
    anfrage_id = "_" + secrets.token_hex(16)
    xml = (
        f'<samlp:AuthnRequest xmlns:samlp="{NS["samlp"]}" xmlns:saml="{NS["saml"]}"'
        f' ID="{anfrage_id}" Version="2.0" IssueInstant="{_zeit(datetime.now(UTC))}"'
        f" Destination={quoteattr(sso_url)} AssertionConsumerServiceURL={quoteattr(acs_url)}"
        ' ProtocolBinding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST">'
        f"<saml:Issuer>{escape(sp_entity_id)}</saml:Issuer>"
        '<samlp:NameIDPolicy AllowCreate="true"/></samlp:AuthnRequest>'
    )
    komp = zlib.compressobj(9, zlib.DEFLATED, -15)
    roh = komp.compress(xml.encode()) + komp.flush()
    params = urlencode({"SAMLRequest": base64.b64encode(roh).decode(), "RelayState": relay_state})
    trenner = "&" if "?" in sso_url else "?"
    return sso_url + trenner + params, anfrage_id


def metadaten(sp_entity_id: str, acs_url: str) -> str:
    """Metadaten des Tools als Service Provider, zum Eintragen beim Anmeldedienst."""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<md:EntityDescriptor xmlns:md="urn:oasis:names:tc:SAML:2.0:metadata" entityID={quoteattr(sp_entity_id)}>'
        '<md:SPSSODescriptor AuthnRequestsSigned="false" WantAssertionsSigned="true"'
        ' protocolSupportEnumeration="urn:oasis:names:tc:SAML:2.0:protocol">'
        '<md:AssertionConsumerService Binding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST"'
        f' Location={quoteattr(acs_url)} index="0" isDefault="true"/>'
        "</md:SPSSODescriptor></md:EntityDescriptor>\n"
    )


def _parse(roh: bytes) -> Any:
    if b"<!DOCTYPE" in roh.upper() or b"<!ENTITY" in roh.upper():
        raise DienstFehler("SAML: DTD nicht erlaubt", "token")
    parser = etree.XMLParser(
        resolve_entities=False, no_network=True, dtd_validation=False, load_dtd=False, huge_tree=False
    )
    try:
        return etree.fromstring(roh, parser=parser)
    except etree.XMLSyntaxError as exc:
        raise DienstFehler("SAML: kein gueltiges XML", "token") from exc


def _zeitpunkt(wert: str | None) -> datetime | None:
    if not wert:
        return None
    try:
        return datetime.fromisoformat(wert.replace("Z", "+00:00"))
    except ValueError as exc:
        raise DienstFehler("SAML: ungueltige Zeitangabe", "token") from exc


def _verifizieren(element: Any, zertifikat: str) -> Any:
    from signxml import XMLVerifier
    from signxml.exceptions import InvalidInput, InvalidSignature

    try:
        ergebnis = XMLVerifier().verify(element, x509_cert=zertifikat)
    except (InvalidSignature, InvalidInput, ValueError) as exc:
        raise DienstFehler(f"SAML: Signatur ungueltig ({type(exc).__name__})", "token") from exc
    if isinstance(ergebnis, list):  # nur eine signierte Stelle erlaubt
        raise DienstFehler("SAML: mehrere Signaturen", "token")
    return ergebnis.signed_xml


def antwort_pruefen(
    b64: str, conf: dict[str, Any], sp_entity_id: str, acs_url: str, anfrage_id: str
) -> tuple[str, list[str]]:
    """(Benutzername, Gruppen) aus einer gueltigen, signierten Antwort, sonst DienstFehler."""
    if len(b64) > MAX_ANTWORT * 2:
        raise DienstFehler("SAML: Antwort zu gross", "token")
    try:
        roh = base64.b64decode(b64, validate=True)
    except ValueError as exc:
        raise DienstFehler("SAML: Antwort nicht lesbar", "token") from exc
    wurzel = _parse(roh)
    if wurzel.tag != f"{{{NS['samlp']}}}Response":
        raise DienstFehler("SAML: keine Response", "token")
    status = wurzel.find("samlp:Status/samlp:StatusCode", NS)
    if status is None or status.get("Value") != ERFOLG:
        raise DienstFehler("SAML: Anmeldedienst meldet keinen Erfolg", "abgelehnt")
    if wurzel.findall(".//saml:EncryptedAssertion", NS):
        raise DienstFehler("SAML: verschluesselte Assertions werden nicht unterstuetzt", "token")
    zert = conf["saml_zertifikat"]
    if wurzel.find("ds:Signature", NS) is not None:
        signiert = _verifizieren(wurzel, zert)
        assertions = signiert.findall("saml:Assertion", NS)
        if wurzel.get("Destination") not in (None, acs_url):
            raise DienstFehler("SAML: Destination stimmt nicht", "token")
    else:
        kandidaten = wurzel.findall("saml:Assertion", NS)
        if len(kandidaten) != 1:
            raise DienstFehler("SAML: genau eine Assertion erwartet", "token")
        assertions = [_verifizieren(kandidaten[0], zert)]
    if len(assertions) != 1 or wurzel.xpath("count(//saml:Assertion)", namespaces=NS) != 1:
        raise DienstFehler("SAML: genau eine Assertion erwartet", "token")
    return _assertion_pruefen(assertions[0], conf, sp_entity_id, acs_url, anfrage_id)


def _assertion_pruefen(
    a: Any, conf: dict[str, Any], sp_entity_id: str, acs_url: str, anfrage_id: str
) -> tuple[str, list[str]]:
    jetzt = datetime.now(UTC)
    if a.tag != f"{{{NS['saml']}}}Assertion":
        raise DienstFehler("SAML: keine Assertion signiert", "token")
    if (a.findtext("saml:Issuer", namespaces=NS) or "").strip() != conf["saml_idp_entity_id"]:
        raise DienstFehler("SAML: Aussteller stimmt nicht", "token")
    bed = a.find("saml:Conditions", NS)
    if bed is None:
        raise DienstFehler("SAML: Conditions fehlen", "token")
    vor, nach = _zeitpunkt(bed.get("NotBefore")), _zeitpunkt(bed.get("NotOnOrAfter"))
    if (vor and jetzt + SPIELRAUM < vor) or nach is None or jetzt - SPIELRAUM >= nach:
        raise DienstFehler("SAML: Assertion nicht (mehr) gueltig", "token")
    zielgruppen = [x.text.strip() for x in bed.findall("saml:AudienceRestriction/saml:Audience", NS) if x.text]
    if sp_entity_id not in zielgruppen:
        raise DienstFehler("SAML: Zielgruppe stimmt nicht", "token")
    ok = False
    for sc in a.findall("saml:Subject/saml:SubjectConfirmation", NS):
        d = sc.find("saml:SubjectConfirmationData", NS)
        if sc.get("Method") != BEARER or d is None:
            continue
        bis = _zeitpunkt(d.get("NotOnOrAfter"))
        if d.get("Recipient") == acs_url and d.get("InResponseTo") == anfrage_id and bis and jetzt - SPIELRAUM < bis:
            ok = True
    if not ok:
        raise DienstFehler("SAML: Empfaenger, Anfrage oder Gueltigkeit stimmt nicht", "token")
    if conf["claim_name"] == "NameID":
        name = (a.findtext("saml:Subject/saml:NameID", namespaces=NS) or "").strip()
    else:
        name = (_werte(a, conf["claim_name"]) or [""])[0]
    return name, _werte(a, conf["claim_gruppen"])


def _werte(a: Any, attribut: str) -> list[str]:
    out: list[str] = []
    for attr in a.findall("saml:AttributeStatement/saml:Attribute", NS):
        if attr.get("Name") == attribut or attr.get("FriendlyName") == attribut:
            out.extend((v.text or "").strip() for v in attr.findall("saml:AttributeValue", NS))
    return [v for v in out if v]
