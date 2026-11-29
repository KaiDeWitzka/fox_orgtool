"""Rulesets unter .github/rulesets/ (D-29): gueltige Regeltypen und nur Pflicht-Checks,
die ein Workflow im Repo tatsaechlich erzeugt. Ein Pflicht-Check, den es nicht gibt,
blockiert ohne Bypass jeden Merge auf main."""

import json
import re
from pathlib import Path

import app

ROOT = Path(__file__).resolve().parents[1]
RULESETS = ROOT / ".github" / "rulesets"
WORKFLOWS = ROOT / ".github" / "workflows"
GITHUB_ACTIONS_APP_ID = 15368

# Regeltypen laut GitHub REST API "Create a repository ruleset"
VALID_RULE_TYPES = {
    "creation",
    "update",
    "deletion",
    "required_linear_history",
    "merge_queue",
    "required_deployments",
    "required_signatures",
    "pull_request",
    "required_status_checks",
    "non_fast_forward",
    "commit_message_pattern",
    "commit_author_email_pattern",
    "committer_email_pattern",
    "branch_name_pattern",
    "tag_name_pattern",
    "workflows",
    "code_scanning",
    "code_quality",
    "code_coverage",
    "copilot_code_review",
    "license_compliance_scanning",
    "file_path_restriction",
    "max_file_path_length",
    "file_extension_restriction",
    "max_file_size",
}


def _load(name: str) -> dict:
    return json.loads((RULESETS / name).read_text(encoding="utf-8"))


def _rule(rs: dict, typ: str) -> dict:
    found = [r for r in rs["rules"] if r["type"] == typ]
    assert len(found) == 1, f"Regel {typ} fehlt oder doppelt in {rs['name']}"
    return found[0]


def _list(text: str, key: str) -> list[str]:
    m = re.search(rf"{key}:\s*\[([^\]]*)\]", text)
    assert m, f"{key} nicht gefunden"
    return [v.strip().strip("\"'") for v in m.group(1).split(",") if v.strip()]


def _produced_checks() -> set[str]:
    """Check-Namen, die die GitHub-Actions-Workflows bei einem Pull Request erzeugen."""
    ci = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    codeql = (WORKFLOWS / "codeql.yml").read_text(encoding="utf-8")
    gitleaks = (WORKFLOWS / "gitleaks.yml").read_text(encoding="utf-8")
    checks = set()
    assert re.search(r"^  test:\s*$", ci, re.M)
    checks |= {f"test ({v})" for v in _list(ci, "python-version")}
    if re.search(r"^  docker:\s*$", ci, re.M):
        checks.add("docker")
    if re.search(r"^  scan:\s*$", gitleaks, re.M) and "pull_request" in gitleaks:
        checks.add("scan")
    if "name: CodeQL ${{ matrix.language }}" in codeql:
        checks |= {f"CodeQL {lang}" for lang in _list(codeql, "language")}
    return checks


def test_rulesets_haben_nur_gueltige_regeltypen() -> None:
    for f in sorted(RULESETS.glob("*.json")):
        rs = json.loads(f.read_text(encoding="utf-8"))
        types = {r["type"] for r in rs["rules"]}
        assert types <= VALID_RULE_TYPES, f"{f.name}: ungueltig {types - VALID_RULE_TYPES}"
        assert rs["enforcement"] == "active"


def test_main_pflichtchecks_existieren_in_workflows() -> None:
    rs = _load("protect-main.json")
    assert rs["target"] == "branch"
    assert rs["conditions"]["ref_name"]["include"] == ["~DEFAULT_BRANCH"]
    checks = _rule(rs, "required_status_checks")["parameters"]["required_status_checks"]
    contexts = {c["context"] for c in checks}
    assert contexts, "keine Pflicht-Checks"
    assert contexts <= _produced_checks(), f"Check ohne Workflow: {contexts - _produced_checks()}"
    # alle Pflicht-Checks kommen von GitHub Actions (der Sammel-Check "CodeQL" nicht!)
    assert {c["integration_id"] for c in checks} == {GITHUB_ACTIONS_APP_ID}


def test_main_regeln_und_kein_deadlock() -> None:
    rs = _load("protect-main.json")
    for typ in ("deletion", "non_fast_forward", "required_linear_history", "code_scanning"):
        _rule(rs, typ)
    pr = _rule(rs, "pull_request")["parameters"]
    # lineare Historie verlangt Squash/Rebase, kein Merge-Commit
    assert set(pr["allowed_merge_methods"]) == {"squash", "rebase"}
    # PRs laufen unter Kais Konto: eigene PRs kann man nicht freigeben -> keine Pflicht-Approvals
    assert pr["required_approving_review_count"] == 0
    assert not pr.get("require_extra_approval_for_unattributed_changes", False)


def test_tags_geschuetzt_und_namensmuster_passt_zu_release() -> None:
    rs = _load("protect-tags.json")
    assert rs["target"] == "tag"
    assert rs["bypass_actors"] == []
    _rule(rs, "deletion")
    _rule(rs, "update")
    pattern = _rule(rs, "tag_name_pattern")["parameters"]
    assert pattern["operator"] == "regex" and pattern["negate"] is False
    rx = re.compile(pattern["pattern"])
    assert rx.match(f"v{app.__version__}")
    for ok in ("v0.1.0", "v1.2.3", "v1.2.3-rc.1"):
        assert rx.match(ok), ok
    for bad in ("1.2.3", "v1.2", "latest", "v1.2.3 x"):
        assert not rx.match(bad), bad
    # release.yml reagiert auf v*.*.*
    assert '"v*.*.*"' in (WORKFLOWS / "release.yml").read_text(encoding="utf-8")
