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

## Review-Runden 2, 3, 5, 6, 8 — erledigt (2026-12-01)

- **R2 (W4 Suche, PR #30):** APPROVED (Claude). Kette stoppt am ersten echten Amtsinhaber — so beibehalten. erledigt.
- **R3 (Tool-Gruppen, PR #31):** APPROVED (Claude). Kontraste geprüft (≥ 4,5:1). erledigt.
- **R5 (W6 PDF/A + Pseudo, PR #34):** Nacharbeit umgesetzt in W9 (D-41): pseudo-PDF bettet nur pseudonymisierte Quelle ein; längste Namen zuerst + Slugs; TTL graph-basiert; Person-N sha256-stabil. erledigt.
- **R6 (Pseudo-Flow, PR #36):** APPROVED (Claude); TTL-Lücken aus R5 mit W9 geschlossen. erledigt.
- **R8 (W8 Freigabe + Rollen, PR #39):** Nacharbeit umgesetzt in W9 (D-41): 409 bei admin-Verlust im Store, fail-closed RANK, Docstring-Reihenfolge, chmod 600, Dummy-Hash. erledigt.
- **Offen:** R4 (Metriken: Referatszählung, Ebenen nach D-30, CSV-Label) und R7 (v1 nur lesend) → W10. R9/R10 in_review (Claude).

## Review-Runden 4, 7, 9 — erledigt in W10 (2026-12-01, D-42)

- **R4 (Metriken, PR #33):** Referate/Abteilungen exakt nach D-30-Typ; „pro Ebene" via rank_map() mit Namen; CSV-Label „CSV (für Excel)“. erledigt.
- **R7 (v1, PR #38):** v1 nur lesend — eigener Router mit expliziter GET-Allowlist, Schreibzugriffe 404/405, Vertrag exakt gepinnt; D-35/Docstring korrigiert. erledigt.
- **R9 (Settings, PR #41):** dry_run + UI-Bestätigung, Auto-Löschung nur noch bei Upload/Start, Limits 64 MB/20 Dateien, D-38-Notizen. erledigt.

## Review-Runde 10 — erledigt in W11 (2026-12-01, D-43)

- **R10/1:** SVG-Ausgabe reproduzierbar (`sorted(cols)` in `app/layout.py:719`); Regressionstest `tests/test_repro.py` (PYTHONHASHSEED 1 vs. 2, alle 4 Layouts byte-gleich). Screenshots neu generiert, Radial-Bild ergänzt. erledigt.
- **R10/2:** Handbuch 07 de/en aktualisiert (Pseudo-PDF-Hinweis W9, dry_run + kein Löschschutz W10, curl `-u` bei Auth, v1 read-only). erledigt.
- **Parität auf Nummern (Kai, D-43):** alle Handbuch-Paare (02, 07) de/en gleiche `## n.`-Nummern, en-Überschriften übersetzt; `test_docs.py` prüft Nummern-Parität + Übersetzung. erledigt.

## Review-Runde 11 — erledigt (2026-12-02, D-49)

- **R11 (zu W12, PR #48):** verwaiste Pseudonym-Mappings werden beim Start/Cleanup entfernt (`cleanup_orphan_mappings`), Rechte repariert (`pseudonym/` 0o700, Dateien 0o600, `repair_mapping_permissions`), `save_mapping` atomar + direkt 0o600. Tests `tests/test_nacharbeit_r11.py`. erledigt.

## Wellen W22–W26 — erledigt (Release v1.0.5, 2026-12-04)

- **W22 (D-66, PR #82):** Export des geprüften Modells als JSON/TTL — `GET /api/documents/{uuid}/export?format=json|ttl` (+`pseudo=1`), v1 lesend in `V1_READONLY_PATHS`, Export-Menü um JSON/TTL (de/en). Tests `tests/test_export.py`, UI-DOM.
- **W23 (D-67, D-19, PR #83):** Treemap als 5. Layout — squarified, Fläche ∝ Blattzahl, Eltern-Kasten mit Titelband; Karte/SVG/PDF/CLI/API `?layout=treemap`. Tests `tests/test_layout_treemap.py`; Layout-Listen auf 5.
- **W24 (D-68, PR #84):** Physik-Layout `force` (Fruchterman-Reingold, deterministisch) + Drag&Drop in Radial/Physik (Knoten ziehen, Kanten folgen); Fix Treemap-Färbung (Eltern-Kästen färben sich mit). Tests `tests/test_layout_force.py`, UI-DOM Drag; Layout-Listen auf 6.
- **W25 (D-69, PR #85):** Branding-Profile mit Kontrastprüfung (WCAG 2.1 AA) — Profil importieren/exportieren, Logo, `ORGT_BRAND_MAP`/`ORGT_BRAND_EXPORT`, Export-API `?brand=1`, Profil nur im Daten-Volume. Tests `tests/test_branding.py`. Handbuch Abschnitt 19.
- **W26 (D-70, PR #86):** Physik-Ansicht überarbeitet — Start aus Baumanordnung, Kollisionsauflösung, Beschriftung mit Kollisionsprüfung, federndes Ziehen, `Alt`+Pfeile, „Anordnung zurücksetzen“. Handbuch Abschnitt 20.
- **Release v1.0.5 (PR #87 + foxhole #79/#80):** Tag v1.0.5 auf `e7cbe29`, GHCR-Image 1.0.5 (Digest `sha256:1d16b798…95d0`), SBOM + Trivy-Report als Release-Assets, Store-Eintrag 1.0.5 mit Digest-Pin (tipi_version 6).
