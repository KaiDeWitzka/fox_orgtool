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
import time
from dataclasses import dataclass, field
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


# D-115: Anzeigename nach aussen. Die Kennung bleibt die feste ID (Ordner, Sicherung, Protokoll);
# der Name darf Grossbuchstaben, Leerzeichen und Umlaute haben und aendert sich nach einer Wahl.
NAME_MAX = 120


def pruefe_name(name: str) -> str:
    """Anzeigename: 1 bis 120 Zeichen, ohne Steuer- und unsichtbare Formatzeichen."""
    import unicodedata

    n = (name or "").strip()
    if not n or len(n) > NAME_MAX:
        raise MandantFehler(f"Anzeigename muss 1 bis {NAME_MAX} Zeichen haben")
    if any(unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp") for c in n):
        raise MandantFehler("Anzeigename ohne Zeilenumbrueche, Steuer- oder unsichtbare Zeichen")
    return n


def anzeigename(kennung: str, rec: dict[str, Any]) -> str:
    """Name fuer die Oberflaeche; ohne eigenen Namen die Kennung."""
    name = rec.get("name")
    return name if isinstance(name, str) and name else kennung


def _pruefe_name_frei(register: dict[str, dict[str, Any]], name: str, ausser: str | None = None) -> None:
    """Ein Anzeigename nur einmal, gross/klein egal (sonst zwei \"BMDS\" in der Liste)."""
    for k, rec in register.items():
        if k != ausser and anzeigename(k, rec).casefold() == name.casefold():
            raise MandantFehler(f"Anzeigename {name!r} hat schon Mandant {k}")


def neue_kennung() -> str:
    """Feste ID fuer einen neuen Mandanten, wenn der Betreiber keine Kennung vorgibt (UUID)."""
    import uuid

    return str(uuid.uuid4())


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
        eintrag = {**rec, "hosts": hosts, "status": status}
        if "name" in eintrag:
            try:
                eintrag["name"] = pruefe_name(str(eintrag["name"]))
            except MandantFehler:
                log.warning("Register: Anzeigename bei %s verworfen (ungueltig)", kennung)
                eintrag.pop("name")
        out[kennung] = eintrag
    return out


# --- Limits des Betreibers (D-101) ---------------------------------------------------------------

# Schluessel -> Einstellung, die der Mandant hoechstens setzen darf (None: eigene Pruefung)
LIMITS: dict[str, str | None] = {
    "max_documents": "max_documents",  # Hoechstzahl der Staende im Verlauf
    "max_upload_mb": "max_upload_mb",  # Groesse je Datei
    "speicher_mb": None,  # Speicherplatz aller Dateien des Mandanten
    "anfragen_pro_minute": None,  # API-Anfragen je Minute, alle Benutzer des Mandanten zusammen
}


def pruefe_limits(roh: Any) -> dict[str, int]:
    """Nur bekannte Schluessel mit positiven Ganzzahlen; alles andere wird verworfen."""
    out: dict[str, int] = {}
    if isinstance(roh, dict):
        for k, v in roh.items():
            if k in LIMITS and isinstance(v, int) and not isinstance(v, bool) and v > 0:
                out[k] = v
    return out


def lade_standard_limits(basis: str | Path) -> dict[str, int]:
    try:
        roh = json.loads(register_pfad(basis).read_text(encoding="utf-8"))
    except FileNotFoundError, ValueError:
        return {}
    return pruefe_limits(roh.get("standard_limits")) if isinstance(roh, dict) else {}


def wirksame_limits(basis: str | Path, rec: dict[str, Any], standard: dict[str, int] | None = None) -> dict[str, int]:
    """Limits eines Mandanten: eigene vor den Standard-Limits des Betreibers."""
    std = lade_standard_limits(basis) if standard is None else standard
    return {**std, **pruefe_limits(rec.get("limits"))}


def speichere_register(
    basis: str | Path, register: dict[str, dict[str, Any]], standard_limits: dict[str, int] | None = None
) -> None:
    p = register_pfad(basis)
    p.parent.mkdir(parents=True, exist_ok=True)
    std = lade_standard_limits(basis) if standard_limits is None else standard_limits
    tmp = p.with_name(p.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump({"mandanten": register, "standard_limits": std}, fh, ensure_ascii=False, indent=1, sort_keys=True)
    tmp.replace(p)  # atomar
    p.chmod(0o600)


# --- Laufzeit ------------------------------------------------------------------------------------


@dataclass
class Mandant:
    kennung: str
    settings: Settings  # data_dir zeigt auf das Verzeichnis des Mandanten
    conn: sqlite3.Connection
    env_admin: bool  # darf der Admin aus ORGT_AUTH_USER/ORGT_AUTH_PASS sich anmelden? nur "einzeln"
    limits: dict[str, int] = field(default_factory=dict)  # Obergrenzen des Betreibers (D-101)
    # Identitaet des Registereintrags: (instanz, generation). Aendert sie sich (geloescht und neu
    # angelegt, wiederhergestellt), wird die Datenbank neu geoeffnet statt die alte weiterzunutzen.
    stand: tuple[str, int] = ("", 0)
    # Adressen, die der Betreiber fuer den Anmeldedienst freigegeben hat (D-102); None = Modus einzeln,
    # dort entscheidet der Administrator selbst
    dienst_hosts: list[str] | None = None
    # D-115: Anzeigename (Oberflaeche); Modus einzeln und ohne eigenen Namen: die Kennung
    name: str = ""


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
        self._anfragen: dict[str, tuple[int, int]] = {}  # kennung -> (Minutenfenster, Anzahl)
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
        standard = lade_standard_limits(self.basis.data_dir)
        for kennung in list(self._offen):
            rec = reg.get(kennung)
            m = self._offen[kennung]
            if rec is None or rec["status"] != "aktiv" or _identitaet(rec) != m.stand:
                # gesperrt, geloescht, neu angelegt oder wiederhergestellt: Datenbank schliessen,
                # beim naechsten Zugriff frisch oeffnen (nie auf geloeschte oder ersetzte Dateien schreiben)
                self._offen.pop(kennung).conn.close()
            else:
                m.limits = wirksame_limits(self.basis.data_dir, rec, standard)
                m.dienst_hosts = _dienst_hosts(rec)
                m.name = anzeigename(kennung, rec)  # Umbenennen wirkt ohne Neustart
                m.settings = _mit_limits(m.conn, self._basis_fuer(m.settings.data_dir), m.limits)

    def _oeffne(self, kennung: str) -> Mandant:
        verzeichnis = mandant_verzeichnis(self.basis.data_dir, kennung)
        verzeichnis.mkdir(parents=True, exist_ok=True, mode=0o700)
        conn = db.connect(verzeichnis)
        rec = self._register[kennung]
        limits = wirksame_limits(self.basis.data_dir, rec)
        settings = _mit_limits(conn, self._basis_fuer(str(verzeichnis)), limits)
        mandant = Mandant(
            kennung,
            settings,
            conn,
            env_admin=False,
            limits=limits,
            stand=_identitaet(rec),
            dienst_hosts=_dienst_hosts(rec),
            name=anzeigename(kennung, rec),
        )
        aufraeumen(mandant)
        return mandant

    def _basis_fuer(self, data_dir: str) -> Settings:
        return self.basis.model_copy(update={"data_dir": data_dir})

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

    def anfrage_zulassen(self, mandant: Mandant, jetzt: float | None = None) -> int | None:
        """D-101: Anfragen je Minute und Mandant (alle Benutzer zusammen). None: zulassen, sonst
        Sekunden bis zum naechsten Fenster. Ohne Limit immer zulassen. Festes Minutenfenster im
        Speicher des Prozesses; bei mehreren Prozessen gilt das Limit je Prozess."""
        grenze = mandant.limits.get("anfragen_pro_minute")
        if grenze is None:
            return None
        t = time.monotonic() if jetzt is None else jetzt
        fenster = int(t // 60)
        with self._lock:
            start, anzahl = self._anfragen.get(mandant.kennung, (fenster, 0))
            if start != fenster:
                start, anzahl = fenster, 0
            if anzahl >= grenze:
                return max(1, int((start + 1) * 60 - t))
            self._anfragen[mandant.kennung] = (start, anzahl + 1)
        return None

    def geoeffnete(self) -> list[Mandant]:
        with self._lock:
            return list(self._offen.values())

    def schliessen(self) -> None:
        with self._lock:
            for m in self._offen.values():
                m.conn.close()
            self._offen.clear()


def _dienst_hosts(rec: dict[str, Any]) -> list[str]:
    roh = rec.get("anmeldedienst_hosts", [])
    return (
        [h for h in (normalisiere_host(str(x)) for x in roh if isinstance(x, str)) if h]
        if isinstance(roh, list)
        else []
    )


def dienst_hosts_setzen(basis: Settings, kennung: str, hosts: list[str]) -> list[str]:
    """Adressen freigeben, an die der Anmeldedienst dieses Mandanten Anfragen stellen darf (D-102).
    Leere Liste: keine. Ohne Freigabe kann der Behoerdenadministrator keinen Dienst einrichten."""
    register = lade_register(basis.data_dir)
    if pruefe_kennung(kennung) not in register:
        raise MandantFehler(f"Mandant {kennung!r} gibt es nicht")
    norm = sorted({pruefe_host(h) for h in hosts})
    register[kennung]["anmeldedienst_hosts"] = norm
    speichere_register(basis.data_dir, register)
    return norm


def _identitaet(rec: dict[str, Any]) -> tuple[str, int]:
    gen = rec.get("generation", 0)
    return (str(rec.get("instanz") or rec.get("angelegt", "")), gen if isinstance(gen, int) else 0)


def _mit_limits(conn: sqlite3.Connection, basis: Settings, limits: dict[str, int]) -> Settings:
    """Umgebung plus gespeicherte Einstellungen des Mandanten, gekappt auf die Obergrenzen. Immer von
    der Umgebung aus, damit eine angehobene Obergrenze den gespeicherten Wert wieder wirksam macht."""
    neu = apply_stored_settings(conn, basis)
    kappen = {ziel: min(getattr(neu, ziel), limits[k]) for k, ziel in LIMITS.items() if ziel and k in limits}
    return neu.model_copy(update=kappen) if kappen else neu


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


def _pruefe_neu(
    register: dict[str, dict[str, Any]], kennung: str, hosts: list[str], name: str | None = None
) -> list[str]:
    pruefe_kennung(kennung)
    if name is not None:
        _pruefe_name_frei(register, pruefe_name(name))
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


def _eintragen(
    basis: str | Path, register: dict[str, dict[str, Any]], kennung: str, hosts: list[str], name: str | None = None
) -> Path:
    from .db import utcnow

    verzeichnis = mandant_verzeichnis(basis, kennung)
    verzeichnis.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    verzeichnis.mkdir(mode=0o700, exist_ok=True)
    verzeichnis.chmod(0o700)
    import secrets

    # "instanz": eindeutig je Anlage, auch wenn dieselbe Kennung in derselben Sekunde neu angelegt wird
    register[kennung] = {"hosts": hosts, "status": "aktiv", "angelegt": utcnow(), "instanz": secrets.token_hex(8)}
    if name is not None:
        register[kennung]["name"] = pruefe_name(name)
    speichere_register(basis, register)
    return verzeichnis


EINRICHTUNG_DATEI = "einrichtung.json"
EINRICHTUNG_STUNDEN = 72


def anlegen(basis: Settings, kennung: str, hosts: list[str], name: str | None = None) -> str:
    """Neuen Mandanten anlegen. Der erste Administrator (ORGT_AUTH_USER) hat noch kein Passwort;
    er setzt es ueber den Einmal-Link, den diese Funktion zurueckgibt (einladen)."""
    register = lade_register(basis.data_dir)
    norm = _pruefe_neu(register, kennung, hosts, name)
    verzeichnis = mandant_verzeichnis(basis.data_dir, kennung)
    if verzeichnis.exists() and any(verzeichnis.iterdir()):
        raise MandantFehler(f"Verzeichnis {verzeichnis} ist nicht leer")
    _eintragen(basis.data_dir, register, kennung, norm, name)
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
    # neuer Zugang ueber den Einmal-Link: auch die Zwei-Faktor-Anmeldung beginnt neu (verlorenes Geraet)
    rest = {k: v for k, v in users[benutzer].items() if k not in ("totp", "totp_schritt")}
    users[benutzer] = {**rest, "salt": salt, "hash": digest}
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


def uebernehmen(basis: Settings, kennung: str, hosts: list[str], name: str | None = None) -> list[str]:
    """Daten aus dem Modus "einzeln" (direkt im Datenverzeichnis) als Mandanten uebernehmen.
    Nur bei gestopptem Container. Rueckgabe: verschobene Eintraege."""
    register = lade_register(basis.data_dir)
    norm = _pruefe_neu(register, kennung, hosts, name)
    quelle = Path(basis.data_dir)
    vorhanden = [n for n in EINZEL_EINTRAEGE if (quelle / n).exists()]
    if "orgtool.db" not in vorhanden:
        raise MandantFehler(f"in {quelle} liegen keine Daten aus dem Modus einzeln (orgtool.db fehlt)")
    verzeichnis = mandant_verzeichnis(basis.data_dir, kennung)
    if verzeichnis.exists() and any(verzeichnis.iterdir()):
        raise MandantFehler(f"Verzeichnis {verzeichnis} ist nicht leer")
    ziel = _eintragen(basis.data_dir, register, kennung, norm, name)
    for eintrag in vorhanden:
        os.replace(quelle / eintrag, ziel / eintrag)  # gleiches Dateisystem: atomar, kein Kopieren
    return vorhanden


def zurueckholen(basis: Settings, kennung: str) -> dict[str, Any]:
    """D-122: Gegenstueck zu ``uebernehmen``. Verschiebt alles aus dem Mandantenverzeichnis zurueck
    ins Datenverzeichnis und traegt den Mandanten aus dem Register aus. Danach mit
    ORGT_MANDANTEN_MODUS=einzeln starten. Nur bei gestopptem Container.

    Liegen im Datenverzeichnis schon Daten aus dem Modus einzeln, bricht es ab (nichts
    ueberschreiben). Ein Nutzungsprotokoll von vor der Umstellung bleibt unter neuem Namen
    erhalten. Rueckgabe: verschobene Eintraege, umbenanntes Altprotokoll, verbliebene Mandanten."""
    from datetime import UTC, datetime

    from .protokoll import NUTZUNG_VERZEICHNIS

    register = lade_register(basis.data_dir)
    if pruefe_kennung(kennung) not in register:
        raise MandantFehler(f"Mandant {kennung!r} gibt es nicht")
    ziel = Path(basis.data_dir)
    quelle = mandant_verzeichnis(basis.data_dir, kennung)
    eintraege = sorted(p.name for p in quelle.iterdir()) if quelle.exists() else []
    if "orgtool.db" not in eintraege:
        raise MandantFehler(f"Mandant {kennung!r} hat keine Datenbank (orgtool.db fehlt in {quelle})")
    belegt = [n for n in eintraege if n != NUTZUNG_VERZEICHNIS and (ziel / n).exists()]
    if belegt:
        raise MandantFehler(
            f"im Datenverzeichnis liegen schon Daten aus dem Modus einzeln ({', '.join(belegt)}); "
            "erst sichern und wegraeumen"
        )
    altprotokoll = ""
    if NUTZUNG_VERZEICHNIS in eintraege and (ziel / NUTZUNG_VERZEICHNIS).exists():
        stempel = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        altprotokoll = f"{NUTZUNG_VERZEICHNIS}-bis-{stempel}"
        os.replace(ziel / NUTZUNG_VERZEICHNIS, ziel / altprotokoll)  # Hash-Ketten bleiben getrennt
    del register[kennung]
    speichere_register(basis.data_dir, register)  # zuerst austragen: Adresse sofort 404
    for name in eintraege:
        os.replace(quelle / name, ziel / name)  # gleiches Dateisystem: atomar, kein Kopieren
    quelle.rmdir()
    return {"eintraege": eintraege, "altprotokoll": altprotokoll, "verblieben": sorted(register)}


def umbenennen(basis: Settings, kennung: str, name: str) -> tuple[str, str]:
    """Anzeigenamen aendern (etwa nach einer Wahl). Kennung, Daten und Adressen bleiben.
    Rueckgabe: (alter Name, neuer Name)."""
    register = lade_register(basis.data_dir)
    if pruefe_kennung(kennung) not in register:
        raise MandantFehler(f"Mandant {kennung!r} gibt es nicht")
    neu = pruefe_name(name)
    _pruefe_name_frei(register, neu, ausser=kennung)
    alt = anzeigename(kennung, register[kennung])
    register[kennung]["name"] = neu
    speichere_register(basis.data_dir, register)
    return alt, neu


def status_setzen(basis: Settings, kennung: str, status: str) -> None:
    if status not in STATUS:
        raise MandantFehler(f"Status muss einer von {STATUS} sein")
    register = lade_register(basis.data_dir)
    if pruefe_kennung(kennung) not in register:
        raise MandantFehler(f"Mandant {kennung!r} gibt es nicht")
    register[kennung]["status"] = status
    speichere_register(basis.data_dir, register)


# --- Limits, Sicherung, Wiederherstellung (D-101) -------------------------------------------------

SICHERUNG_FORMAT = "fox_orgtool-mandant-sicherung"
DB_DATEIEN = ("orgtool.db", "orgtool.db-wal", "orgtool.db-shm", "orgtool.db-journal")


def limits_setzen(basis: Settings, kennung: str | None, werte: dict[str, int]) -> dict[str, int]:
    """Limits eines Mandanten (kennung) oder Standard-Limits (None) aendern; 0 entfernt ein Limit.
    Rueckgabe: die gespeicherten Limits dieses Eintrags."""
    for k, v in werte.items():
        if k not in LIMITS or not isinstance(v, int) or v < 0:
            raise MandantFehler(f"ungueltiges Limit {k}={v!r}")
    register = lade_register(basis.data_dir)
    standard = lade_standard_limits(basis.data_dir)
    if kennung is None:
        alt = standard
    else:
        if pruefe_kennung(kennung) not in register:
            raise MandantFehler(f"Mandant {kennung!r} gibt es nicht")
        alt = pruefe_limits(register[kennung].get("limits"))
    neu = {k: v for k, v in {**alt, **werte}.items() if v > 0}
    if kennung is None:
        speichere_register(basis.data_dir, register, neu)
    else:
        register[kennung]["limits"] = neu
        speichere_register(basis.data_dir, register, standard)
    return neu


def _sha256_datei(pfad: Path) -> str:
    import hashlib

    h = hashlib.sha256()
    with pfad.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def sicherung(basis: Settings, kennung: str, ziel: Path) -> dict[str, Any]:
    """Sicherung eines Mandanten als tar.gz (0600) mit manifest.json (Kennung, SHA-256 je Datei).

    Erst ein Schnappschuss in einem privaten Arbeitsverzeichnis (Datenbank ueber die Backup-API von
    SQLite, also auch im laufenden Betrieb konsistent), dann Hashes und Archiv aus dem Schnappschuss."""
    import shutil
    import tarfile
    import tempfile

    from . import __version__
    from .protokoll import jetzt

    register = lade_register(basis.data_dir)
    if pruefe_kennung(kennung) not in register:
        raise MandantFehler(f"Mandant {kennung!r} gibt es nicht")
    quelle = mandant_verzeichnis(basis.data_dir, kennung)
    ziel = ziel.resolve()
    if ziel.exists():
        raise MandantFehler(f"{ziel} gibt es schon")
    if Path(basis.data_dir).resolve() in ziel.parents:
        raise MandantFehler("Ziel nicht im Datenverzeichnis ablegen")
    arbeit = Path(tempfile.mkdtemp(prefix=".sicherung-", dir=basis.data_dir))
    try:
        snap = arbeit / "daten"
        snap.mkdir(mode=0o700)
        for datei in sorted(quelle.rglob("*")):
            rel = datei.relative_to(quelle)
            if not datei.is_file() or datei.is_symlink() or rel.name in DB_DATEIEN:
                continue
            (snap / rel).parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            shutil.copy2(datei, snap / rel)
        if (quelle / "orgtool.db").exists():
            src = sqlite3.connect(quelle / "orgtool.db")
            dst = sqlite3.connect(snap / "orgtool.db")
            with dst:
                src.backup(dst)
            src.close()
            dst.close()
        dateien = {str(p.relative_to(snap)): _sha256_datei(p) for p in sorted(snap.rglob("*")) if p.is_file()}
        manifest = {
            "format": SICHERUNG_FORMAT,
            "version": 1,
            "kennung": kennung,
            "erstellt": jetzt(),
            "app_version": __version__,
            "dateien": dateien,
        }
        (arbeit / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True), encoding="utf-8")
        ziel.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(ziel, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as fh, tarfile.open(fileobj=fh, mode="w:gz") as tar:
            tar.add(arbeit / "manifest.json", arcname="manifest.json")
            for name in dateien:
                tar.add(snap / name, arcname=f"daten/{name}")
    finally:
        shutil.rmtree(arbeit, ignore_errors=True)
    return {"dateien": len(dateien), "erstellt": manifest["erstellt"], "sha256": _sha256_datei(ziel)}


def _entpacken(tar: Any, kennung: str, arbeit: Path) -> tuple[dict[str, Any], int]:
    """Manifest pruefen und alle Dateien mit Pfad- und Hashpruefung nach arbeit schreiben."""
    import hashlib
    from pathlib import PurePosixPath

    try:
        kopf = tar.extractfile("manifest.json")
        manifest = json.loads(kopf.read()) if kopf else None
    except KeyError, ValueError:
        manifest = None
    if not isinstance(manifest, dict) or manifest.get("format") != SICHERUNG_FORMAT:
        raise MandantFehler("keine Sicherung eines Mandanten (manifest.json fehlt oder falsch)")
    if manifest.get("kennung") != kennung:
        raise MandantFehler(f"Sicherung gehoert zu Mandant {manifest.get('kennung')!r}, nicht zu {kennung!r}")
    erwartet = manifest.get("dateien")
    if not isinstance(erwartet, dict):
        raise MandantFehler("manifest.json ohne Dateiliste")
    gesehen: set[str] = set()
    for m in tar.getmembers():
        if m.name == "manifest.json":
            continue
        pfad = PurePosixPath(m.name)
        rel = str(PurePosixPath(*pfad.parts[1:])) if pfad.parts[:1] == ("daten",) and len(pfad.parts) > 1 else ""
        fh_in = tar.extractfile(m) if m.isfile() else None
        if fh_in is None or pfad.is_absolute() or ".." in pfad.parts or rel not in erwartet or rel in gesehen:
            raise MandantFehler(f"unzulaessiger Eintrag in der Sicherung: {m.name!r}")
        inhalt = fh_in.read()
        if hashlib.sha256(inhalt).hexdigest() != erwartet[rel]:
            raise MandantFehler(f"Pruefsumme stimmt nicht: {rel}")
        out = arbeit.joinpath(*PurePosixPath(rel).parts)
        out.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as fh:
            fh.write(inhalt)
        gesehen.add(rel)
    if gesehen != set(erwartet):
        raise MandantFehler("Sicherung unvollstaendig: Dateien aus manifest.json fehlen")
    return manifest, len(gesehen)


def wiederherstellen(basis: Settings, kennung: str, quelle: Path) -> dict[str, Any]:
    """Sicherung in einen gesperrten Mandanten zurueckspielen. Prueft Format, Kennung (nur derselbe
    Mandant, T11), jeden Pfad (keine absoluten Pfade, kein "..", nur normale Dateien) und jeden Hash,
    erst dann wird das Verzeichnis ausgetauscht. Danach steigt die Generation im Register, damit ein
    laufender Prozess die alte Datenbank schliesst."""
    import secrets
    import shutil
    import tarfile

    register = lade_register(basis.data_dir)
    rec = register.get(pruefe_kennung(kennung))
    if rec is None:
        raise MandantFehler(f"Mandant {kennung!r} gibt es nicht")
    if rec["status"] != "gesperrt":
        raise MandantFehler(f"Mandant {kennung!r} erst sperren, dann wiederherstellen")
    ziel = mandant_verzeichnis(basis.data_dir, kennung)
    arbeit = ziel.parent / f".wiederherstellung-{kennung}-{secrets.token_hex(4)}"
    arbeit.mkdir(mode=0o700)
    try:
        try:
            with tarfile.open(quelle, mode="r:gz") as tar:
                manifest, anzahl = _entpacken(tar, kennung, arbeit)
        except (OSError, tarfile.TarError, EOFError) as exc:
            raise MandantFehler(f"keine lesbare Sicherung: {quelle}") from exc
        alt = ziel.parent / f".alt-{kennung}-{secrets.token_hex(4)}"
        if ziel.exists():
            ziel.rename(alt)
        arbeit.rename(ziel)
        shutil.rmtree(alt, ignore_errors=True)
    finally:
        if arbeit.exists():
            shutil.rmtree(arbeit, ignore_errors=True)
    register = lade_register(basis.data_dir)
    gen = register[kennung].get("generation", 0)
    register[kennung]["generation"] = (gen if isinstance(gen, int) else 0) + 1
    speichere_register(basis.data_dir, register)
    return {"dateien": anzahl, "erstellt": manifest.get("erstellt")}


LIMIT_OPTIONEN = {
    "max_dokumente": "max_documents",
    "max_upload_mb": "max_upload_mb",
    "speicher_mb": "speicher_mb",
    "anfragen_pro_minute": "anfragen_pro_minute",
}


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
        if name == "adressen":
            sp.add_argument("kennung")
        else:  # D-115: ohne Kennung vergibt das orgtool eine UUID als feste ID, dann ist --name Pflicht
            sp.add_argument("kennung", nargs="?", default="", help="feste ID; weglassen: UUID")
            sp.add_argument("--name", help='Anzeigename, etwa "BMDS" (umbenennbar)')
        sp.add_argument("--host", action="append", default=[], required=True, help="Adresse, mehrfach moeglich")
    sp = sub.add_parser("umbenennen", help="Anzeigenamen aendern (Kennung, Daten und Adressen bleiben)")
    sp.add_argument("kennung")
    sp.add_argument("--name", required=True)
    for name in ("sperren", "entsperren"):
        sub.add_parser(name).add_argument("kennung")
    sp = sub.add_parser("einladen", help="neuer Einmal-Link fuer einen Administrator (72 Stunden)")
    sp.add_argument("kennung")
    sp.add_argument("--benutzer", default=basis.auth_user)
    sp = sub.add_parser("zurueckholen", help="Mandanten zurueck in den Modus einzeln holen (Container gestoppt)")
    sp.add_argument("kennung")
    sp.add_argument("--bestaetigen", required=True, help="die Kennung noch einmal")
    sp = sub.add_parser("loeschen", help="gesperrten Mandanten mit allen Daten loeschen")
    sp.add_argument("kennung")
    sp.add_argument("--bestaetigen", required=True, help="die Kennung noch einmal")
    sp = sub.add_parser("limits", help="Obergrenzen eines Mandanten oder (--standard) aller Mandanten; 0 entfernt")
    sp.add_argument("kennung", nargs="?")
    sp.add_argument("--standard", action="store_true", help="Standard-Limits fuer alle Mandanten")
    for opt in LIMIT_OPTIONEN:
        sp.add_argument("--" + opt.replace("_", "-"), dest=opt, type=int)
    sp = sub.add_parser("anmeldedienst-hosts", help="Adressen fuer den Anmeldedienst freigeben (leer: keine)")
    sp.add_argument("kennung")
    sp.add_argument("--host", action="append", default=[])
    sp = sub.add_parser("sicherung", help="Sicherung eines Mandanten als tar.gz")
    sp.add_argument("kennung")
    sp.add_argument("--ziel", required=True)
    sp = sub.add_parser("wiederherstellen", help="Sicherung in einen gesperrten Mandanten zurueckspielen")
    sp.add_argument("kennung")
    sp.add_argument("--quelle", required=True)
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


def _cli_wartung(basis: Settings, args: Any) -> None:
    from . import protokoll

    kennung = args.kennung
    if args.befehl == "limits":
        if bool(args.standard) == bool(kennung):
            raise MandantFehler("entweder eine Kennung oder --standard angeben")
        werte = {ziel: getattr(args, opt) for opt, ziel in LIMIT_OPTIONEN.items() if getattr(args, opt) is not None}
        if werte:
            neu = limits_setzen(basis, None if args.standard else kennung, werte)
            protokoll.betreiber(basis.data_dir, "limits", kennung or "(standard)", limits=neu)
        elif args.standard:
            neu = lade_standard_limits(basis.data_dir)
        else:
            rec = lade_register(basis.data_dir).get(pruefe_kennung(kennung))
            if rec is None:
                raise MandantFehler(f"Mandant {kennung!r} gibt es nicht")
            neu = wirksame_limits(basis.data_dir, rec)
        print(" ".join(f"{k}={v}" for k, v in sorted(neu.items())) or "keine Limits")
        if werte.get("max_documents"):
            print(
                "Hinweis: Liegt der Verlauf ueber der neuen Hoechstzahl, loescht der naechste Upload die aeltesten Staende."
            )
    elif args.befehl == "sicherung":
        info = sicherung(basis, kennung, Path(args.ziel))
        protokoll.betreiber(basis.data_dir, "sicherung", kennung, **info)
        print(f"Sicherung von {kennung}: {args.ziel} ({info['dateien']} Dateien, sha256 {info['sha256']})")
    else:
        if args.bestaetigen != kennung:
            raise MandantFehler("--bestaetigen muss die Kennung wiederholen")
        info = wiederherstellen(basis, kennung, Path(args.quelle))
        protokoll.betreiber(basis.data_dir, "wiederherstellen", kennung, **info)
        print(f"{kennung} wiederhergestellt ({info['dateien']} Dateien, Stand {info['erstellt']}). Danach entsperren.")


def _cli_zurueckholen(basis: Settings, args: Any) -> None:
    from . import protokoll

    if args.bestaetigen != args.kennung:
        raise MandantFehler("--bestaetigen muss die Kennung wiederholen")
    info = zurueckholen(basis, args.kennung)
    protokoll.betreiber(basis.data_dir, "zurueckholen", args.kennung, **info)
    print(f"Mandant {args.kennung} zurueckgeholt: {', '.join(info['eintraege'])}")
    if info["altprotokoll"]:
        print(f"Nutzungsprotokoll von vor der Umstellung liegt jetzt unter {info['altprotokoll']}")
    if info["verblieben"]:
        print(
            "Hinweis: im Modus einzeln nicht erreichbar, Daten bleiben unter mandanten/: "
            + ", ".join(info["verblieben"])
        )
    print("Jetzt ORGT_MANDANTEN_MODUS=einzeln setzen (oder entfernen) und den Container starten.")


def _cli_liste(basis: Settings) -> None:
    """ID, Anzeigename, Status, Adressen, Limits je Zeile (Tabulator)."""
    import sys

    standard = lade_standard_limits(basis.data_dir)
    if sys.stdout.isatty():  # D-115: Kopfzeile nur fuer Menschen; Skripte lesen Spalte 1 als ID
        print("ID\tName\tStatus\tAdressen")
    for k, rec in sorted(lade_register(basis.data_dir).items()):
        lim = wirksame_limits(basis.data_dir, rec, standard)
        text = " ".join(f"{n}={v}" for n, v in sorted(lim.items()))
        zeile = f"{k}\t{anzeigename(k, rec)}\t{rec['status']}\t{', '.join(rec['hosts'])}"
        print(zeile + (f"\t{text}" if text else ""))


def _cli_name(basis: Settings, args: Any, kennung: str, name: str | None) -> None:
    """anlegen, uebernehmen, umbenennen: Befehle mit Anzeigename (D-115)."""
    from . import protokoll

    if args.befehl == "anlegen":
        link = anlegen(basis, kennung, args.host, name)
        rec = lade_register(basis.data_dir)[kennung]
        protokoll.betreiber(basis.data_dir, "anlegen", kennung, hosts=rec["hosts"], name=anzeigename(kennung, rec))
        print(f"Mandant {anzeigename(kennung, rec)} angelegt, ID {kennung}.")
        print(f"Einmal-Link fuer {basis.auth_user} (72 Stunden, einmal nutzbar), nur an die Behoerde geben:")
        print(link)
    elif args.befehl == "uebernehmen":
        verschoben = uebernehmen(basis, kennung, args.host, name)
        protokoll.betreiber(basis.data_dir, "uebernehmen", kennung, eintraege=verschoben, name=name or kennung)
        print(f"Mandant {name or kennung} angelegt, ID {kennung}, uebernommen: {', '.join(verschoben)}")
    else:
        alt, neu = umbenennen(basis, kennung, args.name)
        protokoll.betreiber(basis.data_dir, "umbenennen", kennung, alt=alt, neu=neu)
        print(f"Mandant {kennung}: {alt} -> {neu}")


def pruefe_eigentuemer(data_dir: str | Path) -> None:
    """D-108: Die Kommandozeile laeuft nur als Eigentuemer des Datenverzeichnisses.

    Sonst legt sie Dateien an, die der Anwendung nicht gehoeren (etwa als root per
    ``docker compose exec`` ohne ``-u``): Verzeichnisse 0700 und Dateien 0600 sind fuer den
    App-Benutzer dann unlesbar, neue Mandanten bis zum naechsten Neustart nicht erreichbar."""
    pfad = Path(data_dir)
    if not hasattr(os, "geteuid") or not pfad.exists():
        return
    eigentuemer = pfad.stat().st_uid
    ich = os.geteuid()
    if ich != eigentuemer:
        raise MandantFehler(
            f"als Eigentuemer des Datenverzeichnisses ausfuehren (UID {eigentuemer}, aktuell {ich}); "
            f"im Container: docker compose exec -u {eigentuemer}:{eigentuemer} orgtool python -m app mandant ..."
        )


def cli(argv: list[str], basis: Settings) -> int:
    """Betreiber-Kommandozeile. Jede Aktion landet im Betreiberprotokoll (Hash-Kette)."""
    import sys

    from . import protokoll

    args = _parser(basis).parse_args(argv)
    kennung = getattr(args, "kennung", "")
    name = getattr(args, "name", None)
    try:
        if args.befehl in ("anlegen", "uebernehmen") and not kennung:
            if name is None:
                raise MandantFehler("ohne Kennung einen Anzeigenamen angeben (--name)")
            kennung = neue_kennung()
        pruefe_eigentuemer(basis.data_dir)
        if not basis.mandanten_modus == "mehrere" and args.befehl not in (
            "liste",
            "protokoll",
            "uebernehmen",
            "zurueckholen",
        ):
            raise MandantFehler("nur mit ORGT_MANDANTEN_MODUS=mehrere")
        if args.befehl == "liste":
            _cli_liste(basis)
            return 0
        if args.befehl == "protokoll":
            return _cli_protokoll(basis, args.pruefen)
        if args.befehl in ("limits", "sicherung", "wiederherstellen"):
            _cli_wartung(basis, args)
        elif args.befehl == "anmeldedienst-hosts":
            hosts = dienst_hosts_setzen(basis, kennung, args.host)
            protokoll.betreiber(basis.data_dir, "anmeldedienst-hosts", kennung, hosts=hosts)
            print(f"Mandant {kennung}, Anmeldedienst freigegeben fuer: {', '.join(hosts) or 'keine Adresse'}")
        elif args.befehl in ("anlegen", "uebernehmen", "umbenennen"):
            _cli_name(basis, args, kennung, name)
        elif args.befehl == "einladen":
            link = einladen(basis, kennung, args.benutzer)
            protokoll.betreiber(basis.data_dir, "einladen", kennung, benutzer=args.benutzer)
            print(f"Einmal-Link fuer {args.benutzer} (72 Stunden, einmal nutzbar), nur an die Behoerde geben:")
            print(link)
        elif args.befehl == "adressen":
            hosts = adressen_setzen(basis, kennung, args.host)
            protokoll.betreiber(basis.data_dir, "adressen", kennung, hosts=hosts)
            print(f"Mandant {kennung}: {', '.join(hosts)}")
        elif args.befehl == "zurueckholen":
            _cli_zurueckholen(basis, args)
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
