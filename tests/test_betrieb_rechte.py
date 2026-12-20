"""D-108: Die Betreiber-Kommandozeile laeuft nur als Eigentuemer des Datenverzeichnisses.

Gefunden im Test auf Proxmox (Test 1): ``docker compose exec orgtool python -m app mandant ...``
ohne ``-u 10002:10002`` laeuft als root. Neue Dateien gehoeren dann root (0600/0700) und sind fuer
die Anwendung unlesbar, bis der Entrypoint sie beim naechsten Start zurueckgibt."""

from __future__ import annotations

from pathlib import Path

import pytest

from app import mandanten as mm
from app.config import effective_settings


def _basis(tmp_path: Path):
    return effective_settings(
        data_dir=str(tmp_path / "data"),
        auth_enabled=True,
        auth_user="admin",
        auth_pass="",
        mandanten_modus="mehrere",
    )


def test_fremder_benutzer_wird_abgewiesen(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    basis = _basis(tmp_path)
    mm.anlegen(basis, "amt-a", ["a.example.org"])
    eigentuemer = Path(basis.data_dir).stat().st_uid
    monkeypatch.setattr(mm.os, "geteuid", lambda: eigentuemer + 1)

    rc = mm.cli(["anlegen", "amt-x", "--host", "x.example.org"], basis)

    assert rc == 2
    fehler = capsys.readouterr().err
    assert f"-u {eigentuemer}:{eigentuemer}" in fehler
    assert "amt-x" not in mm.lade_register(basis.data_dir)
    assert not mm.mandant_verzeichnis(basis.data_dir, "amt-x").exists()


def test_eigentuemer_darf(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    basis = _basis(tmp_path)
    mm.anlegen(basis, "amt-a", ["a.example.org"])

    assert mm.cli(["anlegen", "amt-b", "--host", "b.example.org"], basis) == 0
    assert "amt-b" in mm.lade_register(basis.data_dir)
    assert "Einmal-Link" in capsys.readouterr().out


def test_noch_kein_datenverzeichnis(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Vor dem ersten Start gibt es nichts zu schuetzen; die Pruefung greift dann nicht."""
    basis = _basis(tmp_path)
    monkeypatch.setattr(mm.os, "geteuid", lambda: 4242)
    mm.pruefe_eigentuemer(basis.data_dir)
