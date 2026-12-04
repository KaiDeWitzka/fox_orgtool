"""W11 / Review R10 Punkt 1: reproduzierbare SVG-Ausgabe.

Der Render darf nicht vom PYTHONHASHSEED abhaengen (Set-Iteration in app/layout.py) —
sonst sind Exporte/Screenshots nicht byte-gleich (Diff, Pruefsummen, Release-Artefakte).
Regressionstest: CLI-Render in zwei Subprozessen mit verschiedenen Seeds muss identisch sein.
"""

import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
EXAMPLE = REPO / "examples" / "organigramm-beispiel.ttl"


def _render(layout: str, seed: str, out: Path) -> None:
    env = dict(os.environ, PYTHONHASHSEED=seed)
    r = subprocess.run(
        [sys.executable, "-m", "app", "parse", str(EXAMPLE), "--svg", str(out), "--layout", layout],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr


def test_svg_reproduzierbar_ueber_pythonhashseed(tmp_path) -> None:
    for layout in ("tree", "indented", "sunburst", "radial", "treemap", "force"):
        a = tmp_path / f"{layout}-seed1.svg"
        b = tmp_path / f"{layout}-seed2.svg"
        _render(layout, "1", a)
        _render(layout, "2", b)
        assert a.read_bytes() == b.read_bytes(), f"Layout {layout}: SVG haengt vom PYTHONHASHSEED ab"
