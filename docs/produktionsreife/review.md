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
