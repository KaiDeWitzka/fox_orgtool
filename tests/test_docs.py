"""Doku-Konsistenz: CHANGELOG [Unreleased], README-Version, Handbuch-Paritaet de/en."""

import re
from pathlib import Path

from app import __version__

REPO = Path(__file__).resolve().parents[1]


def test_changelog_has_unreleased() -> None:
    text = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "## [Unreleased]" in text


def test_dependabot_actions_monatlich_gruppiert() -> None:
    text = (REPO / ".github/dependabot.yml").read_text(encoding="utf-8")
    assert "  - package-ecosystem: github-actions\n" in text
    assert "      interval: monthly\n" in text
    assert '      github-actions:\n        patterns: ["*"]\n' in text
    assert "      prefix: ci\n" in text


def test_readme_version_matches_app() -> None:
    for name in ("README.md", "README.en.md"):
        text = (REPO / name).read_text(encoding="utf-8")
        assert __version__ in text, f"{name} nennt nicht die App-Version {__version__}"


HANDBUCH_PAIRS = [
    ("02-benutzerhandbuch.md", "02-benutzerhandbuch.en.md"),
    ("05-technikhandbuch.md", "05-technikhandbuch.en.md"),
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


def test_compose_reicht_alle_einstellungen_durch() -> None:
    """D-80: docker-compose.yml nennt jede ORGT_*-Einstellung, mit dem Standard aus config.py
    (der Kommentar "Vollstaendige Liste" stimmte vorher nicht)."""
    import app.config as cfg

    compose = (REPO / "docker-compose.yml").read_text(encoding="utf-8")
    for name, field in cfg.Settings.model_fields.items():
        var = f"ORGT_{name.upper()}"
        assert f"  {var}:" in compose, f"{var} fehlt in docker-compose.yml"
        if name in ("data_dir", "host"):
            continue  # im Container bewusst anders als lokal (/data, 0.0.0.0)
        default = field.default
        text = str(default).lower() if isinstance(default, bool) else ("" if default is None else str(default))
        assert f"${{{var}:-{text}}}" in compose, f"{var}: Standard in docker-compose.yml weicht von config.py ab"


def test_technikhandbuch_nennt_alle_einstellungen() -> None:
    """D-79: Jede ORGT_*-Einstellung steht im Technikhandbuch (de und en)."""
    import app.config as cfg

    for name in ("05-technikhandbuch.md", "05-technikhandbuch.en.md"):
        text = (REPO / "docs" / name).read_text(encoding="utf-8")
        for field in cfg.Settings.model_fields:
            assert f"`ORGT_{field.upper()}`" in text, f"ORGT_{field.upper()} fehlt in {name}"


def test_handbuch_bilder_vorhanden_und_sprachrichtig() -> None:
    """D-79: Jedes Bild im Benutzerhandbuch existiert in docs/screenshots und in der Kopie
    fuer die Online-Hilfe (gleiche Bytes); de verweist auf .de.png, en auf .en.png."""
    for name, lang in (("02-benutzerhandbuch.md", "de"), ("02-benutzerhandbuch.en.md", "en")):
        text = (REPO / "docs" / name).read_text(encoding="utf-8")
        bilder = re.findall(r"!\[[^\]]+\]\(screenshots/([^)]+)\)", text)
        assert len(bilder) >= 10, f"{name}: zu wenige Bilder"
        for bild in bilder:
            assert bild.endswith(f".{lang}.png"), f"{name}: {bild} ist nicht in der Sprache {lang}"
            doc = REPO / "docs" / "screenshots" / bild
            asset = REPO / "app" / "assets" / "help" / "bilder" / bild
            assert doc.is_file() and asset.is_file(), f"{bild} fehlt"
            assert doc.read_bytes() == asset.read_bytes(), f"{bild}: Kopie der Online-Hilfe veraltet"


def test_keine_verweise_auf_entfernte_handbuecher() -> None:
    """D-79: 05-betrieb und 07-benutzerhandbuch-bilder sind in den Handbuechern aufgegangen."""
    alt = ("05-betrieb", "07-benutzerhandbuch-bilder")
    pfade = [*REPO.glob("*.md"), *REPO.glob("docs/*.md"), *REPO.glob("app/assets/help/*.md")]
    for path in pfade:
        if path.name in ("CHANGELOG.md", "entscheidungen.md"):
            continue  # Historie darf die alten Namen nennen
        text = path.read_text(encoding="utf-8")
        for name in alt:
            assert name not in text, f"{path.relative_to(REPO)} verweist noch auf {name}"


def _d_nummern(text: str) -> list[int]:
    return [int(m) for m in re.findall(r"^## D-(\d+)\b", text, flags=re.M)]


def test_entscheidungen_eindeutig_und_neueste_zuletzt() -> None:
    """UEBERGABE 9.7: parallele PRs haben dieselbe D-Nummer vergeben (#53/#54, #56/#57/#58).
    Jede Nummer nur einmal; neue Entscheidungen werden hinten angehaengt."""
    nummern = _d_nummern((REPO / "docs" / "entscheidungen.md").read_text(encoding="utf-8"))
    doppelt = sorted({n for n in nummern if nummern.count(n) > 1})
    assert not doppelt, f"D-Nummern mehrfach vergeben: {doppelt}"
    assert nummern[-1] == max(nummern), f"letzter Eintrag D-{nummern[-1]} ist nicht die hoechste Nummer"


def test_entscheidungs_pruefung_erkennt_doppelte_nummer() -> None:
    text = "## D-1: a\n\n## D-2: b\n\n## D-2: c\n"
    nummern = _d_nummern(text)
    assert nummern == [1, 2, 2] and nummern.count(2) == 2


# Dateien, die die Regel selbst beschreiben, duerfen den Platzhalter nennen
_PLATZHALTER_ERLAUBT = {"CLAUDE.md", "docs/produktionsreife/UEBERGABE.md", "tests/test_docs.py"}


def test_kein_nummern_platzhalter_vor_dem_push() -> None:
    """UEBERGABE 9.7: waehrend der Arbeit steht D-NEU, vor dem Push die echte Nummer."""
    treffer = []
    for path in [
        *REPO.glob("*.md"),
        *REPO.glob("docs/**/*.md"),
        *REPO.glob("app/**/*.py"),
        *REPO.glob("app/static/*.js"),
        *REPO.glob("tests/**/*.py"),
    ]:
        rel = path.relative_to(REPO).as_posix()
        if rel in _PLATZHALTER_ERLAUBT or "node_modules" in rel:
            continue
        if "D-NEU" in path.read_text(encoding="utf-8"):
            treffer.append(rel)
    assert not treffer, f"Platzhalter D-NEU noch nicht ersetzt in: {treffer}"


def test_nginx_beispiel_tls13_verfahren_auf_http_ebene() -> None:
    """Test 1 auf Proxmox: ssl_conf_command im server-Block wirkt nicht (nginx nimmt TLS 1.3 aus dem
    Standard-Server vor der SNI-Wahl). Im Beispiel muss die Zeile vor dem ersten server-Block stehen."""
    text = (REPO / "docs/11-pruefung-mandantentrennung.md").read_text(encoding="utf-8")
    block = text.split("```nginx\n", 1)[1].split("```", 1)[0]
    vor_server, _, rest = block.partition("\nserver {")
    assert "ssl_conf_command Ciphersuites" in vor_server
    assert "ssl_conf_command" not in rest


def test_audit_ausnahmen_sind_begruendet() -> None:
    """D-109: Jede Ausnahme von pip-audit im Gate steht mit Begruendung in den Entscheidungen."""
    gate = (REPO / "scripts/gate.sh").read_text(encoding="utf-8")
    entscheidungen = (REPO / "docs/entscheidungen.md").read_text(encoding="utf-8")
    ausnahmen = re.findall(r"--ignore-vuln\s+(\S+)", gate)
    fehlend = [a for a in ausnahmen if a not in entscheidungen]
    assert not fehlend, f"Ausnahmen ohne Begruendung in docs/entscheidungen.md: {fehlend}"


def test_runtipi_abschnitt_passt_zu_compose() -> None:
    """D-111: Die Runtipi-Anleitung nennt Dienst und Container wie die Compose-Datei (der Store
    foxhole übernimmt beide), sonst greifen user-config und docker exec ins Leere."""
    compose = (REPO / "docker-compose.yml").read_text(encoding="utf-8")
    dienst = re.search(r"^services:\n  ([a-z0-9_-]+):", compose, re.M)
    container = re.search(r"container_name: (\S+)", compose)
    assert dienst and container
    for datei in ("docs/05-technikhandbuch.md", "docs/05-technikhandbuch.en.md"):
        text = (REPO / datei).read_text(encoding="utf-8")
        abschnitt = text.split("### Runtipi", 1)[1].split("\n### ", 1)[0]
        assert "user-config/foxhole/fox_orgtool/docker-compose.yml" in abschnitt, datei
        assert f"services:\n  {dienst.group(1)}:" in abschnitt, datei
        assert f"docker exec -u 10002:10002 {container.group(1)} " in abschnitt, datei
        assert "ORGT_FORWARDED_ALLOW_IPS" in abschnitt, datei


def _befehlszeilen(text: str) -> list[str]:
    """Logische Zeilen: Fortsetzungen mit Backslash werden zusammengefuegt."""
    return re.sub(r"[ \t]*\\\n\s*", " ", text).splitlines()


def test_docker_run_ohne_doppeltes_python_m_app() -> None:
    """D-114: Der Entrypoint des Images setzt `python -m app` selbst davor. Bei `docker run` und
    `docker compose run` beginnt der Befehl deshalb mit dem Unterbefehl; sonst kommt
    `unbekannter Befehl: python` (Test von Kai am 2026-12-23). Bei `docker exec` gehoert
    `python -m app` dazu, dort laeuft kein Entrypoint."""
    dateien = [*(REPO / "docs").glob("*.md"), *(REPO / "app/assets/help").glob("*.md")]
    dateien += [REPO / "README.md", REPO / "README.en.md"]
    funde = [
        f"{d.name}: {zeile.strip()}"
        for d in dateien
        for zeile in _befehlszeilen(d.read_text(encoding="utf-8"))
        # innerhalb eines Befehls: ein Backtick beendet das Code-Stueck (Prosa daneben zaehlt nicht)
        if re.search(r"docker (compose )?run\b[^`]*python -m app", zeile)
    ]
    assert not funde, funde


def test_technikhandbuch_umstellung_mit_compose_und_runtipi() -> None:
    """D-114: Umstellung eines Einzelbetriebs auf Mandanten fuer beide Betriebsarten beschrieben."""
    for datei in ("docs/05-technikhandbuch.md", "docs/05-technikhandbuch.en.md"):
        zeilen = "\n".join(_befehlszeilen((REPO / datei).read_text(encoding="utf-8")))
        assert "docker compose run --rm --no-deps -u 10002:10002 orgtool mandant uebernehmen" in zeilen, datei
        assert "ORGT_MANDANTEN_MODUS=mehrere" in zeilen, datei
        assert "docker run --rm -u 10002:10002" in zeilen and "mandant uebernehmen" in zeilen, datei
