# Archiv abgeschlossener Wellen

## W77 — Dependabot für GitHub Actions (2026-12-30, Draft-PR)

- `.github/dependabot.yml` ergänzt: monatlich ein gemeinsamer PR für alle GitHub Actions, Commit-Präfix `ci`, kein Automerge. Bestehende SHA-Pins und Workflows bleiben unverändert.
- Regressionstest `tests/test_docs.py::test_dependabot_actions_monatlich_gruppiert` zuerst rot (Konfiguration fehlte), danach grün; YAML-Syntaxprüfung und `bash scripts/gate.sh`.
- Doku: CHANGELOG, README de/en, Technikhandbuch de/en, D-125 und STAND. CI wird nach dem Push beobachtet; Kai merged im UI.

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

## Wellen-Log W0–W27 (aus STAND.md verschoben am 2026-12-13)

| Welle | Thema                                                                 | Status              | Nachweis                                                      |
| ----- | --------------------------------------------------------------------- | ------------------- | ------------------------------------------------------------- |
| W0    | Fundament (Stack, CI, Docker, Doku, Parser, Guard)                    | erledigt            | `bash scripts/gate.sh` grün, Commit siehe Log                 |
| W1    | UC 1a Visualisierung (Upload, SVG-Karte, H/D, Exporte, API v0)        | erledigt            | `tests/test_api.py`, `tests/ui_dom_check.mjs`                 |
| W2    | UC 2 Konsistenz-Reports                                               | erledigt 2026-11-28 | `tests/test_report.py`, UI-DOM Bericht                        |
| W3    | UC 1b Versionsvergleich                                               | erledigt            | `tests/test_compare.py`, UI-DOM Vergleich                     |
| W4    | UC 3 Suche & Erreichbarkeit                                           | erledigt            | `tests/test_search.py`, UI-DOM Trefferliste                   |
| W5    | UC 4 Kennzahlen + CSV/Excel                                           | erledigt            | `tests/test_metrics.py`, UI-DOM Kennzahlen                    |
| W6    | UC 5 PDF/A-3b + Pseudonymisierung                                     | erledigt            | `tests/test_pdfa.py`, `tests/test_pseudonym.py`               |
| W7    | UC 6 REST-API /api/v1 (versionierter Vertrag)                         | erledigt            | `tests/test_api_v1.py`                                        |
| W8    | UC 7 Freigabeprozess + Rollen                                         | erledigt            | `tests/test_freigabe.py`, UI-DOM Freigabe                     |
| W9    | UC 8 Syntax-Check & Editor + Laufzeit-Einstellungen (D-38)            | erledigt            | PR #41, `tests/test_editor.py`, `test_settings.py`            |
| W10   | Nacharbeit Review R4+R7+R9 (D-42)                                     | erledigt            | PR #46, `tests/test_nacharbeit_w10.py`                        |
| W11   | Nacharbeit Review R10 + Parität auf Nummern (D-43)                    | erledigt            | PR #47, `tests/test_repro.py`                                 |
| W12   | Pseudo-Prozess (D-45) + DSGVO Mapping-Löschung                        | erledigt            | PR #48, `tests/test_nacharbeit_w12.py`                        |
| —     | Logo Fuchskopf (D-44)                                                 | erledigt            | PR #49                                                        |
| W14   | UC 10: PDF-Upload barrierefrei remediieren (D-50)                     | erledigt            | `tests/test_pdfua.py`, Branch `vibe/orgtool-w14-pdfua-8afaf6` |
| W13   | UC 9 Organigramm aus PDF, Tab „Erstellen“ (D-57, D-58)                | erledigt            | `tests/test_pdfimport.py`, UI-DOM                             |
| W15   | UC 11 Assistent, zweiter Einstieg im Tab „Erstellen“ (D-59)           | erledigt            | `tests/test_wizard.py`, UI-DOM                                |
| W18   | PDF-Import Bundesschema + Zusatzinformationen (D-60)                  | erledigt            | `tests/test_pdfimport_bund.py`, UI-DOM                        |
| W14   | UC 10 PDF barrierefrei (D-50)                                         | erledigt            | `tests/test_pdfua.py`                                         |
| W16   | Organisationsmodell: Kategorien + Hinweise (D-52)                     | erledigt            | `tests/test_orgmodell.py`                                     |
| W17   | Organisationsmodell: Träger, Relationen, Positionsfelder (D-54)       | erledigt            | `tests/test_organisationsmodell_w17.py`                       |
| W19   | Anbindung freistehender Einheiten (D-61)                              | erledigt            | `tests/test_anbindung.py`, UI-DOM                             |
| W20   | Design „Ruhige Werkbank“, Welle 1 App-Hülle (D-62)                    | erledigt            | `tests/test_ui_tokens.py`, UI-DOM                             |
| W21   | Design „Ruhige Werkbank“, Welle 2 Karten, Bericht, Prüfschritt (D-63) | erledigt            | `tests/test_karten_stil.py`, UI-DOM                           |
| W22   | Export JSON+TTL, v0 + v1 lesend (D-66)                                | erledigt            | PR #82, `tests/test_export.py`, UI-DOM                        |
| W23   | Treemap als 5. Layout (D-67, D-19)                                    | erledigt            | `tests/test_layout_treemap.py`                                |
| W24   | Physik-Layout force + Drag&Drop, Treemap-Faerbung (D-68)              | erledigt            | `tests/test_layout_force.py`, UI-DOM                          |
| W25   | Branding-Profile mit Kontrastprüfung (D-69)                           | erledigt            | `tests/test_branding.py`, UI-DOM                              |
| W26   | Physik-Ansicht überarbeitet (D-70)                                    | erledigt            | PR #86, `tests/test_layout_force.py`, UI-DOM                  |
| W27   | Eine Kennung = eine aktive Sitzung (D-71)                             | erledigt            | `tests/test_login.py` (+2)                                    |

## Notizen aus STAND.md bis 2026-12-12 (verschoben am 2026-12-13)

Unverändert übernommen; Teile davon sind überholt (z. B. „Treemap bleibt offen“: Treemap kam mit W23, D-67).

Stand: 2026-12-12, main `edcc598` — Release v1.1.0 durch (W30 Matrix-Raster D-75 + Prüf-Fix). W31 in Arbeit (D-76): Online-Hilfe /help. Ursprünglich: 2026-12-11, main `0c78d56` — W30 Matrix (D-75, #100) gemerged. Fix auf `vibe/matrix-pruefung-164fb6`: Matrix-Angabe wird geprüft und gemeldet (Bericht, Editor, Karte), Doku zu eindeutigen IDs. Später: Aufgaben in Matrix-Zellen.

CI-Monitoring: alle PRs #25–#51 laufend beobachtet — durchgehend grün (gitleaks, codeql ×3, ci mit test 3.12/3.13 + docker, scan ×2). Von Vibe gefixt: PR #40 (Konflikt/D-Nummern nach #41/#42), #45 (prettier + D-42-Kollision), #48 (prettier nach main-Merge + D-44→D-45). Kampagne W0–W12 produktionsreif; alle Review-Runden R2–R10 erledigt; Release-Blocker (D-40) behoben und vom Reviewer bestätigt.

### Korrekturen vor W3 (erledigt 2026-11-28)

Historie unter der Karte + Löschdatum-Spalte + Cap 20 (UI: letzte 5 + Scroll) + Auto-Löschung
(`ORGT_RETENTION_DAYS`/`ORGT_MAX_DOCUMENTS`); PDF DIN A4–A0 skalierbar; Baum kompakter; Indented
Tree luftiger. Details siehe CHANGELOG [Unreleased].

Zusatz-Korrektur (2026-11-28, nach Screenshot-Review): `suborganizationOrientation: "vertical"`
wird im Baum-Layout jetzt ausgewertet (Kinder stapeln sich in einer Spalte -> Baum deutlich
schmaler und tiefer, Beispieldokument 10963px -> 3902px Breite); Verbinder im Indented Tree und
bei vertikalen Eltern werden als Spine-Linien gerendert, damit Linien sich nicht überlappen und
nicht durch Kästchen laufen (SVG + PDF). Tests inkl. geometrischem Nachweis siehe CHANGELOG.

Zusatz-Korrektur 2 (2026-11-28, nach Merge PR #5): Blatt-Kästchen ohne eigene Untereinheiten
(z. B. Beauftragtenstelle B1, Beratungsgremium G1 aus dem pseudonymisierten Beispiel) stapeln sich im Baum in einer Spalte rechts daneben
(3902px -> 3204px Breite) und werden per rechter Spine verbunden; Text wird hart umgebrochen,
damit er immer ins Kästchen passt (CHAR_W 7.6, max. 24 Zeichen/Zeile + Ellipsis).

Zusatz-Korrektur 3 (2026-11-28, nach Screenshot-Review): Einheiten ohne Zuweisung sind im
Quellformat **eigene Top-Level-Wurzeln** (organisations-Array), keine Kinder — deshalb griff
Korrektur 2 nicht. Blatt-Wurzeln stapeln sich jetzt ebenfalls in einer Spalte rechts der
Hauptwurzel (Beispieldokument 3204px -> 2593px Breite). PDF: <=160 Einheiten eine Seite
(vorher je Wurzel eine Seite).

Zusatz-Korrektur 4 (2026-11-28, Abgleich mit Ziel-PDF): Vertikale Spalten stehen jetzt
zentriert direkt unter dem Elternteil und werden mit einer geraden Mittellinie durch die
Luecken verbunden (vorher linker Saum + Spine) — wie im Ziel-PDF; Beispiel 2593px -> 2421px.
PDF rendert Posten (Person + Rolle) inline im Kasten. SVG-Webansicht bleibt kompakt mit
Klick-Details. Spine-Verbinder bleiben bei Blatt-Spalten rechts und im Indented Tree.

Sunburst-Korrektur (2026-11-28, Kai-Feedback): Labels stehen IM Kaestchen entlang der
Laengsseite (breit: gebogen, schmal: radial), Schrift auf Segmentdicke, keine Aussen-Labels
mehr; PDF-Segmente nicht mehr zerrissen, Kreis zentriert. Siehe D-23. W2 bleibt in Arbeit.
Advisor-Nacharbeit uebernommen: echte Schriftmetrik, kuerzere Praefixe statt kein Label,
Schrift nie aufgerundet. Abgelehnt (Begruendung): gebogener Text mittig bei 90/270 Grad
steht an den Enden bis ca. 10 Grad ueber der Senkrechten - das ist senkrecht laufender,
lesbarer Text wie bei radialen Labels an 0/180 Grad, nicht kopfueber (erst ab 90 Grad
Abweichung); eine Teilbogen-Verschiebung wuerde Labels aus der Segmentmitte ruecken.

### Naechste Welle

**W14 (UC 10) gestartet auf Go von Kai (2026-12-02):** hochgeladene PDFs werden barrierefrei remediiert (D-50). **Danach Backlog nach Go:** ~~UC 9 PDF2JSON/TTL (W13)~~ erledigt (D-58), ~~UC 11 Assistent (W15)~~ erledigt (D-59), v1-externe Funktionen (D-40), Fantasie-Version der Originaldaten (D-46). Release v0.4.2 ist durch (PR #50); Tag/Store-Icon siehe D-44.

Nach W8 (2026-12-01, Kai): Einstellungen-Tab wie fox_netmap umgebaut (D-38) — gemerged als PR #41
(c4bc8c7). Laufzeit-Einstellungen (lang, theme, max_upload_mb, max_files_per_request,
retention_days, max_documents) via GET/PATCH /api/settings (admin only, persistiert in
settings-Tabelle im Daten-Volume, gewinnt beim Start vor Umgebung); Container-Betrieb
(host, port, data_dir, auth-Felder, forwarded_allow_ips) bleibt nur Umgebung und taucht nie in
GET/PATCH auf.

Bebildertes Handbuch mit Beispielen (Kai 2026-12-01, D-39): gemerged als PR #42 (08016ad) —
docs/07-benutzerhandbuch-bilder.md/.en.md plus SVG-Bilder unter docs/screenshots/.

### Offene Fragen

- **Aktueller Stand (Kai, 2026-12-02, D-48, löst D-42 ab):** je Organigramm bleibt der neueste freigegebene Stand von Aufbewahrung/Obergrenze verschont, alles andere fällt automatisch raus. Umgesetzt von Claude, Branch `vibe/orgtool-aktueller-stand-01dnf9`.
- **Review-Runde 11 (Claude, 2026-12-02) zu W12:** Nacharbeit an Vibe: verwaiste Mappings von vor W12 gelöschten Dokumenten werden nie entfernt (DSGVO, D-45), alte Mapping-Rechte bleiben `0o644`, Mapping nicht atomar geschrieben. Details in `review.md`.
- **Logo (Kai, 2026-12-01, D-44):** Variante B „Fuchskopf mit Organigramm“ eingebaut (Kopfzeile, Favicon, README). Offen: dasselbe Logo als Store-Icon im Runtipi-Store `foxhole` nachziehen.
- ~~**Review-Runden 2–8 (Claude, 2026-12-01):**~~ → erledigt in W9/W10 (PR #44/#46), Details review.md/ARCHIV.md — ehemals: APPROVED 2, 3, 6. Nacharbeit an Vibe: **R5 kritisch** (pseudonymisiertes PDF bettet die Original-Quelldatei ein; TTL-Pseudonymisierung lässt URIs/Namensreste stehen), **R8 wichtig** (Aussperren: erster Store-User ohne Admin bzw. letzter Admin herabgestuft), R4 (Referate-Zählung, Ebenen nach D-30), R7 (v1 teilt den Router mit v0). Details in `review.md`. Entscheidungen Kai (D-40): R5/1 und R8/1+2 sind Release-Blocker; v1 wird nur lesend.
- ~~**Review-Runde 9 (Claude, 2026-12-01):**~~ → erledigt in W10 (PR #46) — ehemals: Nacharbeit an Vibe: Senken von Max. Organigramme/Aufbewahrung löscht sofort und ohne Rückfrage (auch freigegebene Stände; Frage an Kai offen), `PATCH /api/v1/settings` widerspricht D-40, `max_upload_mb` bis 1024 bei `mem_limit: 512m`. Entscheidung Kai (D-42): freigegebene Stände sind **kein** Löschschutz („Tool bleibt Tool, keine Wissensquelle auf Dauer“).
- ~~**Review-Runde 10 (Claude, 2026-12-01):**~~ → erledigt in W11 (PR #47) — ehemals: Doku APPROVED. Kleine Nacharbeit: SVG-Ausgabe nicht reproduzierbar (`app/layout.py:719`, Reihenfolge über ein Set); Handbuch §5/§7/§9 nach den Fixes aus Runde 5 und 9 anpassen.
- **Release-Blocker (D-40) vom Reviewer bestätigt behoben** (Claude, 2026-12-01, `main` `bad4e7f`): R5/1 und R8/1+2 mit denselben Proben wie in der Review nachgestellt, jetzt grün.
- ~~**Backlog: UC 11**~~ → erledigt in W15 (D-59) — ehemals: (Kai, 2026-12-01, D-47) — Assistent „Daten → Orga“ (geführter Wizard baut JSON/TTL-Vorlage). Als W15 in `docs/01-anforderungen.md`, Umsetzung nach Go — ~~UC 10 (PDF barrierefrei)~~ → erledigt in W14 (D-50, Go von Kai 2026-12-02: hochgeladene PDFs werden remediiert)
- ~~**Backlog: UC 9 PDF2JSON & PDF2TTL**~~ → erledigt in W13 (D-58) — ehemals: (Kai, 2026-12-01) — PDF-Organigramm (z. B. öffentliches BMDS-PDF, D-46) nach JSON/TTL importieren; in `docs/01-anforderungen.md` als W13 aufgenommen, Umsetzung nach Go
- **Backlog: Originaldaten (BMDS, öffentlich, D-46)** — Fantasie-Version zum Testen der Pseudonymisierung (`examples/…-fantasie.*`) wird erstellt, sobald die Originaldatei vorliegt
- ~~**Review-Runde 11 (Claude, zu W12):**~~ → Nacharbeit umgesetzt (D-49, Branch `vibe/orgtool-r11-nacharbeit-653971`): verwaiste Mappings entfernt, Rechte repariert, atomares Schreiben — ehemals offen
- **Backlog: v1 für externe Nutzung einzelner Funktionen** (Kai, 2026-12-01, D-40) — v1 so
  weiterentwickeln, dass einzelne Funktionen des Orgtools von außen nutzbar werden, z. B.
  Organigramm erstellen (Upload/Render) oder pseudonymisieren. Jede schreibende Funktion kommt
  einzeln und bewusst in den v1-Vertrag (eigene Rolle/Token, Vertragstest). v0 bleibt lokal für die
  eigene Oberfläche, ohne Bedarf für ein externes System.
- ~~Freigabeprozess (UC 7): Rollen/Status-Flow~~ → erledigt in W8 (D-36): admin/editor/view, entwurf → in Pruefung → freigegeben.
- ~~**Backlog: Pseudonymisierungs-Prozess**~~ → erledigt in W12 (D-45: editor, Mapping pro Dokument, Löschung mit Dokument, chmod 700/600; kein Vier-Augen-Schritt) — ehemals: **Backlog: Pseudonymisierungs-Prozess grundsaetzlich besprechen** (Kai, 2026-11-30; laut D-40
  erst nach den Fixes aus Review-Runde 5) — aktuell:
  deterministische Ersetzung in Exporte/History-Kopie (W6, D-34), Mapping im Daten-Volume. Offen:
  Wer darf pseudonymisieren? Soll es einen Freigabe-/Vier-Augen-Schritt geben, bevor pseudonymisierte
  Daten das Haus verlassen? Soll das Mapping pro Dokument oder global gelten? Was passiert bei
  Re-Identifizierung (DSGVO)? → eigenes Thema, vor W8/W9 klären.

### Erledigte Entscheidungen (2026-11-28, Kai)

- Archivierung: **PDF/A-3b** (mit eingebetteter Quelldatei), siehe D-6
- SVG-Rendering: **serverseitig** fuer alle Layouts, siehe D-13

### Getroffene Entscheidungen

Siehe `docs/entscheidungen.md` (D-1 … D-27). Kurz: Stack = fox*netmap-Konventionen;
JSON+TTL → ein Modell; Originaldaten nie ins Repo (Guard-Test); Port 8477/ORGT*\*/UID 10002;
de+en; Basic-Auth optional, Rollen in W8; Wellenprozess nach UEBERGABE.md.

### Fortsetzungsschritte

1. Release-Prozess (Maintainer: Version bumpen, Tag vX.Y.Z, Release-Assets SBOM+Trivy)
2. Vor jedem Merge: Doku, CHANGELOG [Unreleased], SBOM/Scan in CI, gehärtetes Image aktualisieren

### Wellen-Log (eine Zeile je Welle)

| UX-1 | Bedienung aus Nutzersicht, schnelle Punkte (D-55) | erledigt | `tests/test_ui_styles.py`, UI-DOM |
| UX-2 | Bedienung: aktuelles Organigramm, Karte nach oben (D-56) | erledigt | `tests/test_bedienung.py`, UI-DOM |

Fix (2026-11-28, Screenshots): Titel im Sunburst wird per fit_text() mit Ellipsis auf die
viewBox-Breite gekuerzt (nicht mehr abgeschnitten); Typ-Zeile im Baum wird gekuerzt (Ellipsis)
und in den Font-Shrink einbezogen — Text ragt nicht mehr aus dem Kasten.

Feedback-Runde (2026-11-28): Text-Fit im Kasten (est_text_width + Font-Shrink bei Cap,
keine Ueberlappung mehr), Orientation-Inferenz fuer TTL (>=75 % Blatt-Kinder -> Spalte wie
im Ziel-PDF), Sunburst-Labels in den Segmenten (Code bevorzugt), Farbschemata
aus/ebenen/zweige (UI + SVG/PDF-Export + API ?scheme=). Siehe D-20.

Neue Layouts (2026-11-28): **Sunburst** (Ringe, Winkelanteil nach Blattzahl) und **Radial**
(Node-Link im Kreis wie das Referenzbild) — serverseitig gerendert, voll interaktiv (Zoom/Pan/
Klick/Tastatur/Suche/Hell-Dunkel), API `?layout=sunburst|radial`, UI-Select + i18n erweitert.
Treemap bleibt offen. Siehe D-19.

Export-Korrektur (2026-11-28): SVG- und PDF-Export nutzen immer das in der UI gewaehlte Layout
(PDF war bisher hart Baum; API `GET /pdf?layout=`, CLI `--layout`, UI-Export als echte Links mit
passendem href). Sunburst-Labels sitzen im Segment, tangential oder waagerecht, per fit_text auf
die Segmentbreite gekuerzt und nie kopfueber (Rotation mod 360 in [0,90] ∪ [270,360)). Siehe D-21.

Druck-Korrektur (2026-11-28): PDF nutzt die Seite voll (fit-to-page ohne 1.0-Cap/Mindestschrift,
Rand ~10mm, Kopf/Fuss unskaliert; A0 skaliert hoch, A4 herunter — MediaBox-getestet). Sunburst:
Aussenring-Labels waagerecht (innen oder daneben ausserhalb, nie ~90 gedreht), Innenringe gebogen
per textPath (linke Seite rueckwaerts). CLI `--paper/--orientation`. Siehe D-22.

Reihenfolge-Korrektur (2026-11-28): Untereinheiten werden natuerlich nach Code sortiert
(altName: DS I 1 < DS I 2 < DS I 10), sonst Name — wie im Ziel-PDF. Bisher sortierte der
TTL-Pfad alphabetisch nach Langname (rdflib-Subjectorder beliebig) -> DS I 1 landete an 3. Stelle. Jetzt in `order_document()` fuer JSON+TTL gleich; Hauptorganisation erste Wurzel
(isMainOrganisation-Bugfix: bisher alle JSON-Wurzeln als main markiert). Siehe D-18.

Farbschema „typen“ (2026-11-28): Abteilung, Unterabteilung, Referatsgruppe und Referat bekommen
je eine eigene Farbe (bekannte Typen fest verdrahtet, unbekannte deterministisch per crc32);
Schema per `?scheme=typen` in UI + SVG/PDF + API. Siehe D-24.

W9 / UC 8 Editor (2026-11-28): eigener Editor-Button in der Menüleiste — Syntax-Check
(`POST /api/check`, JSON mit Zeile/Spalte, TTL via rdflib + Modell), Formatieren
(`POST /api/format`), Bearbeiten und als neue Version in die History laden. Prüfen speichert
nichts, Fehlermeldungen sanitizert und per textContent gerendert. Siehe D-25.

W3 / UC 1b Versionsvergleich (2026-11-28): Tab „Versionsvergleich“ aktiv — Diff zweier History-Stände
(neu/entfernt/verschoben/umbenannt/Typ/Posten) als Bericht + farblich markierte Karte
(`/api/compare?a=&b=`, `/svg?compare=`; Match über id, sonst uri). Siehe D-26.

UI-Gruppen (2026-11-29, Kai-Feedback Screenshot): Suchfeld und Export/Druck (SVG, PDF, DIN A)
sitzen in gerahmten Gruppen mit Label (Muster `.hdr-group` aus fox_netmap -> `.tool-group`);
aria-label des Suchfelds via `data-i18n-aria`. UI-DOM +3 Checks. Siehe CHANGELOG [Unreleased].

W6 / UC 5 (2026-11-30, Go von Kai): PDF/A-3b nach D-6 (`app/pdfa.py` + pikepdf; XMP pdfaid 3/B,
sRGB-ICC-OutputIntent via Asset `app/assets/sRGB.icc`, eingebettete Vera-TTF, Quelldatei als
Attachment AFRelationship=Source, PDF 1.7) — `GET /pdf` liefert PDF/A-3b. Pseudonymisierung
(`app/pseudonym.py`): deterministisch „Person N“, Mapping im Daten-Volume nie im Repo;
`?pseudo=1` an /file /svg /pdf + POST /pseudonymize (History-Kopie); Tab „Pseudonymisieren"
aktiv. Tests test_pdfa.py + test_pseudonym.py + UI-DOM. Siehe D-34.

W8 / UC 7 (2026-11-30, Go von Kai): Freigabeprozess serverseitig erzwungen (entwurf -> in_pruefung -> freigegeben; POST /documents/{uuid}/status; 409 bei ungueltiger Transition), Tab „Freigabe“ VOR „Einstellungen“ (Kai-Wunsch). Rollen admin/editor/view im User-Store des Daten-Volumes (app/users.py, pbkdf2; nie im Repo; Env-Fallback admin); Guards auf allen mutierenden Endpunkten; /api/users CRUD (admin only, letzter Admin geschuetzt); Tab „Einstellungen“ aktiv. Gilt auch fuer /api/v1. Tests test_freigabe.py + UI-DOM. Siehe D-36.

W7 / UC 6 (2026-11-30, Go von Kai): versionierte REST-API `/api/v1` als eigene Sub-App (`app/api_v1.py`) mit eigenem OpenAPI-Schema `/api/v1/openapi.json`; gleicher Router wie v0 -> identischer Vertrag; v0 bleibt; `/api/v1/health` oeffentlich; Auth/CSRF gelten fürs Mount. Tests `tests/test_api_v1.py`. Siehe D-35.

Pseudo-Flow (2026-11-30, Kai-Feedback): History-Aktion „Pseudonymisieren“ pro Zeile oeffnet den Tab mit vorausgewaehlter Datei; dort Export (?pseudo=1) oder „In die History laden“. UI-DOM +2 Checks. Siehe CHANGELOG.

Pseudo-Export (2026-11-30, Kai-Feedback): `/file?pseudo=1` nennt die Datei `<name>-pseudonymisiert.<ext>` (Quellformat bleibt); Export-Gruppe auf der Organigramm-Seite zweizeilig (DIN oben, SVG/PDF darunter). UI-DOM +1 Check. Siehe CHANGELOG.

W5 / UC 4 Kennzahlen (2026-11-29, Go von Kai): `app/metrics.py` (Einheiten pro Ebene, Ø
Referate/Abteilung, Vakanzquote, Tiefe/Breite), API `/metrics` + `/metrics.csv` (BOM,
Semikolon, `?sep=comma`), Kennzahlen auch im Report (`metrics`), Bericht-Tab mit Tabelle +
CSV/Excel-Button. Tests `tests/test_metrics.py` + UI-DOM. Siehe D-33.

W4 / UC 3 Suche & Erreichbarkeit (2026-11-29, Go von Kai): serverseitige Volltextsuche
(`GET /api/documents/{uuid}/search?q=`, Einheiten + Posten + Kontakt/Adresse) mit Trefferliste
in der UI (Klick selektiert + scrollt in die Karte) sowie Erreichbarkeitsfinder
(`GET /api/documents/{uuid}/reachability?unit=`, Kontakt/Adresse + Stellvertretungs-Kette bis
zum ersten echten Amtsinhaber). `app/search.py`, Tests `tests/test_search.py` + UI-DOM. Siehe D-32.

Fix (2026-11-29, Kai-Feedback Screenshot): Karte wird beim Laden ins feste Sichtfenster eingepasst (komplett sichtbar) und zentriert — kein freier Rand mehr rechts/unten beim Verkleinern; Zoom-Reset und Resize (ohne manuelles Zoomen) passen automatisch ein. UI-DOM: 4 neue Fit-Checks. Siehe CHANGELOG [Unreleased].

Fix (2026-11-29, Kai-Feedback, Variante b): Karte **fuellt** das Sichtfenster jetzt aus statt
komplett eingepasst zu werden (hoch = volle Breite, flach = volle Hoehe, Rest scrollen);
Verkleinern bis Gesamtansicht bleibt, Karte dann mittig, Sichtfenster uebernimmt den
Kartenhintergrund. Branch `vibe/orgtool-fill-view-01dnf9`, Draft-PR. Siehe D-28.
N-1 (behoben 2026-11-29, Branch `vibe/orgtool-theme-01dnf9`, D-31): Karte folgt jetzt dem
Hell/Dunkel-Schalter der App; Ursache war zusaetzlich ein Nachfahren-Selektor im SVG-CSS.

Ebenen (2026-11-29, Kai-Auftrag): Schema „ebenen“ nach Leitung/StS+PStS/Abteilung/UAL+RG/Referat,
Stab = Ebene seiner Einheit; Baum mit fester Zeile je Ebene (Referate nie mehr auf Abteilungs-Zeile),
Staebe seitlich; Schema gewinnt vor Dokumentfarbe. Branch `vibe/orgtool-ebenen-01dnf9`. Siehe D-30.
Rulesets (2026-11-29, Kai-Auftrag): `main` war ungeschuetzt. Korrigierte Rulesets unter
`.github/rulesets/` (Pflicht-Check `CodeQL` mit falscher App-ID und ungueltiger Regeltyp
`secret_scanning_push_protection` aus dem Entwurf behoben), Import durch Kai im UI, weil die
Sandbox Repo-Einstellungen nicht schreiben darf. Siehe D-29.

Farben-Korrektur (2026-11-28): Schema „ebenen“ faerbt nach Typ-Rang (Abteilung=1,
Unterabteilung/Referatsgruppe=2, Referat=3), nicht mehr nach roher Tiefe — Ebenen beginnen
einheitlich. BITV/WCAG als Test: Paletten mind. 4,5:1 Kontrast (hell 13,4–15,4:1, dunkel
6,0–9,7:1), Markierungs-Rahmen mind. 3:1 (verschoben abgedunkelt auf #a16207). Siehe D-27.
