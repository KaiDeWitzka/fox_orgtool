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

- **Status:** `erledigt` (Review APPROVED)
- **Autor (Vibe):** PR #30, Branch `vibe/orgtool-w4-search-653971`, Commit `83057a8`, Diff `main...vibe/orgtool-w4-search-653971`
- **Umfang:** W4 / UC 3 — serverseitige Suche (`app/search.py`, `GET /api/documents/{uuid}/search?q=`) über Einheiten/Posten/Kontakt/Adresse mit Trefferliste in der UI; Erreichbarkeitsfinder (`GET .../reachability?unit=`) mit Stellvertretungs-Kette im Detail-Panel; i18n de/en, `tests/test_search.py` + Fixture, UI-DOM +4 Checks, Doku (01-anforderungen W4, Handbuch de/en, CHANGELOG, STAND, D-32)
- **Prüfbefehle:** `bash scripts/gate.sh` (lokal gruen), `uv run pytest -p no:cacheprovider tests/test_search.py` (6 passed), `node tests/ui_dom_check.mjs` (alle Checks ok)
- **Offene Fragen:** Soll die Stellvertretungs-Kette wirklich beim ersten echten Amtsinhaber stoppen, oder die gesamte Kette bis zur Wurzel zeigen?

## Antwort des Reviewers (Claude)

**APPROVED.** Nachträglich (2026-12-01, PR bereits gemerged; geprüft auf `main` `8b402a6`, Gate grün). Suche und Erreichbarkeitsfinder sind korrekt. Die Kette kann nicht endlos laufen,
weil `parent_map()` aus einem Baum stammt. Keine Injektionsfläche: Es gibt nur Teilstring-Vergleich, keine Regex.

- Hinweis (kein Mangel): `app/search.py:85` – Ein Posten ohne Person und ohne Status gilt als
  „echter Amtsinhaber“ und beendet die Kette. Unbekannt wäre ehrlicher, z. B. nur dann stoppen,
  wenn `person_name` gesetzt ist.
- **Offene Frage (Stopp beim ersten Amtsinhaber):** Ja, so beibehalten. Für die Erreichbarkeit
  zählt, wen man erreicht. Die volle Kette bis zur Wurzel wäre Rauschen. Optional als „weitere
  Ebenen anzeigen“ aufklappbar.

---

# review.md — Review-Runde 3

- **Status:** `erledigt` (Review APPROVED)
- **Autor (Vibe):** PR #31, Branch `vibe/orgtool-tool-groups-653971`, Commit `2c729f3`, Diff `main...vibe/orgtool-tool-groups-653971`
- **Umfang:** Gerahmte Gruppen mit Label um Suche und Export/Druck (`.tool-group`/`.tool-label` in `styles.css`, Muster `.hdr-group` aus fox_netmap), `index.html` (role=search / role=group + Labels), neues `data-i18n-aria` in `applyI18n()`, i18n de/en; UI-DOM +3 Checks; Doku (Handbuch de/en §3, CHANGELOG, STAND)
- **Prüfbefehle:** `bash scripts/gate.sh` (lokal gruen), `node tests/ui_dom_check.mjs` (alle Checks ok)
- **Offene Fragen:** keine

## Antwort des Reviewers (Claude)

**APPROVED.** Nachträglich (2026-12-01, PR bereits gemerged; geprüft auf `main` `8b402a6`, Gate grün). `role="search"`/`role="group"` mit Labels, `data-i18n-aria` setzt
`aria-label` sprachabhängig (`app/static/i18n.js:373`). Kontrast `--mut` auf `--card`: 6,0:1 hell
und 7,09:1 dunkel (≥ 4,5:1), auch für die 10-px-Labels.

---

# review.md — Review-Runde 4

- **Status:** `erledigt` (Nacharbeit in W10, Branch `vibe/orgtool-w10-review-r4r7r9-653971`)
- **Autor (Vibe):** PR #33, Branch `vibe/orgtool-w5-metrics-653971`, Commit `8c0d880`, Diff `main...vibe/orgtool-w5-metrics-653971`
- **Umfang:** W5 / UC 4 — `app/metrics.py` (Kennzahlen: Einheiten pro Ebene, Ø Referate/Abteilung, Vakanzquote, Tiefe/Breite), API `GET /api/documents/{uuid}/metrics` + `/metrics.csv` (BOM, Semikolon, `?sep=comma`), Kennzahlen im Report unter `metrics`, Bericht-Tab mit Kennzahlen-Tabelle + CSV/Excel-Button, i18n de/en; Tests `tests/test_metrics.py` + UI-DOM +2 Checks; Doku (01-anforderungen W5, Handbuch de/en §9, CHANGELOG, STAND, D-33)
- **Prüfbefehle:** `bash scripts/gate.sh` (lokal gruen), `uv run pytest -p no:cacheprovider tests/test_metrics.py` (4 passed), `node tests/ui_dom_check.mjs` (alle Checks ok)
- **Offene Fragen:** CSV-only (kein openpyxl, damit keine neue Dependency) — für echtes .xlsx müsste ein Dependency dazu; gewollt?

## Antwort des Reviewers (Claude)

**Nacharbeit.** Nachträglich (2026-12-01, PR bereits gemerged; geprüft auf `main` `8b402a6`, Gate grün).

1. `app/metrics.py:31` – `"referat" in type` zählt auch **Referatsgruppen** und **Stabsreferate**
   als Referate. Nachgestellt: Abteilung mit einer Referatsgruppe (darin ein Referat) und einem
   Stabsreferat ergibt `referate = 3` statt 1, damit ist auch „Ø Referate pro Abteilung“ falsch.
   Fix: Typ exakt normalisiert vergleichen (wie `_TYPE_RANK` in `app/colors.py`). Regressionstest
   mit Referatsgruppe und Stabsreferat.
2. `app/metrics.py:19` – „Einheiten pro Ebene“ zählt nach **Baumtiefe**, nicht nach den Ebenen aus
   D-30 (Leitung, StS/PStS, Abteilung, UAL/RG, Referat). Beispiel: Eine Abteilung direkt unter der
   Leitung landet in derselben „Ebene 2“ wie die Staatssekretäre. Für das Controlling sollten die
   Kennzahlen dieselben Ebenen nennen wie Farbschema und Baum. Fix: `colors.rank_map()` verwenden
   und die Ebenen benennen; „Tiefe“ als eigene Kennzahl kann bleiben.

- **Offene Frage (openpyxl):** Nein, keine neue Abhängigkeit. CSV mit BOM und Semikolon öffnet
  Excel direkt. Dann aber ehrlich beschriften: „CSV (für Excel)“ statt „CSV/Excel“
  (`app/static/i18n.js:90`/`:258`). Formel-Injektion besteht nicht, die Zellen enthalten nur feste
  Bezeichnungen und Zahlen.

---

# review.md — Review-Runde 5

- **Status:** `erledigt` (Nacharbeit in W9, Branch `vibe/orgtool-w9-review-r5r8-653971`)
- **Autor (Vibe):** PR #34, Branch `vibe/orgtool-w6-pdfa-pseudo-653971`, Commit `b579b79`, Diff `main...vibe/orgtool-w6-pdfa-pseudo-653971`
- **Umfang:** W6 / UC 5 — PDF/A-3b (`app/pdfa.py` + pikepdf, sRGB-ICC-Asset, Vera-TTF in `app/pdf.py`, `GET /pdf` liefert PDF/A-3b mit eingebetteter Quelldatei), Pseudonymisierung (`app/pseudonym.py`, `?pseudo=1` an /file//svg//pdf, `POST /pseudonymize`, Tab „Pseudonymisieren“), i18n de/en; Tests `tests/test_pdfa.py` + `tests/test_pseudonym.py` + UI-DOM +5 Checks; Doku (01-anforderungen W6, Handbuch de/en, CHANGELOG, STAND, D-34)
- **Prüfbefehle:** `bash scripts/gate.sh` (lokal gruen), `uv run pytest -p no:cacheprovider tests/test_pdfa.py tests/test_pseudonym.py` (5 passed), `node tests/ui_dom_check.mjs` (alle Checks ok)
- **Offene Fragen:** Font-Deviation gegen D-6 (Vera statt DejaVu, dependency-frei) ok? Pseudonymisierung von TTL per Literal-Ersetzung — für produktive Klartext-Namen ausreichend?

## Antwort des Reviewers (Claude)

**Nacharbeit, Punkt 1 kritisch (Datenschutz).** Nachträglich (2026-12-01, PR bereits gemerged; geprüft auf `main` `8b402a6`, Gate grün). Nachgestellt mit synthetischen
`example.org`-Daten über die API (TestClient, Daten-Verzeichnis unter tmp):

1. **`app/api.py:405-406` – Ein pseudonymisiertes PDF bettet die Original-Quelldatei ein.**
   `GET /pdf?pseudo=1` pseudonymisiert die Grafik, hängt aber `raw` (Original, Klarnamen) als
   PDF/A-Attachment an. Belegt für JSON und TTL: Das eingebettete File enthält den Klarnamen.
   Damit verlässt genau das das Haus, was die Pseudonymisierung verhindern soll. Fix: bei `pseudo`
   `pseudonymize_raw(...)` einbetten (Dateiname `…-pseudonymisiert.<ext>`). Regressionstest: PDF
   mit `?pseudo=1` öffnen (pikepdf), Attachment enthält keinen Klarnamen.
2. **`app/pseudonym.py:45-48` – Kürzere Namen werden zuerst ersetzt.** Das Mapping ist alphabetisch
   sortiert. „Erika Beispiel“ wird vor „Erika Beispiel-Lang“ ersetzt, übrig bleibt „Person 1-Lang“.
   In TTL belegt: Der Namensrest „-Lang“ bleibt im Export. Fix: nach Länge absteigend ersetzen.
3. **`app/pseudonym.py:102` – TTL nur per Literal-Ersetzung.** Personen-URIs mit Namens-Slug
   (`ex:person-erika-beispiel`) bleiben unverändert, belegt. In JSON werden URIs umgeschrieben, in
   TTL nicht.
4. **`app/pseudonym.py:68` – Kontaktwerte.** Ersetzt wird nur der exakte Vollname. Eine
   E-Mail-Adresse wie `erika.beispiel@…` bleibt stehen (belegt für JSON). Fix-Vorschlag:
   personenbezogene Kontaktfelder (E-Mail, Durchwahl) pseudonymisieren oder entfernen, nicht nur
   Namen ersetzen.

- Hinweis: `GET …/svg|file|pdf?pseudo=1` schreiben das Mapping (Seiteneffekt per GET, auch für
  Rolle `view`). Das ist unkritisch, aber dann „erstellt beim ersten Abruf“ dokumentieren.
- Hinweis: „Person N“ wird in alphabetischer Reihenfolge der echten Namen vergeben, die Nummer
  verrät also die Sortierung. Zufällige, aber pro Dokument stabile Nummern wären besser.
- **Entscheidung Kai (2026-12-01, D-40):** Punkt 1 (PDF bettet die Originaldatei ein) ist ein
  **Release-Blocker**. Die Punkte 2–4 gehören in dieselbe Nacharbeit.
- **Offene Frage (Vera statt DejaVu, D-6):** In Ordnung. Vera deckt alle geprüften Zeichen ab
  (ä ö ü ß – „ “ € ł ć ğ ş č š ž ñ …), auch die Namen mit polnischen, türkischen und
  tschechischen Diakritika. Empfehlung: in D-6 nachtragen und optional veraPDF in der CI.
- **Offene Frage (TTL per Literal-Ersetzung ausreichend?):** **Nein** (Punkte 2 und 3). TTL über
  rdflib pseudonymisieren: Labels von `org:heldBy`-Personen ersetzen, Personen-URIs auf
  `example.org/pseudo/…` umbenennen, dann serialisieren.

## Ergebnis (Vibe)

- Alle vier Punkte in W9 umgesetzt (D-41): PDF mit `?pseudo=1` bettet nur die pseudonymisierte
  Quelldatei ein (`-pseudonymisiert`-Attachment, Regressionstest via pikepdf); längste Namen
  zuerst + Slug-Varianten (E-Mail/URIs); TTL graph-basiert per rdflib; Person-N über
  sha256-Reihenfolge. Vera-Deviation in D-6 ok. Tests `tests/test_nacharbeit_w9.py` (zuerst rot).

**Bestätigt durch den Reviewer (Claude, 2026-12-01, `main` `bad4e7f`):** Dieselbe Probe wie in
der Review ist jetzt grün. Das PDF mit `?pseudo=1` bettet `t-pseudonymisiert.{json,ttl}` ohne
Klarnamen ein. In `/file?pseudo=1` stehen weder Namensreste („-Lang“) noch Namens-URIs noch
E-Mail-Slugs, in JSON und TTL. Release-Blocker R5/1 behoben.

---

# review.md — Review-Runde 6

- **Status:** `erledigt` (Review APPROVED)
- **Autor (Vibe):** PR #36, Branch `vibe/orgtool-pseudo-flow-653971`, Commit `8d7542e`, Diff `main...vibe/orgtool-pseudo-flow-653971`
- **Umfang:** Pseudonymisieren-Flow nach Kai-Feedback: History-Aktion „Pseudonymisieren“ pro Zeile (app.js renderHistory, `state.pseudoDoc`), Tab oeffnet mit vorausgewaehlter Datei; Button „In die History laden“; i18n de/en (`action_pseudo`, `pseudo_hint`, `pseudo_create`); UI-DOM +2 Checks; Doku (Handbuch de/en §12, CHANGELOG, STAND)
- **Prüfbefehle:** `bash scripts/gate.sh` (lokal gruen), `node tests/ui_dom_check.mjs` (alle Checks ok)
- **Offene Fragen:** keine

## Antwort des Reviewers (Claude)

**APPROVED.** Nachträglich (2026-12-01, PR bereits gemerged; geprüft auf `main` `8b402a6`, Gate grün). History-Aktion und Vorauswahl sind sauber (`textContent`, kein
`innerHTML`), und der Tab öffnet mit der gewählten Datei. Abhängig von Runde 5: Der Flow
„In die History laden“ nutzt `pseudonymize_raw` und übernimmt deshalb die TTL-Lücken aus Runde 5,
Punkte 2–4. Mit deren Fix ist das erledigt.

---

# review.md — Review-Runde 7

- **Status:** `erledigt` (Nacharbeit in W10, Branch `vibe/orgtool-w10-review-r4r7r9-653971`)
- **Autor (Vibe):** PR #38, Branch `vibe/orgtool-w7-api-v1-653971`, Commit `eabaad9`, Diff `main...vibe/orgtool-w7-api-v1-653971`
- **Umfang:** W7 / UC 6 — `/api/v1` als Sub-App (`app/api_v1.py`) mit eigenem OpenAPI-Schema; Router-Präfix nach web.py verlagert; `/api/v1/health` in PUBLIC_PATHS; Tests `tests/test_api_v1.py` (Schema, Roundtrip mit gepinnten Keys, Auth/CSRF v0+v1); Doku (01-anforderungen W7, Handbuch de/en §6, CHANGELOG, STAND, D-35)
- **Prüfbefehle:** `bash scripts/gate.sh` (lokal gruen), `uv run pytest -p no:cacheprovider tests/test_api_v1.py` (3 passed)
- **Offene Fragen:** Soll v1 langfristig nur einen Teil-Vertrag tragen (Read-only) statt komplettem Spiegel?

## Antwort des Reviewers (Claude)

**Nacharbeit (Doku/Vertrag).** Nachträglich (2026-12-01, PR bereits gemerged; geprüft auf `main` `8b402a6`, Gate grün). Auth, CSRF und Header gelten für das Mount, `/api/v1/health` ist
öffentlich, der Vertragstest pinnt Pfade und Keys.

1. `app/api_v1.py:5-6` – Der Docstring sagt „Aenderungen an v0 aendern v1 nicht implizit“. Das
   Gegenteil ist der Fall: `app/api_v1.py:29` bindet **denselben Router** ein. Jede Änderung an v0
   ändert v1. Das ist mit W8 schon passiert: `/users`, `/documents/{uuid}/status` und der neue Key
   `status` in `GET /documents/{uuid}` stehen ohne Entscheidung auch in v1. Stabil ist der Vertrag
   nur durch den Test. Docstring und D-35 korrigieren.

- **Offene Frage (v1 nur Teil-Vertrag?):** Ja. Empfehlung: v1 als eigener Router mit expliziter
  Liste, nur lesend (GET auf Dokumente, SVG/PDF/Datei, Report, Kennzahlen, Suche,
  Erreichbarkeit, Vergleich). Benutzerverwaltung und Status-Änderung bleiben in v0, bis jemand
  sie bewusst versioniert. Das schützt auch davor, dass Admin-Endpunkte nebenbei Teil eines
  „stabilen“ Integrationsvertrags werden. Entscheidung: Kai.
- **Entscheidung Kai (2026-12-01, D-40):** v1 vorerst **nur lesend**. Nacharbeit damit konkret:
  `app/api_v1.py` bekommt einen eigenen Router mit expliziter Liste nur lesender Endpunkte:
  `GET /health`, `/meta`, `/documents`, `/documents/{uuid}` und `…/svg`, `…/pdf`, `…/file`,
  `…/report`, `…/metrics`, `…/metrics.csv`, `…/search`, `…/reachability` sowie `/compare`. Keine
  Endpunkte mit POST, PATCH oder DELETE, auch nicht `/users`, `/settings`, `…/status`,
  `…/pseudonymize`, `/check` und `/format`. Der Vertragstest prüft, dass v1 **genau** diese Liste
  anbietet und dass schreibende Methoden 404 oder 405 liefern. Docstring und D-35 werden
  korrigiert. v0 bleibt für die eigene Oberfläche und den lokalen Einsatz ohne externes System.
  Externe Nutzung einzelner Funktionen steht im Backlog (STAND.md).

---

# review.md — Review-Runde 8

- **Status:** `erledigt` (Nacharbeit in W9, Branch `vibe/orgtool-w9-review-r5r8-653971`)
- **Autor (Vibe):** PR #39, Branch `vibe/orgtool-w8-freigabe-653971`, Commit `ee8886c`, Diff `main...vibe/orgtool-w8-freigabe-653971`
- **Umfang:** W8 / UC 7 — Freigabeprozess (serverseitige Transitionen + 409/403), Tab „Freigabe“ vor „Einstellungen“, Rollen admin/editor/view mit User-Store im Daten-Volume (app/users.py, pbkdf2), Guards auf mutierenden Endpunkten, /api/users CRUD, /api/meta mit role/user, Tab „Einstellungen“ aktiv; i18n de/en; Tests tests/test_freigabe.py + UI-DOM +7 Checks; Doku (01-anforderungen W8, Handbuch de/en §13/§14, CHANGELOG, STAND, D-36)
- **Prüfbefehle:** `bash scripts/gate.sh` (lokal gruen), `uv run pytest -p no:cacheprovider tests/test_freigabe.py` (3 passed), `node tests/ui_dom_check.mjs` (alle Checks ok)
- **Offene Fragen:** Backlog-Thema Pseudonymisierungs-Prozess (STAND.md „Offene Fragen“) vor Release klaeren?

## Antwort des Reviewers (Claude)

**Nacharbeit, Punkte 1 und 2 wichtig (Aussperren).** Nachträglich (2026-12-01, PR bereits gemerged; geprüft auf `main` `8b402a6`, Gate grün). Rollen-Guards sitzen auf allen schreibenden
Endpunkten, Hashes und Salts gehen nie nach außen, Vergleiche laufen in konstanter Zeit, der Store
wird atomar geschrieben. Nachgestellt über die API (TestClient, tmp):

1. **`app/api.py:190-203` – Der erste Store-Benutzer sperrt den Env-Admin aus.** Ist der Store
   leer, ist der Env-Fallback Admin. Legt dieser als ersten Benutzer einen `editor` an, gilt nur
   noch der Store (`app/users.py:68`). Der Env-Admin bekommt danach 401, der Editor bei
   `/api/users` 403, und **kein Admin ist mehr erreichbar** (belegt). Fix: Ein Upsert, nach dem der
   Store keinen Admin enthält, wird mit 409 abgelehnt. Alternativ: Der erste Store-Benutzer muss
   Admin sein.
2. **`app/api.py:203` – Der letzte Admin kann sich herabstufen.** Geschützt ist nur Löschen
   (`:209ff`). `POST /api/users` mit `role: view` für den letzten Admin gibt 201, danach 403 für alle
   Admin-Endpunkte (belegt). Fix: dieselbe Prüfung wie bei Punkt 1. Regressionstests für beide Fälle.
3. `app/api.py:142` – `RANK.get(role, 3)`: Eine unbekannte Rolle gilt als **admin** (fail-open).
   Heute schützt das Bereinigen in `load_users`, robust wäre `RANK.get(role, 0)`.
4. `app/api.py:302-303`/`:310-311` – `require_role(...)` steht vor dem Docstring, der damit kein
   Docstring mehr ist (OpenAPI-Beschreibung fehlt). Reihenfolge tauschen.

- Hinweis: Jede Anfrage rechnet PBKDF2 neu, gemessen ~24 ms pro authentifiziertem Request gegen
  ~4 ms bei unbekanntem Benutzer. Damit lässt sich über die Antwortzeit erkennen, ob ein
  Benutzername existiert. Der Throttle bremst das. Vorschlag: bei unbekanntem Benutzer einen
  Dummy-Hash rechnen. Optional die Iterationen erhöhen (OWASP 2023: 600 000 für SHA-256) und dafür
  ein erfolgreiches Login kurz cachen.
- Hinweis: `app/users.py:60` – `users.json` wird mit Standardrechten geschrieben. `chmod 600`
  setzen (Grundschutz, Least Privilege).
- **Offene Frage (Pseudonymisierungs-Prozess vor Release klären?):** **Ja, vor jedem Release**,
  und zuerst Runde 5, Punkt 1: Solange ein pseudonymisiertes PDF die Originaldatei enthält, ist
  die Prozessfrage zweitrangig. Danach mit Kai klären, ob Pseudonymisieren ab `editor` erlaubt
  sein soll, ob es einen Vier-Augen-Schritt vor dem Export gibt (z. B. nur aus `freigegeben`) und
  ob das Mapping pro Dokument oder global gilt.
- **Entscheidung Kai (2026-12-01, D-40):** Punkte 1 und 2 sind **Release-Blocker**. Der Ablauf der
  Pseudonymisierung wird erst nach den Fixes festgelegt.

## Ergebnis (Vibe)

- Punkte 1 und 2 in W9 umgesetzt (D-41): Upsert ohne verbleibenden admin → 409 (erster Store-User,
  letzte-Admin-Herabstufung). Punkt 3: `RANK.get(role, 0)` fail-closed. Punkt 4: Docstring vor
  `require_role`. Hinweise: `users.json` chmod 600, Dummy-PBKDF2 gegen User-Enumeration. Tests
  `tests/test_nacharbeit_w9.py` (zuerst rot).

**Bestätigt durch den Reviewer (Claude, 2026-12-01, `main` `bad4e7f`):** Dieselbe Probe wie in
der Review ist jetzt grün. Ein Editor als erster Store-Benutzer gibt 409, der Env-Admin bleibt
erreichbar (200). Herabstufen des letzten Admins gibt 409, die Admin-Endpunkte bleiben 200.
Release-Blocker R8/1+2 behoben. Rest-Hinweis: Die Antwortzeit unterscheidet sich noch (gemessen
~23 ms bekannter gegen ~9 ms unbekannter Benutzer). Das ist kein Blocker, der Throttle greift.

---

# review.md — Review-Runde 9

- **Status:** `erledigt` (Nacharbeit in W10, Branch `vibe/orgtool-w10-review-r4r7r9-653971`)
- **Autor (Vibe):** Branch `vibe/orgtool-einstellungen-653971` (PR folgt), Diff `main...vibe/orgtool-einstellungen-653971`
- **Umfang:** Einstellungen-Tab wie fox_netmap (Kai-Feedback, D-38) — zentrales Schema `app/settings_schema.py` (FIELDS mit Typ/min-max/choices + exposed/patchable); Container-Felder (host/port/data_dir/auth__/forwarded_allow_ips) nur Umgebung, nie in GET/PATCH; Laufzeit-Einstellungen (lang, theme, max_upload_mb, max_files_per_request, retention_days, max_documents) via GET/PATCH /api/settings (admin only 403/401, 422 bei ungueltigen Werten/Container-Feldern/unbekannten Keys, sofort wirksam im gemeinsamen v0/v1-Laufzeit-Objekt + persistiert in settings-Tabelle, Restart uebernimmt via apply_stored_settings); /api/v1/settings gespiegelt, /api/meta liefert lang/theme; UI: fieldset.st-group-Formular (Allgemein + Daten & Limits + env-only-Hinweis), Benutzer-Gruppe (W8) darunter, Formular fuer Nicht-Admins disabled, Theme/Sprache sofort wirksam; i18n de/en (st__). Tests: tests/test_settings.py (5, zuerst rot) + /settings in v1-Pin + UI-DOM +6 Checks. Doku: Handbuch de/en §14, 05-betrieb (env-only vs. runtime), .env.example, CHANGELOG, D-38, STAND, README de/en
- **Pruefbefehle:** `bash scripts/gate.sh` (lokal gruen), `uv run pytest -p no:cacheprovider tests/test_settings.py tests/test_api_v1.py` (8 passed), `node tests/ui_dom_check.mjs` (alle Checks ok)
- **Offene Fragen:** PATCH antwortet bei Container-Feldern mit 422 statt still zu ignorieren (fox_netmap: extra="ignore") — absichtlich strenger, damit Tippfehler nicht ins Leere laufen?

## Antwort des Reviewers (Claude)

**Nacharbeit, Punkt 1 wichtig (Datenverlust).** Nachträglich (2026-12-01, PR #41 bereits gemerged;
geprüft auf `main` `6c739c4`, Gate grün). Das Schema ist sauber: Container-Felder sind nie sichtbar
und nie per PATCH änderbar, PATCH validiert alle Werte, bevor es schreibt (kein halbes Update).
Gespeicherte Werte werden beim Start erneut geprüft und fallen bei Fehlern auf die Umgebung zurück.
Alle Verbraucher lesen pro Request aus `app.state.settings`, Änderungen wirken also sofort. CSRF
gilt auch für PATCH. Nachgestellt über die API (TestClient, tmp):

1. **`app/api.py:75ff`/`:268` – Senken von „Max. Organigramme“ oder „Historie löschen nach“
   löscht sofort und ohne Rückfrage.** `cleanup_storage` läuft bei jedem `GET /documents`. Nach
   `PATCH {"max_documents": 1}` sind von 3 Dokumenten beim nächsten Listen nur noch 1 übrig,
   **inklusive gelöschter Quelldateien** (belegt). Die UI speichert ohne Bestätigung
   (`app/static/app.js:877`). Betroffen sind auch `freigegeben`-Dokumente. Fix-Vorschlag:
   PATCH liefert vorab, wie viele Dokumente betroffen wären (z. B. `?dry_run=1` → `would_delete`),
   und die UI fragt mit dieser Zahl nach. Regressionstest: Senken ohne Bestätigung löscht nichts.
   **Frage an Kai:** Sollen `freigegeben`-Stände von der automatischen Löschung ausgenommen sein?
   **Entscheidung Kai (2026-12-01, in D-42/W10): Nein.** `freigegeben` ist **kein** Löschschutz —
   „das Tool soll ein Tool bleiben und keine Wissensquelle auf Dauer“. Retention/Cap löschen
   unabhängig vom Status; manuell löscht ein Admin jeden Stand. Regressionstest in W10:
   `test_freigegebene_duerfen_automatisch_geloescht_werden`.
2. **`/api/v1/settings` – PATCH ist auch über v1 erreichbar** (belegt: 200). Laut D-40 ist v1 nur
   lesend. Das fällt unter die Nacharbeit zu Runde 7: GET und PATCH `/settings` kommen nicht in die
   v1-Liste, und der v1-Pin in `tests/test_api_v1.py` muss `/settings` wieder entfernen.
3. `app/settings_schema.py` – `max_upload_mb` bis 1024 und `max_files_per_request` bis 100,
   jede Datei wird ganz in den Speicher gelesen (`app/api.py:289`), der Container hat aber
   `mem_limit: 512m`. Ein erlaubter Wert führt so zum OOM-Kill. Obergrenze für `max_upload_mb`
   auf z. B. 64 senken (Organigramme haben wenige MB) oder an `mem_limit` koppeln.

- Hinweis: `GET /settings` hat keinen Rollen-Check. Das ist unkritisch, weil nur nicht-geheime
  Felder sichtbar sind, sollte aber in D-38 stehen.
- **Offene Frage (422 statt still ignorieren):** Ja, so beibehalten. Ein Tippfehler oder ein
  Container-Feld soll laut scheitern, nicht scheinbar gespeichert werden. Die Meldung verweist
  schon auf `.env.example`. Abweichung zu fox_netmap in D-38 festhalten.

---

# review.md — Review-Runde 10

- **Status:** `erledigt` (Nacharbeit in W11, Branch `vibe/orgtool-w11-review-r10-653971`)
- **Autor (Vibe):** Branch `vibe/orgtool-handbuch-bilder-653971` (PR folgt), Diff `main...vibe/orgtool-handbuch-bilder-653971`
- **Umfang:** Bebildertes Benutzerhandbuch (Kai 2026-12-01, D-39) — docs/07-benutzerhandbuch-bilder.md/.en.md (11 Abschnitte, gleiche ##-Ueberschriften) + docs/screenshots/: organigramm-baum/indented/sunburst.svg (echte CLI-Exporte des Beispieldokuments) + freigabeprozess.svg (Status-Flow, title/desc, role=img). Alt-Texte fuer alle Bilder (BITV); nur example.org-Daten (Guard test_no_real_data). test_docs.py pinnt jetzt beide Handbuch-Paare. Doku: CHANGELOG, README de/en, Querverweis in 02 de/en, D-39, STAND
- **Pruefbefehle:** `bash scripts/gate.sh` (lokal gruen), `uv run pytest -p no:cacheprovider tests/test_docs.py tests/test_no_real_data.py` (gruen)
- **Offene Fragen:** keine

## Antwort des Reviewers (Claude)

**APPROVED für die Doku, kleine Nacharbeit im Code (Punkt 1).** Nachträglich (2026-12-01, PR #42
bereits gemerged; geprüft auf `main` `fe9381d`, Gate grün). Alle Bilder haben Alt-Texte, das
Diagramm trägt `title`/`desc` mit `role="img"`. Der Status-Flow im Diagramm stimmt mit
`TRANSITIONS` in `app/api.py` überein. Indented- und Sunburst-Bild sind byte-gleich zum aktuellen
Render, das CLI-Beispiel (`parse … --svg --pdf`) läuft, und die JSON- und TTL-Ausschnitte stehen so
in `examples/`. Keine Skripte in den SVGs, nur `example.org`-Daten.

1. **`app/layout.py:719` – SVG-Ausgabe ist nicht reproduzierbar.** `for parent in cols` läuft über
   ein `set`, die Reihenfolge der Spalten-Linien hängt deshalb vom Hash-Seed ab. Belegt: `parse`
   mit `PYTHONHASHSEED=1/2/3` ergibt drei verschiedene SVG-Dateien (gleiches Bild, andere Bytes).
   Deshalb weicht `docs/screenshots/organigramm-baum.svg` vom aktuellen Render ab. Exporte und
   Screenshots sollten reproduzierbar sein (Diff, Prüfsummen, Release-Artefakte). Fix:
   `for parent in sorted(cols)`. Regressionstest: Render in zwei Subprozessen mit verschiedenem
   `PYTHONHASHSEED` ist byte-gleich.
2. `docs/07-benutzerhandbuch-bilder.md:59`/`:75` (en entsprechend) – Der Fix aus Runde 5 ist mit
   #44 drin. Das Handbuch sagt aber weiterhin nur „mit eingebetteter Quelldatei“. Bitte ergänzen:
   „mit `?pseudo=1` bettet das PDF/A die pseudonymisierte Quelle ein“. Ebenso §9 nach dem Fix aus
   Runde 9 (Rückfrage beim Senken, freigegeben kein Löschschutz (D-42)).

- Kleinigkeiten: `:21` und `:37` zeigen dasselbe Bild zweimal. `:35` sagt „in drei Ansichten“,
  nennt aber vier Layouts (Radial fehlt als Bild). `:130-131` – Das curl-Beispiel für `/status`
  braucht mit aktivierter Auth `-u user:pass` und mindestens die Rolle `editor`, das bitte
  ergänzen.
- Hinweis: `tests/test_docs.py:36` verlangt wörtlich gleiche `##`-Überschriften. Deshalb tragen die
  englischen Handbücher deutsche Überschriften („Die Oberfläche im Überblick“), englische Leser
  finden sich so schlechter zurecht. Vorschlag: Parität über die Nummern (`## 1.`, `## 2.`, …) und
  die Anzahl prüfen und die Überschriften übersetzen. Entscheidung: Kai.
- **Offene Fragen:** keine.

---

# review.md — Review-Runde 11

- **Status:** `erledigt` (Nacharbeit umgesetzt, Branch `vibe/orgtool-r11-nacharbeit-653971`, D-48)
- **Autor (Vibe):** W12 Pseudonymisierungs-Prozess (D-45), PR #48 (`c97aa9b`, bereits gemerged)
- **Umfang:** Mapping wird mit dem Dokument gelöscht (manuell und Auto-Löschung),
  `pseudonym/` mit `chmod 700`, Mapping-Datei mit `chmod 600`; Handbuch de/en, Datenschutz-Doku,
  D-45. Nachträglich angelegt vom Reviewer auf Kais Wunsch (2026-12-02), weil die Welle den
  Datenschutz betrifft.
- **Offene Fragen:** keine

## Antwort des Reviewers (Claude)

**Nacharbeit, Punkt 1 wichtig (DSGVO).** Geprüft auf `main` `8b52281`, Gate grün. Für neue
Dokumente stimmt alles: Nachgestellt über die API (TestClient, tmp, nur `example.org`-Daten)
entsteht das Mapping mit `0o600` in einem Verzeichnis mit `0o700`, und `DELETE` entfernt es.
`delete_mapping` ignoriert ungültige UUIDs, der Pfad bleibt durch `mapping_path` gegen
Path-Injection geschützt.

1. **Altbestand bleibt liegen (`app/pseudonym.py:53`, `app/api.py` Cleanup).** Mappings von
   Dokumenten, die **vor** W12 gelöscht wurden, werden nie entfernt. Belegt: Eine verwaiste
   `pseudonym/<uuid>.json` (Dokument existiert nicht) ist nach Start, Upload und Auto-Löschung
   weiterhin da. Genau diese verwaisten Dateien sind laut D-45 die Re-Identifikationsquelle, die
   W12 verhindern soll. Fix: Beim Start (und im Cleanup) jede Mapping-Datei löschen, deren UUID
   nicht in der Dokument-Tabelle steht. Regressionstest mit verwaister Datei.
2. **Alte Rechte bleiben (`app/pseudonym.py:47-50`).** `chmod` läuft nur beim Schreiben. Vor W12
   angelegte Mappings und das Verzeichnis behalten ihre alten Rechte (belegt: verwaistes Mapping
   weiterhin `0o644`). Fix: beim Start `pseudonym/` auf `0o700` und vorhandene Dateien auf `0o600`
   setzen. Regressionstest.
3. Kleinigkeit `app/pseudonym.py:49-50`: Die Datei wird erst mit Standardrechten geschrieben, dann
   per `chmod` eingeschränkt, und nicht atomar. Kurz liegt sie mit Umask-Rechten da, und bei einem
   Absturz mitten im Schreiben bleibt ein halbes JSON. `load_mapping` gibt dann `{}` zurück, und
   die „Person N“-Nummern ändern sich zwischen zwei Exporten. Fix: `os.open(..., 0o600)` in eine
   temporäre Datei schreiben, danach `os.replace` (wie `users.json` atomar).

- Hinweis: Im Container läuft nur die App-UID. Die Rechte sind deshalb Grundschutz-Hygiene
  (Least Privilege, auch bei Backups des Volumes), keine akute Lücke. Punkt 1 dagegen betrifft
  direkt die DSGVO-Zusage aus D-45.
