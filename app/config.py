"""Konfiguration aus Umgebungsvariablen (Prefix ORGT_)."""

import logging
import sqlite3
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

log = logging.getLogger("fox_orgtool")


class Settings(BaseSettings):
    """Laufzeit-Einstellungen.

    Default-Host ist 127.0.0.1 (loopback only); docker-compose.yml setzt ORGT_HOST=0.0.0.0,
    damit der Container vom Host erreichbar ist. Secrets (ORGT_AUTH_PASS) nie committen.
    """

    model_config = SettingsConfigDict(env_prefix="ORGT_", env_file=".env", extra="ignore")

    data_dir: str = "./data"
    host: str = "127.0.0.1"
    port: int = 8477
    auth_enabled: bool = True  # Login-Pflicht Default an (wie fox_netmap); nur explizit false deaktiviert (Dev)
    auth_user: str = "admin"
    auth_pass: str = ""
    lang: str = "de"
    theme: str = "auto"  # auto | hell | dunkel
    max_upload_mb: int = 25
    max_files_per_request: int = 20
    retention_days: int = 90  # Auto-Loeschung der Historie nach dieser Frist
    # Historie wird auf diese Anzahl beschraenkt (aelteste zuerst weg). Mindestens 1 wie im
    # Settings-Tab: mit 0 wuerde jeder Upload sofort wieder geloescht (D-48, Advisor-Fund)
    max_documents: int = Field(default=20, ge=1)
    brand_map: bool = True  # Branding-Profil faerbt die Karte am Bildschirm (D-69)
    brand_export: bool = False  # ... und auf Wunsch auch SVG-/PDF-Exporte
    pseudonym_vorlage: str = "Person {n}"  # Ausgabeform der Pseudonyme, {n} = laufende Nummer
    pseudonym_klartext_bis: str = "keine"  # Leitungsposten bis zu dieser Ebene im Klartext
    # D-116: Organisationsart je Mandant (verwaltung | unternehmen | bildung | eigene, app/orgart.py)
    org_art: str = "verwaltung"
    forwarded_allow_ips: str = ""
    # D-99: "einzeln" (ein Mandant, wie bisher) oder "mehrere" (Mandantenregister, Verzeichnis je Mandant)
    mandanten_modus: str = "einzeln"


@lru_cache
def get_settings() -> Settings:
    return Settings()


def effective_settings(**overrides: object) -> Settings:
    """Settings fuer Tests/CLI mit expliziten Overrides (env bleibt unangetastet)."""
    return Settings(**{**get_settings().model_dump(), **overrides})


def apply_stored_settings(conn: sqlite3.Connection, base: Settings) -> Settings:
    """Fuehrt Umgebung (base) und gespeicherte Laufzeit-Einstellungen (settings-Tabelle
    im Daten-Volume) zusammen: Gespeichertes gewinnt fuer patchable Felder (D-38).
    Wirft nie - ungueltige oder ausserhalb der Grenzen liegende Werte werden mit
    WARNING geloggt und der Umgebungswert bleibt."""
    from . import db
    from .settings_schema import FIELDS, validate_value

    data = base.model_dump()
    for key, field in FIELDS.items():
        if not field.patchable:
            continue  # Container-Betrieb bleibt Umgebung-only
        stored = db.get_setting(conn, key)
        if stored is None:
            continue
        try:
            value = field.cast(stored)
        except ValueError, TypeError:
            log.warning("ungueltiger gespeicherter Wert fuer %s: %r - Umgebungswert bleibt", key, stored)
            continue
        error = validate_value(key, value)
        if error:
            log.warning("gespeicherter Wert fuer %s ungueltig (%s) - Umgebungswert bleibt", key, error)
            continue
        data[key] = value
    return base.model_copy(update=data)
