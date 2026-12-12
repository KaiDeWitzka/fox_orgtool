# Mitmachen (Contributing)

Danke für dein Interesse an fox_orgtool! 🦊

## Schnellstart

```bash
git clone https://github.com/KaiDeWitzka/fox_orgtool.git && cd fox_orgtool
uv sync
npm ci
bash scripts/gate.sh   # ruff + format + mypy + pytest+cov + UI-DOM + eslint + prettier + pip-audit
```

## Pull Requests

- Branch vom aktuellen `main`: `vibe/<kurz-slug>` (z. B. `vibe/neues-layout`)
- Ein PR = ein Thema; kleine, fokussierte Commits
- Vor dem PR lokal: `bash scripts/gate.sh` muss grün sein; CI prüft dasselbe auf Python 3.14 (Pflicht, wie im Image) und 3.15 (Vorwarnung, blockiert nicht) plus den docker/Trivy-Job
- **Commits:** Conventional Commits, deutsch, Umlaute im Betreff als `ae oe ue ss` (z. B. `feat(ui): H/D-Umschalter fuer Hell/Dunkel`)
- **Doku mitpflegen:** Änderungen an der Bedienung gehören in `docs/02-benutzerhandbuch.md` + `.en.md` und dessen Kopie unter `app/assets/help/` (Online-Hilfe, Bilder in `docs/screenshots/` und `app/assets/help/bilder/`), Änderungen an Betrieb, Einstellungen, API oder Formaten in `docs/05-technikhandbuch.md` + `.en.md` (jeweils gleiche `## N.`-Nummern in beiden Sprachen), README (`README.md` de + `README.en.md`) und `CHANGELOG.md` (`[Unreleased]`)
- **Version:** wird zentral vom Maintainer gebumpt (PR + Tag `vX.Y.Z`); bitte nicht selbst erhöhen. `release.yml` bricht ab, wenn Tag ≠ `app.__version__`
- **Datenschutz-Regel (hart):** Original-Organigramme (Realdaten) dürfen nie committet werden — weder als Datei noch als Ausschnitt in Doku/Tests/Issues. Nur pseudonymisierte Beispieldaten (Basis-URI `example.org`). `tests/test_no_real_data.py` und gitleaks prüfen das automatisch
- PR-Template ausfüllen (siehe `.github/PULL_REQUEST_TEMPLATE.md`)

## Issues

- Bug? → Issue-Template „Bug report" (inkl. Version, Log-Ausschnitt **ohne Personendaten**, Schritte zur Reproduktion)
- Idee? → Issue-Template „Feature request" (Use Case aus `docs/01-anforderungen.md`)
- **Sicherheitslücken bitte NICHT als öffentliches Issue** — siehe [SECURITY.md](SECURITY.md) (Private Vulnerability Reporting)

## Stil

- Python: `ruff` (Konfig in `pyproject.toml`), `mypy`, Deutsch in Logs/UI-Default; UI-Texte i18n in `app/static/i18n.js` (de + en)
- JS: Vanilla, kein Build-Schritt; UI-Audit via `tests/ui_dom_check.mjs` (jsdom) + eslint
- Barrierefreiheit ist Pflicht, keine Option: WCAG 2.1 AA (BITV 2.0) — Tastatur, Fokus, Kontrast ≥ 4,5:1, aria, reduced motion

## Lizenz

Mit dem PR stimmst du zu, dass dein Beitrag unter der [MIT-Lizenz](LICENSE) steht.
