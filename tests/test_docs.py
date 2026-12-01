"""Doku-Konsistenz: CHANGELOG [Unreleased], README-Version, Handbuch-Paritaet de/en."""

import re
from pathlib import Path

from app import __version__

REPO = Path(__file__).resolve().parents[1]


def test_changelog_has_unreleased() -> None:
    text = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "## [Unreleased]" in text


def test_readme_version_matches_app() -> None:
    for name in ("README.md", "README.en.md"):
        text = (REPO / name).read_text(encoding="utf-8")
        assert __version__ in text, f"{name} nennt nicht die App-Version {__version__}"


HANDBUCH_PAIRS = [
    ("02-benutzerhandbuch.md", "02-benutzerhandbuch.en.md"),
    ("07-benutzerhandbuch-bilder.md", "07-benutzerhandbuch-bilder.en.md"),
]


def test_handbooks_same_structure() -> None:
    """D-43: Paritaet ueber die Abschnitts-Nummern (## 1., ## 2., ...); die en-Ueberschriften
    sind in die jeweilige Landessprache uebersetzt (nicht mehr byte-gleich zur de-Version)."""

    def headings(name: str) -> list[tuple[str, str]]:
        text = (REPO / "docs" / name).read_text(encoding="utf-8")
        out: list[tuple[str, str]] = []
        for line in text.splitlines():
            if line.startswith("## "):
                m = re.match(r"^##\s+(\d+)\.\s*(.*)$", line)
                out.append((m.group(1) if m else "", m.group(2) if m else line[3:].strip()))
        return out

    for de_name, en_name in HANDBUCH_PAIRS:
        de = headings(de_name)
        en = headings(en_name)
        assert [n for n, _ in de] == [n for n, _ in en], (
            f"Abschnitts-Nummern verletzt ({de_name} vs {en_name}):\nde={de}\nen={en}"
        )
        assert len(de) >= 5
        assert [t for _, t in de] != [t for _, t in en], f"{en_name}: Ueberschriften nicht uebersetzt (D-43)"


def test_env_example_covers_settings() -> None:
    """Jede ORGT_*-Einstellung aus app/config.py ist in .env.example dokumentiert."""
    import app.config as cfg

    env = (REPO / ".env.example").read_text(encoding="utf-8")
    for field in cfg.Settings.model_fields:
        assert f"ORGT_{field.upper()}=" in env, f"ORGT_{field.upper()} fehlt in .env.example"
