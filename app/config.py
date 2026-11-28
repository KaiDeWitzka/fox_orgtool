"""Konfiguration aus Umgebungsvariablen (Prefix ORGT_)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Laufzeit-Einstellungen.

    Default-Host ist 127.0.0.1 (loopback only); docker-compose.yml setzt ORGT_HOST=0.0.0.0,
    damit der Container vom Host erreichbar ist. Secrets (ORGT_AUTH_PASS) nie committen.
    """

    model_config = SettingsConfigDict(env_prefix="ORGT_", env_file=".env", extra="ignore")

    data_dir: str = "./data"
    host: str = "127.0.0.1"
    port: int = 8477
    auth_enabled: bool = False
    auth_user: str = "admin"
    auth_pass: str = ""
    lang: str = "de"
    theme: str = "auto"  # auto | hell | dunkel
    max_upload_mb: int = 25
    max_files_per_request: int = 20
    retention_days: int = 90  # Auto-Loeschung der Historie nach dieser Frist
    max_documents: int = 20  # Historie wird auf diese Anzahl beschraenkt (aelteste zuerst weg)
    forwarded_allow_ips: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()


def effective_settings(**overrides: object) -> Settings:
    """Settings fuer Tests/CLI mit expliziten Overrides (env bleibt unangetastet)."""
    return Settings(**{**get_settings().model_dump(), **overrides})
