"""Protokolle mit Hash-Kette (D-100, Konzept docs/10-mandantenfaehigkeit.md, 6.5).

- **Betreiberprotokoll** ``<ORGT_DATA_DIR>/betreiber-protokoll.jsonl``: jede Aktion der
  Kommandozeile ``python -m app mandant`` (anlegen, loeschen, sperren ...). Enthaelt keine Inhalte.
- **Nutzungsprotokoll** je Mandant ``<mandant>/protokoll/nutzung-JJJJ-MM.jsonl``: Anmeldungen und
  jede schreibende Anfrage (wer, wann, was, welches Dokument). Nur fuer den Behoerdenadministrator
  ueber ``GET /api/protokoll``. Monatsdateien, aeltere als die Aufbewahrungsfrist werden geloescht.

Jede Zeile ist ein JSON-Objekt mit ``vorher`` (Hash der Vorzeile, bei der ersten Zeile leer) und
``hash`` (SHA-256 ueber die Zeile ohne ``hash``). Eine nachtraeglich geaenderte, eingefuegte oder
geloeschte Zeile bricht die Kette; ``pruefen`` findet die erste solche Stelle. Das schuetzt nicht
gegen jemanden, der die ganze Datei neu schreibt; dafuer muss das Protokoll regelmaessig in ein
anderes System abgezogen werden (Technikhandbuch).
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

BETREIBER_DATEI = "betreiber-protokoll.jsonl"
NUTZUNG_VERZEICHNIS = "protokoll"
NUTZUNG_RE = re.compile(r"^nutzung-(\d{4})-(\d{2})\.jsonl$")

_locks: dict[str, threading.Lock] = {}
_locks_lock = threading.Lock()


def _lock(pfad: Path) -> threading.Lock:
    with _locks_lock:
        return _locks.setdefault(str(pfad), threading.Lock())


def _hash(eintrag: dict[str, Any]) -> str:
    roh = json.dumps(eintrag, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(roh.encode("utf-8")).hexdigest()


def _letzter_hash(pfad: Path) -> str:
    """Hash der letzten Zeile (liest nur das Dateiende)."""
    try:
        with pfad.open("rb") as fh:
            fh.seek(0, os.SEEK_END)
            groesse = fh.tell()
            fh.seek(max(0, groesse - 4096))
            zeilen = fh.read().splitlines()
    except FileNotFoundError:
        return ""
    for zeile in reversed(zeilen):
        if zeile.strip():
            try:
                return str(json.loads(zeile)["hash"])
            except ValueError, KeyError, TypeError:
                return "kaputt"  # Kette ist ohnehin gebrochen; pruefen() zeigt die Stelle
    return ""


def jetzt() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def anhaengen(pfad: Path, eintrag: dict[str, Any]) -> dict[str, Any]:
    """Eintrag mit Zeit und Hash-Kette anhaengen (Datei 0600, Verzeichnis 0700)."""
    pfad.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with _lock(pfad):
        fd = os.open(pfad, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            # Sperre auch zwischen Prozessen (Kommandozeile parallel zur Sicherung, D-105): erst
            # unter der Sperre den letzten Hash lesen, sonst haengen zwei Prozesse an dieselbe Zeile
            fcntl.flock(fd, fcntl.LOCK_EX)
            rec = {"zeit": jetzt(), **eintrag, "vorher": _letzter_hash(pfad)}
            rec["hash"] = _hash(rec)
            zeile = json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n"
            os.write(fd, zeile.encode("utf-8"))
        finally:
            os.close(fd)  # gibt auch die Sperre frei
    return rec


def lesen(pfad: Path) -> list[dict[str, Any]]:
    try:
        text = pfad.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    out = []
    for zeile in text.splitlines():
        if zeile.strip():
            try:
                out.append(json.loads(zeile))
            except ValueError:
                out.append({"kaputt": True})
    return out


def pruefen(pfad: Path) -> tuple[bool, int, int | None]:
    """(unversehrt, Anzahl Eintraege, erste fehlerhafte Zeile ab 1 oder None)."""
    vorher = ""
    eintraege = lesen(pfad)
    for nr, rec in enumerate(eintraege, start=1):
        gespeichert = rec.get("hash")
        ohne = {k: v for k, v in rec.items() if k != "hash"}
        if rec.get("kaputt") or rec.get("vorher") != vorher or gespeichert != _hash(ohne):
            return False, len(eintraege), nr
        vorher = str(gespeichert)
    return True, len(eintraege), None


# --- Betreiberprotokoll --------------------------------------------------------------------------


def betreiber_pfad(basis: str | Path) -> Path:
    return Path(basis) / BETREIBER_DATEI


def betreiber(basis: str | Path, aktion: str, kennung: str = "", **details: Any) -> dict[str, Any]:
    return anhaengen(betreiber_pfad(basis), {"aktion": aktion, "mandant": kennung, **details})


# --- Nutzungsprotokoll je Mandant --------------------------------------------------------------


def nutzung_verzeichnis(data_dir: str | Path) -> Path:
    return Path(data_dir) / NUTZUNG_VERZEICHNIS


def nutzung_pfad(data_dir: str | Path, zeit: datetime | None = None) -> Path:
    z = zeit or datetime.now(UTC)
    return nutzung_verzeichnis(data_dir) / f"nutzung-{z:%Y-%m}.jsonl"


def nutzung(data_dir: str | Path, aktion: str, benutzer: str, *, tage: int, **details: Any) -> dict[str, Any]:
    """Eintrag ins Nutzungsprotokoll; beim ersten Eintrag eines Monats laeuft die Aufbewahrung."""
    pfad = nutzung_pfad(data_dir)
    if not pfad.exists():
        nutzung_aufraeumen(data_dir, tage)
    return anhaengen(pfad, {"aktion": aktion, "benutzer": benutzer, **details})


def nutzung_dateien(data_dir: str | Path) -> list[Path]:
    d = nutzung_verzeichnis(data_dir)
    if not d.is_dir():
        return []
    return sorted(p for p in d.iterdir() if NUTZUNG_RE.fullmatch(p.name))


def nutzung_aufraeumen(data_dir: str | Path, tage: int, heute: datetime | None = None) -> list[str]:
    """Monatsdateien loeschen, deren Monat vollstaendig vor der Aufbewahrungsfrist liegt."""
    grenze = (heute or datetime.now(UTC)) - timedelta(days=tage)
    geloescht = []
    for p in nutzung_dateien(data_dir):
        m = NUTZUNG_RE.fullmatch(p.name)
        if m is None:  # nutzung_dateien filtert schon; fuer mypy
            continue
        jahr, monat = int(m.group(1)), int(m.group(2))
        monatsende = datetime(jahr + monat // 12, monat % 12 + 1, 1, tzinfo=UTC)
        if monatsende <= grenze:
            p.unlink()
            geloescht.append(p.name)
    return geloescht
