"""Zwei-Faktor-Anmeldung mit Einmalcodes nach RFC 6238 (TOTP), D-104.

Kompatibel mit gängigen Authenticator-Apps: HMAC-SHA1, 6 Stellen, 30 Sekunden. Akzeptiert wird
der aktuelle Zeitschritt und je einer davor und danach (Uhrabweichung). Ein Code gilt nur einmal:
gespeichert wird der zuletzt benutzte Zeitschritt, ältere und gleiche werden abgelehnt.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote, urlencode

SCHRITT = 30
STELLEN = 6
FENSTER = 1


def neues_geheimnis() -> str:
    """160 Bit Zufall, Base32 ohne Auffuellung (wie Authenticator-Apps es erwarten)."""
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _schluessel(geheimnis: str) -> bytes:
    roh = geheimnis.replace(" ", "").upper()
    return base64.b32decode(roh + "=" * (-len(roh) % 8))


def code(geheimnis: str, schritt: int) -> str:
    """RFC 4226 HOTP fuer einen Zeitschritt."""
    digest = hmac.new(_schluessel(geheimnis), struct.pack(">Q", schritt), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    wert = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(wert % 10**STELLEN).zfill(STELLEN)


def pruefen(geheimnis: str, eingabe: str, letzter_schritt: int, jetzt: float | None = None) -> int | None:
    """Zeitschritt des passenden Codes oder None (falsch, abgelaufen, schon benutzt)."""
    eingabe = (eingabe or "").replace(" ", "")
    if len(eingabe) != STELLEN or not eingabe.isdigit():
        return None
    aktuell = int((time.time() if jetzt is None else jetzt) // SCHRITT)
    treffer = None
    for schritt in range(aktuell - FENSTER, aktuell + FENSTER + 1):
        # alle Schritte pruefen (konstante Arbeit), nur neuere als der letzte benutzte zaehlen
        if hmac.compare_digest(code(geheimnis, schritt), eingabe) and schritt > letzter_schritt:
            treffer = schritt
    return treffer


def uri(geheimnis: str, konto: str, aussteller: str) -> str:
    """otpauth-URI fuer die App (Konto und Aussteller erscheinen dort als Bezeichnung)."""
    label = quote(f"{aussteller}:{konto}", safe=":@")
    params = urlencode(
        {"secret": geheimnis, "issuer": aussteller, "algorithm": "SHA1", "digits": STELLEN, "period": SCHRITT}
    )
    return f"otpauth://totp/{label}?{params}"


def gruppiert(geheimnis: str) -> str:
    """Zum Abtippen in Vierergruppen."""
    return " ".join(geheimnis[i : i + 4] for i in range(0, len(geheimnis), 4))
