"""Review-Runde 11 zu W12 (PR #52, Claude): DSGVO-Hygiene fuer Pseudonym-Mappings.

1. Verwaiste Mappings (Dokument nicht mehr in der DB) werden beim Start und im Cleanup entfernt.
2. Rechte werden repariert: `pseudonym/` 0o700, vorhandene Mapping-Dateien 0o600.
3. `save_mapping` schreibt atomar (tmp + os.replace) und direkt mit 0o600 — nie Umask-Rechte,
   kein halbes JSON bei Absturz.
"""

from conftest import MINI_JSON, make_client

from app.pseudonym import load_mapping, mapping_path, save_mapping


def test_verwaiste_mappings_werden_beim_start_entfernt(tmp_path) -> None:
    orphan = "aaaaaaaaaaaa"
    p = mapping_path(tmp_path / "data", orphan)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('{"X": "Person 1"}', encoding="utf-8")  # Dokument existiert nicht
    with make_client(tmp_path) as c:
        assert not p.exists(), "verwaistes Mapping muss beim Start entfernt werden (DSGVO, D-45)"
        files = [("files", ("mini.json", MINI_JSON.read_bytes(), "application/json"))]
        assert c.post("/api/documents", files=files).status_code == 201  # App funktioniert weiter


def test_rechte_werden_repariert(tmp_path) -> None:
    from app.pseudonym import repair_mapping_permissions

    p = mapping_path(tmp_path / "data", "bbbbbbbbbbbb")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("{}", encoding="utf-8")
    p.chmod(0o644)  # Altbestand vor W12
    p.parent.chmod(0o755)
    repair_mapping_permissions(tmp_path / "data")
    assert p.stat().st_mode & 0o777 == 0o600, oct(p.stat().st_mode & 0o777)
    assert p.parent.stat().st_mode & 0o777 == 0o700, oct(p.parent.stat().st_mode & 0o777)


def test_save_mapping_atomic_direkt_600(tmp_path) -> None:
    save_mapping(tmp_path / "data", "cccccccccccc", {"A": "Person 1"})
    p = mapping_path(tmp_path / "data", "cccccccccccc")
    assert p.stat().st_mode & 0o777 == 0o600, oct(p.stat().st_mode & 0o777)
    assert load_mapping(tmp_path / "data", "cccccccccccc") == {"A": "Person 1"}
    assert not list(p.parent.glob("*.tmp")), "atomar: kein tmp-Rest nach os.replace"
