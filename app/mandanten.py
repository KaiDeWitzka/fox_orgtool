"""Mandanten: mehrere Behörden in einem Betrieb, strikt getrennt (D-98 Konzept, D-99 Kern).

Zwei Modi (``ORGT_MANDANTEN_MODUS``):

- ``einzeln`` (Standard): genau ein Mandant ``standard``, Daten direkt in ``ORGT_DATA_DIR`` wie
  bisher. Jede Adresse gehört zu diesem Mandanten.
- ``mehrere``: das Mandantenregister ``mandanten.json`` in ``ORGT_DATA_DIR`` ordnet Adressen
  (Host) einem Mandanten zu. Jeder Mandant hat ein eigenes Verzeichnis
  ``mandanten/<kennung>/`` mit eigener Datenbank, eigenen Uploads, Pseudonym-Zuordnungen,
  Branding und Benutzern. Es gibt keine gemeinsame Tabelle mit einer Mandantenspalte.

Der Mandant wird einmal je Anfrage aus dem ``Host``-Header ermittelt (Middleware in web.py) und
liegt danach in ``request.state.mandant``. ``X-Forwarded-Host`` zählt bewusst nicht: Der
Reverse-Proxy muss den ``Host`` unverändert weitergeben. Unbekannte und gesperrte Adressen
bekommen 404 ohne Hinweis, ob es den Mandanten gibt.

Das Register enthält keine Inhalte, nur Kennung, Adressen, Status und Zeitstempel.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import db
from .config import Settings, apply_stored_settings
from .logsetup import get_logger

log = get_logger("mandanten")

REGISTER_DATEI = "mandanten.json"
MANDANTEN_VERZEICHNIS = "mandanten"
STANDARD = "standard"  # Kennung des einzigen Mandanten im Modus "einzeln"
MODI = ("einzeln", "mehrere")
STATUS = ("aktiv", "gesperrt")

# Kleinbuchstaben, Ziffern, Bindestrich; 1-40 Zeichen; nicht mit Bindestrich beginnen/enden.
# Die Kennung wird Verzeichnisname - deshalb so eng (kein Punkt, kein Schraegstrich).
KENNUNG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?$")
# Hostname nach Normalisierung: DNS-Labels, keine IP-Literale mit Klammern, kein Port
HOST_RE = re.compile(r"^(?=.{1,253}$)[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*$")


class MandantFehler(ValueError):
    """Ungueltige Kennung, Adresse oder Registeraenderung (Meldung ist fuer die Kommandozeile)."""


def pruefe_kennung(kennung: str) -> str:
    if not KENNUNG_RE.fullmatch(kennung or ""):
        raise MandantFehler(
            f"ungueltige Kennung {kennung!r}: nur a-z, 0-9 und '-', 1-40 Zeichen, nicht mit '-' am Rand"
        )
    return kennung


def normalisiere_host(roh: str | None) -> str | None:
    """Host-Header -> Vergleichsform (klein, ohne Port, ohne abschliessenden Punkt) oder None.

    None heisst: unbrauchbar (leer, Leerzeichen, Komma, IP in Klammern, ungueltige Zeichen).
    Ein Port wird abgeschnitten, damit `a.example.org:8477` und `a.example.org` gleich sind."""
    if roh is None:
        return None
    host = roh.strip().lower()
    if not host or any(c in host for c in " \t,/\\@"):
        return None
    if host.startswith("["):
        return None  # IPv6-Literal: nie eine Mandantenadresse
    if host.count(":") == 1:
        host, port = host.split(":")
        if not port.isdigit():
            return None
    elif ":" in host:
        return None
    host = host.rstrip(".")
    return host if HOST_RE.fullmatch(host) else None


def pruefe_host(roh: str) -> str:
    host = normalisiere_host(roh)
    if host is None or ":" in roh.strip():
        raise MandantFehler(f"ungueltige Adresse {roh!r}: nur ein Hostname ohne Port, z. B. behoerde.example.org")
    return host


# --- Register ------------------------------------------------------------------------------------


def register_pfad(basis: str | Path) -> Path:
    return Path(basis) / REGISTER_DATEI


def mandant_verzeichnis(basis: str | Path, kennung: str) -> Path:
    """Verzeichnis eines Mandanten. Der Pfad entsteht nur aus einer geprueften Kennung."""
    return Path(basis) / MANDANTEN_VERZEICHNIS / pruefe_kennung(kennung)


def lade_register(basis: str | Path) -> dict[str, dict[str, Any]]:
    """Register lesen: {kennung: {"hosts": [...], "status": "aktiv", ...}}. Fehlt die Datei: leer.

    Ungueltige Eintraege (Kennung, Status, Adressen) werden verworfen und geloggt, damit ein
    Tippfehler im Register nie einen Mandanten unter falscher Adresse erreichbar macht."""
    p = register_pfad(basis)
    try:
        roh = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    eintraege = roh.get("mandanten", {}) if isinstance(roh, dict) else {}
    out: dict[str, dict[str, Any]] = {}
    gesehen: dict[str, str] = {}
    for kennung, rec in (eintraege if isinstance(eintraege, dict) else {}).items():
        if not isinstance(rec, dict) or not KENNUNG_RE.fullmatch(str(kennung)):
            log.warning("Register: ungueltiger Eintrag verworfen")
            continue
        status = rec.get("status", "aktiv")
        hosts_roh = rec.get("hosts", [])
        if status not in STATUS or not isinstance(hosts_roh, list):
            log.warning("Register: Eintrag %s verworfen (Status oder Adressen ungueltig)", kennung)
            continue
        hosts = []
        for h in hosts_roh:
            n = normalisiere_host(str(h))
            if n is None or n in gesehen:
                log.warning("Register: Adresse bei %s verworfen (ungueltig oder doppelt)", kennung)
                continue
            gesehen[n] = kennung
            hosts.append(n)
        out[kennung] = {**rec, "hosts": hosts, "status": status}
    return out


def speichere_register(basis: str | Path, register: dict[str, dict[str, Any]]) -> None:
    p = register_pfad(basis)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump({"mandanten": register}, fh, ensure_ascii=False, indent=1, sort_keys=True)
    tmp.replace(p)  # atomar
    p.chmod(0o600)


# --- Laufzeit ------------------------------------------------------------------------------------


@dataclass
class Mandant:
    kennung: str
    settings: Settings  # data_dir zeigt auf das Verzeichnis des Mandanten
    conn: sqlite3.Connection
    env_admin: bool  # darf der Admin aus ORGT_AUTH_USER/ORGT_AUTH_PASS sich anmelden? nur "einzeln"


class Mandanten:
    """Haelt das Register und die geoeffneten Mandanten eines Prozesses."""

    def __init__(self, basis: Settings) -> None:
        if basis.mandanten_modus not in MODI:
            raise MandantFehler(f"ORGT_MANDANTEN_MODUS muss einer von {MODI} sein")
        self.basis = basis
        self.mehrere = basis.mandanten_modus == "mehrere"
        if self.mehrere and not basis.auth_enabled:
            # ohne Anmeldung gaebe es keine Trennung der Konten - Start verweigern
            raise MandantFehler("ORGT_MANDANTEN_MODUS=mehrere verlangt ORGT_AUTH_ENABLED=true")
        self._lock = threading.Lock()
        self._offen: dict[str, Mandant] = {}
        self._register: dict[str, dict[str, Any]] = {}
        self._hosts: dict[str, str] = {}
        self._register_stand: tuple[int, int] | None = None
        Path(basis.data_dir).mkdir(parents=True, exist_ok=True)
        if not self.mehrere:
            self._offen[STANDARD] = self._oeffne_einzeln()

    # -- einzeln: bisheriges Verhalten, ein Mandant direkt im Datenverzeichnis --
    def _oeffne_einzeln(self) -> Mandant:
        conn = db.connect(self.basis.data_dir)
        settings = apply_stored_settings(conn, self.basis)
        return Mandant(STANDARD, settings, conn, env_admin=True)

    # -- mehrere --
    def _lade_register_wenn_geaendert(self) -> None:
        p = register_pfad(self.basis.data_dir)
        try:
            st = p.stat()
            # speichere_register ersetzt die Datei atomar: neue Inode bei jeder Aenderung, auch
            # wenn zwei Aenderungen in denselben Zeitstempel fallen
            stand: tuple[int, int] | None = (st.st_mtime_ns, st.st_ino)
        except FileNotFoundError:
            stand = None
        if stand == self._register_stand:
            return
        reg = lade_register(self.basis.data_dir)
        self._register = reg
        self._hosts = {h: k for k, rec in reg.items() for h in rec["hosts"]}
        self._register_stand = stand
        # gesperrte oder geloeschte Mandanten schliessen (keine offene Datenbank auf geloeschte Dateien)
        for kennung in [k for k in self._offen if reg.get(k, {}).get("status") != "aktiv"]:
            self._offen.pop(kennung).conn.close()

    def _oeffne(self, kennung: str) -> Mandant:
        verzeichnis = mandant_verzeichnis(self.basis.data_dir, kennung)
        verzeichnis.mkdir(parents=True, exist_ok=True, mode=0o700)
        conn = db.connect(verzeichnis)
        settings = apply_stored_settings(conn, self.basis.model_copy(update={"data_dir": str(verzeichnis)}))
        mandant = Mandant(kennung, settings, conn, env_admin=False)
        aufraeumen(mandant)
        return mandant

    def fuer_host(self, host_header: str | None) -> Mandant | None:
        """Mandant zur Adresse oder None (unbekannt, gesperrt, ungueltiger Header)."""
        if not self.mehrere:
            return self._offen[STANDARD]
        host = normalisiere_host(host_header)
        if host is None:
            return None
        with self._lock:
            self._lade_register_wenn_geaendert()
            kennung = self._hosts.get(host)
            if kennung is None or self._register[kennung]["status"] != "aktiv":
                return None
            mandant = self._offen.get(kennung)
            if mandant is None:
                mandant = self._oeffne(kennung)
                self._offen[kennung] = mandant
            return mandant

    def geoeffnete(self) -> list[Mandant]:
        with self._lock:
            return list(self._offen.values())

    def schliessen(self) -> None:
        with self._lock:
            for m in self._offen.values():
                m.conn.close()
            self._offen.clear()


def mandant_der_anfrage(request: Any) -> Mandant:
    """Mandant der Anfrage, gesetzt von der Middleware in web.py (D-99).

    Es gibt bewusst keinen Rueckfall auf einen App-weiten Zustand: Fehlt der Mandant, ist das ein
    Programmfehler, und die Anfrage scheitert, statt Daten eines anderen Mandanten zu zeigen."""
    mandant = getattr(request.state, "mandant", None)
    if not isinstance(mandant, Mandant):
        raise RuntimeError("Anfrage ohne Mandant")
    return mandant


def aufraeumen(mandant: Mandant) -> None:
    """Retention/Cap und Pseudonym-Pflege eines Mandanten (frueher im lifespan, W10/R9, R11)."""
    from . import api, pseudonym

    api.cleanup_storage_conn(mandant.conn, mandant.settings)
    pseudonym.repair_mapping_permissions(mandant.settings.data_dir)
    verwaist = pseudonym.cleanup_orphan_mappings(
        mandant.settings.data_dir, {r["uuid"] for r in db.list_documents(mandant.conn)}
    )
    if verwaist:
        log.info("Verwaiste Pseudonym-Mappings entfernt (%s): %d", mandant.kennung, len(verwaist))


# --- Betreiber-Kommandozeile (python -m app mandant ...) -----------------------------------------

# Was im Modus "einzeln" direkt im Datenverzeichnis liegt und bei "uebernehmen" umzieht
EINZEL_EINTRAEGE = (
    "orgtool.db",
    "orgtool.db-wal",
    "orgtool.db-shm",
    "orgtool.db-journal",
    "uploads",
    "pseudonym",
    "branding",
    "users.json",
    "initial-admin-password.txt",
)


def _pruefe_neu(register: dict[str, dict[str, Any]], kennung: str, hosts: list[str]) -> list[str]:
    pruefe_kennung(kennung)
    if kennung in register:
        raise MandantFehler(f"Mandant {kennung!r} gibt es schon")
    if not hosts:
        raise MandantFehler("mindestens eine Adresse (--host) angeben")
    belegt = {h: k for k, rec in register.items() for h in rec["hosts"]}
    norm = []
    for h in hosts:
        n = pruefe_host(h)
        if n in belegt or n in norm:
            raise MandantFehler(f"Adresse {n} ist schon vergeben")
        norm.append(n)
    return norm


def _eintragen(basis: str | Path, register: dict[str, dict[str, Any]], kennung: str, hosts: list[str]) -> Path:
    from .db import utcnow

    verzeichnis = mandant_verzeichnis(basis, kennung)
    verzeichnis.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    verzeichnis.mkdir(mode=0o700, exist_ok=True)
    verzeichnis.chmod(0o700)
    register[kennung] = {"hosts": hosts, "status": "aktiv", "angelegt": utcnow()}
    speichere_register(basis, register)
    return verzeichnis


EINRICHTUNG_DATEI = "einrichtung.json"
EINRICHTUNG_STUNDEN = 72


def anlegen(basis: Settings, kennung: str, hosts: list[str]) -> str:
    """Neuen Mandanten anlegen. Der erste Administrator (ORGT_AUTH_USER) hat noch kein Passwort;
    er setzt es ueber den Einmal-Link, den diese Funktion zurueckgibt (einladen)."""
    register = lade_register(basis.data_dir)
    norm = _pruefe_neu(register, kennung, hosts)
    verzeichnis = mandant_verzeichnis(basis.data_dir, kennung)
    if verzeichnis.exists() and any(verzeichnis.iterdir()):
        raise MandantFehler(f"Verzeichnis {verzeichnis} ist nicht leer")
    _eintragen(basis.data_dir, register, kennung, norm)
    return einladen(basis, kennung, basis.auth_user)


def einladen(basis: Settings, kennung: str, benutzer: str) -> str:
    """Einmal-Link fuer einen Administrator: legt das Konto ohne Passwort an (falls noch nicht
    vorhanden) und speichert nur den Hash des Links, gueltig 72 Stunden, ein Link je Mandant.
    Ein frueherer, noch nicht eingeloester Link wird damit ungueltig."""
    import hashlib
    import secrets
    from datetime import UTC, datetime, timedelta

    from .users import USERNAME_RE, load_users, save_users

    register = lade_register(basis.data_dir)
    rec = register.get(pruefe_kennung(kennung))
    if rec is None:
        raise MandantFehler(f"Mandant {kennung!r} gibt es nicht")
    if not rec["hosts"]:
        raise MandantFehler(f"Mandant {kennung!r} hat keine Adresse")
    if not USERNAME_RE.fullmatch(benutzer):
        raise MandantFehler(f"ungueltiger Benutzername {benutzer!r}")
    verzeichnis = mandant_verzeichnis(basis.data_dir, kennung)
    users = load_users(verzeichnis)
    if benutzer not in users:
        users[benutzer] = {"salt": "", "hash": "", "role": "admin"}  # ohne Passwort: Anmeldung unmoeglich
        save_users(verzeichnis, users)
    elif users[benutzer]["role"] != "admin":
        raise MandantFehler(f"{benutzer!r} ist kein Administrator")
    token = secrets.token_urlsafe(32)
    bis = datetime.now(UTC) + timedelta(hours=EINRICHTUNG_STUNDEN)
    daten = {
        "benutzer": benutzer,
        "hash": hashlib.sha256(token.encode()).hexdigest(),
        "gueltig_bis": bis.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    pfad = verzeichnis / EINRICHTUNG_DATEI
    fd = os.open(pfad, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(daten, fh)
    return f"https://{rec['hosts'][0]}/einrichten#{token}"


def einrichtung_einloesen(data_dir: str | Path, token: str, passwort: str) -> str | None:
    """Einmal-Link einloesen: Passwort setzen, Link loeschen. Rueckgabe: Benutzer oder None
    (unbekannt, abgelaufen, schon benutzt). Vergleich in konstanter Zeit."""
    import hashlib
    import hmac
    from datetime import UTC, datetime

    from .users import hash_password, load_users, save_users

    pfad = Path(data_dir) / EINRICHTUNG_DATEI
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
    except FileNotFoundError, ValueError:
        return None
    soll = str(daten.get("hash", ""))
    ist = hashlib.sha256(token.encode()).hexdigest()
    if not soll or not hmac.compare_digest(soll, ist):
        return None
    if str(daten.get("gueltig_bis", "")) < datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"):
        pfad.unlink(missing_ok=True)
        return None
    benutzer = str(daten.get("benutzer", ""))
    users = load_users(data_dir)
    if benutzer not in users:
        return None
    salt, digest = hash_password(passwort)
    users[benutzer] = {**users[benutzer], "salt": salt, "hash": digest}
    save_users(data_dir, users)
    pfad.unlink(missing_ok=True)
    return benutzer


def adressen_setzen(basis: Settings, kennung: str, hosts: list[str]) -> list[str]:
    register = lade_register(basis.data_dir)
    if pruefe_kennung(kennung) not in register:
        raise MandantFehler(f"Mandant {kennung!r} gibt es nicht")
    ohne = {k: v for k, v in register.items() if k != kennung}
    _pruefe_neu(ohne, kennung, hosts)
    norm = [pruefe_host(h) for h in hosts]
    register[kennung]["hosts"] = norm
    speichere_register(basis.data_dir, register)
    return norm


def loeschen(basis: Settings, kennung: str) -> int:
    """Mandanten mit allen Daten loeschen (Verzeichnis und Registereintrag). Nur fuer gesperrte
    Mandanten, damit nicht waehrend der Nutzung geloescht wird. Rueckgabe: Anzahl geloeschter Dateien."""
    import shutil

    register = lade_register(basis.data_dir)
    rec = register.get(pruefe_kennung(kennung))
    if rec is None:
        raise MandantFehler(f"Mandant {kennung!r} gibt es nicht")
    if rec["status"] != "gesperrt":
        raise MandantFehler(f"Mandant {kennung!r} erst sperren, dann loeschen")
    verzeichnis = mandant_verzeichnis(basis.data_dir, kennung)
    anzahl = sum(1 for p in verzeichnis.rglob("*") if p.is_file()) if verzeichnis.exists() else 0
    del register[kennung]
    speichere_register(basis.data_dir, register)  # zuerst austragen: Adresse sofort 404
    if verzeichnis.exists():
        shutil.rmtree(verzeichnis)
    return anzahl


def uebernehmen(basis: Settings, kennung: str, hosts: list[str]) -> list[str]:
    """Daten aus dem Modus "einzeln" (direkt im Datenverzeichnis) als Mandanten uebernehmen.
    Nur bei gestopptem Container. Rueckgabe: verschobene Eintraege."""
    register = lade_register(basis.data_dir)
    norm = _pruefe_neu(register, kennung, hosts)
    quelle = Path(basis.data_dir)
    vorhanden = [n for n in EINZEL_EINTRAEGE if (quelle / n).exists()]
    if "orgtool.db" not in vorhanden:
        raise MandantFehler(f"in {quelle} liegen keine Daten aus dem Modus einzeln (orgtool.db fehlt)")
    verzeichnis = mandant_verzeichnis(basis.data_dir, kennung)
    if verzeichnis.exists() and any(verzeichnis.iterdir()):
        raise MandantFehler(f"Verzeichnis {verzeichnis} ist nicht leer")
    ziel = _eintragen(basis.data_dir, register, kennung, norm)
    for name in vorhanden:
        os.replace(quelle / name, ziel / name)  # gleiches Dateisystem: atomar, kein Kopieren
    return vorhanden


def status_setzen(basis: Settings, kennung: str, status: str) -> None:
    if status not in STATUS:
        raise MandantFehler(f"Status muss einer von {STATUS} sein")
    register = lade_register(basis.data_dir)
    if pruefe_kennung(kennung) not in register:
        raise MandantFehler(f"Mandant {kennung!r} gibt es nicht")
    register[kennung]["status"] = status
    speichere_register(basis.data_dir, register)


def _parser(basis: Settings) -> Any:
    import argparse

    p = argparse.ArgumentParser(prog="python -m app mandant", description="Mandanten verwalten (Betreiber)")
    sub = p.add_subparsers(dest="befehl", required=True)
    sub.add_parser("liste", help="Mandanten mit Status und Adressen")
    for name, hilfe in (
        ("anlegen", "neuen Mandanten anlegen, Einmal-Link fuer den ersten Administrator"),
        ("uebernehmen", "Daten aus dem Modus einzeln als Mandanten uebernehmen (Container gestoppt)"),
        ("adressen", "Adressen eines Mandanten ersetzen"),
    ):
        sp = sub.add_parser(name, help=hilfe)
        sp.add_argument("kennung")
        sp.add_argument("--host", action="append", default=[], required=True, help="Adresse, mehrfach moeglich")
    for name in ("sperren", "entsperren"):
        sub.add_parser(name).add_argument("kennung")
    sp = sub.add_parser("einladen", help="neuer Einmal-Link fuer einen Administrator (72 Stunden)")
    sp.add_argument("kennung")
    sp.add_argument("--benutzer", default=basis.auth_user)
    sp = sub.add_parser("loeschen", help="gesperrten Mandanten mit allen Daten loeschen")
    sp.add_argument("kennung")
    sp.add_argument("--bestaetigen", required=True, help="die Kennung noch einmal")
    sp = sub.add_parser("protokoll", help="Betreiberprotokoll anzeigen")
    sp.add_argument("--pruefen", action="store_true", help="nur die Hash-Kette pruefen")
    return p


def _cli_protokoll(basis: Settings, nur_pruefen: bool) -> int:
    from . import protokoll

    pfad = protokoll.betreiber_pfad(basis.data_dir)
    ok, anzahl, fehler = protokoll.pruefen(pfad)
    if not nur_pruefen:
        for e in protokoll.lesen(pfad):
            rest = {k: v for k, v in e.items() if k not in ("zeit", "aktion", "mandant", "hash", "vorher")}
            print(f"{e.get('zeit')}\t{e.get('aktion')}\t{e.get('mandant')}\t{json.dumps(rest, ensure_ascii=False)}")
    print(f"{anzahl} Eintraege, Hash-Kette " + ("unversehrt" if ok else f"gebrochen ab Zeile {fehler}"))
    return 0 if ok else 1


def cli(argv: list[str], basis: Settings) -> int:
    """Betreiber-Kommandozeile. Jede Aktion landet im Betreiberprotokoll (Hash-Kette)."""
    import sys

    from . import protokoll

    args = _parser(basis).parse_args(argv)
    kennung = getattr(args, "kennung", "")
    try:
        if not basis.mandanten_modus == "mehrere" and args.befehl not in ("liste", "protokoll", "uebernehmen"):
            raise MandantFehler("nur mit ORGT_MANDANTEN_MODUS=mehrere")
        if args.befehl == "liste":
            for k, rec in sorted(lade_register(basis.data_dir).items()):
                print(f"{k}\t{rec['status']}\t{', '.join(rec['hosts'])}")
            return 0
        if args.befehl == "protokoll":
            return _cli_protokoll(basis, args.pruefen)
        if args.befehl == "anlegen":
            link = anlegen(basis, kennung, args.host)
            protokoll.betreiber(
                basis.data_dir, "anlegen", kennung, hosts=lade_register(basis.data_dir)[kennung]["hosts"]
            )
            print(f"Mandant {kennung} angelegt.")
            print(f"Einmal-Link fuer {basis.auth_user} (72 Stunden, einmal nutzbar), nur an die Behoerde geben:")
            print(link)
        elif args.befehl == "einladen":
            link = einladen(basis, kennung, args.benutzer)
            protokoll.betreiber(basis.data_dir, "einladen", kennung, benutzer=args.benutzer)
            print(f"Einmal-Link fuer {args.benutzer} (72 Stunden, einmal nutzbar), nur an die Behoerde geben:")
            print(link)
        elif args.befehl == "uebernehmen":
            verschoben = uebernehmen(basis, kennung, args.host)
            protokoll.betreiber(basis.data_dir, "uebernehmen", kennung, eintraege=verschoben)
            print(f"Mandant {kennung} angelegt, uebernommen: {', '.join(verschoben)}")
        elif args.befehl == "adressen":
            hosts = adressen_setzen(basis, kennung, args.host)
            protokoll.betreiber(basis.data_dir, "adressen", kennung, hosts=hosts)
            print(f"Mandant {kennung}: {', '.join(hosts)}")
        elif args.befehl == "loeschen":
            if args.bestaetigen != kennung:
                raise MandantFehler("--bestaetigen muss die Kennung wiederholen")
            anzahl = loeschen(basis, kennung)
            protokoll.betreiber(basis.data_dir, "loeschen", kennung, dateien=anzahl)
            print(f"Mandant {kennung} geloescht ({anzahl} Dateien).")
        else:
            status = "gesperrt" if args.befehl == "sperren" else "aktiv"
            status_setzen(basis, kennung, status)
            protokoll.betreiber(basis.data_dir, args.befehl, kennung)
            print(f"Mandant {kennung}: {status}")
    except MandantFehler as exc:
        print(f"Fehler: {exc}", file=sys.stderr)
        return 2
    log.info("Betreiber: mandant %s %s", args.befehl, kennung)
    return 0
