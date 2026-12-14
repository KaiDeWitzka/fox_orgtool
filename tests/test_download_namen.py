"""Fix (Advisor W41): Download-Namen mit Zeichen ausserhalb von Latin-1.

``metrics.csv`` (und jeder andere Download) baute den Content-Disposition-Kopf aus dem rohen
Datei- oder Dokumentnamen; Zeichen wie der Gedankenstrich fuehrten zu ``UnicodeEncodeError`` und Serverfehler.
Jetzt: ASCII-Ersatz in ``filename`` plus der volle Name nach RFC 5987/6266 in ``filename*``.
"""

import json
from pathlib import Path
from urllib.parse import unquote

import pytest

from app.api import content_disposition

ROOT = Path(__file__).resolve().parent.parent
NAME = "Plan \u2013 Übersicht „2026“.json"


def _upload(client) -> str:
    data = json.loads((ROOT / "examples" / "gvpl-beispiel.json").read_text(encoding="utf-8"))
    data["document"]["title"] = "Behörde \u2013 Plan"
    data["document"]["version"] = "Stand \u2013 Dez"
    raw = json.dumps(data, ensure_ascii=False).encode()
    r = client.post("/api/documents", files={"files": (NAME, raw, "application/json")})
    assert r.status_code == 201, r.text
    return r.json()["created"][0]["uuid"]


@pytest.mark.parametrize(
    "path",
    [
        "metrics.csv",
        "file",
        "file?pseudo=1",
        "svg",
        "pdf?paper=A4",
        "export?format=json",
        "export?format=ttl",
        "export?format=kiras",
        "export?format=json&pseudo=1",
    ],
)
def test_downloads_mit_sonderzeichen(client, path: str) -> None:
    uuid = _upload(client)
    r = client.get(f"/api/documents/{uuid}/{path}")
    assert r.status_code == 200, r.text
    cd = r.headers["content-disposition"]
    cd.encode("latin-1")  # Kopf muss sich kodieren lassen
    assert cd.startswith('attachment; filename="') and "filename*=UTF-8''" in cd
    full = unquote(cd.split("filename*=UTF-8''", 1)[1])
    assert "\u2013" in full  # voller Name bleibt erhalten


def test_metrics_csv_behaelt_den_dateinamen(client) -> None:
    uuid = _upload(client)
    cd = client.get(f"/api/documents/{uuid}/metrics.csv").headers["content-disposition"]
    assert unquote(cd.split("filename*=UTF-8''", 1)[1]) == f"kennzahlen-{NAME}.csv"


@pytest.mark.parametrize(
    ("name", "ascii_name"),
    [
        ("Plan \u2013 Übersicht.csv", "Plan - Ubersicht.csv"),
        ('a"b\\c.json', "a_b_c.json"),
        ("x\r\nX-Evil: 1.json", "x__X-Evil: 1.json"),
        ("日本.json", "_.json"),
        ("", "download"),
    ],
)
def test_content_disposition(name: str, ascii_name: str) -> None:
    cd = content_disposition(name)
    cd.encode("latin-1")
    assert "\r" not in cd and "\n" not in cd
    assert cd.split('filename="', 1)[1].split('"', 1)[0] == ascii_name
    assert unquote(cd.split("filename*=UTF-8''", 1)[1]) == "".join(c for c in name if c >= " " and c != "\x7f")
