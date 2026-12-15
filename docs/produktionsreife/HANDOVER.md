# Chat-Handover fox_orgtool

Übergabe für einen neuen Chat/Agenten. Grundtext vom 2026-11-28; Abschnitte 4 und 5 verweisen seit
2026-12-15 auf die laufend gepflegten Dateien. Aktueller Stand: [`STAND.md`](STAND.md).
Alles hier ist pseudonymisiert — **Originaldaten dürfen nie ins Repo** (Guard
`tests/test_no_real_data.py` + gitleaks in CI, inkl. Commit-Messages). Beispiele nur mit
`example.org` (siehe `examples/organigramm-beispiel.{json,ttl}`).

## 1. Projekt & Ziel

**fox_orgtool** (public Repo `KaiDeWitzka/fox_orgtool`, bewusst public laut D-12): internes
Werkzeug, das aus JSON- oder TTL(RDF)-Dateien Organigramme als Publikationsformate erzeugt —
interaktive SVG-Karte (Web-Einbettung), PDF (Druck, DIN A4–A0, fit-to-page vollflächig), SVG-Datei-Export,
Konsistenz-Bericht, Versionsvergleich, Syntax-Check/Editor. Lokal first (Daten bleiben im
Container-Volume `./data`), optional Basic-Auth (`ORGT_AUTH_ENABLED`).

Lokaler Pfad in der Sandbox: `/workspace/github__KaiDeWitzka__fox_orgtool`.
Runtipi-Logik: Apps gehen direkt aus diesem Repo in den Store `foxhole` (D-12).

## 2. Arbeitsweise (wie bisher erfolgreich)

- Branch **`vibe/orgtool-164fb6`** (vom jeweiligen `origin/main` starten). Commit: **explizite
  `git add <pfade>`** (nie `-A`/`- .`, siehe UEBERGABE §9.1), deutsche konventionelle Commits mit
  ASCII-Umlauten (`ae/oe/ue/ss`), Footer `Co-authored-by: KaiDeWitzka <KaiDeWitzka@users.noreply.github.com>`.
- Vor jedem Push: **`bash scripts/gate.sh` muss grün sein** (ruff check+format, mypy,
  pytest+coverage fail_under=75, npm ci + `node tests/ui_dom_check.mjs`, eslint, prettier (Markdown),
  pip-audit).
- Push Branch, **Draft-PR via `gh pr create --draft`** (Titel/Body per heredoc-Dateien), dann
  **`gh pr checks <nr>` beobachten** und CI-Fehler fixen. **Kai merged manuell** — nie selbst mergen/pushen auf main.
- Bei jedem Merge: CHANGELOG `[Unreleased]`, Handbuch de+en (Überschriften-Parität! gleicher `## `-Text),
  STAND.md (Wellen-Log), `docs/entscheidungen.md` (nächste D-Nummer), README, ggf. 01-anforderungen.
  CI image-scan (Trivy+SBOM+Smoke) läuft automatisch.
- Wellenprozess nach `docs/produktionsreife/UEBERGABE.md` (Abschnitt 9). Design-Guides:
  emilkowalski/skills, pbakaus/impeccable. BITV 2.0 / WCAG 2.1 AA und Grundschutz sind Pflicht (Kontrast als Test in
  `tests/test_colors.py`).

## 3. Architektur-Kurzbild

- Stack: Python 3.14 (Image, `requires-python >= 3.14`), uv+hatchling, FastAPI+uvicorn, pydantic-settings (`ORGT_*`, Port 8477,
  Host 127.0.0.1), python-multipart, rdflib, reportlab. Frontend Vanilla-JS
  (`app/static/{index.html,app.js,i18n.js,styles.css}`, de+en), jsdom-Test `tests/ui_dom_check.mjs`.
  Docker: zweistufig, digest-gepinnt, UID 10002, read-only, Image `ghcr.io/kaidewitzka/fox_orgtool`.
- Module (`app/`): `models` (OrgDocument/Unit/Position), `parsers` (JSON+TTL → ein Modell,
  `order_document()` mit natürlicher Sortierung nach Code + Orientation-Inferenz),
  `layout` (tree/indented/sunburst/radial + `make_layout`, Spalten-Mittellinie, Spine-Verbinder,
  `sunburst_label`), `svg` (serverseitig, D-13; 4 Layouts, Schemes, Diff-Marks, textPath-Sunburst),
  `pdf` (reportlab; fit-to-page `_fit_scale`, PDF_MARGIN 10, alle Layouts, `?scheme=`),
  `colors` (SCHEMES aus/ebenen/zweige/typen, Paletten, `level_index` Typ-Rang, `type_index`),
  `report` (UC2), `compare` (UC1b/W3 Diff), `editor` (UC8/W9 Check+Format), `api`, `web`
  (CSRF-Origin-Middleware, Security-Header), `storage`, `db`, `config`, `auth`, `logsetup`.
- REST-API v0: `GET /api/health`, `/api/meta`; `POST/GET/DELETE /api/documents`; `GET /api/documents/{uuid}`;
  `GET .../svg?layout=tree|indented|sunburst|radial&scheme=aus|ebenen|zweige|typen&selected&match&compare=<uuid>`;
  `GET .../pdf?paper=A0..A4&orientation=&scheme=&layout=`; `GET .../report`; `GET .../file`;
  `GET /api/compare?a=<uuid>&b=<uuid>`; `POST /api/check`, `POST /api/format` (Body `{filename, content}`, speichern nichts);
  OpenAPI: `/api/openapi.json`.
- UI-Tabs: **Organigramm** (Upload/Drag&Drop, History unter der Karte, Cap 20 / letzte 5 + Scroll,
  Auto-Löschung `ORGT_RETENTION_DAYS`=90, Zoom/Pan/Klick+Tastatur/Suche clientseitig, H/D-Toggle 🌗,
  Layout- + Schema-Select, Export als `<a download>` mit layout+scheme+paper im href),
  **Bericht** (UC2), **Editor** (UC8), **Versionsvergleich** (W3), **Erstellen** (PDF-Import,
  Assistent, Geschäftsverteilungsplan), **Freigabe**, **Pseudonymisieren**, **Einstellungen**.
  Diese Übersicht ist ein Kurzbild; maßgeblich sind Code und Handbuch.

## 4. Entscheidungen

Alle Entscheidungen stehen in `docs/entscheidungen.md` (fortlaufend, nächste Nummer = höchste + 1).
Stehende Grundlagen: D-3 Originaldaten nie im Repo; D-12 public + Runtipi direkt → `foxhole`;
D-13 serverseitiges SVG; D-92 Versionierung nach SemVer (Version setzt nur der Maintainer).

## 5. Offene Punkte / nächste Wellen

Nicht hier pflegen. Was offen ist und welche Welle läuft, steht nur in
[`STAND.md`](STAND.md) (Abschnitte „Laufende Welle“ und „Offen“); erledigte Wellen im Wellen-Log
dort und in [`ARCHIV.md`](ARCHIV.md). Eine eigene Liste an dieser Stelle war veraltet und führte
längst erledigte Wellen (Suche, Kennzahlen/CSV, PDF/A, API v1, Freigabe, Treemap) als offen (D-93).

Stehende Notiz: fox_netmap: NDP-Warnung ohne `iproute2` außerhalb des Images wird **bewusst
ignoriert** (Entscheidung Kai 2026-11-28).

## 6. Sandbox-Quirks (wichtig)

- `curl` ist blockiert → `python urllib` oder `gh`. Kein Docker-Daemon. `analyze_image` braucht
  Dateien unter `/workspace` (uploads erst dorthin kopieren; Debug-Kopien mit echten Daten danach
  löschen). `search_replace`: `content` ist eine JSON-Liste von Blöcken; `\uXXXX` wird literal
  übergeben — echte UTF-8-Zeichen schreiben. Python-heredoc-Replaces schlagen still — danach
  immer `grep`/assert prüfen. `uv run --with pymupdf` für PDF-Messungen (pymupdf ist keine Projekt-Dependency).
- Tests: `uv run pytest` (aktuelle Zahlen liefert das Gate), UI: `node tests/ui_dom_check.mjs`,
  Gate: `bash scripts/gate.sh`.

## 7. Schnell-Referenz Kommandos

```bash
cd /workspace/github__KaiDeWitzka__fox_orgtool
git checkout -B vibe/orgtool-164fb6 origin/main   # neue Runde starten
bash scripts/gate.sh                               # muss grün sein
git add <pfade...> && git commit -m "<typ>(<scope>): <deutsch, ascii-umlaute>"
git push -u origin vibe/orgtool-164fb6
gh pr create --repo KaiDeWitzka/fox_orgtool --draft --head vibe/orgtool-164fb6 --title "$(cat /tmp/t)" --body-file /tmp/b.md
gh pr checks <NR> --repo KaiDeWitzka/fox_orgtool   # CI beobachten
```
