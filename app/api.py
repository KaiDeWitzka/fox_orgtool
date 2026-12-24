"""REST-API v0 (Welle 1): Upload, History, Modell, SVG/PDF-Export, Loeschen.

Versionierung folgt in Welle 7 (/api/v1/...) mit stabilem Vertrag fuer Intranet/Ticketsystem.
Alle Antworten sind JSON; Fehler als {"detail": ...} mit passendem Statuscode.
"""

import json
import re
import sqlite3
import threading
import time
import unicodedata
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from . import (
    __version__,
    anmeldedienst,
    branding,
    darstellung,
    db,
    editor,
    gvpl_edit,
    protokoll,
    storage,
    totp,
    verzeichnis,
)
from .compare import compare_documents, diff_marks
from .config import Settings
from .gvpl import gvpl_view
from .layout import make_layout
from .logsetup import get_logger
from .mandanten import LIMITS, Mandant, mandant_der_anfrage
from .metrics import compute_metrics, metrics_csv
from .models import OrgDocument
from .parsers import ParseError, parse_document, slugify
from .pdf import WATERMARK_MAX, render_pdf
from .pdfa import make_pdfa3b
from .pdfimport import PdfImportError, analyse_pdf, build_document, embedded_source
from .pdfua import PdfRemediationError, remediate_pdf
from .pseudonym import (
    PseudoOptions,
    cleanup_orphan_mappings,
    delete_mapping,
    load_mapping,
    options_for,
    pseudonymize_document,
    pseudonymize_raw,
    repair_mapping_permissions,
    save_mapping,
)
from .report import build_report
from .search import reachability, search_document
from .settings_schema import FIELDS, exposed_fields, validate_value
from .svg import render_svg
from .textexport import TEXT_EXT, TEXT_FORMATS, render_organigramm, render_report
from .users import MIN_PASSWORT, RANK, USERNAME_RE, hash_password, load_users, public_user_list, save_users
from .wizard import WizardError, build_wizard_document, vorlagen
from .writer import serialize

logger = get_logger("api")


router = APIRouter()  # Prefix /api wird beim include_router in web.py gesetzt (v1 mountet ohne Prefix)

LAYOUTS = {"tree", "indented", "sunburst", "radial", "treemap", "force", "matrix"}  # W23/D-19, W24/D-68, D-75 Matrix
SAVE_FORMATS = ("json", "ttl")  # D-85: gespeichert wird nur verlustfrei, KIRAS ist nur Export
PAPERS = {"A0", "A1", "A2", "A3", "A4"}
SCHEMES = {"aus", "ebenen", "zweige", "typen"}  # app/colors.py


def get_mandant(request: Request) -> Mandant:
    return mandant_der_anfrage(request)


def get_settings(request: Request) -> Settings:
    return get_mandant(request).settings


def get_conn(request: Request) -> sqlite3.Connection:
    return get_mandant(request).conn


def _summary(
    row: dict[str, Any], settings: Settings | None = None, protected: set[str] | None = None
) -> dict[str, Any]:
    out = {
        k: row[k]
        for k in (
            "uuid",
            "title",
            "version",
            "format",
            "filename",
            "sha256",
            "size",
            "uploaded_at",
            "unit_count",
            "position_count",
            "status",
        )
    }
    retention = settings.retention_days if settings else 90
    uploaded = datetime.fromisoformat(row["uploaded_at"])
    # D-48: der aktuelle Stand je Organigramm laeuft nicht ab -> kein Loeschdatum (null)
    keep = protected is not None and row["uuid"] in protected
    out["expires_at"] = None if keep else (uploaded + timedelta(days=retention)).isoformat(timespec="seconds")
    out["retention_days"] = retention
    out["max_documents"] = settings.max_documents if settings else 20
    return out


def _organigramm_key(title: str) -> str:
    """Welche Staende zum selben Organigramm gehoeren: gleicher Titel, ohne Gross/Klein und
    Leerraum-Unterschiede (D-48)."""
    return " ".join(str(title).split()).casefold()


def aktuelle_staende(rows: list[dict[str, Any]]) -> set[str]:
    """UUIDs der aktuellen Staende: je Organigramm der neueste `freigegeben`-Stand (D-48).
    Er ist von der Auto-Loeschung ausgenommen; alles andere faellt unter Retention/Cap."""
    newest: dict[str, dict[str, Any]] = {}
    for r in rows:  # rows aufsteigend nach Upload: spaetere ueberschreiben fruehere
        if r["status"] == "freigegeben":
            newest[_organigramm_key(r["title"])] = r
    return {r["uuid"] for r in newest.values()}


def _doomed(conn: sqlite3.Connection, settings: Settings) -> list[dict[str, Any]]:
    """Welche Staende Retention + Cap jetzt entfernen wuerden — EINE Quelle fuer Vorschau
    (dry_run) und Loeschung, damit beide nie auseinanderlaufen (D-48)."""
    rows = db.oldest_documents(conn, 10_000)  # aufsteigend nach Upload
    keep = aktuelle_staende(rows)
    candidates = [r for r in rows if r["uuid"] not in keep]
    doomed: dict[str, dict[str, Any]] = {}
    if settings.retention_days >= 0:
        cutoff = (datetime.now(UTC) - timedelta(days=settings.retention_days)).isoformat(
            timespec="microseconds"
        )  # Mikrosekunden: Sekunden-Timestamps sind sonst nie < cutoff
        doomed.update((r["uuid"], r) for r in candidates if r["uploaded_at"] < cutoff)
    # Cap gilt nur fuer die nicht geschuetzten Staende: geschuetzte zaehlen nicht mit, sonst
    # loeschte das Aufraeumen den gerade hochgeladenen Stand, sobald so viele Organigramme
    # geschuetzt sind wie der Cap erlaubt (Advisor-Fund D-48; Cap >= 1 laesst den neuesten Upload stehen)
    over = len(candidates) - len(doomed) - settings.max_documents
    for r in candidates:  # aelteste nicht geschuetzte zuerst
        if over <= 0:
            break
        if r["uuid"] not in doomed:
            doomed[r["uuid"]] = r
            over -= 1
    return list(doomed.values())


def _would_delete_count(conn: sqlite3.Connection, settings: Settings) -> int:
    """Wie viele Dokumente Retention/Cap aktuell entfernen wuerden (W10/R9: dry_run)."""
    return len(_doomed(conn, settings))


def cleanup_storage_conn(conn: sqlite3.Connection, settings: Settings) -> list[str]:
    """Retention + Cap durchsetzen: abgelaufene und ueberzaehlige Eintraege inkl. Datei loeschen.
    W10/R9: nicht bei jedem GET /documents, sondern nur bei Upload/Start. D-48 (Kai): der
    jeweils neueste freigegebene Stand je Organigramm bleibt, alles andere faellt automatisch
    raus (aeltere freigegebene Staende, Entwuerfe, Staende in Pruefung)."""
    doomed = _doomed(conn, settings)
    for row in doomed:
        db.delete_document(conn, row["uuid"])
        storage.delete_raw(settings.data_dir, row["storage_path"])
        delete_mapping(settings.data_dir, row["uuid"])  # W12/D-45: Mapping mitloeschen (DSGVO)
    # R11: Rechte reparieren + verwaiste Mappings (Dokument weg) entfernen
    repair_mapping_permissions(settings.data_dir)
    orphaned = cleanup_orphan_mappings(settings.data_dir, {r["uuid"] for r in db.list_documents(conn)})
    if orphaned:
        logger.info("Verwaiste Pseudonym-Mappings entfernt: %d", len(orphaned))
    if doomed:
        logger.info(
            "Auto-Loeschung: %d Dokument(e) entfernt (Retention %d Tage, Cap %d)",
            len(doomed),
            settings.retention_days,
            settings.max_documents,
        )
    return [r["uuid"] for r in doomed]


def cleanup_storage(request: Request) -> list[str]:
    return cleanup_storage_conn(get_conn(request), get_settings(request))


def _load_doc(request: Request, uuid: str) -> tuple[dict[str, Any], OrgDocument]:
    row = db.get_document(get_conn(request), uuid)
    if row is None:
        raise HTTPException(status_code=404, detail="Dokument nicht gefunden")
    settings = get_settings(request)
    raw = storage.load_raw(settings.data_dir, row["storage_path"])
    try:
        doc = parse_document(row["filename"], raw)
    except ValueError as exc:
        # CodeQL py/stack-trace-exposure + py/log-injection: keine Exception-Texte oder User-Input ins Log
        logger.warning("Dokument sha256=%s nicht mehr parsebar: %s", row["sha256"][:12], type(exc).__name__)
        raise HTTPException(
            status_code=422, detail="Gespeicherte Datei ist nicht mehr parsebar (Details im Server-Log)"
        ) from exc
    return row, doc


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/meta")
def meta(request: Request) -> dict[str, str]:
    out: dict[str, str] = {"name": "fox_orgtool", "version": __version__}
    settings = get_settings(request)
    out["lang"] = settings.lang  # Server-Default fuer die UI (Einstellungen-Tab, D-38)
    out["theme"] = settings.theme
    out["org_art"] = settings.org_art  # D-117: Texte, Assistent und Beispiele je Organisationsart
    out["examples"] = ",".join(available_examples())  # "Beispiel ansehen" nur, wenn im Image
    role = getattr(request.state, "role", None)  # von der Auth-Middleware gesetzt (W8)
    if role:
        out["role"] = role
        out["user"] = getattr(request.state, "user", "")
        mandant = get_mandant(request)
        if mandant.settings.mandanten_modus == "mehrere":
            # D-113: unter "Abmelden" anzeigen, nur nach Anmeldung; D-115: Anzeigename statt ID
            out["mandant"] = mandant.name or mandant.kennung
    return out


# --- Laufzeit-Einstellungen (Einstellungen-Tab, Vorbild fox_netmap, D-38) ---------


@router.get("/settings")
def get_settings_api(request: Request) -> dict[str, Any]:
    """Nur Nicht-Container-Einstellungen (exposed) - nie Secrets, nie host/port/data_dir/auth_*."""
    mandant = get_mandant(request)
    out: dict[str, Any] = {key: getattr(mandant.settings, key) for key in exposed_fields()}
    # D-101: Obergrenzen des Betreibers (nur Modus "mehrere"), damit die Oberflaeche sie zeigen kann
    out["obergrenzen"] = {ziel: mandant.limits[k] for k, ziel in LIMITS.items() if ziel and k in mandant.limits}
    return out


@router.patch("/settings")
def patch_settings(request: Request, payload: dict[str, Any]) -> dict[str, Any]:
    """Laufzeit-Einstellungen aendern (admin only) + in der settings-Tabelle persistieren."""
    require_role(request, "admin")
    if not isinstance(payload, dict) or not payload:
        raise HTTPException(status_code=422, detail="Body muss ein JSON-Objekt mit Einstellungen sein")
    settings = get_settings(request)
    updates: dict[str, Any] = {}
    for key, value in payload.items():
        field = FIELDS.get(key)
        if field is None:
            raise HTTPException(status_code=422, detail=f"unbekannte Einstellung '{key}'")
        if not field.patchable:
            raise HTTPException(
                status_code=422,
                detail=f"'{key}' ist Container-Einstellung (nur per ORGT_*-Umgebungsvariable, siehe .env.example)",
            )
        error = validate_value(key, value)
        if error:
            raise HTTPException(status_code=422, detail=error)
        grenze = _obergrenze(request, key)
        if grenze is not None and value > grenze:
            raise HTTPException(status_code=422, detail=f"{key}: hoechstens {grenze} (Obergrenze des Betreibers)")
        updates[key] = value
    conn = get_conn(request)
    if request.query_params.get("dry_run") == "1":
        # W10/R9: Vorschau ohne Seiteneffekt — wie viele Dokumente wuerden Retention/Cap
        # mit den neuen Werten entfernen? (UI fragt damit vor dem Speichern nach)
        preview = settings.model_copy(update=updates)
        return {
            "ok": True,
            "dry_run": True,
            "would_delete": _would_delete_count(conn, preview),
            "settings": {k: getattr(settings, k) for k in exposed_fields()},
        }
    for key, value in updates.items():
        db.set_setting(conn, key, str(value).lower() if isinstance(value, bool) else str(value))
        setattr(settings, key, value)  # Laufzeit sofort wirksam; v0 und v1 teilen das Objekt
    return {"ok": True, "settings": {k: getattr(settings, k) for k in exposed_fields()}}


# --- Branding-Profil (W25, D-69) ---------------------------------------------------


def _branding_error(err: branding.BrandingError) -> HTTPException:
    return HTTPException(status_code=422, detail={"errors": err.errors, "checks": err.checks})


async def _profile_body(request: Request) -> Any:
    raw = await request.body()
    if len(raw) > branding.MAX_PROFILE_BYTES:
        raise HTTPException(status_code=413, detail="Profil groesser als 64 KB")
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=422, detail={"errors": [f"kein gueltiges JSON: {exc}"], "checks": []}) from exc


@router.get("/branding")
def get_branding(request: Request) -> dict[str, Any]:
    """Aktives Profil (oder Standard) mit Pruefergebnis, Logo-Status und Schaltern."""
    settings = get_settings(request)
    out = branding.public_view(branding.load(settings.data_dir))
    out["logo"] = branding.logo_path(settings.data_dir) is not None
    out["brand_map"] = settings.brand_map
    out["brand_export"] = settings.brand_export
    return out


@router.post("/branding/check")
async def check_branding(request: Request) -> dict[str, Any]:
    """Prueft ein Profil, ohne es zu speichern (Vorschau in den Einstellungen)."""
    require_role(request, "admin")
    data = await _profile_body(request)
    try:
        profile = branding.validate(data)
    except branding.BrandingError as err:
        return {"ok": False, "errors": err.errors, "checks": err.checks}
    return {"ok": True, "errors": [], "checks": branding.run_checks(profile), "profile": profile}


@router.put("/branding")
async def put_branding(request: Request) -> dict[str, Any]:
    """Profil speichern (admin). Verfehlt eine Kontrastregel, wird nichts gespeichert."""
    require_role(request, "admin")
    data = await _profile_body(request)
    try:
        profile = branding.validate(data)
    except branding.BrandingError as err:
        raise _branding_error(err) from err
    settings = get_settings(request)
    branding.save(settings.data_dir, profile)
    logger.info("Branding-Profil gespeichert: %s", profile["name"])
    return get_branding(request)


@router.delete("/branding")
def delete_branding(request: Request) -> dict[str, Any]:
    """Zurueck zum Standard; das Logo bleibt, bis es eigens entfernt wird."""
    require_role(request, "admin")
    branding.reset(get_settings(request).data_dir)
    return get_branding(request)


@router.put("/branding/logo")
async def put_branding_logo(request: Request, file: UploadFile = File(...)) -> dict[str, Any]:
    require_role(request, "admin")
    raw = await file.read(branding.MAX_LOGO_BYTES + 1)
    try:
        branding.save_logo(get_settings(request).data_dir, raw)
    except branding.BrandingError as err:
        raise _branding_error(err) from err
    return get_branding(request)


@router.delete("/branding/logo")
def delete_branding_logo(request: Request) -> dict[str, Any]:
    require_role(request, "admin")
    branding.remove_logo(get_settings(request).data_dir)
    return get_branding(request)


def export_brand(request: Request, brand: int) -> dict[str, Any] | None:
    """Profil fuer einen Export: nur mit ?brand=1 und aktivem Profil, sonst neutral."""
    if brand != 1:
        return None
    return branding.load(get_settings(request).data_dir)


# --- Rollen & Freigabeprozess (UC7 / W8) ------------------------------------------


def _role(request: Request) -> str:
    # ohne Auth (lokale App, Default) ist alles erlaubt
    return getattr(request.state, "role", "admin")


def require_role(request: Request, min_role: str) -> None:
    # W9/R8: unbekannte Rolle fail-closed (Default 0, nie admin)
    if RANK.get(_role(request), 0) < RANK[min_role]:
        raise HTTPException(status_code=403, detail=f"Rolle '{min_role}' oder hoeher erforderlich")


STATUS_VALUES = ("entwurf", "in_pruefung", "freigegeben")
# (von, nach) -> mindestens noetige Rolle; alles andere ist 409
TRANSITIONS = {
    ("entwurf", "in_pruefung"): "editor",
    ("in_pruefung", "freigegeben"): "admin",
    ("in_pruefung", "entwurf"): "admin",
    ("freigegeben", "entwurf"): "admin",
}


class StatusIn(BaseModel):
    status: str


class UserIn(BaseModel):
    name: str
    password: str
    role: str


@router.post("/documents/{uuid}/status")
def set_doc_status(request: Request, uuid: str, payload: StatusIn) -> dict[str, str]:
    """UC7: Freigabeprozess — Transition serverseitig erzwungen (Rolle siehe D-36)."""
    row, _doc = _load_doc(request, uuid)  # 404 bei unbekanntem Dokument
    cur = row.get("status") or "entwurf"
    new = payload.status.strip()
    if new not in STATUS_VALUES:
        raise HTTPException(status_code=409, detail=f"ungueltiger Status '{new}' (erlaubt: {list(STATUS_VALUES)})")
    need = TRANSITIONS.get((cur, new))
    if need is None:
        raise HTTPException(status_code=409, detail=f"ungueltige Transition '{cur}' -> '{new}'")
    require_role(request, need)
    db.set_status(get_conn(request), uuid, new)
    return {"uuid": uuid, "status": new, "previous": cur}


@router.get("/users")
def list_users_ep(request: Request) -> dict[str, object]:
    """UC7: User-Liste (admin only; nie Hashes/Salts)."""
    require_role(request, "admin")
    return {"users": public_user_list(load_users(get_settings(request).data_dir))}


@router.post("/users", status_code=201)
def upsert_user(request: Request, payload: UserIn) -> dict[str, object]:
    """UC7: User anlegen/aktualisieren (admin only). Store im Daten-Volume, pbkdf2."""
    require_role(request, "admin")
    settings = get_settings(request)
    name = payload.name.strip()
    if not USERNAME_RE.fullmatch(name):
        raise HTTPException(status_code=400, detail="ungueltiger Benutzername (2-32 Zeichen: A-Z a-z 0-9 _ . -)")
    if len(payload.password) < MIN_PASSWORT:
        raise HTTPException(status_code=400, detail=f"Passwort zu kurz (mindestens {MIN_PASSWORT} Zeichen)")
    if payload.role not in RANK:
        raise HTTPException(status_code=400, detail=f"ungueltige Rolle '{payload.role}' (erlaubt: {list(RANK)})")
    users = load_users(settings.data_dir)
    salt, digest = hash_password(payload.password)
    # Zwei-Faktor bleibt bei Passwort- oder Rollenaenderung erhalten (D-104)
    users[name] = {**users.get(name, {}), "salt": salt, "hash": digest, "role": payload.role}
    # W9/R8: Aussperren verhindern — nach dem Upsert muss der Store mindestens einen admin
    # enthalten (erster Store-User ohne Admin wuerde den Env-Fallback-Admin aussperren;
    # letzter Admin darf sich nicht selbst herabstufen)
    if not any(r["role"] == "admin" for r in users.values()):
        raise HTTPException(
            status_code=409,
            detail="Store darf nach der Aenderung keinen admin verlieren (mindestens ein admin erforderlich)",
        )
    save_users(settings.data_dir, users)
    return {"users": public_user_list(users)}


@router.delete("/users/{name}")
def delete_user_ep(request: Request, name: str) -> dict[str, object]:
    """UC7: User loeschen (admin only; letzter admin nicht loeschbar)."""
    require_role(request, "admin")
    settings = get_settings(request)
    users = load_users(settings.data_dir)
    rec = users.get(name)
    if rec is None:
        raise HTTPException(status_code=404, detail="Benutzer nicht gefunden")
    if rec["role"] == "admin" and sum(1 for r in users.values() if r["role"] == "admin") == 1:
        raise HTTPException(status_code=409, detail="letzter admin darf nicht geloescht werden")
    del users[name]
    save_users(settings.data_dir, users)
    return {"users": public_user_list(users)}


# --- Zwei-Faktor-Anmeldung fuer lokale Konten (D-104) ----------------------------------------------

_zf_offen: dict[tuple[str, str], tuple[str, float]] = {}  # (mandant, benutzer) -> (geheimnis, bis)
_zf_lock = threading.Lock()
ZF_TTL = 600


class CodeIn(BaseModel):
    code: str = Field(min_length=6, max_length=16)


def _lokales_konto(request: Request) -> tuple[str, dict[str, dict[str, str]]]:
    """Name und Benutzerspeicher, wenn die Anfrage von einem lokalen Konto im Speicher kommt."""
    name = str(getattr(request.state, "user", "") or "")
    users = load_users(get_settings(request).data_dir)
    if getattr(request.state, "quelle", "lokal") != "lokal" or name not in users:
        raise HTTPException(status_code=409, detail="Zwei-Faktor nur fuer lokale Konten aus der Benutzerverwaltung")
    return name, users


@router.get("/zwei-faktor")
def zwei_faktor_status(request: Request) -> dict[str, bool]:
    name = str(getattr(request.state, "user", "") or "")
    users = load_users(get_settings(request).data_dir)
    moeglich = getattr(request.state, "quelle", "lokal") == "lokal" and name in users
    return {"moeglich": moeglich, "aktiv": moeglich and bool(users[name].get("totp"))}


@router.post("/zwei-faktor/start")
def zwei_faktor_start(request: Request) -> dict[str, str]:
    """Neues Geheimnis fuer das eigene Konto; wirksam erst nach Bestaetigung mit einem Code."""
    name, users = _lokales_konto(request)
    if users[name].get("totp"):
        raise HTTPException(status_code=409, detail="Zwei-Faktor ist schon eingerichtet")
    geheimnis = totp.neues_geheimnis()
    with _zf_lock:
        _zf_offen[(get_mandant(request).kennung, name)] = (geheimnis, time.time() + ZF_TTL)
    host = (request.headers.get("host") or "").split(":")[0]
    return {"geheimnis": totp.gruppiert(geheimnis), "uri": totp.uri(geheimnis, name, f"fox_orgtool {host}".strip())}


@router.post("/zwei-faktor/bestaetigen")
def zwei_faktor_bestaetigen(request: Request, payload: CodeIn) -> dict[str, bool]:
    name, users = _lokales_konto(request)
    with _zf_lock:
        offen = _zf_offen.get((get_mandant(request).kennung, name))
    if offen is None or offen[1] < time.time():
        raise HTTPException(status_code=409, detail="Einrichtung abgelaufen, bitte neu beginnen")
    schritt = totp.pruefen(offen[0], payload.code, 0)
    if schritt is None:
        raise HTTPException(status_code=422, detail="Code stimmt nicht")
    with _zf_lock:
        _zf_offen.pop((get_mandant(request).kennung, name), None)
    users[name] = {**users[name], "totp": offen[0], "totp_schritt": str(schritt)}
    save_users(get_settings(request).data_dir, users)
    return {"aktiv": True}


@router.post("/zwei-faktor/aus")
def zwei_faktor_aus(request: Request, payload: CodeIn) -> dict[str, bool]:
    """Eigene Zwei-Faktor-Anmeldung abschalten; braucht einen gueltigen Code."""
    name, users = _lokales_konto(request)
    rec = users[name]
    if not rec.get("totp"):
        return {"aktiv": False}
    if totp.pruefen(rec["totp"], payload.code, int(rec.get("totp_schritt") or 0)) is None:
        raise HTTPException(status_code=422, detail="Code stimmt nicht")
    users[name] = {k: v for k, v in rec.items() if k not in ("totp", "totp_schritt")}
    save_users(get_settings(request).data_dir, users)
    return {"aktiv": False}


@router.delete("/users/{name}/zwei-faktor")
def zwei_faktor_zuruecksetzen(request: Request, name: str) -> dict[str, object]:
    """Admin setzt die Zwei-Faktor-Anmeldung eines anderen Kontos zurueck (verlorenes Geraet)."""
    require_role(request, "admin")
    settings = get_settings(request)
    users = load_users(settings.data_dir)
    if name not in users:
        raise HTTPException(status_code=404, detail="Benutzer nicht gefunden")
    users[name] = {k: v for k, v in users[name].items() if k not in ("totp", "totp_schritt")}
    save_users(settings.data_dir, users)
    return {"users": public_user_list(users)}


# --- Anmeldedienst der Behoerde (D-102) -----------------------------------------------------------


def _dienst_antwort(request: Request, conf: dict[str, Any]) -> dict[str, Any]:
    m = get_mandant(request)
    host = request.headers.get("host", "")
    https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
    return {
        **anmeldedienst.oeffentlich(conf),
        "rueckruf_url": f"{'https' if https else 'http'}://{host}/api/anmeldung/rueckruf",
        "abmelde_url": f"{'https' if https else 'http'}://{host}/login",  # D-110: nach dem Abmelden
        "erlaubte_hosts": m.dienst_hosts,
    }


@router.get("/anmeldedienst")
def anmeldedienst_lesen(request: Request) -> dict[str, Any]:
    """Konfiguration des Anmeldedienstes (admin only), Client-Secret nur als configured ja/nein."""
    require_role(request, "admin")
    return _dienst_antwort(request, anmeldedienst.laden(get_settings(request).data_dir))


@router.put("/anmeldedienst")
def anmeldedienst_schreiben(request: Request, payload: dict[str, Any]) -> dict[str, Any]:
    """Anmeldedienst einrichten oder aendern (admin only). Im Modus mehrere nur Adressen, die der
    Betreiber fuer diesen Mandanten freigegeben hat."""
    require_role(request, "admin")
    data_dir = get_settings(request).data_dir
    try:
        conf = anmeldedienst.pruefen(payload, anmeldedienst.laden(data_dir), get_mandant(request).dienst_hosts)
    except anmeldedienst.DienstFehler as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    anmeldedienst.speichern(data_dir, conf)
    anmeldedienst.cache_leeren()
    return _dienst_antwort(request, conf)


@router.delete("/anmeldedienst")
def anmeldedienst_entfernen(request: Request) -> dict[str, Any]:
    """Anmeldedienst entfernen (admin only); bestehende Sitzungen ueber den Dienst enden sofort."""
    require_role(request, "admin")
    data_dir = get_settings(request).data_dir
    anmeldedienst.pfad(data_dir).unlink(missing_ok=True)
    return _dienst_antwort(request, anmeldedienst.laden(data_dir))


# --- Verzeichnisdienst AD/LDAP (D-103) -----------------------------------------------------------


def _verzeichnis_antwort(request: Request, conf: dict[str, Any]) -> dict[str, Any]:
    return {**verzeichnis.oeffentlich(conf), "erlaubte_hosts": get_mandant(request).dienst_hosts}


@router.get("/verzeichnis")
def verzeichnis_lesen(request: Request) -> dict[str, Any]:
    """Konfiguration AD/LDAP (admin only), Passwort des Dienstkontos nur als configured ja/nein."""
    require_role(request, "admin")
    return _verzeichnis_antwort(request, verzeichnis.laden(get_settings(request).data_dir))


@router.put("/verzeichnis")
def verzeichnis_schreiben(request: Request, payload: dict[str, Any]) -> dict[str, Any]:
    require_role(request, "admin")
    data_dir = get_settings(request).data_dir
    try:
        conf = verzeichnis.pruefen(payload, verzeichnis.laden(data_dir), get_mandant(request).dienst_hosts)
    except anmeldedienst.DienstFehler as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    verzeichnis.speichern(data_dir, conf)
    return _verzeichnis_antwort(request, conf)


@router.delete("/verzeichnis")
def verzeichnis_entfernen(request: Request) -> dict[str, Any]:
    """AD/LDAP entfernen (admin only); Sitzungen ueber das Verzeichnis enden sofort."""
    require_role(request, "admin")
    data_dir = get_settings(request).data_dir
    verzeichnis.pfad(data_dir).unlink(missing_ok=True)
    return _verzeichnis_antwort(request, verzeichnis.laden(data_dir))


@router.get("/protokoll", response_model=None)
def nutzungsprotokoll(request: Request, format: str = Query("json")) -> dict[str, Any] | Response:
    """D-100: Nutzungsprotokoll des eigenen Mandanten (admin only). json: die letzten 200 Eintraege
    und je Monatsdatei, ob die Hash-Kette unversehrt ist; jsonl: alle aufbewahrten Zeilen."""
    require_role(request, "admin")
    data_dir = get_settings(request).data_dir
    dateien = protokoll.nutzung_dateien(data_dir)
    if format == "jsonl":
        roh = b"".join(p.read_bytes() for p in dateien)
        return Response(
            roh,
            media_type="application/jsonl; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="nutzungsprotokoll.jsonl"'},
        )
    if format != "json":
        raise HTTPException(status_code=400, detail="format: json oder jsonl")
    pruefung = []
    eintraege: list[dict[str, Any]] = []
    for p in dateien:
        ok, anzahl, fehler = protokoll.pruefen(p)
        pruefung.append({"datei": p.name, "unversehrt": ok, "eintraege": anzahl, "erste_fehlerhafte_zeile": fehler})
        eintraege.extend(protokoll.lesen(p))
    return {
        "unversehrt": all(x["unversehrt"] for x in pruefung),
        "dateien": pruefung,
        "eintraege": [{k: v for k, v in e.items() if k not in ("hash", "vorher")} for e in eintraege[-200:]][::-1],
        "aufbewahrung_tage": get_settings(request).retention_days,
    }


@router.get("/documents")
def list_documents(request: Request) -> dict[str, Any]:
    settings = get_settings(request)
    # W10/R9: KEIN cleanup_storage hier — sonst loescht ein per Settings gesenktes Limit sofort
    # und ohne Bestaetigung (Datenverlust). Cleanup laeuft bei Upload und Start (web.py).
    conn = get_conn(request)
    protected = aktuelle_staende(db.oldest_documents(conn, 10_000))
    return {"documents": [_summary(r, settings, protected) for r in db.list_documents(conn)]}


def _obergrenze(request: Request, setting: str) -> int | None:
    m = get_mandant(request)
    return next((m.limits[k] for k, ziel in LIMITS.items() if ziel == setting and k in m.limits), None)


def speicher_belegt(data_dir: str) -> int:
    """Bytes aller Dateien des Mandanten (Datenbank, Uploads, Pseudonyme, Branding, Protokolle)."""
    return sum(p.stat().st_size for p in Path(data_dir).rglob("*") if p.is_file())


def speicher_frei(request: Request, zusatz: int) -> str | None:
    """D-101: Meldung, wenn zusatz Bytes das Speicherlimit des Mandanten ueberschreiten, sonst None."""
    m = get_mandant(request)
    grenze = m.limits.get("speicher_mb")
    if grenze is None:
        return None
    belegt = speicher_belegt(m.settings.data_dir)
    if belegt + zusatz > grenze * 1024 * 1024:
        return f"Speicher voll: {belegt / 1048576:.1f} von {grenze} MB belegt (Obergrenze des Betreibers)"
    return None


def _speichern(request: Request, data_dir: str, name: str, raw: bytes) -> storage.SavedFile:
    meldung = speicher_frei(request, len(raw))
    if meldung:
        raise HTTPException(status_code=507, detail=meldung)
    return storage.save_upload(data_dir, name, raw)


def _store(request: Request, settings: Settings, name: str, raw: bytes, doc: OrgDocument) -> dict[str, Any]:
    """Quelldatei speichern und als Entwurf in den Verlauf eintragen."""
    saved = _speichern(request, settings.data_dir, name, raw)
    row = {
        "uuid": saved.uuid,
        "title": doc.title or name,
        "version": doc.version,
        "format": doc.source_format,
        "filename": name,
        "sha256": saved.sha256,
        "size": saved.size,
        "uploaded_at": db.utcnow(),
        "unit_count": doc.unit_count,
        "position_count": doc.position_count,
        "status": "entwurf",
        "storage_path": saved.storage_path,
    }
    db.insert_document(get_conn(request), row)
    return _summary(row, settings)


# Pseudonyme Beispiele aus dem Repo (example.org, D-3/D-46) fuer den ersten Aufruf ("Beispiel
# ansehen"). Feste Liste: der Name aus der URL wird nie als Pfad verwendet.
EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"
EXAMPLES = {
    "bund": "organigramm-beispiel.json",
    "kommune": "kommune-beispiel.json",
    "unternehmen": "unternehmen-beispiel.json",  # D-117
    "vhs": "vhs-beispiel.json",
}


def available_examples() -> list[str]:
    return [key for key, fname in EXAMPLES.items() if (EXAMPLES_DIR / fname).is_file()]


@router.post("/examples/{name}", status_code=201)
def load_example(request: Request, name: str) -> JSONResponse:
    require_role(request, "editor")  # legt wie ein Upload einen Eintrag an
    fname = EXAMPLES.get(name)
    if fname is None or name not in available_examples():
        raise HTTPException(status_code=404, detail="Beispiel nicht vorhanden")
    settings = get_settings(request)
    raw = (EXAMPLES_DIR / fname).read_bytes()
    entry = _store(request, settings, fname, raw, parse_document(fname, raw))
    cleanup_storage(request)
    return JSONResponse(status_code=201, content={"created": [entry], "errors": []})


# --- W13 / UC 9: Organigramm aus PDF (Tab "Erstellen", D-57) ---------------------------------


def _pdf_row(request: Request, uuid: str) -> tuple[dict[str, Any], bytes]:
    if not re.fullmatch(r"[0-9a-f]{12}", uuid):
        raise HTTPException(status_code=404, detail="Dokument nicht gefunden")
    row = db.get_document(get_conn(request), uuid)
    if row is None:
        raise HTTPException(status_code=404, detail="Dokument nicht gefunden")
    if row["format"] != "pdf":
        raise HTTPException(status_code=409, detail="nur PDF-Dokumente lassen sich auslesen")
    return row, storage.load_raw(get_settings(request).data_dir, row["storage_path"])


@router.post("/import/pdf/{uuid}/analyse")
def import_pdf_analyse(request: Request, uuid: str) -> dict[str, Any]:
    """Vorschlag fuer den Pruefschritt; speichert nichts."""
    require_role(request, "editor")
    _, raw = _pdf_row(request, uuid)
    try:
        return analyse_pdf(raw)
    except PdfImportError as exc:
        logger.warning("PDF-Import nicht moeglich: %s", type(exc).__name__)
        raise HTTPException(status_code=422, detail=exc.public) from None


class ImportSaveIn(BaseModel):
    format: str = "json"
    title: str = ""
    version: str = ""
    embedded: bool = False  # eingebettete Quelldatei unveraendert uebernehmen
    units: list[dict[str, Any]] = []


@router.post("/import/pdf/{uuid}/save", status_code=201)
def import_pdf_save(request: Request, uuid: str, payload: ImportSaveIn) -> JSONResponse:
    """Bestaetigten Vorschlag als JSON/TTL in den Verlauf legen. Unsichere Einheiten muessen
    bestaetigt sein (serverseitig erzwungen, Regel "nie raten")."""
    require_role(request, "editor")
    settings = get_settings(request)
    row, raw = _pdf_row(request, uuid)
    if payload.embedded:
        emb = embedded_source(raw)  # serverseitig neu lesen, nie dem Client vertrauen
        if emb is None:
            raise HTTPException(status_code=422, detail="PDF enthaelt keine eingebettete Quelldatei")
        name, data = emb
        doc = parse_document(name, data)
        entry = _store(request, settings, name, data, doc)
    else:
        if payload.format not in SAVE_FORMATS:
            raise HTTPException(status_code=422, detail="Format muss json oder ttl sein")
        try:
            built = build_document(payload.model_dump())
            data = serialize(built, payload.format)
            doc = parse_document(f"import.{payload.format}", data)  # Round-Trip: Parser muss es lesen
        except PdfImportError as exc:
            raise HTTPException(status_code=422, detail=exc.public) from None
        except ValueError:
            raise HTTPException(status_code=422, detail="Vorschlag laesst sich nicht speichern") from None
        base = storage.sanitize_filename(Path(row["filename"]).stem or "organigramm")
        entry = _store(request, settings, f"{base}.{payload.format}", data, doc)
    cleanup_storage(request)
    return JSONResponse(status_code=201, content={"created": [entry], "errors": []})


# --- W15: Assistent "Daten -> Orga" (UC 11) ------------------------------------------------


@router.get("/create/vorlagen")
def create_vorlagen(request: Request) -> dict[str, Any]:
    """Ebenen, Typen und Rollen je Traeger aus dem Organisationsmodell (D-52/D-54)."""
    require_role(request, "editor")
    return vorlagen()


async def _wizard_payload(request: Request) -> dict[str, Any]:
    """JSON-Body lesen; Groesse vor dem Parsen pruefen (Limit wie beim Upload)."""
    settings = get_settings(request)
    body = await request.body()
    if len(body) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"Eingabe groesser als {settings.max_upload_mb} MB")
    try:
        payload = json.loads(body)
    except ValueError:
        raise HTTPException(status_code=400, detail="ungueltiger JSON-Body") from None
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Body muss ein JSON-Objekt sein")
    return payload


def _wizard_build(payload: dict[str, Any], fmt: str) -> tuple[bytes, OrgDocument]:
    """Aufbauen, schreiben und wieder einlesen (Round-Trip: der Parser muss es lesen)."""
    if fmt not in SAVE_FORMATS:
        raise HTTPException(status_code=422, detail="Format muss json oder ttl sein")
    try:
        data = serialize(build_wizard_document(payload), fmt)
        return data, parse_document(f"assistent.{fmt}", data)
    except WizardError as exc:
        raise HTTPException(status_code=422, detail=exc.public) from None
    except ValueError:
        raise HTTPException(status_code=422, detail="Eingabe laesst sich nicht speichern") from None


@router.post("/create/check")
async def create_check(request: Request) -> dict[str, Any]:
    """Pruefung je Schritt: Fehler (422) blockieren, Befunde des Konsistenz-Berichts (UC 2) sind
    Hinweise. Mit {"preview": true} kommt eine SVG-Vorschau dazu. Speichert nichts."""
    require_role(request, "editor")
    payload = await _wizard_payload(request)
    _data, doc = _wizard_build(payload, "json")
    out: dict[str, Any] = {"ok": True, "report": build_report(doc).as_dict()}
    if payload.get("preview") is True:
        out["svg"] = render_svg(doc, make_layout(doc, "tree"))
    return out


@router.post("/create/save", status_code=201)
async def create_save(request: Request) -> JSONResponse:
    """Ergebnis des Assistenten als JSON oder TTL in den Verlauf legen (Entwurf)."""
    require_role(request, "editor")
    settings = get_settings(request)
    payload = await _wizard_payload(request)
    fmt = str(payload.get("format") or "json")
    data, doc = _wizard_build(payload, fmt)
    base = slugify(doc.title or "organigramm")[:80]
    entry = _store(request, settings, f"{base}.{fmt}", data, doc)
    cleanup_storage(request)
    return JSONResponse(status_code=201, content={"created": [entry], "errors": []})


@router.post("/documents", status_code=201)
async def upload_documents(
    request: Request,
    files: list[UploadFile] = File(...),
) -> JSONResponse:
    settings = get_settings(request)
    require_role(request, "editor")  # UC7: Upload ab editor
    if not files:
        raise HTTPException(status_code=400, detail="keine Dateien uebergeben")
    if len(files) > settings.max_files_per_request:
        raise HTTPException(status_code=413, detail=f"zu viele Dateien (max. {settings.max_files_per_request})")
    max_bytes = settings.max_upload_mb * 1024 * 1024
    created: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for f in files:
        name = f.filename or "datei"
        raw = await f.read(max_bytes + 1)
        if len(raw) > max_bytes:
            errors.append({"filename": name, "error": f"Datei groesser als {settings.max_upload_mb} MB"})
            continue
        try:
            doc = parse_document(name, raw)
        except ValueError as exc:
            # CodeQL py/log-injection: keine User-Werte (Dateiname) ins Log, nur Typ + Groesse
            logger.warning("Upload nicht parsebar: %s, %d Bytes", type(exc).__name__, len(raw))
            # nur die sanitizierte Meldung geht an den Client (kein Dateiinhalt/Stacktrace)
            public = exc.public if isinstance(exc, ParseError) else "Parse-Fehler (Details im Server-Log)"
            errors.append({"filename": name, "error": public})
            continue
        kiras_notes: list[str] | None = None
        if doc.source_format == "kiras":
            # D-86: KIRAS-Datei immer als neues Organigramm im JSON-Format speichern (das Original
            # bleibt nicht liegen), damit Editor, Darstellung und Export wie gewohnt arbeiten
            # Hinweise je hoechstens 200 Zeichen; sie bleiben in document.note erhalten, weil das
            # gespeicherte JSON neu eingelesen wird und der Bericht sie danach nicht mehr kennt
            kiras_notes = [i.removeprefix("GVPL: ").removeprefix("KIRAS: ")[:200] for i in doc.gvpl_issues]
            if kiras_notes:
                mehr = f" … ({len(kiras_notes)} insgesamt)" if len(kiras_notes) > 20 else ""
                doc = doc.model_copy(update={"note": f"{doc.note} Hinweise: " + "; ".join(kiras_notes[:20]) + mehr})
            name = _kiras_upload_name(name)
            raw = serialize(doc, "json")
            doc = parse_document(name, raw)
        pdfua_report: dict[str, object] | None = None
        if doc.source_format == "pdf":  # W14/UC10: hochgeladenes PDF barrierefrei remediieren
            try:
                raw, pdfua_report = remediate_pdf(raw, title=doc.title or name)
            except ValueError as exc:
                # CodeQL py/stack-trace-exposure: nur die sanitizierte Meldung geht an den Client
                logger.warning("PDF-Remediation fehlgeschlagen: %s, %d Bytes", type(exc).__name__, len(raw))
                public = (
                    exc.public if isinstance(exc, PdfRemediationError) else "Remediation-Fehler (Details im Server-Log)"
                )
                errors.append({"filename": name, "error": public})
                continue
        voll = speicher_frei(request, len(raw))
        if voll:
            errors.append({"filename": name, "error": voll})
            continue
        entry = _store(request, settings, name, raw, doc)
        if kiras_notes is not None:
            entry["kiras"] = {"notes": kiras_notes}  # D-86: Hinweise aus der Uebernahme
        if pdfua_report is not None:
            entry["pdfua"] = pdfua_report  # W14: Pruefbericht der Barrierefrei-Remediation
        created.append(entry)
    cleanup_storage(request)  # Cap 20: aelteste Uploads (inkl. Datei) fallen automatisch raus
    return JSONResponse(status_code=201, content={"created": created, "errors": errors})


def content_disposition(fname: str) -> str:
    """Content-Disposition fuer Downloads (Fix nach Advisor W41): HTTP-Koepfe sind Latin-1, Datei-
    und Dokumentnamen nicht. ``filename`` bekommt einen ASCII-Ersatz (Umlaute ohne Punkte,
    Gedankenstrich als "-", sonst "_"), ``filename*`` den vollen Namen nach RFC 5987/6266.
    Steuerzeichen fallen weg bzw. werden "_" (keine Kopf-Injektion), Anfuehrungszeichen und
    Backslash ebenso."""
    clean = "".join(c for c in fname if c >= " " and c != "\x7f")
    t = unicodedata.normalize("NFKD", fname.replace("\u2013", "-").replace("\u2014", "-"))
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r'[\x00-\x1f\x7f"\\]', "_", t)
    t = re.sub(r"[^\x20-\x7e]+", "_", t).strip()
    return f"attachment; filename=\"{t or 'download'}\"; filename*=UTF-8''{quote(clean, safe='')}"


def _kiras_upload_name(name: str) -> str:
    """D-86: Name fuer das aus KIRAS erzeugte JSON: ohne Pfad, ohne ``.json``/``.kiras`` (Gross-
    und Kleinschreibung egal), Umlaute bleiben. Abgelegt wird ohnehin unter einem Hash-Namen."""
    base = name.replace("\\", "/").rsplit("/", 1)[-1]
    for suffix in (".json", ".kiras"):
        if base.lower().endswith(suffix):
            base = base[: -len(suffix)]
    return (base.strip(" .") or "kiras") + ".json"


async def _editor_payload(request: Request) -> tuple[str, bytes]:
    """Body {filename: str, content: str} pruefen; Groessenlimit wie beim Upload (Bytes nach UTF-8)."""
    settings = get_settings(request)
    try:
        payload = await request.json()
    except ValueError:
        raise HTTPException(status_code=400, detail="ungueltiger JSON-Body (erwartet: {filename, content})") from None
    if (
        not isinstance(payload, dict)
        or not isinstance(payload.get("filename"), str)
        or not isinstance(payload.get("content"), str)
    ):
        raise HTTPException(status_code=400, detail="Body muss {filename: str, content: str} sein")
    raw = payload["content"].encode("utf-8")
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(raw) > max_bytes:
        raise HTTPException(status_code=413, detail=f"Inhalt groesser als {settings.max_upload_mb} MB")
    return payload["filename"], raw


@router.post("/check")
async def check_document(request: Request) -> dict[str, Any]:
    """Syntax-Check (JSON/TTL) ohne Speichern - fuer den Editor-Tab (UC 8)."""
    require_role(request, "editor")  # UC7 (nach dem Docstring, sonst ist es keiner — W9/R8)
    filename, raw = await _editor_payload(request)
    return editor.check_content(filename, raw)


@router.post("/format")
async def format_document(request: Request) -> dict[str, Any]:
    """Inhalt sauber formatieren (JSON: Einrueckung 2; TTL: kanonisch) - ohne Speichern."""
    require_role(request, "editor")  # UC7 (nach dem Docstring, sonst ist es keiner — W9/R8)
    filename, raw = await _editor_payload(request)
    return editor.format_content(filename, raw)


PREVIEW_PARAMS = ("layout", "scheme", "compare")


@router.post("/preview")
async def preview_document(request: Request) -> dict[str, Any]:
    """D-123: Vorschau fuer den Editor - SVG wie auf der Karte, Befunde und optional die Aenderungen
    gegenueber einem gespeicherten Stand. Body {filename, content, layout?, scheme?, compare?}.
    Speichert nichts. Syntaxfehler kommen wie bei /check als {ok: false, errors} (kein 4xx)."""
    require_role(request, "editor")
    filename, raw = await _editor_payload(request)
    body = await request.json()  # schon von _editor_payload geprueft
    opts = {k: body.get(k) or "" for k in PREVIEW_PARAMS}
    if not all(isinstance(v, str) for v in opts.values()):
        raise HTTPException(status_code=400, detail="layout, scheme und compare muessen Text sein")
    layout, scheme = opts["layout"] or "tree", opts["scheme"] or "aus"
    if layout not in LAYOUTS:
        raise HTTPException(status_code=400, detail=f"unbekanntes Layout '{layout}' (erlaubt: {sorted(LAYOUTS)})")
    if scheme not in SCHEMES:
        raise HTTPException(status_code=400, detail=f"unbekanntes Farbschema '{scheme}' (erlaubt: {sorted(SCHEMES)})")
    checked = editor.check_content(filename, raw)
    if not checked["ok"]:
        return {"ok": False, "errors": checked["errors"]}
    doc = parse_document(filename, raw)
    if layout == "matrix" and doc.matrix is None:
        layout = "tree"  # Vorschau faellt zurueck statt zu scheitern
    marks = None
    changes: dict[str, Any] | None = None
    if opts["compare"]:
        _row_a, doc_a = _load_doc(request, opts["compare"])  # 404 bei fremdem/fehlendem Stand
        diff = compare_documents(doc_a, doc)
        marks = {i: kind for kind, ids in diff["marks"].items() for i in ids}
        changes = {
            "by_kind": diff["by_kind"],
            "entfernt": [c["name"] for c in diff["changes"] if c["kind"] == "entfernt"],
        }
    report = build_report(doc).as_dict()
    svg = render_svg(doc, make_layout(doc, layout), scheme=scheme, marks=marks)
    return {
        "ok": True,
        "svg": svg,
        "layout": layout,
        "unit_count": report["unit_count"],
        "finding_count": report["finding_count"],
        "by_severity": report["by_severity"],
        "changes": changes,
    }


@router.get("/documents/{uuid}")
def get_document(request: Request, uuid: str) -> dict[str, Any]:
    row, doc = _load_doc(request, uuid)
    data = doc.model_dump()
    data["unit_count"] = doc.unit_count  # Properties sind nicht serialisiert
    data["position_count"] = doc.position_count
    data["status"] = row.get("status", "entwurf")  # UC7: Freigabestatus
    return data


def _mapping_or_404(request: Request, row: dict[str, Any]) -> dict[str, str]:
    """Mapping laden; nur die gespeicherte DB-UUID (nie der rohe URL-Pfad) landet im Pfad
    (CodeQL py/path-injection); mapping_path() prueft zusaetzlich gegen Allowlist."""
    settings = get_settings(request)
    try:
        return load_mapping(settings.data_dir, row["uuid"])
    except ValueError:
        raise HTTPException(status_code=404, detail="Dokument nicht gefunden") from None


def _need_matrix(doc: OrgDocument, layout: str) -> None:
    """Ansicht "matrix" nur fuer Dokumente mit Matrix-Angabe (D-75)."""
    if layout == "matrix" and doc.matrix is None:
        raise HTTPException(status_code=400, detail="Dokument hat keine Matrix (Angabe 'matrix' fehlt)")


def _pseudo_opts(request: Request, doc: OrgDocument) -> PseudoOptions:
    """Vorlage und Klartext-Ebene aus den Einstellungen (D-74)."""
    settings = get_settings(request)
    return options_for(doc, settings.pseudonym_vorlage, settings.pseudonym_klartext_bis)


def _pseudo_raw(request: Request, row: dict[str, Any], doc: OrgDocument) -> tuple[bytes, str]:
    """Pseudonymisierte Quelldatei + Dateiname mit -pseudonymisiert (W9/R5: ein pseudonymisiertes
    PDF bettet nie die Original-Quelldatei ein). Erweitert und speichert das Mapping serverseitig."""
    if row["format"] == "pdf":
        # W14: PDF-Text-Pseudonymisierung erst mit W13 (UC 9, PDF2JSON) sinnvoll
        raise HTTPException(status_code=409, detail="Pseudonymisieren von PDF erst nach W13 (UC 9)")
    settings = get_settings(request)
    mapping = _mapping_or_404(request, row)
    opts = _pseudo_opts(request, doc)
    pseudonymize_document(doc, mapping, opts)  # Mapping um alle Personen des Dokuments erweitern
    try:
        save_mapping(settings.data_dir, row["uuid"], mapping)
    except ValueError:
        raise HTTPException(status_code=404, detail="Dokument nicht gefunden") from None
    raw = pseudonymize_raw(row["filename"], storage.load_raw(settings.data_dir, row["storage_path"]), mapping, opts)
    stem, dot, ext = row["filename"].rpartition(".")
    fname = f"{stem}-pseudonymisiert.{ext}" if dot else f"{row['filename']}-pseudonymisiert"
    return raw, fname


def _pseudonymize(request: Request, row: dict[str, Any], doc: OrgDocument) -> OrgDocument:
    """Pseudonymisiert das Dokument mit dem serverseitigen Mapping (Daten-Volume, nie Repo)."""
    settings = get_settings(request)
    mapping = _mapping_or_404(request, row)
    pdoc = pseudonymize_document(doc, mapping, _pseudo_opts(request, doc))
    try:
        save_mapping(settings.data_dir, row["uuid"], mapping)
    except ValueError:
        raise HTTPException(status_code=404, detail="Dokument nicht gefunden") from None
    return pdoc


@router.get("/documents/{uuid}/svg")
def get_svg(
    request: Request,
    uuid: str,
    layout: str = Query("tree"),
    selected: str = Query(""),
    match: str = Query(""),
    scheme: str = Query("aus"),
    compare: str = Query(""),
    pseudo: bool = Query(False),
    brand: int = Query(0),
    rels: int = Query(1),
) -> Response:
    if layout not in LAYOUTS:
        raise HTTPException(status_code=400, detail=f"unbekanntes Layout '{layout}' (erlaubt: {sorted(LAYOUTS)})")
    if scheme not in SCHEMES:
        raise HTTPException(status_code=400, detail=f"unbekanntes Farbschema '{scheme}' (erlaubt: {sorted(SCHEMES)})")
    _row, doc = _load_doc(request, uuid)
    _need_matrix(doc, layout)
    if pseudo:
        doc = _pseudonymize(request, _row, doc)
    lay = make_layout(doc, layout)
    matches = {m for m in match.split(",") if m} if match else None
    marks = None
    if compare:
        _row_a, doc_a = _load_doc(request, compare)  # 404, wenn der Vergleichsstand fehlt
        marks = diff_marks(doc_a, doc)  # A = alt, dieses Dokument = neu
    profile = export_brand(request, brand)
    svg = render_svg(
        doc,
        lay,
        selected=selected or None,
        matches=matches,
        scheme=scheme,
        marks=marks,
        brand_css=branding.map_css(profile) if profile else "",
        relations=bool(rels),
    )
    fname = f"{slugify(doc.title or 'organigramm')}-{doc.version or 'stand'}.svg"
    return Response(
        content=svg,
        media_type="image/svg+xml",
        headers={"Content-Disposition": content_disposition(fname), "Cache-Control": "no-cache"},
    )


WATERMARK_DEFAULT = "ENTWURF"
WATERMARK_AUTO = frozenset({"entwurf", "in_pruefung"})  # noch nicht freigegeben


def _watermark_text(value: str | None, status: str) -> str:
    """D-121: ohne Angabe bekommen Entwurf und In Pruefung "ENTWURF", freigegebene Staende keins.
    Leerer Wert = bewusst abgewaehlt; sonst der eigene Text (eine Zeile, hoechstens 60 Zeichen)."""
    if value is None:
        return WATERMARK_DEFAULT if status in WATERMARK_AUTO else ""
    text = value.strip()
    if len(text) > WATERMARK_MAX or any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
        raise HTTPException(status_code=400, detail=f"Wasserzeichen: eine Zeile, hoechstens {WATERMARK_MAX} Zeichen")
    return text


@router.get("/documents/{uuid}/pdf")
def get_pdf(
    request: Request,
    uuid: str,
    paper: str = Query(""),
    orientation: str = Query(""),
    scheme: str = Query("aus"),
    layout: str = Query("tree"),
    pseudo: bool = Query(False),
    brand: int = Query(0),
    rels: int = Query(1),
    wasserzeichen: str | None = Query(None),
) -> Response:
    if paper and paper.upper() not in PAPERS:
        raise HTTPException(status_code=400, detail=f"unbekanntes Papierformat '{paper}' (erlaubt: {sorted(PAPERS)})")
    if scheme not in SCHEMES:
        raise HTTPException(status_code=400, detail=f"unbekanntes Farbschema '{scheme}' (erlaubt: {sorted(SCHEMES)})")
    if layout not in LAYOUTS:
        raise HTTPException(status_code=400, detail=f"unbekanntes Layout '{layout}' (erlaubt: {sorted(LAYOUTS)})")
    row, doc = _load_doc(request, uuid)
    _need_matrix(doc, layout)
    watermark = _watermark_text(wasserzeichen, row.get("status") or "entwurf")
    if pseudo:
        doc = _pseudonymize(request, row, doc)
    settings = get_settings(request)
    pdf = render_pdf(
        doc,
        paper=paper.upper(),
        orientation=orientation,
        scheme=scheme,
        layout=layout,
        brand=export_brand(request, brand),
        relations=bool(rels),
        watermark=watermark,
    )
    # PDF/A-3b nach D-6: XMP + sRGB-OutputIntent + eingebettete TTF + Quelldatei als Attachment
    # W9/R5 (Release-Blocker): bei pseudo=1 wird NUR die pseudonymisierte Kopie eingebettet
    if pseudo:
        raw, source_name = _pseudo_raw(request, row, doc)
    else:
        raw = storage.load_raw(settings.data_dir, row["storage_path"])
        source_name = row["filename"]
    pdf = make_pdfa3b(
        pdf, source_name=source_name, source_bytes=raw, title=doc.title, creator=doc.creator, version=doc.version
    )
    fname = f"{slugify(doc.title or 'organigramm')}-{doc.version or 'stand'}.pdf"
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": content_disposition(fname), "Cache-Control": "no-cache"},
    )


@router.get("/compare")
def compare_docs(request: Request, a: str = Query(...), b: str = Query(...)) -> dict[str, Any]:
    """Versionsvergleich (UC 1b / W3): Diff zweier hochgeladener Staende a (alt) -> b (neu)."""
    _row_a, doc_a = _load_doc(request, a)
    _row_b, doc_b = _load_doc(request, b)
    return compare_documents(doc_a, doc_b)


@router.get("/documents/{uuid}/report")
def get_report(request: Request, uuid: str) -> dict[str, object]:
    """Konsistenz-Report (UC2) inkl. Kennzahlen (UC4): Referat ohne Leitung, doppelte Leitung, N.N., fehlende Eltern."""
    _row, doc = _load_doc(request, uuid)
    result = build_report(doc).as_dict()
    result["metrics"] = compute_metrics(doc)
    return result


@router.get("/documents/{uuid}/report/export")
def export_report(request: Request, uuid: str, format: str = Query("wiki"), pseudo: bool = Query(False)) -> Response:
    """D-97: Bericht (Kennzahlen und Befunde) als Wiki-Text (MediaWiki/BlueSpice) oder Markdown."""
    if format not in TEXT_FORMATS:
        raise HTTPException(
            status_code=400, detail=f"unbekanntes Format '{format}' für den Bericht (erlaubt: {sorted(TEXT_FORMATS)})"
        )
    row, doc = _load_doc(request, uuid)
    if pseudo:
        doc = _pseudonymize(request, row, doc)
    content = render_report(doc, format, status=row["status"] or "")
    stem = "bericht-" + slugify(doc.title or "organigramm")
    if pseudo:
        stem = f"{stem}-pseudonymisiert"
    fname = f"{stem}-{doc.version or 'stand'}.{TEXT_EXT[format]}"
    return Response(
        content=content.encode("utf-8"),
        media_type=TEXT_FORMATS[format],
        headers={"Content-Disposition": content_disposition(fname), "Cache-Control": "no-cache"},
    )


@router.get("/documents/{uuid}/metrics")
def get_metrics(request: Request, uuid: str) -> dict[str, object]:
    """UC4: Kennzahlen pro Organigramm (JSON)."""
    _row, doc = _load_doc(request, uuid)
    return compute_metrics(doc)


@router.get("/documents/{uuid}/metrics.csv")
def get_metrics_csv(request: Request, uuid: str, sep: str = Query("semicolon")) -> Response:
    """UC4: Kennzahlen als CSV/Excel-Export (UTF-8-BOM; Semikolon fuer de-Excel, ?sep=comma)."""
    row, doc = _load_doc(request, uuid)
    content = metrics_csv(compute_metrics(doc), sep="," if sep == "comma" else ";")
    return Response(
        content=content.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": content_disposition(f"kennzahlen-{row['filename']}.csv"),
            "Cache-Control": "no-cache",
        },
    )


@router.get("/documents/{uuid}/search")
def search_documents(request: Request, uuid: str, q: str = Query("")) -> dict[str, object]:
    """UC3: serverseitige Volltextsuche ueber Einheiten, Posten, Kontakt, Adresse."""
    _row, doc = _load_doc(request, uuid)
    return search_document(doc, q)


@router.get("/documents/{uuid}/reachability")
def get_reachability(request: Request, uuid: str, unit: str = Query(...)) -> dict[str, object]:
    """UC3: Erreichbarkeitsfinder - Kontakt/Adresse + Stellvertretungs-Kette einer Einheit."""
    _row, doc = _load_doc(request, uuid)
    result = reachability(doc, unit)
    if result is None:
        raise HTTPException(status_code=404, detail="Einheit nicht gefunden")
    return result


@router.get("/documents/{uuid}/gvpl")
def get_gvpl(
    request: Request, uuid: str, unit: str | None = Query(None), pseudo: bool = Query(False)
) -> dict[str, Any]:
    """D-87: Geschaeftsverteilungsplan lesend, Aufgaben mit aktuellem Namen und Pfad der Einheit;
    ``unit`` filtert auf die Aufgaben einer Einheit, ``pseudo=1`` wie bei den Exporten."""
    row, doc = _load_doc(request, uuid)
    if pseudo:
        doc = _pseudonymize(request, row, doc)
    try:
        return gvpl_view(doc, unit)
    except KeyError:
        raise HTTPException(status_code=404, detail="Einheit nicht gefunden") from None


@router.get("/documents/{uuid}/file")
def get_file(request: Request, uuid: str, pseudo: bool = Query(False)) -> Response:
    row, doc = _load_doc(request, uuid)
    settings = get_settings(request)
    raw = storage.load_raw(settings.data_dir, row["storage_path"])
    fname = row["filename"]
    if pseudo:
        raw, fname = _pseudo_raw(request, row, doc)  # Quellformat bleibt erhalten, Name mit -pseudonymisiert
    media = {"json": "application/json", "ttl": "text/turtle"}.get(row["format"], "application/pdf")
    return Response(
        content=raw,
        media_type=media,
        headers={"Content-Disposition": content_disposition(fname), "Cache-Control": "no-cache"},
    )


EXPORT_FORMATS = {"json": "application/json", "ttl": "text/turtle", "kiras": "application/json", **TEXT_FORMATS}
EXPORT_EXT = {"json": "json", "ttl": "ttl", "kiras": "kiras.json", **TEXT_EXT}  # kiras: D-85, wiki/md: D-97


@router.get("/documents/{uuid}/export")
def export_document(
    request: Request,
    uuid: str,
    format: str = Query("json"),
    pseudo: bool = Query(False),
    details: bool = Query(False),
) -> Response:
    """W22 (D-66): geprüftes Modell als JSON oder TTL exportieren - auch für per PDF
    importierte Dokumente (das gespeicherte PDF bleibt Quellformat, /file liefert es).
    D-85: ``format=kiras`` liefert den Geschäftsverteilungsplan im Format von KIRAS.
    D-97: ``format=wiki`` (MediaWiki/BlueSpice) und ``format=md`` (Markdown) liefern das
    Organigramm als Text; ``details=1`` fügt Zweck, Kontakt, Anschrift und Bemerkungen hinzu."""
    if format not in EXPORT_FORMATS:
        raise HTTPException(
            status_code=400, detail=f"unbekanntes Exportformat '{format}' (erlaubt: {sorted(EXPORT_FORMATS)})"
        )
    row, doc = _load_doc(request, uuid)
    if pseudo:
        doc = _pseudonymize(request, row, doc)
    if format in TEXT_FORMATS:
        content: bytes = render_organigramm(doc, format, status=row["status"] or "", details=details).encode("utf-8")
    else:
        content = serialize(doc, format)
    stem = slugify(doc.title or "organigramm")
    if pseudo:
        stem = f"{stem}-pseudonymisiert"
    fname = f"{stem}-{doc.version or 'stand'}.{EXPORT_EXT[format]}"
    return Response(
        content=content,
        media_type=EXPORT_FORMATS[format],
        headers={"Content-Disposition": content_disposition(fname), "Cache-Control": "no-cache"},
    )


@router.post("/documents/{uuid}/pseudonymize", status_code=201)
def pseudonymize_stored(request: Request, uuid: str) -> JSONResponse:
    """UC5: pseudonymisierte Kopie der Quelldatei als neues Dokument in die History laden."""
    require_role(request, "editor")  # UC7
    settings = get_settings(request)
    row, doc = _load_doc(request, uuid)
    if row["format"] == "pdf":  # W14: PDF-Text-Pseudonymisierung erst mit W13 (UC 9)
        raise HTTPException(status_code=409, detail="Pseudonymisieren von PDF erst nach W13 (UC 9)")
    mapping = _mapping_or_404(request, row)
    opts = _pseudo_opts(request, doc)
    pseudonymize_document(doc, mapping, opts)  # Mapping erweitern
    try:
        save_mapping(settings.data_dir, row["uuid"], mapping)
    except ValueError:
        raise HTTPException(status_code=404, detail="Dokument nicht gefunden") from None
    raw = storage.load_raw(settings.data_dir, row["storage_path"])
    praw = pseudonymize_raw(row["filename"], raw, mapping, opts)
    name = storage.sanitize_filename(f"{row['filename']}-pseudonymisiert")
    saved = _speichern(request, settings.data_dir, name, praw)
    new_row = {
        "uuid": saved.uuid,
        "title": f"{doc.title or row['filename']} (pseudonymisiert)",
        "version": doc.version,
        "format": doc.source_format,
        "filename": name,
        "sha256": saved.sha256,
        "size": saved.size,
        "uploaded_at": db.utcnow(),
        "unit_count": doc.unit_count,
        "position_count": doc.position_count,
        "status": "entwurf",
        "storage_path": saved.storage_path,
    }
    db.insert_document(get_conn(request), new_row)
    cleanup_storage(request)
    return JSONResponse(status_code=201, content={"created": [_summary(new_row, settings)]})


# --- Darstellung anpassen (D-73): Reihenfolge und Farbe je Kaestchen ------------------------


async def _darstellung_input(
    request: Request, uuid: str
) -> tuple[dict[str, Any], OrgDocument, dict[str, Any], darstellung.Changes, bytes]:
    """Body pruefen, Aenderungen gegen das Dokument validieren und in die Quelldatei schreiben."""
    require_role(request, "editor")  # UC7: wie Upload
    try:
        payload = await request.json()
    except ValueError:
        raise HTTPException(status_code=400, detail="ungueltiger JSON-Body (erwartet: {changes})") from None
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Body muss ein Objekt sein")
    row, doc = _load_doc(request, uuid)
    if row["format"] not in ("json", "ttl"):
        raise HTTPException(status_code=409, detail="Darstellung anpassen geht nur fuer JSON und TTL")
    try:
        changes = darstellung.parse_changes(doc, payload.get("changes"))
        raw = storage.load_raw(get_settings(request).data_dir, row["storage_path"])
        new_raw = darstellung.apply_raw(row["format"], raw, changes, doc)
    except darstellung.DarstellungError as exc:
        raise HTTPException(status_code=400, detail=exc.public) from None
    return row, doc, payload, changes, new_raw


@router.post("/documents/{uuid}/darstellung/vorschau")
async def preview_darstellung(request: Request, uuid: str) -> Response:
    """Karte mit noch nicht gespeicherten Aenderungen (nichts wird gespeichert)."""
    row, _doc, payload, _changes, new_raw = await _darstellung_input(request, uuid)
    layout = str(payload.get("layout") or "tree")
    scheme = str(payload.get("scheme") or "aus")
    if layout not in LAYOUTS:
        raise HTTPException(status_code=400, detail=f"unbekanntes Layout '{layout}' (erlaubt: {sorted(LAYOUTS)})")
    if scheme not in SCHEMES:
        raise HTTPException(status_code=400, detail=f"unbekanntes Farbschema '{scheme}' (erlaubt: {sorted(SCHEMES)})")
    doc = parse_document(row["filename"], new_raw)
    _need_matrix(doc, layout)
    match = payload.get("match")
    matches = {str(m) for m in match if m} if isinstance(match, list) else None
    svg = render_svg(
        doc,
        make_layout(doc, layout),
        selected=str(payload.get("selected") or "") or None,
        matches=matches,
        scheme=scheme,
        relations=payload.get("rels", True) is not False,
    )
    return Response(content=svg, media_type="image/svg+xml", headers={"Cache-Control": "no-store"})


@router.post("/documents/{uuid}/darstellung", status_code=201)
async def save_darstellung(request: Request, uuid: str) -> JSONResponse:
    """Aenderungen als neues Dokument (Entwurf) in den Verlauf legen; das Original bleibt."""
    row, _doc, _payload, changes, new_raw = await _darstellung_input(request, uuid)
    if changes.empty:
        raise HTTPException(status_code=400, detail="keine Aenderungen")
    settings = get_settings(request)
    doc = parse_document(row["filename"], new_raw)
    stem, dot, ext = row["filename"].rpartition(".")
    base = (stem or row["filename"]).removesuffix("-darstellung")
    name = storage.sanitize_filename(f"{base}-darstellung.{ext}" if dot else f"{base}-darstellung")
    saved = _speichern(request, settings.data_dir, name, new_raw)
    suffix = " (Darstellung angepasst)"
    title = str(row.get("title") or doc.title or name)
    new_row = {
        "uuid": saved.uuid,
        "title": title if title.endswith(suffix) else title + suffix,
        "version": doc.version,
        "format": doc.source_format,
        "filename": name,
        "sha256": saved.sha256,
        "size": saved.size,
        "uploaded_at": db.utcnow(),
        "unit_count": doc.unit_count,
        "position_count": doc.position_count,
        "status": "entwurf",
        "storage_path": saved.storage_path,
    }
    db.insert_document(get_conn(request), new_row)
    cleanup_storage(request)
    return JSONResponse(status_code=201, content={"created": [_summary(new_row, settings)]})


async def _gvpl_edit_input(request: Request, uuid: str) -> tuple[dict[str, Any], OrgDocument, list[str], bytes]:
    """D-90: GVPL-Bearbeitung pruefen und in die Quelldatei schreiben (Rollen und Formate wie
    bei der Darstellung, D-73). Rueckgabe: Zeile, neu eingelesenes Dokument, Hinweise, Rohdaten."""
    require_role(request, "editor")
    payload = await _wizard_payload(request)
    row, doc = _load_doc(request, uuid)
    if row["format"] not in ("json", "ttl"):
        raise HTTPException(status_code=409, detail="Geschaeftsverteilungsplan bearbeiten geht nur fuer JSON und TTL")
    settings = get_settings(request)
    raw = storage.load_raw(settings.data_dir, row["storage_path"])

    def work() -> tuple[OrgDocument, bytes]:
        gv, _notes = gvpl_edit.parse_edit(doc, payload)
        new_raw = gvpl_edit.apply_raw(row["format"], raw, gv, doc)
        if len(new_raw) > settings.max_upload_mb * 1024 * 1024:  # Advisor W45: TTL waechst stark
            raise HTTPException(status_code=413, detail=f"Ergebnis groesser als {settings.max_upload_mb} MB")
        return parse_document(row["filename"], new_raw), new_raw

    try:  # rechenintensiv: nicht in der Event-Loop (Advisor W45)
        new_doc, new_raw = await run_in_threadpool(work)
    except gvpl_edit.GvplEditError as exc:
        raise HTTPException(status_code=400, detail=exc.public) from None
    return row, new_doc, list(new_doc.gvpl_issues), new_raw


@router.post("/documents/{uuid}/gvpl/vorschau")
async def preview_gvpl(request: Request, uuid: str) -> dict[str, Any]:
    """D-90: GVPL so, wie er nach dem Speichern aussaehe (Name und Pfad je Aufgabe), plus Hinweise;
    nichts wird gespeichert."""
    _row, new_doc, notes, _raw = await _gvpl_edit_input(request, uuid)
    return {**gvpl_view(new_doc), "notes": notes}


@router.post("/documents/{uuid}/gvpl", status_code=201)
async def save_gvpl(request: Request, uuid: str) -> JSONResponse:
    """D-90: bearbeiteten GVPL als neues Dokument (Entwurf) in den Verlauf legen; das Original
    und freigegebene Staende bleiben unveraendert (wie D-73)."""
    row, doc, notes, new_raw = await _gvpl_edit_input(request, uuid)
    settings = get_settings(request)
    stem, dot, ext = row["filename"].rpartition(".")
    base = (stem or row["filename"]).removesuffix("-gvpl")
    name = storage.sanitize_filename(f"{base}-gvpl.{ext}" if dot else f"{base}-gvpl")
    saved = _speichern(request, settings.data_dir, name, new_raw)
    suffix = " (Geschäftsverteilungsplan bearbeitet)"
    title = str(row.get("title") or doc.title or name)
    new_row = {
        "uuid": saved.uuid,
        "title": title if title.endswith(suffix) else title + suffix,
        "version": doc.version,
        "format": doc.source_format,
        "filename": name,
        "sha256": saved.sha256,
        "size": saved.size,
        "uploaded_at": db.utcnow(),
        "unit_count": doc.unit_count,
        "position_count": doc.position_count,
        "status": "entwurf",
        "storage_path": saved.storage_path,
    }
    db.insert_document(get_conn(request), new_row)
    cleanup_storage(request)
    return JSONResponse(status_code=201, content={"created": [_summary(new_row, settings)], "notes": notes})


@router.delete("/documents/{uuid}")
def delete_document(request: Request, uuid: str) -> dict[str, Any]:
    require_role(request, "admin")  # UC7: Loeschen nur admin
    settings = get_settings(request)
    row = db.delete_document(get_conn(request), uuid)
    if row is None:
        raise HTTPException(status_code=404, detail="Dokument nicht gefunden")
    storage.delete_raw(settings.data_dir, row["storage_path"])
    delete_mapping(settings.data_dir, row["uuid"])  # W12/D-45: Pseudonym-Mapping mitloeschen (DSGVO)
    return {"deleted": uuid}
