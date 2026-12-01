"""SQLite-Persistenz fuer hochgeladene Organigramme (nur Metadaten + Verweis auf Datei).

Die Originaldateien liegen unter {data_dir}/uploads/, die Datenbank unter {data_dir}/orgtool.db.
Personendaten werden nicht separat geloggt; Logs enthalten nur Titel/Version/Counts.
"""

import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    uuid TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    version TEXT NOT NULL DEFAULT '',
    format TEXT NOT NULL,
    filename TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    size INTEGER NOT NULL,
    uploaded_at TEXT NOT NULL,
    unit_count INTEGER NOT NULL,
    position_count INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'entwurf',
    storage_path TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_documents_uploaded ON documents(uploaded_at DESC);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

_lock = threading.RLock()  # reentrant: delete_document ruft get_document auf


def utcnow() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def connect(data_dir: str | Path) -> sqlite3.Connection:
    path = Path(data_dir) / "orgtool.db"
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    with _lock:
        conn.executescript(SCHEMA)
    return conn


def insert_document(conn: sqlite3.Connection, row: dict[str, Any]) -> None:
    with _lock:
        conn.execute(
            "INSERT INTO documents (uuid, title, version, format, filename, sha256, size, uploaded_at,"
            " unit_count, position_count, status, storage_path) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                row["uuid"],
                row["title"],
                row["version"],
                row["format"],
                row["filename"],
                row["sha256"],
                row["size"],
                row["uploaded_at"],
                row["unit_count"],
                row["position_count"],
                row.get("status", "entwurf"),
                row["storage_path"],
            ),
        )
        conn.commit()


def list_documents(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    with _lock:
        cur = conn.execute("SELECT * FROM documents ORDER BY uploaded_at DESC, rowid DESC")
        return [dict(r) for r in cur.fetchall()]


def get_document(conn: sqlite3.Connection, uuid: str) -> dict[str, Any] | None:
    with _lock:
        cur = conn.execute("SELECT * FROM documents WHERE uuid = ?", (uuid,))
        row = cur.fetchone()
        return dict(row) if row else None


def count_documents(conn: sqlite3.Connection) -> int:
    with _lock:
        cur = conn.execute("SELECT COUNT(*) FROM documents")
        return int(cur.fetchone()[0])


def oldest_documents(conn: sqlite3.Connection, limit: int) -> list[dict[str, Any]]:
    """Die aeltesten Eintraege (Ueberhang beim Cap bzw. abgelaufene Retention)."""
    with _lock:
        cur = conn.execute(
            "SELECT * FROM documents ORDER BY uploaded_at ASC, rowid ASC LIMIT ?", (limit,)
        )  # rowid = Einfuegereihenfolge
        return [dict(r) for r in cur.fetchall()]


def delete_document(conn: sqlite3.Connection, uuid: str) -> dict[str, Any] | None:
    with _lock:
        row = get_document(conn, uuid)
        if row is not None:
            conn.execute("DELETE FROM documents WHERE uuid = ?", (uuid,))
            conn.commit()
        return row


def set_status(conn: sqlite3.Connection, uuid: str, status: str) -> None:
    with _lock:
        conn.execute("UPDATE documents SET status = ? WHERE uuid = ?", (status, uuid))
        conn.commit()


def get_setting(conn: sqlite3.Connection, key: str) -> str | None:
    with _lock:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row[0] if row else None


def set_setting(conn: sqlite3.Connection, key: str, value: str) -> None:
    with _lock:
        conn.execute(
            "INSERT INTO settings(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
        conn.commit()


def delete_setting(conn: sqlite3.Connection, key: str) -> None:
    with _lock:
        conn.execute("DELETE FROM settings WHERE key = ?", (key,))
        conn.commit()
