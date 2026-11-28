## Zusammenfassung

- Was ändert sich? (1–3 Sätze)

## Wellen-Bezug

- Welche Welle/Use-Case aus `docs/01-anforderungen.md` wird adressiert?

## Nachweis

- `bash scripts/gate.sh` lokal grün? (ruff, format, mypy, pytest+cov, UI-DOM, eslint, prettier, pip-audit)
- Relevante neue Tests: (Namen)

## Doku & Compliance

- `docs/02-benutzerhandbuch.md` + `.en.md`, `README.md`/`README.en.md`, `CHANGELOG.md` ([Unreleased]) aktualisiert?
- Keine Originaldaten (Real-Organigramm) im Diff? (`tests/test_no_real_data.py` + gitleaks grün)
- Barrierefreiheit (WCAG 2.1 AA / BITV 2.0) beachtet? (Kontraste, Fokus, Tastatur, aria)

## Sicherheit

- Keine neuen Secrets, keine externen Requests aus dem App-Code, Security-Header unverändert?
- Bei Docker/CI-Änderungen: `docker`-Job in CI grün (Trivy-Gate, SBOM, Härtung)?
