# Archiv abgeschlossener Wellen

## W0 — Fundament (2026-11-28)

- uv/pyproject + `uv.lock` (fastapi, uvicorn, pydantic-settings, python-multipart,
  rdflib, reportlab), ruff/mypy/pytest-cov/pip-audit, jsdom + eslint, prettier;
  `scripts/gate.sh` als Gate lokal + CI
- Gehärtetes Docker-Image (Digest-Pins, non-root UID 10002, read-only, no-new-privileges,
  Healthcheck), compose, entrypoint; CI: ci.yml (Gate 3.12/3.13 + docker-Job mit Trivy,
  SBOM, Härtungschecks, Smoke auf 127.0.0.1), gitleaks, codeql, main-scan (SBOM+Image
  :main), image-scan (wöchentlich), release.yml (Tag = app.**version**, Release mit SBOM)
- Parser JSON + TTL → `OrgDocument`; Beispiele pseudonymisiert in `examples/`
- Guard `tests/test_no_real_data.py` gegen Originaldaten im Repo
- Doku: README de/en, CONTRIBUTING, SECURITY, CODE_OF_CONDUCT, CHANGELOG [Unreleased],
  THIRD_PARTY, docs/01–06, entscheidungen.md, STAND.md

## W1 — UC 1a Visualisierung (2026-11-28)

- Upload (multi, Drag & Drop) → SQLite-History + `uploads/`; API v0
  (`/api/documents`, `/svg`, `/pdf`, `/file`, DELETE, health, meta)
- Interaktive SVG-Karte: Zoom/Pan, Klick+Tastatur-Details, Layouts Baum/Indented,
  clientseitige Suche; H/D-Umschalter (persistiert, prefers-color-scheme-Default)
- WCAG 2.1 AA: Skip-Link, Fokus, aria, Kontraste, reduced motion; UI-DOM-Tests (jsdom)
- PDF-Export (reportlab, A0–A4, Metadaten), SVG-Export (standalone, theme-fähig)
- Optionale Basic-Auth + Drosselung, CSRF-Origin-Check, Security-Header
- Tests: Parser (JSON/TTL-Parität), Layout/SVG (A11y, XSS-Escaping), PDF, API (inkl.
  Auth/CSRF/Fehlerfälle), Guard, Doku-Konsistenz

## W2 — UC2 Konsistenz-Reports (2026-11-28)

- `app/report.py` mit 5 Prüfungen + Schwere; `Unit.orphan_parent` für fehlende TTL-Eltern
- API `GET /api/documents/{uuid}/report`; UI-Tab „Bericht“ (Chips, Tabelle, Sprung zur Einheit in der Karte)
- Tests: test_report.py, API-Endpunkt, UI-DOM; Doku: Handbuch Abschnitt 9 (de/en), README, CHANGELOG, STAND
