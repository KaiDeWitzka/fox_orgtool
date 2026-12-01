# review.md — Review-Runde 1

- **Status:** `erledigt` (PR #25 von Kai am 2026-11-29 gemerged; offene Frage per D-28 beantwortet)
- **Autor (Vibe):** PR #25, Branch `vibe/orgtool-fit-view-653971`, Commit `ce0be84`, Diff `main...vibe/orgtool-fit-view-653971`
- **Umfang:** Fit-to-View der Organigramm-Karte (`app/static/app.js`: `fitToView()`, Reset-Button/Taste `0`/Resize rufen einpassen auf; manuelles Zoom/Pan setzt `userAdjusted` und wird beim Resize nicht ueberschrieben), aria-label in `app/static/index.html`, 4 neue UI-DOM-Checks, Doku (Handbuch de/en Abschnitt 3, CHANGELOG [Unreleased], STAND.md)
- **Prüfbefehle:** `bash scripts/gate.sh` (lokal gruen), `node tests/ui_dom_check.mjs` (alle Checks ok; Fit-Checks vor dem Fix fehlschlagend)
- **Offene Fragen:** Fit skaliert nie ueber 100 % Breite hinaus (`scale <= 1`) — bei sehr breiten Organigrammen bleibt dadurch ggf. etwas Hoehe frei. Soll stattdessen auf Fensterhoehe hochskaliert werden (dann horizontal scrollbar)?

## Antwort des Reviewers (Claude)

Nachträglich (2026-11-29, PR #25 war bereits gemerged): Kein Fehler im Diff. Zur offenen Frage
hat Kai entschieden: Die Karte soll das Sichtfenster **ausfüllen**, nicht komplett einpassen
(`app/static/app.js` `fitToView()`: `Math.min(...)` ließ bei hohen Bäumen links/rechts
Leerfläche, Kai-Screenshot bei 74 %). Verkleinern bis zur Gesamtansicht bleibt möglich, ohne
Leerfläche (Variante b). Umgesetzt in `vibe/orgtool-fill-view-01dnf9`, siehe D-28.

## Ergebnis (Vibe)

- `<umgesetzte Punkte / abgelehnte Punkte mit schriftlicher Begründung — landet zusätzlich in ARCHIV.md>`

---

# review.md — Review-Runde 2

- **Status:** `in_review`
- **Autor (Vibe):** PR #30, Branch `vibe/orgtool-w4-search-653971`, Commit `83057a8`, Diff `main...vibe/orgtool-w4-search-653971`
- **Umfang:** W4 / UC 3 — serverseitige Suche (`app/search.py`, `GET /api/documents/{uuid}/search?q=`) über Einheiten/Posten/Kontakt/Adresse mit Trefferliste in der UI; Erreichbarkeitsfinder (`GET .../reachability?unit=`) mit Stellvertretungs-Kette im Detail-Panel; i18n de/en, `tests/test_search.py` + Fixture, UI-DOM +4 Checks, Doku (01-anforderungen W4, Handbuch de/en, CHANGELOG, STAND, D-32)
- **Prüfbefehle:** `bash scripts/gate.sh` (lokal gruen), `uv run pytest -p no:cacheprovider tests/test_search.py` (6 passed), `node tests/ui_dom_check.mjs` (alle Checks ok)
- **Offene Fragen:** Soll die Stellvertretungs-Kette wirklich beim ersten echten Amtsinhaber stoppen, oder die gesamte Kette bis zur Wurzel zeigen?

---

# review.md — Review-Runde 3

- **Status:** `in_review`
- **Autor (Vibe):** PR #31, Branch `vibe/orgtool-tool-groups-653971`, Commit `2c729f3`, Diff `main...vibe/orgtool-tool-groups-653971`
- **Umfang:** Gerahmte Gruppen mit Label um Suche und Export/Druck (`.tool-group`/`.tool-label` in `styles.css`, Muster `.hdr-group` aus fox_netmap), `index.html` (role=search / role=group + Labels), neues `data-i18n-aria` in `applyI18n()`, i18n de/en; UI-DOM +3 Checks; Doku (Handbuch de/en §3, CHANGELOG, STAND)
- **Prüfbefehle:** `bash scripts/gate.sh` (lokal gruen), `node tests/ui_dom_check.mjs` (alle Checks ok)
- **Offene Fragen:** keine

---

# review.md — Review-Runde 4

- **Status:** `in_review`
- **Autor (Vibe):** PR #33, Branch `vibe/orgtool-w5-metrics-653971`, Commit `8c0d880`, Diff `main...vibe/orgtool-w5-metrics-653971`
- **Umfang:** W5 / UC 4 — `app/metrics.py` (Kennzahlen: Einheiten pro Ebene, Ø Referate/Abteilung, Vakanzquote, Tiefe/Breite), API `GET /api/documents/{uuid}/metrics` + `/metrics.csv` (BOM, Semikolon, `?sep=comma`), Kennzahlen im Report unter `metrics`, Bericht-Tab mit Kennzahlen-Tabelle + CSV/Excel-Button, i18n de/en; Tests `tests/test_metrics.py` + UI-DOM +2 Checks; Doku (01-anforderungen W5, Handbuch de/en §9, CHANGELOG, STAND, D-33)
- **Prüfbefehle:** `bash scripts/gate.sh` (lokal gruen), `uv run pytest -p no:cacheprovider tests/test_metrics.py` (4 passed), `node tests/ui_dom_check.mjs` (alle Checks ok)
- **Offene Fragen:** CSV-only (kein openpyxl, damit keine neue Dependency) — für echtes .xlsx müsste ein Dependency dazu; gewollt?

---

# review.md — Review-Runde 5

- **Status:** `in_review`
- **Autor (Vibe):** PR #34, Branch `vibe/orgtool-w6-pdfa-pseudo-653971`, Commit `b579b79`, Diff `main...vibe/orgtool-w6-pdfa-pseudo-653971`
- **Umfang:** W6 / UC 5 — PDF/A-3b (`app/pdfa.py` + pikepdf, sRGB-ICC-Asset, Vera-TTF in `app/pdf.py`, `GET /pdf` liefert PDF/A-3b mit eingebetteter Quelldatei), Pseudonymisierung (`app/pseudonym.py`, `?pseudo=1` an /file//svg//pdf, `POST /pseudonymize`, Tab „Pseudonymisieren“), i18n de/en; Tests `tests/test_pdfa.py` + `tests/test_pseudonym.py` + UI-DOM +5 Checks; Doku (01-anforderungen W6, Handbuch de/en, CHANGELOG, STAND, D-34)
- **Prüfbefehle:** `bash scripts/gate.sh` (lokal gruen), `uv run pytest -p no:cacheprovider tests/test_pdfa.py tests/test_pseudonym.py` (5 passed), `node tests/ui_dom_check.mjs` (alle Checks ok)
- **Offene Fragen:** Font-Deviation gegen D-6 (Vera statt DejaVu, dependency-frei) ok? Pseudonymisierung von TTL per Literal-Ersetzung — für produktive Klartext-Namen ausreichend?

---

# review.md — Review-Runde 6

- **Status:** `in_review`
- **Autor (Vibe):** PR #36, Branch `vibe/orgtool-pseudo-flow-653971`, Commit `8d7542e`, Diff `main...vibe/orgtool-pseudo-flow-653971`
- **Umfang:** Pseudonymisieren-Flow nach Kai-Feedback: History-Aktion „Pseudonymisieren“ pro Zeile (app.js renderHistory, `state.pseudoDoc`), Tab oeffnet mit vorausgewaehlter Datei; Button „In die History laden“; i18n de/en (`action_pseudo`, `pseudo_hint`, `pseudo_create`); UI-DOM +2 Checks; Doku (Handbuch de/en §12, CHANGELOG, STAND)
- **Prüfbefehle:** `bash scripts/gate.sh` (lokal gruen), `node tests/ui_dom_check.mjs` (alle Checks ok)
- **Offene Fragen:** keine

---

# review.md — Review-Runde 7

- **Status:** `in_review`
- **Autor (Vibe):** PR #38, Branch `vibe/orgtool-w7-api-v1-653971`, Commit `eabaad9`, Diff `main...vibe/orgtool-w7-api-v1-653971`
- **Umfang:** W7 / UC 6 — `/api/v1` als Sub-App (`app/api_v1.py`) mit eigenem OpenAPI-Schema; Router-Präfix nach web.py verlagert; `/api/v1/health` in PUBLIC_PATHS; Tests `tests/test_api_v1.py` (Schema, Roundtrip mit gepinnten Keys, Auth/CSRF v0+v1); Doku (01-anforderungen W7, Handbuch de/en §6, CHANGELOG, STAND, D-35)
- **Prüfbefehle:** `bash scripts/gate.sh` (lokal gruen), `uv run pytest -p no:cacheprovider tests/test_api_v1.py` (3 passed)
- **Offene Fragen:** Soll v1 langfristig nur einen Teil-Vertrag tragen (Read-only) statt komplettem Spiegel?

---

# review.md — Review-Runde 8

- **Status:** `in_review`
- **Autor (Vibe):** PR #39, Branch `vibe/orgtool-w8-freigabe-653971`, Commit `ee8886c`, Diff `main...vibe/orgtool-w8-freigabe-653971`
- **Umfang:** W8 / UC 7 — Freigabeprozess (serverseitige Transitionen + 409/403), Tab „Freigabe“ vor „Einstellungen“, Rollen admin/editor/view mit User-Store im Daten-Volume (app/users.py, pbkdf2), Guards auf mutierenden Endpunkten, /api/users CRUD, /api/meta mit role/user, Tab „Einstellungen“ aktiv; i18n de/en; Tests tests/test_freigabe.py + UI-DOM +7 Checks; Doku (01-anforderungen W8, Handbuch de/en §13/§14, CHANGELOG, STAND, D-36)
- **Prüfbefehle:** `bash scripts/gate.sh` (lokal gruen), `uv run pytest -p no:cacheprovider tests/test_freigabe.py` (3 passed), `node tests/ui_dom_check.mjs` (alle Checks ok)
- **Offene Fragen:** Backlog-Thema Pseudonymisierungs-Prozess (STAND.md „Offene Fragen“) vor Release klaeren?

---

# review.md — Review-Runde 9

- **Status:** `in_review`
- **Autor (Vibe):** Branch `vibe/orgtool-einstellungen-653971` (PR folgt), Diff `main...vibe/orgtool-einstellungen-653971`
- **Umfang:** Einstellungen-Tab wie fox_netmap (Kai-Feedback, D-38) — zentrales Schema `app/settings_schema.py` (FIELDS mit Typ/min-max/choices + exposed/patchable); Container-Felder (host/port/data_dir/auth__/forwarded_allow_ips) nur Umgebung, nie in GET/PATCH; Laufzeit-Einstellungen (lang, theme, max_upload_mb, max_files_per_request, retention_days, max_documents) via GET/PATCH /api/settings (admin only 403/401, 422 bei ungueltigen Werten/Container-Feldern/unbekannten Keys, sofort wirksam im gemeinsamen v0/v1-Laufzeit-Objekt + persistiert in settings-Tabelle, Restart uebernimmt via apply_stored_settings); /api/v1/settings gespiegelt, /api/meta liefert lang/theme; UI: fieldset.st-group-Formular (Allgemein + Daten & Limits + env-only-Hinweis), Benutzer-Gruppe (W8) darunter, Formular fuer Nicht-Admins disabled, Theme/Sprache sofort wirksam; i18n de/en (st__). Tests: tests/test_settings.py (5, zuerst rot) + /settings in v1-Pin + UI-DOM +6 Checks. Doku: Handbuch de/en §14, 05-betrieb (env-only vs. runtime), .env.example, CHANGELOG, D-38, STAND, README de/en
- **Pruefbefehle:** `bash scripts/gate.sh` (lokal gruen), `uv run pytest -p no:cacheprovider tests/test_settings.py tests/test_api_v1.py` (8 passed), `node tests/ui_dom_check.mjs` (alle Checks ok)
- **Offene Fragen:** PATCH antwortet bei Container-Feldern mit 422 statt still zu ignorieren (fox_netmap: extra="ignore") — absichtlich strenger, damit Tippfehler nicht ins Leere laufen?

---

# review.md — Review-Runde 10

- **Status:** `in_review`
- **Autor (Vibe):** Branch `vibe/orgtool-handbuch-bilder-653971` (PR folgt), Diff `main...vibe/orgtool-handbuch-bilder-653971`
- **Umfang:** Bebildertes Benutzerhandbuch (Kai 2026-12-01, D-39) — docs/07-benutzerhandbuch-bilder.md/.en.md (11 Abschnitte, gleiche ##-Ueberschriften) + docs/screenshots/: organigramm-baum/indented/sunburst.svg (echte CLI-Exporte des Beispieldokuments) + freigabeprozess.svg (Status-Flow, title/desc, role=img). Alt-Texte fuer alle Bilder (BITV); nur example.org-Daten (Guard test_no_real_data). test_docs.py pinnt jetzt beide Handbuch-Paare. Doku: CHANGELOG, README de/en, Querverweis in 02 de/en, D-39, STAND
- **Pruefbefehle:** `bash scripts/gate.sh` (lokal gruen), `uv run pytest -p no:cacheprovider tests/test_docs.py tests/test_no_real_data.py` (gruen)
- **Offene Fragen:** keine
