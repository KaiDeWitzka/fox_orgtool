"""Ablage der hochgeladenen Originaldateien unter {data_dir}/uploads/.

Dateinamen werden sanitisiert; der UUID-Praefix verhindert Kollisionen. Zugriff nur
ueber die API, nie direkt als statischer Pfad (kein Directory Listing, kein Pfad-Traversal).
"""

import hashlib
import re
import uuid as uuidlib
from pathlib import Path
from typing import NamedTuple


class SavedFile(NamedTuple):
    uuid: str
    storage_path: str
    sha256: str
    size: int


def sanitize_filename(name: str) -> str:
    base = name.replace("\\", "/").rsplit("/", 1)[-1]
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return base[:120] or "datei"


def save_upload(data_dir: str | Path, filename: str, content: bytes) -> SavedFile:
    uploads = Path(data_dir) / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    safe = sanitize_filename(filename)
    uid = uuidlib.uuid4().hex[:12]
    rel = f"uploads/{uid}_{safe}"
    base = uploads.resolve()
    path = (Path(data_dir) / rel).resolve()
    # Zweite Sperre neben sanitize_filename: Ziel muss direkt unter uploads/ liegen.
    if path.parent != base:
        raise ValueError("Pfad liegt nicht unter uploads/")
    path.write_bytes(content)
    return SavedFile(uuid=uid, storage_path=rel, sha256=hashlib.sha256(content).hexdigest(), size=len(content))


def load_raw(data_dir: str | Path, storage_path: str) -> bytes:
    """Lädt eine gespeicherte Datei; nur Pfade innerhalb von uploads/ sind zulaessig."""
    base = (Path(data_dir) / "uploads").resolve()
    target = (Path(data_dir) / storage_path).resolve()
    if base not in target.parents:
        raise ValueError("Pfad liegt nicht unter uploads/")
    return target.read_bytes()


def delete_raw(data_dir: str | Path, storage_path: str) -> None:
    base = (Path(data_dir) / "uploads").resolve()
    target = (Path(data_dir) / storage_path).resolve()
    if base in target.parents and target.exists():
        target.unlink()
