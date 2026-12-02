"""Regression (D-58, CodeQL py/path-injection): save_upload prueft den Zielpfad selbst."""

from pathlib import Path

import pytest

from app import storage


@pytest.mark.parametrize("name", ["../../etc/passwd", "..\\..\\x.json", "/abs/pfad.ttl", "..", "", "a/../../b.json"])
def test_save_upload_bleibt_unter_uploads(tmp_path: Path, name: str) -> None:
    saved = storage.save_upload(tmp_path, name, b"{}")
    target = (tmp_path / saved.storage_path).resolve()
    assert (tmp_path / "uploads").resolve() in target.parents
    assert target.read_bytes() == b"{}"


def test_save_upload_lehnt_pfad_ausserhalb_ab(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Faellt die Bereinigung je aus, greift die Pfadpruefung in save_upload.
    monkeypatch.setattr(storage, "sanitize_filename", lambda n: n)
    with pytest.raises(ValueError, match="uploads"):
        storage.save_upload(tmp_path, "../../../draussen.json", b"{}")
    assert not (tmp_path / "draussen.json").exists()
