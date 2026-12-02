"""Ablage der hochgeladenen Originaldateien unter {data_dir}/uploads/.

Der Ablagename ist <uuid><endung>; der Originalname steht nur in der Datenbank. Zugriff nur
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


# Endungen, die im Ablagepfad vorkommen duerfen. Der Originalname steht nur in der Datenbank.
_EXTENSIONS = (".json", ".jsonld", ".ttl", ".pdf")


def _extension(filename: str) -> str:
    lower = filename.lower()
    for ext in _EXTENSIONS:
        if lower.endswith(ext):
            return ext
    return ".bin"


def save_upload(data_dir: str | Path, filename: str, content: bytes) -> SavedFile:
    """Legt den Inhalt unter uploads/<uuid><endung> ab. Der Name von aussen fliesst nicht in den
    Pfad ein (nur die Endung aus einer festen Liste), so ist kein Pfad-Traversal moeglich."""
    uploads = Path(data_dir) / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    uid = uuidlib.uuid4().hex[:12]
    rel = f"uploads/{uid}{_extension(filename)}"
    (Path(data_dir) / rel).write_bytes(content)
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
