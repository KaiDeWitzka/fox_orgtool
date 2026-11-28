# Architektur- und Prozessentscheidungen

## D-1: Stack = fox_netmap-Konventionen

Python 3.12 + uv (gepinntes `uv.lock`), FastAPI + uvicorn, pydantic-settings, rdflib
(TTL), reportlab (PDF); Vanilla-JS-Frontend ohne Build-Schritt; Gate = ruff + mypy +
pytest-cov + jsdom-UI-DOM + eslint + prettier + pip-audit (`scripts/gate.sh`). Begründung:
gleiche bewährte Härtung/CI/Scans wie im Schwesterprojekt, geringer Pflegeaufwand.

## D-2: Zwei Quellformate, ein Modell

JSON-Export und TTL/RDF werden beide in `OrgDocument` normalisiert
(`app/parsers.py`). rdflib als Parser (Standard, gepflegt). Namespace-URIs per lokalem
Namen (Basis-URI egal) — damit pseudonymisierte Testdaten (`example.org`) funktionieren.

## D-3: Originaldaten nie im Repo

Hartes Verbot (CONTRIBUTING + Guard-Test `tests/test_no_real_data.py` + gitleaks).
Nur pseudonymisierte Beispiele in `examples/`. Begründung: Datenschutz/Grundschutz;
Repos bleiben bis zur ausdrücklichen Freigabe privat.

## D-4: Port 8477, Env-Präfix `ORGT_`, UID/GID 10002

Kollisionsfrei zu fox_netmap (8399/10001). Default-Bind loopback-only; Compose setzt
`0.0.0.0` für Container-Betrieb hinter eigenem Proxy.

## D-5: SVG serverseitig gerendert, inline injiziert

Die SVG enthält eigene CSS-Variablen (`.ot-*`) → funktioniert standalone (Export,
`prefers-color-scheme`) und inline in der UI (Theme über `data-theme` auf `<html>`).
Barrierefreiheit (tabindex/aria auf Knoten) ist serverseitig fest eingebaut.

## D-6: PDF via reportlab, Papier aus Dokument

Default A0 landscape (Poster), pro Request A0–A4 überschreibbar. PDF/A (Langzeit-
archivierung) folgt in W6 (XMP-Metadaten + ICC-Output-Intent, z. B. via pikepdf);
OCR ist bei digital erzeugten PDFs nicht nötig (Text ist eingebettet).

## D-7: Sprachen de + en (nicht 6 wie fox_netmap)

Internes Behörden-Werkzeug mit deutscher Pflichtdoku (BITV); en als zweite Sprache.
Weitere Sprachen sind über `app/static/i18n.js` ohne Code-Änderung nachrüstbar.
Handbücher de/en müssen gleiche `## `-Überschriften haben (`tests/test_docs.py`).

## D-8: Auth: optional Basic jetzt, Rollen in W8

`ORGT_AUTH_ENABLED` schützt alles außer `/api/health` + `/static/`; Drosselung +
konstanter Vergleich. Feingranulare Rollen (admin/editor/view) + Freigabeprozess
(Status `documents.status`: Entwurf → in Prüfung → freigegeben) in W8 auf SQLite-Basis.

## D-9: Wellen-Prozess nach docs/produktionsreife/UEBERGABE.md

Aufgaben in Wellen, Gate nach jeder Welle, Commits lokal auf Arbeitsbranch
(`vibe/<slug>`), Conventional Commits deutsch (Umlaute als ae/oe/ue/ss), Version bump
nur durch Maintainer, CHANGELOG nur `[Unreleased]`, `git add` nur explizite Pfade.
Kampagnenstand in `docs/produktionsreife/STAND.md`/`ARCHIV.md`.

## D-10: Design-Guide (emilkowalski/skills) für die UI

emil-design-eng + ui-cheatsheet: `scale(0.97)` auf `:active`, ease-out-Kurven,
UI-Animationen < 300 ms, keine Animation bei Tastatur-Aktionen, `prefers-reduced-motion`,
Hover nur unter `@media (hover:hover) and (pointer:fine)`, Kontraste geprüft, tabular-nums,
max. 65ch Textbreite. Das Mockup des Auftraggebers (Header, Tabs, H/D, Dropzone,
History-Tabelle) wurde 1:1 in `app/static/index.html` umgesetzt.

## D-11: Modell-Wahl

Für diese Aufgabe arbeitet der Orchestrator selbst auf dem stärksten verfügbaren Modell
(mistral-large-4-0); Scouts/Writes würden bei Verfügbarkeit auf kleineren bzw.
Coding-Modellen laufen (siehe UEBERGABE.md Abschnitt 9, Modelltabelle).

## D-12: Runtipi-Verteilung

Runtipi-Apps entstehen bis zur Freigabe in `fox_tmp`, produktiv in `foxhole`
(Projektkonvention des Auftraggebers). Dieses Repo bleibt bis zur ausdrücklichen
Freigabe privat.
