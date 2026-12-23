"""Zentrales Einstellungs-Schema (Vorbild fox_netmap app/settings_schema.py, D-38).

FIELDS beschreibt jedes ORGT_*-Feld: Typ, Grenzen, Choices sowie Sichtbarkeit in
GET /api/settings (exposed) und Aenderbarkeit per PATCH /api/settings (patchable).
Container-Betrieb (host, port, data_dir, auth_*, forwarded_allow_ips, mandanten_modus) bleibt reine
Umgebungsvariable (exposed=False, patchable=False) - Kai: alles, was nicht fuer den
Betrieb des Containers gebraucht wird, liegt im Einstellungen-Tab und wird in der
settings-Tabelle im Daten-Volume persistiert.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


def cast_bool(value: str) -> bool:
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def _check_vorlage(value: Any) -> str | None:
    from .pseudonym import check_vorlage  # spaet importieren: pseudonym zieht das Organisationsmodell

    return check_vorlage(value)


@dataclass(frozen=True)
class SettingField:
    type: str  # "str" | "int" | "bool"
    cast: Callable[[str], Any]
    minimum: float | None = None
    maximum: float | None = None
    choices: tuple[str, ...] | None = None
    secret: bool = False  # nie im Klartext ausliefern
    exposed: bool = True  # in GET /api/settings sichtbar
    patchable: bool = True  # per PATCH /api/settings aenderbar
    check: Callable[[Any], str | None] | None = None  # zusaetzliche Pruefung (Meldung oder None)


FIELDS: dict[str, SettingField] = {
    # Container-Betrieb: nur Umgebung (ORGT_*), nie in GET/PATCH
    "data_dir": SettingField("str", str, exposed=False, patchable=False),
    "host": SettingField("str", str, exposed=False, patchable=False),
    "port": SettingField("int", int, exposed=False, patchable=False),
    "auth_enabled": SettingField("bool", cast_bool, exposed=False, patchable=False),
    "auth_user": SettingField("str", str, exposed=False, patchable=False),
    "auth_pass": SettingField("str", str, secret=True, exposed=False, patchable=False),
    "forwarded_allow_ips": SettingField("str", str, exposed=False, patchable=False),
    "mandanten_modus": SettingField("str", str, choices=("einzeln", "mehrere"), exposed=False, patchable=False),
    # Laufzeit-Einstellungen (Einstellungen-Tab, persistiert im Daten-Volume)
    "lang": SettingField("str", str, choices=("de", "en")),
    "theme": SettingField("str", str, choices=("auto", "hell", "dunkel")),
    # W10/R9: gedeckelt — jede Datei wird voll in den Speicher gelesen, der Container hat
    # mem_limit 512m; 1024 MB fuehrten zum OOM-Kill (Review Runde 9)
    "max_upload_mb": SettingField("int", int, minimum=1, maximum=64),
    "max_files_per_request": SettingField("int", int, minimum=1, maximum=20),
    "retention_days": SettingField("int", int, minimum=1, maximum=3650),
    "max_documents": SettingField("int", int, minimum=1, maximum=1000),
    # W25/D-69: Branding-Profil auch auf das Organigramm anwenden (Karte am Bildschirm bzw.
    # SVG-/PDF-Export). Die Oberflaeche nutzt ein aktives Profil immer.
    "brand_map": SettingField("bool", cast_bool),
    "brand_export": SettingField("bool", cast_bool),
    # D-74: Pseudonym-Vorlage ({n} = laufende Nummer) und Klartext fuer Leitungsposten bis
    # einschliesslich der gewaehlten Ebene (Datenschutzentscheidung des Hauses, Default: keine)
    "pseudonym_vorlage": SettingField("str", str, check=_check_vorlage),
    "pseudonym_klartext_bis": SettingField(
        "str", str, choices=("keine", "leitung", "sts", "abteilung", "unterabteilung")
    ),
    # D-116: Organisationsart; bestimmt Ebenen, Farben und Kennzahlen (app/orgart.py)
    "org_art": SettingField("str", str, choices=("verwaltung", "unternehmen", "bildung", "eigene")),
}


def patchable_fields() -> list[str]:
    return sorted(k for k, f in FIELDS.items() if f.patchable)


def exposed_fields() -> list[str]:
    return sorted(k for k, f in FIELDS.items() if f.exposed)


def validate_value(key: str, value: Any) -> str | None:
    """Liefert eine Fehlermeldung oder None; prueft Typ, Grenzen und Choices."""
    field = FIELDS[key]
    if field.type == "int":
        if isinstance(value, bool) or not isinstance(value, int):
            return f"{key}: Ganzzahl erwartet"
        v: Any = value
    elif field.type == "bool":
        if not isinstance(value, bool):
            return f"{key}: bool erwartet"
        v = value
    else:
        if not isinstance(value, str):
            return f"{key}: Text erwartet"
        v = value
    if field.minimum is not None and v < field.minimum:
        return f"{key}: mindestens {field.minimum}"
    if field.maximum is not None and v > field.maximum:
        return f"{key}: hoechstens {field.maximum}"
    if field.choices is not None and v not in field.choices:
        return f"{key}: erlaubt sind {list(field.choices)}"
    if field.check is not None:
        msg = field.check(v)
        if msg:
            return f"{key}: {msg}"
    return None
