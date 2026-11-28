"""Guard: Die Originaldaten duerfen niemals ins Repo gelangen — weder in Dateien noch in
Commit-Messages (nur pseudonymisierte Beispiele mit base URI example.org erlaubt).

Marker: Dateiname des Originals, die produktive Datensatz-Basis-URI sowie typische
Einheiten-Namen des Originals. Die pseudonymisierten Beispiele (examples/) muessen dagegen
example.org verwenden. CI scannt zusaetzlich die volle History mit gitleaks.
"""

import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
FORBIDDEN = [
    b"Organigramm 15.08.2026",
    b"technologiestiftung.github.io/DATENREPO",
    b"CISO Bund",
    b"Normenkontrollrat",
    b"Beauftragte im Bundesministerium",
]
SKIP_DIRS = {
    ".git",
    ".venv",
    "node_modules",
    "data",
    "reports",
    "__pycache__",
    ".mypy_cache",
    ".ruff_cache",
    ".pytest_cache",
}


def _iter_files() -> list[Path]:
    out = []
    for p in REPO.rglob("*"):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.name == "test_no_real_data.py":
            continue  # dieser Guard enthaelt die Marker absichtlich als Literale
        if p.stat().st_size > 5_000_000:
            continue
        out.append(p)
    return out


def test_no_real_data_markers_in_repo() -> None:
    offenders = []
    for p in _iter_files():
        try:
            data = p.read_bytes()
        except OSError:
            continue
        for marker in FORBIDDEN:
            if marker in data:
                offenders.append(f"{p.relative_to(REPO)} enthaelt {marker.decode()}")
    assert not offenders, "Realdaten-Marker im Repo:\n" + "\n".join(offenders)


def test_examples_are_pseudonymized() -> None:
    import json
    import re

    for name in ("organigramm-beispiel.json", "organigramm-beispiel.ttl"):
        data = (REPO / "examples" / name).read_bytes()
        # verankerte Pruefung auf die Basis-URI (kein Substring-Match, CodeQL py/incomplete-url-substring-sanitization)
        uris = re.findall(rb"https://([A-Za-z0-9.-]+)/", data)
        assert uris and all(u == b"example.org" for u in uris), (
            f"{name} muss ausschliesslich example.org als Host nutzen"
        )
        if name.endswith(".json"):
            doc = json.loads(data)
            doc_uri = doc["document"]["uri"]["uri"]
            assert doc_uri.startswith("https://example.org/")
        for marker in FORBIDDEN:
            assert marker not in data


def test_no_real_data_markers_in_pr_commit_messages() -> None:
    """Commit-Messages des Branches (origin/main..HEAD) duerfen keine Realdaten-Marker enthalten."""
    try:
        out = subprocess.run(
            ["git", "-C", str(REPO), "log", "--format=%B", "origin/main..HEAD"],
            capture_output=True,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired):
        pytest.skip("git nicht verfuegbar")
    if out.returncode != 0 or not out.stdout.strip():
        pytest.skip("keine Branch-History gegen origin/main verfuegbar (shallow checkout)")
    for marker in FORBIDDEN:
        assert marker not in out.stdout, f"Realdaten-Marker in Commit-Message: {marker.decode()}"
