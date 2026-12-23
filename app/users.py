"""UC7 / Welle 8: Benutzer mit Rollen (admin/editor/view).

User-Store liegt im Daten-Volume ({data_dir}/users.json, pbkdf2-Hashes — nie Klartext,
nie im Repo; Guard tests/test_no_real_data.py + gitleaks). Ohne Store greift der
Env-Fallback (ORGT_AUTH_USER/ORGT_AUTH_PASS, Rolle admin). Hat der Store Eintraege,
gewinnt er (Env-Fallback dann inaktiv).
"""

import hashlib
import hmac
import json
import logging
import os
import secrets
from contextlib import suppress
from pathlib import Path
from typing import Any

from .config import Settings

log = logging.getLogger("fox_orgtool")

ROLES = ("view", "editor", "admin")
RANK = {"view": 1, "editor": 2, "admin": 3}
PBKDF2_ITER = 100_000
USERNAME_RE = __import__("re").compile(r"^[A-Za-z0-9_.-]{2,32}$")
# D-119: eine Regel fuer neue Passwoerter, im Formular "Benutzer & Rollen" wie beim Einmal-Link
MIN_PASSWORT = 12


def users_path(data_dir: str | Path) -> Path:
    return Path(data_dir) / "users.json"


def hash_password(password: str, salt: bytes | None = None) -> tuple[str, str]:
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITER)
    return salt.hex(), digest.hex()


def load_users(data_dir: str | Path) -> dict[str, dict[str, str]]:
    p = users_path(data_dir)
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError, OSError:
            return {}
        users = data.get("users", {})
        if not isinstance(users, dict):
            return {}
        out: dict[str, dict[str, str]] = {}
        for name, rec in users.items():
            if not isinstance(rec, dict):
                continue
            out[str(name)] = {
                "salt": str(rec.get("salt", "")),
                "hash": str(rec.get("hash", "")),
                "role": str(rec.get("role", "view")) if str(rec.get("role", "")) in RANK else "view",
            }
            # D-104: Zwei-Faktor (TOTP) - Geheimnis und zuletzt benutzter Zeitschritt
            if rec.get("totp"):
                out[str(name)]["totp"] = str(rec["totp"])
                out[str(name)]["totp_schritt"] = str(rec.get("totp_schritt", "0"))
        return out
    return {}


def save_users(data_dir: str | Path, users: dict[str, dict[str, str]]) -> None:
    p = users_path(data_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps({"users": users}, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    tmp.replace(p)  # atomar
    p.chmod(0o600)  # W9/R8: Least Privilege — Hashes nur fuer die App-UID lesbar


_DUMMY_SALT = bytes(16)  # fest, damit unbekannte User dieselbe PBKDF2-Zeit brauchen


def verify_user(
    data_dir: str | Path, settings: Settings, user: str, password: str, *, env_admin: bool = True
) -> str | None:
    """Rolle des Users oder None. Store gewinnt; ohne Store Env-Fallback (admin), aber nur mit
    env_admin (Modus einzeln). Im Modus mehrere gilt der Env-Admin in keinem Mandanten (D-99)."""
    users = load_users(data_dir)
    if users:
        rec = users.get(user)
        if rec and rec["salt"] and rec["hash"]:
            digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(rec["salt"]), PBKDF2_ITER)
            if hmac.compare_digest(digest.hex(), rec["hash"]):
                return rec["role"]
        else:
            # W9/R8-Hinweis: Dummy-Hash bei unbekanntem User — sonst liesse sich per
            # Antwortzeit erkennen, ob ein Benutzername existiert (User-Enumeration)
            hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), _DUMMY_SALT, PBKDF2_ITER)
        return None
    if (
        env_admin
        and hmac.compare_digest(user, settings.auth_user)
        and bool(settings.auth_pass)
        and hmac.compare_digest(password, settings.auth_pass)
    ):
        return "admin"
    return None


INITIAL_PASSWORD_FILE = "initial-admin-password.txt"  # noqa: S105 - Dateiname, kein Secret


def ensure_default_user(data_dir: str | Path, settings: Settings) -> None:
    """Start: admin sicherstellen (Login-Pflicht, Default an) - analog fox_netmap.

    Mit ORGT_AUTH_PASS wird der Env-Admin (ORGT_AUTH_USER) im Store angelegt bzw. sein
    Passwort aktualisiert - so greift die Env-Aenderung auch gegen einen bestehenden Store
    aus einem frueheren Start (sonst wuerde der Store gewinnen und das neue Passwort nicht
    ziehen). Ohne ORGT_AUTH_PASS und leerem Store: Zufallspasswort in
    initial-admin-password.txt (0600, nie ins Log)."""
    users = load_users(data_dir)
    if settings.auth_pass:
        salt_hex, digest = hash_password(settings.auth_pass)
        rec = users.get(settings.auth_user)
        if not rec or rec.get("hash") != digest or rec.get("role") != "admin":
            # weitere Felder (Zwei-Faktor, D-104) bleiben bei jedem Start erhalten
            users[settings.auth_user] = {**(rec or {}), "salt": salt_hex, "hash": digest, "role": "admin"}
            save_users(data_dir, users)
        with suppress(FileNotFoundError):
            os.remove(Path(data_dir) / INITIAL_PASSWORD_FILE)
        return
    if users:
        return
    password = secrets.token_urlsafe(16)
    salt_hex, digest = hash_password(password)
    save_users(data_dir, {settings.auth_user: {"salt": salt_hex, "hash": digest, "role": "admin"}})
    path = Path(data_dir) / INITIAL_PASSWORD_FILE
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(f"Benutzer: {settings.auth_user}\nPasswort: {password}\n")
    log.warning(
        "ORGT_AUTH_PASS nicht gesetzt: Startpasswort fuer '%s' liegt in %s (nur App-UID lesbar).",
        settings.auth_user,
        path,
    )


def public_user_list(users: dict[str, dict[str, str]]) -> list[dict[str, Any]]:
    """Nie Hashes/Salts nach aussen."""
    return [
        {"name": name, "role": rec["role"], "zwei_faktor": bool(rec.get("totp"))} for name, rec in sorted(users.items())
    ]
