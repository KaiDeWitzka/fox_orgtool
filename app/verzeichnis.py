"""Anmeldung gegen den Verzeichnisdienst der Behörde: Active Directory / LDAP (D-103, Konzept
docs/10-mandantenfaehigkeit.md, Abschnitt 8).

Je Mandant eine Konfiguration ``verzeichnis.json`` (0600). Ablauf bei der Anmeldung über das
normale Anmeldeformular, wenn kein lokales Konto passt:

1. Mit dem Dienstkonto (nur Leserechte) verbinden, nur verschlüsselt: LDAPS oder StartTLS, das
   Zertifikat wird geprüft.
2. Den Benutzer mit dem konfigurierten Filter suchen; der Name wird für LDAP-Filter maskiert
   (gegen Filter-Injection). Genau ein Treffer, sonst keine Anmeldung.
3. Als dieser Benutzer mit seinem Passwort binden. Ein leeres Passwort wird vorher abgelehnt,
   weil viele Server sonst eine anonyme Bindung als Erfolg melden.
4. Gruppen (``memberOf``) auf Rollen abbilden; eine Gruppe darf als vollständiger DN oder nur mit
   ihrem CN eingetragen werden.

Das Passwort geht hier durch den Server des Tools (anders als bei OpenID Connect). Im Modus
``mehrere`` nur gegen Hosts, die der Betreiber freigegeben hat (wie beim Anmeldedienst).
"""

from __future__ import annotations

import json
import os
import re
import ssl
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from .anmeldedienst import NAME_RE, ROLLEN, DienstFehler, rolle_aus_gruppen
from .logsetup import get_logger

log = get_logger("verzeichnis")

DATEI = "verzeichnis.json"
ATTR_RE = re.compile(r"^[A-Za-z][A-Za-z0-9-]{0,63}$")
TIMEOUT = 10

STANDARD: dict[str, Any] = {
    "aktiv": False,
    "url": "",
    "starttls": False,
    "bind_dn": "",
    "bind_passwort": "",
    "basis_dn": "",
    "filter": "(sAMAccountName={name})",
    "attr_name": "sAMAccountName",
    "attr_gruppen": "memberOf",
    "rollen": {"admin": [], "editor": [], "view": []},
}


def pfad(data_dir: str | Path) -> Path:
    return Path(data_dir) / DATEI


def laden(data_dir: str | Path) -> dict[str, Any]:
    try:
        roh = json.loads(pfad(data_dir).read_text(encoding="utf-8"))
    except FileNotFoundError, ValueError:
        return dict(STANDARD)
    return {**STANDARD, **(roh if isinstance(roh, dict) else {})}


def speichern(data_dir: str | Path, conf: dict[str, Any]) -> None:
    p = pfad(data_dir)
    tmp = p.with_name(p.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(conf, fh, ensure_ascii=False, indent=1, sort_keys=True)
    tmp.replace(p)
    p.chmod(0o600)


def oeffentlich(conf: dict[str, Any]) -> dict[str, Any]:
    out = {k: v for k, v in conf.items() if k != "bind_passwort"}
    out["bind_passwort"] = {"configured": bool(conf.get("bind_passwort"))}
    return out


def _ziel(url: str, starttls: bool, erlaubt: list[str] | None) -> tuple[str, int, bool]:
    """(Host, Port, LDAPS?) aus der URL; nur ldaps:// oder ldap:// mit StartTLS."""
    teile = urlsplit(url)
    if teile.scheme not in ("ldaps", "ldap") or not teile.hostname or teile.path not in ("", "/"):
        raise DienstFehler("url: ldaps://host[:port] oder ldap://host[:port] mit StartTLS")
    if teile.scheme == "ldap" and not starttls:
        raise DienstFehler("url: ldap:// nur mit StartTLS (unverschluesselt nicht erlaubt)")
    host = teile.hostname.lower()
    if erlaubt is not None and host not in erlaubt:
        raise DienstFehler(f"url: Adresse {host} ist fuer diesen Mandanten nicht freigegeben (Betreiber)")
    port = teile.port or (636 if teile.scheme == "ldaps" else 389)
    return host, port, teile.scheme == "ldaps"


def _pruefe_felder(conf: dict[str, Any]) -> None:
    for k in ("aktiv", "starttls"):
        if not isinstance(conf[k], bool):
            raise DienstFehler(f"{k}: true oder false")
    for k in ("url", "bind_dn", "bind_passwort", "basis_dn", "filter"):
        if not isinstance(conf[k], str) or len(conf[k]) > 500:
            raise DienstFehler(f"{k}: Text bis 500 Zeichen")
    for k in ("attr_name", "attr_gruppen"):
        if not isinstance(conf[k], str) or not ATTR_RE.fullmatch(conf[k]):
            raise DienstFehler(f"{k}: LDAP-Attributname")
    f = conf["filter"]
    if f.count("{name}") != 1 or not (f.startswith("(") and f.endswith(")")) or f.count("{") != 1:
        raise DienstFehler("filter: in Klammern und mit genau einmal {name}, z. B. (sAMAccountName={name})")


def pruefen(neu: dict[str, Any], alt: dict[str, Any], erlaubt: list[str] | None) -> dict[str, Any]:
    """Eingabe pruefen; ``bind_passwort`` fehlt/None = unveraendert, "" = loeschen."""
    from .anmeldedienst import _pruefe_rollen

    if not isinstance(neu, dict):
        raise DienstFehler("JSON-Objekt erwartet")
    unbekannt = set(neu) - set(STANDARD)
    if unbekannt:
        raise DienstFehler(f"unbekannte Felder: {sorted(unbekannt)}")
    conf = {**alt, **{k: v for k, v in neu.items() if k != "bind_passwort"}}
    if "bind_passwort" in neu and neu["bind_passwort"] is not None:
        conf["bind_passwort"] = neu["bind_passwort"]
    _pruefe_felder(conf)
    conf["rollen"] = _pruefe_rollen(conf["rollen"])
    if conf["url"]:
        _ziel(conf["url"], conf["starttls"], erlaubt)
    if conf["aktiv"]:
        for k in ("url", "bind_dn", "bind_passwort", "basis_dn"):
            if not conf[k]:
                raise DienstFehler(f"{k} fehlt")
        if not any(conf["rollen"][r] for r in ROLLEN):
            raise DienstFehler("mindestens eine Gruppe einer Rolle zuordnen")
    return conf


# --- Verbindung (in Tests ersetzt) ----------------------------------------------------------------


def _verbindung(conf: dict[str, Any], user: str, passwort: str, erlaubt: list[str] | None) -> Any:
    """Gebundene, verschluesselte Verbindung oder DienstFehler. Zertifikat wird immer geprueft."""
    import ldap3

    host, port, ldaps = _ziel(conf["url"], conf["starttls"], erlaubt)
    tls = ldap3.Tls(validate=ssl.CERT_REQUIRED, version=ssl.PROTOCOL_TLS_CLIENT)
    server = ldap3.Server(host, port=port, use_ssl=ldaps, tls=tls, get_info=ldap3.NONE, connect_timeout=TIMEOUT)
    conn = ldap3.Connection(server, user=user, password=passwort, receive_timeout=TIMEOUT, raise_exceptions=False)
    try:
        conn.open()
        if conf["starttls"] and not ldaps and not conn.start_tls():
            raise DienstFehler("StartTLS fehlgeschlagen", "verzeichnis")
        if not conn.bind():
            return None
    except ldap3.core.exceptions.LDAPException as exc:
        raise DienstFehler(f"Verzeichnis nicht erreichbar: {type(exc).__name__}", "verzeichnis") from exc
    return conn


def _gruppen(werte: Any) -> list[str]:
    """memberOf-Werte als DN und zusaetzlich als CN (cn=Redaktion,ou=... -> Redaktion)."""
    out: list[str] = []
    for w in werte if isinstance(werte, list) else [werte] if werte else []:
        dn = str(w)
        out.append(dn)
        erster = dn.split(",", 1)[0]
        if erster.lower().startswith("cn="):
            out.append(erster[3:])
    return out


def anmelden(conf: dict[str, Any], name: str, passwort: str, erlaubt: list[str] | None) -> tuple[str, str]:
    """(Benutzername, Rolle) oder DienstFehler (code "verzeichnis", "passwort" oder "rolle")."""
    from ldap3.utils.conv import escape_filter_chars

    if not conf.get("aktiv"):
        raise DienstFehler("kein Verzeichnis eingerichtet", "aus")
    if not passwort or not NAME_RE.fullmatch(name):
        raise DienstFehler("Name oder Passwort ungueltig", "passwort")  # leeres Passwort = anonym
    dienst = _verbindung(conf, conf["bind_dn"], conf["bind_passwort"], erlaubt)
    if dienst is None:
        raise DienstFehler("Dienstkonto: Anmeldung am Verzeichnis fehlgeschlagen", "verzeichnis")
    try:
        filt = conf["filter"].replace("{name}", escape_filter_chars(name))
        dienst.search(conf["basis_dn"], filt, attributes=[conf["attr_name"], conf["attr_gruppen"]], size_limit=2)
        treffer = [e for e in dienst.response or [] if e.get("type") == "searchResEntry"]
    finally:
        dienst.unbind()
    if len(treffer) != 1:
        raise DienstFehler("Benutzer nicht eindeutig gefunden", "passwort")
    eintrag = treffer[0]
    benutzer = _verbindung(conf, eintrag["dn"], passwort, erlaubt)
    if benutzer is None:
        raise DienstFehler("Passwort falsch", "passwort")
    benutzer.unbind()
    attrs = eintrag.get("attributes", {})
    wert = attrs.get(conf["attr_name"])
    gefunden = str(wert[0] if isinstance(wert, list) and wert else wert or "")
    if not NAME_RE.fullmatch(gefunden):
        raise DienstFehler("Benutzername im Verzeichnis ungueltig", "passwort")
    rolle = rolle_aus_gruppen(_rollen_klein(conf), [g.lower() for g in _gruppen(attrs.get(conf["attr_gruppen"]))])
    if rolle is None:
        raise DienstFehler("keine Gruppe mit Zugang", "rolle")
    return gefunden, rolle


def _rollen_klein(conf: dict[str, Any]) -> dict[str, Any]:
    """Gruppen ohne Unterscheidung von Gross- und Kleinschreibung vergleichen (DNs in AD)."""
    return {"rollen": {r: [g.lower() for g in conf["rollen"].get(r, [])] for r in ROLLEN}}
