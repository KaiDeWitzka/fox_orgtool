"""UC7 / Welle 8: Benutzer mit Rollen (admin/editor/view).

User-Store liegt im Daten-Volume ({data_dir}/users.json, pbkdf2-Hashes — nie Klartext,
nie im Repo; Guard tests/test_no_real_data.py + gitleaks). Ohne Store greift der
Env-Fallback (ORGT_AUTH_USER/ORGT_AUTH_PASS, Rolle admin). Hat der Store Eintraege,
gewinnt er (Env-Fallback dann inaktiv).
"""

import hashlib
import hmac
import json
import os
from pathlib import Path
from typing import Any

from .config import Settings

ROLES = ("view", "editor", "admin")
RANK = {"view": 1, "editor": 2, "admin": 3}
PBKDF2_ITER = 100_000
USERNAME_RE = __import__("re").compile(r"^[A-Za-z0-9_.-]{2,32}$")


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
        except (json.JSONDecodeError, OSError):
            return {}
        users = data.get("users", {})
        if not isinstance(users, dict):
            return {}
        return {
            str(name): {
                "salt": str(rec.get("salt", "")),
                "hash": str(rec.get("hash", "")),
                "role": str(rec.get("role", "view")) if str(rec.get("role", "")) in RANK else "view",
            }
            for name, rec in users.items()
            if isinstance(rec, dict)
        }
    return {}


def save_users(data_dir: str | Path, users: dict[str, dict[str, str]]) -> None:
    p = users_path(data_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps({"users": users}, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    tmp.replace(p)  # atomar
    p.chmod(0o600)  # W9/R8: Least Privilege — Hashes nur fuer die App-UID lesbar


_DUMMY_SALT = bytes(16)  # fest, damit unbekannte User dieselbe PBKDF2-Zeit brauchen


def verify_user(data_dir: str | Path, settings: Settings, user: str, password: str) -> str | None:
    """Rolle des Users oder None. Store gewinnt; ohne Store Env-Fallback (admin)."""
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
        hmac.compare_digest(user, settings.auth_user)
        and bool(settings.auth_pass)
        and hmac.compare_digest(password, settings.auth_pass)
    ):
        return "admin"
    return None


def public_user_list(users: dict[str, dict[str, str]]) -> list[dict[str, Any]]:
    """Nie Hashes/Salts nach aussen."""
    return [{"name": name, "role": rec["role"]} for name, rec in sorted(users.items())]
