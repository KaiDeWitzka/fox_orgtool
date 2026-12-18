"""Basis-Image und Runtime-Stufe (D-72): Python 3.14, per Digest gepinnt, ohne pip."""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DOCKERFILE = (REPO / "Dockerfile").read_text(encoding="utf-8")


def _stages() -> list[tuple[str, str]]:
    return re.findall(r"^FROM (python:\S+) AS (\w+)$", DOCKERFILE, flags=re.M)


def test_python_stufen_auf_314_und_per_digest_gepinnt() -> None:
    stages = _stages()
    assert {name for _, name in stages} == {"build", "runtime"}
    for image, _ in stages:
        assert re.fullmatch(r"python:3\.14-slim@sha256:[0-9a-f]{64}", image), image
    assert len({image for image, _ in stages}) == 1  # Build und Runtime auf demselben Stand


def test_runtime_stufe_entfernt_pip() -> None:
    """pip des Basis-Images brachte verwundbare Kopien von msgpack/urllib3/setuptools mit."""
    runtime = DOCKERFILE.split(" AS runtime", 1)[1]
    assert "python -m pip uninstall -y --root-user-action=ignore pip" in runtime
    assert "rm -rf /usr/local/lib/python3*/ensurepip /usr/local/bin/pip /usr/local/bin/pip3*" in runtime
    assert '! python -c "import pip"' in runtime  # Build bricht ab, falls pip doch bleibt


def test_runtime_stufe_zieht_gefixte_systempakete() -> None:
    """Trivy-Gate (HIGH): Pakete mit gefixtem CVE werden ausdruecklich installiert, solange das
    Basis-Image sie noch alt mitbringt (kein apt-get upgrade, siehe Kommentar im Dockerfile)."""
    runtime = DOCKERFILE.split(" AS runtime", 1)[1]
    install = runtime.split("install -y --no-install-recommends", 1)[1].split("&&", 1)[0]
    # shadow-utils (login.defs, passwd): CVE-2026-150246 HIGH, Fix 1:4.17.5-0+deb13u1
    for pkg in ("libc6", "libc-bin", "libzstd1", "libssl3t64", "openssl", "login.defs", "passwd"):
        assert re.search(rf"^\s+{re.escape(pkg)} \\$", install, flags=re.M), pkg


def test_ci_prueft_pip_im_fertigen_image() -> None:
    ci = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "Image enthaelt kein pip (D-72)" in ci
    assert "find_spec('pip')" in ci


def test_matrix_gelieferte_plus_naechste_version() -> None:
    ci = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert 'python-version: ["3.14", "3.15"]' in ci
    assert "continue-on-error: ${{ matrix.python-version == '3.15' }}" in ci
    ruleset = (REPO / ".github" / "rulesets" / "protect-main.json").read_text(encoding="utf-8")
    assert '"test (3.14)"' in ruleset and '"test (3.15)"' not in ruleset and '"test (3.12)"' not in ruleset
