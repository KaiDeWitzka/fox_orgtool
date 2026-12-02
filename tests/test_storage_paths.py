"""Regression (D-58, CodeQL py/path-injection): der Name von aussen fliesst nicht in den Ablagepfad."""

import re
from pathlib import Path

import pytest

from app import storage


@pytest.mark.parametrize(
    ("name", "ext"),
    [
        ("../../../draussen.json", ".json"),
        ("..\\..\\x.TTL", ".ttl"),
        ("/abs/pfad.pdf", ".pdf"),
        ("..", ".bin"),
        ("", ".bin"),
        ("a/../../b.jsonld", ".jsonld"),
    ],
)
def test_save_upload_nutzt_nur_uuid_und_endung(tmp_path: Path, name: str, ext: str) -> None:
    saved = storage.save_upload(tmp_path, name, b"{}")
    assert re.fullmatch(rf"uploads/[0-9a-f]{{12}}{re.escape(ext)}", saved.storage_path)
    target = (tmp_path / saved.storage_path).resolve()
    assert target.parent == (tmp_path / "uploads").resolve()
    assert storage.load_raw(tmp_path, saved.storage_path) == b"{}"
    assert not (tmp_path / "draussen.json").exists()
