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

## D-6: PDF via reportlab, Papier aus Dokument; Archivierung als PDF/A-3b (beschlossen 2026-11-28)

Default A0 landscape (Poster), pro Request A0–A4 überschreibbar. W6 liefert **PDF/A-3b**
(beschlossen): gegenueber PDF/A-2b duerfen beliebige Dateien eingebettet werden — die
maschinenlesbare Quelle (JSON/TTL/CSV) wird als Attachment in die PDF/A eingebettet
(Provenance/eAkte-tauglich). Technisch: XMP-Metadaten + sRGB-ICC-Output-Intent via pikepdf,
eingebettete TTF (DejaVu, reportlab-Standard-14 sind nicht eingebettet), keine Verschluesselung
(in PDF/A verboten). OCR nur bei Scans; digital erzeugte PDFs sind textbasiert.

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

## D-10: Design-Guide (emilkowalski/skills, pbakaus/impeccable) für die UI

emil-design-eng + ui-cheatsheet: `scale(0.97)` auf `:active`, ease-out-Kurven,
UI-Animationen < 300 ms, keine Animation bei Tastatur-Aktionen, `prefers-reduced-motion`,
Hover nur unter `@media (hover:hover) and (pointer:fine)`, Kontraste geprüft, tabular-nums,
max. 65ch Textbreite. Das Mockup des Auftraggebers (Header, Tabs, H/D, Dropzone,
History-Tabelle) wurde 1:1 in `app/static/index.html` umgesetzt.

## D-11: Modell-Wahl

Für diese Aufgabe arbeitet der Orchestrator selbst auf dem stärksten verfügbaren Modell
(mistral-large-4-0); Scouts/Writes würden bei Verfügbarkeit auf kleineren bzw.
Coding-Modellen laufen (siehe UEBERGABE.md Abschnitt 9, Modelltabelle).

## D-13: SVG serverseitig gerendert (beschlossen 2026-11-28)

Alle Layouts (Baum, Indented Tree, spaeter Sunburst/Treemap) werden serverseitig in
`app/layout.py`/`app/svg.py` berechnet — eine Code-Path fuer Web-UI, SVG-Export und Tests
(Geometrie, aria, Escaping). Client-JS bleibt auf Zoom/Pan/Selektion/Suche beschraenkt.
Begruendung: kein zusaetzliches JS-Bundle, UI und Export koennen nicht auseinanderlaufen,
Barrierefreiheit (echtes SVG-DOM, tabindex/aria) ist serverseitig testbar. Kein vendored d3.

## D-14: Layout-Ausrichtung aus den Quelldaten + Spine-Verbinder (2026-11-28)

`suborganizationOrientation` (`vertical`/`horizontal`) wird beim Baum-Layout ausgewertet:
`vertical` stapelt die Kinder in einer Spalte unter dem Elternteil (plus linkem Saum für die
Spine-Linie), `horizontal` bleibt nebeneinander. Dadurch wird der Baum schmaler und tiefer
statt extrem breit und flach. Verbinder werden im Indented Tree generell und im Baum bei
vertikaler Ausrichtung als **Spine-Linie** gezeichnet (vertikale Linie links der Kind-Kästchen

- horizontale Zubringer) — Knie-Linien würden bei gestapelten/Listen-Ansichten durch
  zwischenliegende Kästchen laufen und sich überlappen. Gilt für SVG und PDF gleichermaßen
  (serverseitig, siehe D-13). Geometrie per Test abgesichert (keine Kasten-Überlappung,
  Spine schneidet kein Kasten-Inneres).

## D-15: Blatt-Kaestchen stapeln sich, Text passt garantiert ins Kasten (2026-11-28)

Einheiten **ohne eigene Untereinheiten** (keine Zuweisung — im pseudonymisierten Beispiel
z. B. Beauftragtenstelle B1, Beratungsgremium G1) werden im Baum-Layout nicht nebeneinander in die Breite gezogen, sondern
in einer **Spalte rechts** neben der Nicht-Blatt-Zeile untereinander gestapelt und per rechter
Spine-Linie verbunden (Elternteil wird dabei ueber der Nicht-Blatt-Zeile zentriert, damit
Knie-Verbinder die Spine nicht kreuzen). Ergebnis Beispieldokument: 3902px -> 3204px Breite.
Text-Fit: `wrap_text` bricht Worte hart bei 24 Zeichen (lange IDs als Fallback-Name duerfen
nicht ueberstehen), `CHAR_W` = 7.6 als Puffer fuer 13px-Schrift, abgeschnittener Text endet
mit Ellipsis. Per Test abgesichert: Zeilen <= 24 Zeichen und Textbreite + Padding <= Kastenbreite.

## D-16: Blatt-Wurzeln stapeln sich rechts der Hauptwurzel (2026-11-28)

Im Quellformat sind Einheiten ohne Zuweisung (im Beispiel Beauftragtenstelle B1,
Beratungsgremium G1, Organisationseinheit O3/O4) **eigene Eintraege im `organisations`-Array** (Top-Level-Wurzeln), keine
Kinder der Hauptorganisation. Bisher wurden alle Wurzeln nebeneinander in eine Zeile
gelegt — das machte den Baum extrem breit. Jetzt stapeln sich Blatt-Wurzeln (wie
Blatt-Kinder, siehe D-15) in einer Spalte rechts neben den Hauptwurzeln; Hauptwurzeln
mit Untereinheiten bleiben nebeneinander. Zielbild ist das PDF des Original-Tools:
Abteilungen in einer Zeile, Referate darunter vertikal gestapelt (dafür sorgt bei
JSON `suborganizationOrientation=vertical`, bei TTL ohne Orientation die
Blatt-Spalten-Regel aus D-15). PDF-Paginierung: bis 160 Einheiten eine Seite.

## D-17: Spalten-Verbinder als Mittellinie, Posten inline im PDF (2026-11-28)

Abgleich mit dem Ziel-PDF des Original-Tools: Bei vertikal gestapelten Spalten
(`suborganizationOrientation=vertical` oder nur Blatt-Kinder) stehen die Kinder **zentriert
direkt unter dem Elternteil** und werden mit einer **geraden Mittellinie durch die Luecken**
zwischen den Kaesten verbunden (`ot-column`, Segmente nur in den Luecken — geometrisch
per Test abgesichert). Der linke Saum + Spine entfällt dort (war breiter und sah anders aus).
Spine-Verbinder bleiben dort, wo eine Mittellinie durch Kaesten laufen wuerde: Blatt-Spalten
rechts bei gemischten Eltern und im Indented Tree. Im **PDF** werden Posten (Person + Rolle,
bis zu 2) inline im Kasten gerendert wie im Ziel-PDF (`with_positions=True`); die
interaktive SVG-Karte bleibt kompakt mit Klick-Details (UC 1a).

## D-18: Einheiten-Reihenfolge = natuerliche Sortierung nach Code (2026-11-28)

Untereinheiten werden nach dem Kurzname/Code (`altName`, z. B. `DS I 1`) **natuerlich** sortiert
(Zahlen als Zahlen: `DS I 2` < `DS I 10`), sonst nach Name/URI; Posten nach Rolle/Person. Das
matcht das Ziel-PDF (dort stehen die Referate nach Geschaeftszeichen in Spaltenreihenfolge) und
ist fuer JSON und TTL identisch — rdflib liefert Subjects naemlich in beliebiger Reihenfolge,
wodurch ohne Sortierung z. B. `DS I 1` an 3. Stelle landen konnte. Hauptorganisation
(`isMainOrganisation` / `org:Organization`) bleibt erste Wurzel. `order_document()` im Parser,
wirkt auf alle Ausgaben (SVG, PDF, Indented, Berichte).

## D-19: Zwei weitere Layouts: Sunburst + Radial (2026-11-28)

Neben Baum und Indented Tree gibt es **Sunburst** (Ringsegment pro Einheit, Ring pro Ebene,
Winkelanteil proportional zur Blattzahl des Teilbaums — klassische Sunburst-Konvention) und
**Radial** (Node-Link-Baum im Kreis wie das Referenzbild: Wurzel innen, Kreisbahn pro Ebene,
gerade Kanten). Beide serverseitig in `app/layout.py` (`RadialLayout`, `_alloc_angles` mit
gleicher Blattgewichtung) und `app/svg.py` gerendert (D-13) — gleiche a11y/Interaktion wie der
Baum (`ot-node`, `data-id`, `tabindex`, `aria-label`, ot-sel/ot-match, bg_color, Theme-CSS).
Knotenradius und Wurzelring werden adaptiv so gewaehlt, dass keine Knoten ueberlappen
(per Test abgesichert). PDF-Export bleibt Baum (Poster). Treemap folgt spaeter.

## D-20: Text-Fit, Orientation-Inferenz, Sunburst-Labels, Farbschemata (2026-11-28)

- **Text-Fit**: Kastenbreite aus geschaetzter realer Textbreite (`est_text_width`: Grossbuchstaben/
  Ziffern 0.70em, Kleinbuchstaben 0.54em, fett), Cap 230px; bei Cap wird die Schrift des Knotens
  per `font-size` auf bis zu 9px verkleinert — Text ragt nie aus dem Kasten.
- **Orientation-Inferenz** (TTL enthaelt keine Orientation): >=75 % Blatt-Kinder -> `vertical`
  (eine Spalte wie im Ziel-PDF), sonst `horizontal`. JSON mit expliziter Orientation bleibt unberuehrt.
- **Sunburst-Labels** sitzen IN den Segmenten: Kurzname/Code (`altName`) bevorzugt, tangential bei
  ausreichender Bogenlaenge, sonst radial.
- **Farbschemata** auf Wunsch (`?scheme=aus|ebenen|zweige`): „ebenen“ faerbt pro Tiefe, „zweige“
  pro Top-Level-Wurzel; 10 Pastelltoene als CSS-Variablen mit Hell/Dunkel-Umschaltung (Kontrast
  zum Text in beiden Themes). Dokument-eigene `bgColor` gewinnt immer. Wirkt auf SVG (UI+Export)
  und PDF.

## D-12: Runtipi-Verteilung und Sichtbarkeit

Runtipi-Apps gehen direkt aus dem Projekt-Repo in den Store `foxhole` (Projektkonvention des
Auftraggebers; ein Test-Store dazwischen entfällt, Kai 2026-12-02). **fox_orgtool ist bewusst public** (beschlossen
2026-11-28, Kai): Das Repo enthaelt ausschliesslich pseudonymisierte Beispieldaten —
der Guard `tests/test_no_real_data.py` + gitleaks stellen sicher, dass Originaldaten nie
eingecheckt werden. Interne Daten liegen nur im Daten-Volume der jeweiligen Instanz.

## D-21: Export immer mit gewaehltem Layout; Sunburst-Labels lesbar (2026-11-28)

- **Export = gewaehlte Ansicht**: SVG- und PDF-Export nutzen das in der UI gewaehlte Layout
  (Baum / Indented Tree / Sunburst / Radial) plus Farbschema und (beim PDF) Papierformat.
  API: `GET /svg?layout=&scheme=`, `GET /pdf?paper=&orientation=&scheme=&layout=` (400 bei
  unbekanntem Wert). UI: Export sind echte Links (`<a class="btn" download>`), deren `href` bei
  jedem Wechsel neu gesetzt wird; SVG-Export mit `Content-Disposition`-Dateinamen. CLI `--layout`
  gilt fuer SVG und PDF gleichermassen.
- **PDF mit radialen Layouts**: Sunburst als Ringsegmente (Vektor-Pfade), Radial als Knoten +
  Kanten + Label darunter, seitenweise auf das Papier skaliert; Posten-inline-im-Kasten gilt nur
  fuer die Kasten-Layouts (wie im Ziel-PDF).
- **Sunburst-Labels**: sitzen im Segment, bevorzugt `altName` (Code); tangential wenn die
  Bogenlaenge >= 20px und die Ringhoehe >= 14px, sonst waagerecht zentriert; per `fit_text()` mit
  Ellipsis auf die verfuegbare Breite gekuerzt (nie breiter als das Segment); linke Seite
  (90° < Winkel < 270°) wird um 180° gedreht — nie kopfueber.

## D-23: Sunburst-Labels im Kaestchen entlang der Laengsseite (2026-11-28, ersetzt die Label-Regel aus D-21/D-22)

Feedback Kai: Der Text soll lesbar IN den Kaestchen entlang der Laengsseite stehen. Die
waagerechten Aussen-Labels aus D-22 lagen ausserhalb des Rings und wurden auf „R4…“ gekuerzt.

- **Laengsseite entscheidet**: Bogenlaenge auf Ringmitte >= Ringhoehe -> gebogen per
  `textPath` (linke Seite Pfad rueckwaerts); sonst radial gedreht, `rotate` in [-90, 90]
  (rechts von innen nach aussen, links von aussen nach innen gelesen) - nie kopfueber.
- **Passt immer hinein**: Schrift = min(11, 0,7 x Dicke), Dicke bei radial = Sehne am inneren
  Textende; Text per `fit_text` auf Laenge minus 2 x 4 Innenabstand. Unter 7 px kein Label
  (aria-label + Klick-Details bleiben, WCAG 1.1.1/2.1.1).
- **Ringhoehe adaptiv** (46-96) nach dem laengsten Code/Namen; kein Aussenplatz mehr.
- **Ein Baustein** `sunburst_label()` fuer SVG und PDF; PDF setzt gebogenen Text zeichenweise.
- **Breite sicher gemessen**: `sun_text_width()` = Maximum aus Schaetzung und echter
  Helvetica-Bold-Metrik (PDF-Schrift) + 5 %; Schrift in 0,1er-Schritten abwaerts (nie
  aufgerundet); passt der volle Text nicht, werden kuerzere Praefixe mit „…“ probiert,
  bevor ein Segment unbeschriftet bleibt.

## D-22: PDF fuellt die Seite voll; Sunburst: Aussenring waagerecht, innen gebogen (2026-11-28)

- **PDF fit-to-page vollflächig**: `_fit_scale()` = `min(avail_w/w, avail_h/h)` ohne 1.0-Cap und
  ohne Mindestschrift-Clamp — auf A0/A1 wird HOCHskaliert, auf A4 herunter; Seitenrand `PDF_MARGIN`
  10 Einheiten (~10mm), Kopf-/Fusszeile unskaliert mit fester Hoehe. Papier/Ausrichtung per
  `?paper=&orientation=` (API) bzw. `--paper/--orientation` (CLI) landen in der MediaBox
  (getestet). UI: Papier-Wechsel aktualisiert den Export-Link sofort.
- **Sunburst-Labels lesbar**: Aussenring (letzte Ebene) waagerecht, nie gedreht — innen im Segment
  wenn die Sehne reicht, sonst daneben ausserhalb des Rings (abwechselnd Radius +14/+26 gegen
  Ueberlappung; `label_room` 84 im viewBox). Innenringe gebogen entlang des Bogens via `textPath`
  auf einem Guide-Pfad; linke Seite (90°<Winkel<270°) laeuft der Pfad rueckwaerts (nie kopfüber);
  Vollkreis wird in zwei Halbboegen zerlegt. Alle Labels per `fit_text` gekuerzt. PDF: Labels
  waagerecht innen/aussen (reportlab kann keinen Text auf Pfad legen).

## D-24: Farbschema „typen“ — Farbe pro Einheitentyp (2026-11-28)

- Schema `?scheme=typen` (UI-Select + SVG/PDF-Export + API, 400 bei unbekannt): Abteilung,
  Unterabteilung, Referatsgruppe, Referat usw. bekommen je eine eigene Palette-Farbe
  (bekannte Typen fest verdrahtet in `_TYPE_PALETTE`; unbekannte Typen deterministisch per
  `zlib.crc32` auf die Restfarben — nicht `hash()`, das ist pro Prozess randomisiert).
  Dokument-eigene `bgColor` gewinnt weiterhin vor jedem Schema. Bestehende Schemata
  `aus`/`ebenen`/`zweige` bleiben.

## D-25: UC 8 (W9) — Editor-Tab: Syntax-Check & Formatieren (2026-11-28)

- Eigener aktiver Tab „Editor“ in der Menüleiste (de/en). Inhalt: Dokument aus der History
  per „Bearbeiten“/Select laden (`GET /api/documents/{uuid}/file`) oder frei editieren.
- `POST /api/check` `{filename, content}`: Syntax (JSON mit Zeile/Spalte via JSONDecodeError,
  TTL via rdflib) + semantischer Modell-Check via `parse_document`; **speichert nichts**,
  gleiches Größenlimit wie Upload. Fehlermeldungen sanitizert: nur feste Texte +
  Zeile/Spalte (nie Dateiinhalt/Stacktrace — CodeQL stack-trace-exposure), im UI per
  `textContent` (kein HTML/XSS), Status via `aria-live`.
- `POST /api/format`: JSON indent 2 (UTF-8), TTL kanonisch per rdflib — dokumentiert, dass
  TTL-Kommentare beim Formatieren verloren gehen.
- „Als Organigramm laden“ = normaler Upload (`POST /api/documents`) → neue Version in der
  History (Cap 20/Retention greifen), Karte wechselt automatisch. CSRF-Middleware gilt.

## D-26: UC 1b (W3) — Versionsvergleich (Bericht + markierte Karte) (2026-11-28)

- Tab „Versionsvergleich“ aktiv. Vergleich zweier History-Stände A (alt) → B (neu):
  `GET /api/compare?a=&b=` liefert `changes` (kind: neu/entfernt/verschoben/umbenannt/
  typ_geaendert/posten_geaendert mit Detail), `by_kind`, `marks`.
- Einheiten-Match: stabile `id`, Fallback `uri` (id kann sich zwischen Exporten ändern).
- Farbige Markierung auf der Karte von B: `/svg?compare=<uuidA>` — grün=neu, amber
  gestrichelt=verschoben, blau=geändert (umbenannt/typ/posten); in allen 4 Layouts; entfernte
  Einheiten nur im Bericht (existieren auf B nicht mehr). 404 bei unbekanntem Vergleichsstand.
- UI rendert Namen/Details per `textContent` (kein HTML/XSS), Status via `aria-live`.

## D-27: „Ebenen“ nach Typ-Rang + BITV-Kontrast als Test (2026-11-28)

- Schema `ebenen` nutzt `level_index()` (app/colors.py): Typ-Rang Wurzel/Ministerium=0,
  Abteilung=1, Unterabteilung/Referatsgruppe=2, Referat=3; unbekannte Typen ohne Typangabe
  fallen auf die echte Hierarchie-Tiefe zurueck. Damit beginnen Abteilungen immer auf einer
  Farbe, Unterabteilungen/Referatsgruppen auf der naechsten, Referate auf der dritten —
  unabhaengig von der absoluten Tiefe im Baum. SVG (UI+Export) und PDF nutzen dieselbe
  Funktion. Schema „typen“ (exakter Typ) bleibt.
- BITV 2.0 / WCAG 2.1 AA als Regressionstest (`tests/test_colors.py`): Text auf allen 10
  hellen Palette-Farben >= 4,5:1 gegen #1b1f24 (gemessen 13,4–15,4:1), auf allen 10 dunklen
  > = 4,5:1 gegen #e6edf3 (6,0–9,7:1); Non-Text-Rahmen (WCAG 1.4.11) >= 3:1 gegen Kartengrund
  > hell/dunkel — „verschoben“ #d97706 (2,99:1) wurde auf #a16207 (4,62:1) abgedunkelt.

## D-28: Karte füllt das Sichtfenster aus statt einzupassen (2026-11-29)

- Entscheidung Kai (Variante b): Die Karte füllt das feste Sichtfenster immer aus
  (Skalierung = max(1, Fensterhöhe / Kartenhöhe bei voller Breite)). Hohe Organigramme nutzen
  die volle Breite und scrollen vertikal, flache die volle Höhe und scrollen horizontal. Löst
  das Einpassen aus PR #25 ab, bei dem hohe Bäume verkleinert wurden und seitlich Leerfläche
  blieb.
- Verkleinern bleibt bis zur Gesamtansicht möglich (Variante a, Untergrenze „ausgefüllt“, wurde
  verworfen, damit das ganze Organigramm auf einmal sichtbar bleibt). Die kleinere Karte steht
  mittig, das Sichtfenster übernimmt per `getComputedStyle` den Hintergrund des SVG, damit
  keine Leerfläche in anderer Farbe entsteht — auch dann, wenn das SVG hell/dunkel nach
  Systemeinstellung rendert.

## D-29: Rulesets für `main` und Tags als Dateien im Repo (2026-11-29)

- Ausgangslage: `main` war ungeschützt (kein Ruleset, keine Branch-Protection), obwohl die
  Übergabe-Dokumente Human-Approval per Ruleset voraussetzen. Kai hat zwei Entwürfe geliefert;
  sie liegen korrigiert unter `.github/rulesets/` und werden per UI-Import eingespielt.
- Korrekturen an Kais Entwurf „Protect main“: Pflicht-Check `CodeQL` mit `integration_id`
  15368 hätte nie gegriffen (dieser Check kommt von der App github-advanced-security, 57789)
  und hätte ohne Bypass jeden Merge blockiert → ersetzt durch die Actions-Checks
  `CodeQL python`/`CodeQL javascript` plus Regel `code_scanning` (CodeQL,
  `high_or_higher`/`errors`). Regeltyp `secret_scanning_push_protection` gibt es nicht
  (API lehnt ab) → entfernt; Push-Protection ist als Repo-Einstellung bereits aktiv.
  `require_extra_approval_for_unattributed_changes` entfernt: bei 0 Pflicht-Approvals und PRs,
  die unter Kais Konto laufen (eigene PRs kann man nicht freigeben), droht sonst ein
  unauflösbarer Block. Leeres `required_reviewers` entfernt.
- Beibehalten: 0 Approvals (Kai ist PR-Autor; die menschliche Freigabe ist sein Merge-Klick),
  lineare Historie mit Squash/Rebase (statt Merge-Commits wie bisher), strikte Checks, keine
  Bypass-Akteure.
- „Protect tags“: zusätzlich `tag_name_pattern` (`^v[0-9]+\.[0-9]+\.[0-9]+(-…)?$`, passend zu
  `release.yml` `v*.*.*`), Geltung `~ALL`. Kein `creation`-Verbot: Agenten laufen unter Kais
  Konto, ein Admin-Bypass würde sie nicht ausschließen; die Regel „kein Tag durch Agenten“
  bleibt Prozessregel.

## D-30: Ebenen einheitlich – Farben, Baum-Zeilen, Stäbe seitlich (2026-11-29)

- Auftrag Kai: gleiche Ebenen gleich einfärben; Kategorien Leitung (Minister/Direktor/
  Präsident), StS/PStS, Abteilung, Unterabteilung/Referatsgruppe, Referat. Stäbe stehen immer
  auf der Ebene der Einheit, der sie angehängt sind, und hängen seitlich, nicht darunter.
  Im Baum standen Referate teils auf der Abteilungs-Zeile – behoben.
- `rank_map()` (`app/colors.py`) ist die eine Quelle für Farbe und Zeile: bekannter Typ =
  feste Ebene (Leitung 0, StS/PStS 1, Abteilung 2, UAL/RG 3, Referat 4); Typ beginnt mit
  „Stab“ = Ebene der Eltern-Einheit; sonst Eltern-Ebene + 1; Wurzeln ohne Typ = Leitung.
- Baum: Zeile = Ebene, nie auf/über der Zeile des Elternteils; Zeilenhöhe = höchster Kasten
  der Ebene. Spalten (vertikal, Blatt-Spalten) stapeln ab der Zeile ihrer Ebene. Knie über eine
  Sammelschiene halb über dem höchsten Kind; tiefere Kinder fallen senkrecht in ihrem eigenen
  Teilbaum durch die freie Zeile (geometrischer Test: kein Verbinder durch ein Kasten-Inneres).
- Stäbe ohne Untereinheiten stehen seitlich (erster rechts, dann abwechselnd), waagerecht
  verbunden; mehrere Stäbe auf einer Seite werden verkettet (Einheit – Stab 1 – Stab 2).
  Einheiten ohne eigene Untereinheiten hängen alle Stäbe rechts an, damit in einer
  Blatt-Spalte die linke Seite für den Zubringer von der Spine frei bleibt. Stäbe mit
  Untereinheiten bleiben normale Einheiten.
- Nacharbeit nach Advisor-Prüfung (konstruierte Grenzfälle + Zufallsdokumente): Blatt-Spalte
  rechnet linke/rechte Ausdehnung getrennt (Teilbäume mit Stäben sind asymmetrisch);
  Elternteil steht immer mittig über den Achsen seiner Zeile (auch wenn er breiter ist – sonst
  kreuzte sein Knie ein höher stehendes Blatt); Blatt-Spalte nach Ebene sortiert; liegt die
  Spine nicht rechts des Elternkastens oder steht rechts ein Stab, startet der Zubringer an der
  Unterkante (behebt auch einen schon vorher bestehenden Schnitt durch breite Elternkästen).
  Regressionstests: Grenzfälle und 120 Zufallsdokumente ohne Überlappung und ohne Verbinder
  durch ein Kasten-Inneres.
- Farbschema gewinnt vor Dokument-`bgColor` (löst D-20 ab): in typischen Quelldaten tragen fast
  alle Einheiten dieselbe Dokumentfarbe, sonst wäre „Ebenen“ wirkungslos; „Aus“ zeigt die
  Dokumentfarben. Indented Tree, Sunburst und Radial behalten ihre Geometrie (nach Tiefe), nur die
  Farben folgen dem Schema.

## D-31: Karte folgt dem App-Theme (2026-11-29, N-1)

- Die App setzt `data-theme` (hell/dunkel) ihres Schalters auf das eingebettete `<svg>`, beim
  Rendern und bei jedem Umschalten; der Sichtfenster-Hintergrund (D-28) wird neu übernommen.
- Die Theme-Overrides im SVG-CSS waren Nachfahren-Selektoren (`.ot [data-theme=…]`) und haben
  nie gegriffen; jetzt zusammengesetzt (`.ot[data-theme=…]`), auch für die Schema-Paletten.
- Export-Dateien (SVG-Download) bleiben `data-theme="auto"`: Wer die Datei einbettet, bekommt
  die Systemeinstellung seines Betrachters, nicht die zufällige UI-Wahl beim Export.

## D-32: UC3 Suche serverseitig + Erreichbarkeitsfinder (2026-11-29, W4)

- Suche laeuft serverseitig (`app/search.py`, `GET /api/documents/{uuid}/search?q=`), nicht mehr clientseitig im Dokument: Felder Einheiten (Name, Kurzname, Typ, Zweck, URI), Posten (Rolle, Person, Status) sowie Kontakt- und Adressfelder (Key + Value). Treffer enthalten Vorfahren-Pfad und die gematchten Felder; UI zeigt Trefferliste mit Anzahl, Dimmen in der Karte bleibt, Klick selektiert und scrollt zentriert.
- Erreichbarkeitsfinder (`GET /api/documents/{uuid}/reachability?unit=`): Kontakt/Adresse der Einheit plus Stellvertretungs-Kette nach oben (ueber `parent_map()`), bis zum ersten echten Amtsinhaber (Position weder `is_deputy` noch `is_vacant`); vakante/N.N.-Posten werden in der Kette markiert. 404 bei unbekannter Einheit.
- API bleibt v0; der versionierte Vertrag `/api/v1/...` folgt in W7 (UC 6).

## D-33: UC4 Kennzahlen — Definitionen und Exportformat (2026-11-29, W5)

- Metriken (`app/metrics.py compute_metrics`): Einheiten gesamt, Posten gesamt, Tiefe (Ebenenanzahl) und Breite (max. Einheiten pro Ebene) ueber die Baumtiefe; Einheiten pro Ebene; Abteilungen = Typ enthaelt „abteilung“ ohne „unter“; Referate = Typ enthaelt „referat“; Ø Referate pro Abteilung = Referate/Abteilungen (gerundet 2 Stellen, `null` bei 0 Abteilungen); Vakanzquote = vakante Posten (N.N./unbesetzt, `Position.is_vacant`)/alle Posten (4 Stellen).
- Export: CSV mit UTF-8-BOM und Semikolon (de-Excel-Default), `?sep=comma` optional; Dateiname `kennzahlen-<datei>.csv`. Kein zusaetzliches Dependency (kein openpyxl) — CSV oeffnet direkt in Excel. API: `GET /api/documents/{uuid}/metrics` (JSON) und `/metrics.csv`; Kennzahlen zusaetzlich im Report unter `metrics`.

## D-34: UC5 — PDF/A-3b-Details und Pseudonymisierungs-Regeln (2026-11-30, W6)

- PDF/A-3b via pikepdf (Dependency laut D-6): XMP `pdfaid:part=3`/`conformance=B` + dc-Metadaten, sRGB-ICC-OutputIntent (Profil als statisches Asset `app/assets/sRGB.icc`, via lcms erzeugt — 588 Bytes), PDF-Version 1.7, keine Verschlüsselung. Fonts: gebundelte Vera-TTF aus reportlab (`initialFontName="Vera"`, damit auch der Default-Font /F1 eingebettet ist) statt DejaVu — DejaVu ist im Image nicht vorhanden, Vera ist metrisch kompatibel und dependency-frei. Quelldatei (JSON/TTL) als Attachment mit `AFRelationship=Source` + Catalog-`/AF` (nur PDF/A-3 erlaubt beliebige Anhänge). `GET /api/documents/{uuid}/pdf` liefert immer PDF/A-3b.
- Pseudonymisierung deterministisch: Pseudonyme „Person 1“, „Person 2“, … in sortierter Reihenfolge der echten Namen; Mapping persistiert in `{data_dir}/pseudonym/<uuid>.json` (Daten-Volume, nie im Repo — Guard `tests/test_no_real_data.py` + gitleaks). Ersetzt: Personen-Namen in Posten, Vorkommen der Namen in Kontakt-/Adresswerten, Personen-URIs → `https://example.org/pseudo/...`. Exporte: `?pseudo=1` an `/file`, `/svg`, `/pdf`; `POST /api/documents/{uuid}/pseudonymize` legt eine pseudonymisierte Kopie in der History an. JSON-Quellen werden strukturell pseudonymisiert, TTL/RDF per Literal-Ersetzung der Namen.

## D-35: UC6 — versionierte API /api/v1, Vertrag und Deprecation (2026-11-30, W7)

- v1 ist eine eigene FastAPI-Sub-App (`app/api_v1.py`), gemountet unter `/api/v1`, mit eigenem OpenAPI-Schema `/api/v1/openapi.json`. Sie registriert denselben Router wie v0 — das Präfix `/api` wandert dafuer von `api.router` zum `include_router(..., prefix="/api")` in `web.py`. Antwort-Shapes sind dadurch per Konstruktion identisch; kuenftige Aenderungen duerfen nur v0 (/api) betreffen, v1 bleibt stabil (Vertrag gepinnt durch `tests/test_api_v1.py`).
- Vertragsumfang v1: health, meta, documents (List/Upload/Get/Delete), svg, pdf (PDF/A-3b), file, report (inkl. metrics), metrics + metrics.csv, search, reachability, compare, pseudonymize. `/api/v1/health` ist oeffentlich wie `/api/health` (PUBLIC_PATHS); Auth (Basic) und CSRF-Origin-Check der Haupt-App gelten auch fuer das Mount.
- v0 (`/api/...`) bleibt vollstaendig verfuegbar (Rueckwaertskompatibilitaet, Web-UI nutzt weiter v0). Deprecation von v0: fruehestens nach Migration aller Konsumenten, angekuendigt im CHANGELOG; Versionierung der App selbst bleibt Maintainer-Sache.

## D-36: UC7 — Freigabeprozess und Rollen (2026-11-30, W8)

- Status pro Dokument: `entwurf` -> `in_pruefung` -> `freigegeben`, plus admin-only zurueck auf `entwurf`. Serverseitig erzwungen in `POST /api/documents/{uuid}/status`: ungueltige Transition oder ungueltiger Status -> 409, fehlende Rolle -> 403. Gilt identisch fuer `/api/v1` (gleiches Mount, gleiche Guards).
- Rollen: `view` (nur GET), `editor` (+ Upload, /api/check, /api/format, Pseudonymisieren, Status einreichen), `admin` (+ Loeschen, Freigeben, Zurueck, User-Verwaltung). Ohne Auth (Default lokal) ist alles erlaubt.
- User-Store: `{data_dir}/users.json` mit pbkdf2-Hashes (100k Iterationen, eigener Salt) — nie Klartext, nie im Repo (Guard + gitleaks). API nie mit Hash/Salt. Ohne Store: Env-Fallback (ORGT_AUTH_USER/ORGT_AUTH_PASS) mit Rolle admin; sobald der Store Eintraege hat, gewinnt er. Letzter admin ist nicht loeschbar (409). UI: Tab „Freigabe“ (vor „Einstellungen“, Kai-Wunsch) + Tab „Einstellungen“ mit User-Verwaltung (admin only).
- `/api/meta` liefert bei aktiver Auth zusaetzlich `user` und `role`.

## D-38: Einstellungen-Tab wie fox_netmap — Laufzeit-Einstellungen vs. Container-Umgebung (2026-12-01, Kai-Feedback)

- Vorbild `fox_netmap`: zentrales Schema `app/settings_schema.py` (`FIELDS`: Typ, min/max, choices, `secret`/`exposed`/`patchable`). Kai: alles, was **nicht fuer den Betrieb des Containers** gebraucht wird, liegt im Tab Einstellungen; Container-Betrieb bleibt Umgebung.
- Container-only (nie in GET/PATCH): `data_dir`, `host`, `port`, `auth_enabled`, `auth_user`, `auth_pass` (secret), `forwarded_allow_ips`.
- Laufzeit-Einstellungen (exposed + patchable, admin only): `lang` (de/en), `theme` (auto/hell/dunkel), `max_upload_mb` (1–1024), `max_files_per_request` (1–100), `retention_days` (1–3650), `max_documents` (1–1000). PATCH validiert (422), persistiert in der `settings`-Tabelle im Daten-Volume und aendert das gemeinsame Laufzeit-Settings-Objekt sofort (v0 `/api` und v1 `/api/v1` teilen es). Beim Start gewinnt der gespeicherte Wert vor der Umgebung (`apply_stored_settings`, ungueltige gespeicherte Werte werden geloggt und verworfen).
- `GET /api/settings` liefert ausschliesslich die exposed Felder — nie Secrets, nie Container-Variablen. `/api/meta` ergaenzt `lang`/`theme` als Server-Defaults; die UI nutzt sie als Fallback hinter `?lang=`/localStorage.
- UI: gerahmte Gruppen (`fieldset.st-group`) wie fox_netmap — Allgemein (Theme, Sprache) + Daten & Limits + env-only-Hinweis; Benutzer-Verwaltung (W8) als eigene Gruppe darunter; Formular fuer Nicht-Admins deaktiviert.
- Notizen aus Review R9 (W10): `GET /api/settings` hat bewusst keinen Rollen-Check (liefert nur non-secret Felder); PATCH antwortet bei Container-Feldern mit 422 statt still zu ignorieren — bewusste Abweichung zu fox_netmap (`extra="ignore"`), damit Tippfehler nicht ins Leere laufen.

## D-39: Bebildertes Benutzerhandbuch als eigenes Doku-Paar (2026-12-01, Kai)

- Kai-Wunsch: Benutzerhandbuch mit Bildern und Beispielen — umgesetzt als `docs/07-benutzerhandbuch-bilder.md` + `.en.md` (de/en-Parität der `##`-Überschriften per `tests/test_docs.py` gepinnt, wie beim textuellen Handbuch 02)
- Bilder liegen als SVG unter `docs/screenshots/` (gitignore-Ausnahme `!docs/screenshots/*.svg`): drei echte Exporte des Beispieldokuments (Baum / Indented Tree / Sunburst, via CLI generiert) + handgezeichnetes `freigabeprozess.svg` (Status-Flow mit Rollen). Ausschliesslich `example.org`-Beispieldaten — Guard `tests/test_no_real_data.py` + gitleaks
- BITV 2.0 / WCAG 2.1 AA: alle Bilder mit Alt-Text im Markdown; Diagramm-SVG mit `role="img"` + `title`/`desc`
- Querverweise: README de/en (Doku-Index) und Einleitung von docs/02-benutzerhandbuch(.en).md

## D-40: Release-Sperre nach Review 2–8, v1 nur lesend (2026-12-01, Kai)

- Release erst, wenn diese Punkte behoben sind (Review-Runden in `docs/produktionsreife/review.md`):
  Runde 5, Punkt 1 (pseudonymisiertes PDF bettet die Original-Quelldatei mit Klarnamen ein) und
  Runde 8, Punkte 1 und 2 (Aussperren: erster Store-Benutzer ohne Admin, letzter Admin
  herabgestuft).
- Der Ablauf der Pseudonymisierung (wer darf pseudonymisieren, Freigabe durch eine zweite Person
  vor dem Export, Mapping pro Dokument oder global) wird erst nach diesen Fixes festgelegt.
- `/api/v1` ist vorerst **nur lesend**, mit eigenem Router und expliziter Endpunkt-Liste; das
  korrigiert D-35, wo v1 denselben Router wie v0 nutzt. `/api` (v0) bleibt für die eigene
  Oberfläche und den lokalen Einsatz ohne externes System.
- Backlog: v1 so ausbauen, dass einzelne Funktionen (z. B. Organigramm erstellen,
  pseudonymisieren) von außen nutzbar werden, jede einzeln und bewusst in den Vertrag
  aufgenommen.
- Nummer D-37 ist auf `main` frei; sie bleibt für einen offenen Branch reserviert und wird hier
  nicht belegt.

## D-41: W9 — Nacharbeit Review R5 + R8 (Release-Blocker aus D-40), 2026-12-01

- **R5/1 (pseudonymisiertes PDF):** `GET /pdf?pseudo=1` bettet nur noch die pseudonymisierte Quelldatei ein (`_pseudo_raw`, Attachment `<name>-pseudonymisiert.<ext>`); das Original mit Klarnamen verlässt das Haus nie. Regressionstest via pikepdf auf das Attachment. `/file?pseudo=1` nutzt denselben Pfad.
- **R5/2–4 (Pseudonymisierung hart):** längste Namen zuerst; Namens-Slug-Varianten (E-Mail, URIs) werden mitersetzt; JSON: alle String-Werte; TTL/RDF: graph-basiert per rdflib (heldBy-Personen: Label → Pseudonym, URI → `example.org/pseudo/...`). Person-N-Nummerierung: sha256-Reihenfolge (stabil pro Dokument, verrät keine alphabetische Sortierung).
- **R8/1+2 (Aussperren):** `POST /api/users` → 409, wenn der Store danach keinen admin mehr hätte (erster Store-User ohne Admin, letzte-Admin-Herabstufung). Deckt auch den Env-Fallback ab.
- **R8/3 + Hinweise:** unbekannte Rolle fail-closed (`RANK.get(role, 0)`); `require_role` nach dem Docstring; `users.json` mit `chmod 600`; Dummy-PBKDF2 bei unbekanntem User gegen Timing/User-Enumeration.
- R4 (Metriken) und R7 (v1 nur lesend) bleiben offen für W10 — keine Release-Blocker laut D-40.

## D-42: W10 — Nacharbeit Review R4 + R7 + R9 (2026-12-01, Kai: Option (a))

> Teilweise abgelöst durch **D-48** (2026-12-02): Der neueste freigegebene Stand je Organigramm ist
> von der Auto-Löschung ausgenommen. Der Satz „`freigegeben` ist kein Löschschutz“ unten gilt nur
> noch für ältere freigegebene Stände.

- **R7 / D-40 umgesetzt:** `/api/v1` ist **nur lesend** — eigener Router in `app/api_v1.py` mit expliziter GET-Allowlist (`V1_READONLY_PATHS`); Schreibendpunkte (Upload/Delete/Status/Pseudonymize/Check/Format/Users/Settings) → 404/405. v1-Vertrag = exakt diese Liste, per OpenAPI-Test gepinnt. v0 bleibt der volle Vertrag. Korrigiert D-35 (dort stand fälschlich, v0-Änderungen änderten v1 nicht — beim Router-Spiegel war das Gegenteil der Fall).
- **R4:** Metriken exakt nach D-30: Referate/Abteilungen über `colors.type_rank` (Referatsgruppe/Stabsreferat zählen nicht), „pro Ebene" über `rank_map()` mit Ebenennamen; CSV-Button „CSV (für Excel)“; kein openpyxl.
- **R9:** `PATCH /api/settings?dry_run=1` → `would_delete`; Auto-Löschung nur noch bei Upload/Start (nicht bei GET /documents) — kein Datenverlust ohne Bestätigung, UI fragt mit der Zahl nach. Kai: **`freigegeben` ist kein Löschschutz** — „das Tool soll ein Tool bleiben und keine Wissensquelle auf Dauer“. Limits: max 64 MB/Datei, 20 Dateien/Upload (mem_limit 512m).
- **D-38-Notizen (aus R9):** `GET /api/settings` hat bewusst keinen Rollen-Check (nur non-secret Felder sichtbar); 422 statt stillem Ignorieren bei PATCH ist bewusste Abweichung zu fox_netmap (`extra="ignore"`).

## D-43: W11 — Nacharbeit Review R10 + Handbuch-Parität auf Nummern (2026-12-01, Kai)

- **R10/1:** SVG-Ausgabe reproduzierbar — `sorted(cols)` in `app/layout.py` (Set-Iteration war hash-seed-abhängig); Regressionstest `tests/test_repro.py` (PYTHONHASHSEED 1 vs. 2, byte-gleich, alle 4 Layouts); Screenshots regeneriert, Radial ergänzt
- **R10/2:** Handbuch 07 de/en nach den Fixes aus R5/R9 aktualisiert (Pseudo-PDF einbetten, dry_run, curl-Auth, v1 read-only)
- **Parität auf Nummern (Kai):** alle Benutzerhandbuch-Paare (02, 07) de/en führen gleiche Abschnitts-Nummern; die en-Überschriften sind in die jeweilige Landessprache übersetzt (nicht mehr byte-gleich). `tests/test_docs.py` pinnt Nummern-Parität + Übersetzung statt identischer Überschriften

## D-45: Pseudonymisierungs-Prozess (2026-12-01, Kai: 1a + 2a) — Release damit freigegeben

- **Wer darf:** `editor` darf pseudonymisieren und pseudonymisierte Exporte erzeugen (Status quo D-36/D-41). **Kein Vier-Augen-Schritt nötig:** seit W9 (R5/1, D-41) enthalten pseudonymisierte Exporte (Datei/SVG/PDF/History-Kopie) keine Klarnamen mehr — das PDF bettet nur die pseudonymisierte Quelle ein, TTL ist graph-basiert bereinigt, Slug-/E-Mail-Reste entfernt. Interne Vorschau ohne Freigabe bleibt erlaubt.
- **Mapping pro Dokument** (Status quo, `{data_dir}/pseudonym/<uuid>.json`): keine globale Klarname-Liste; Re-Identifikation nur dokumentweise und nur über das Daten-Volume (nie im Repo).
- **DSGVO/Löschung:** das Mapping wird mit dem Dokument gelöscht — manuell (`DELETE /api/documents/{uuid}`) und bei Auto-Löschung (Retention/Cap, `cleanup_storage_conn`). Verwaiste Mappings wären sonst Re-Identifikationsquellen. `pseudonym/`-Verzeichnis `chmod 700`, Mapping-Datei `chmod 600`. Regressionstests in `tests/test_nacharbeit_w12.py`.
- Externe Nutzung einzelner Funktionen (z. B. Pseudonymisieren via v1) bleibt Backlog (D-40) mit eigener Rolle/Token und Vertragstest, wenn Bedarf besteht.

## D-44: Logo „Fuchskopf mit Organigramm“ (2026-12-01, Kai)

- Kai hat aus drei Entwürfen Variante B gewählt: geometrischer Fuchskopf (Fuchsorange `#E2611B`,
  Schiefer `#1C2431`, helle Maske `#FFF4EC`), auf der Stirn ein kleines Organigramm (Wurzel und
  drei Einheiten in Weiß).
- Einsatz: `app/static/logo.svg` (Kopfzeile, README), `favicon.svg` (gleiche Grafik) und
  `apple-touch-icon.png` (180 px, aus dem SVG gerendert). In der Kopfzeile ist das Logo dekorativ
  (`alt=""`), weil der Name direkt daneben steht.
- Die SVGs enthalten keine aktiven Inhalte (kein Skript, keine Event-Handler, keine externen
  Verweise); der Test `tests/test_logo.py` sichert das ab. Das Logo funktioniert hell und dunkel ohne
  eigene Dunkel-Variante.

## D-46: Originaldaten (BMDS) sind öffentlich — Veröffentlichung erlaubt (2026-12-01, Kai)

- Die Original-Organigrammdaten des BMDS sind auf der Behördenseite frei verfügbar → sie dürfen
  veröffentlicht werden (Repo-Beispiele, Doku, Demos). Der Guard `tests/test_no_real_data.py`
  bleibt für nicht-öffentliche Daten bestehen; das öffentliche BMDS-Dataset wird per Allowlist
  ausgenommen, sobald die Datei vorliegt
- **Fantasie-Version zum Testen der Pseudonymisierung:** neue Version der Originaldaten mit
  Fantasienamen (`examples/…-fantasie.json/.ttl`), damit Pseudonymisierung (W6/W9) end-to-end
  prüfbar ist, ohne echte Personendaten zu verwenden. Erstellung sobald die Originaldatei
  bereitliegt
- **UC 9 (PDF2JSON/PDF2TTL):** PDF-Import als eigene Welle (W13) in `docs/01-anforderungen.md`
  aufgenommen

## D-47: Weitere Use Cases UC 10 + UC 11 aufgenommen (2026-12-01, Kai)

- **UC 10 (W14): PDF nachträglich barrierefrei machen** — bestehendes PDF → barrierefreies PDF
  (BITV 2.0/PDF/UA: Strukturbaum, Titel, Sprache, Lesereihenfolge, Alt-Texte); Ansatz Re-Render
  aus JSON/TTL-Quelle vs. Tagging via pikepdf wird bei Umsetzung gewählt
- **UC 11 (W15): Assistent „Daten → Orga“** — geführter Frage-Antwort-Dialog baut valide
  JSON/TTL-Datenquelle (Organigramm-Vorlage), die gerendert/exportiert wird
- Beide als Backlog in `docs/01-anforderungen.md` (W14/W15) und STAND.md; Umsetzung erst nach Go

## D-48: Aktueller Stand bleibt, der Rest fällt automatisch raus (2026-12-02, Kai)

- Kai (Mittelweg, löst D-42 ab): „Das aktuelle Organigramm darf länger bleiben, der Rest muss
  automatisch raus.“ Hintergrund: D-42 entstand aus einem Missverständnis zwischen „freigegebene
  Stände immer schützen“ und „gar nicht schützen“.
- Regel: Je Organigramm bleibt der **neueste freigegebene** Stand von Aufbewahrungsfrist und
  Obergrenze verschont, auch über die Frist hinaus. Alles andere fällt automatisch raus: ältere
  freigegebene Stände, Entwürfe, Stände in Prüfung. Wird ein neuerer Stand freigegeben, löst er
  den bisherigen ab, der dann unter die normale Frist fällt. Ein Admin kann jeden Stand von Hand
  löschen.
- Obergrenze (`max_documents`) gilt nur für die **übrigen** Stände; geschützte zählen nicht mit.
  So bleibt ein neuer Upload immer stehen und kann freigegeben werden. Insgesamt liegen höchstens
  `max_documents` + Anzahl der Organigramme mit freigegebenem Stand im Tool. Freigeben darf nur
  `admin` (D-36), ein `editor` kann so keine Stände dauerhaft festhalten.
- In der Historie zeigen geschützte Stände kein Löschdatum, sondern „bleibt (aktueller Stand)“
  (`expires_at` ist `null`).
- „Dasselbe Organigramm“ = gleicher Titel aus der Quelldatei (`document.title`), ohne Groß/Klein-
  und Leerraum-Unterschiede. Versionen und Upload-Zeitpunkte wechseln, der Titel bleibt.
- Datenschutz: Die Ausnahme ist eng (genau ein Stand je Organigramm) und an den gültigen Stand
  gebunden. Das passt zur Speicherbegrenzung (Art. 5 Abs. 1 lit. e DSGVO); Altstände mit
  Personendaten sammeln sich nicht an.
- Umsetzung: `aktuelle_staende()` und `_doomed()` in `app/api.py`; Vorschau (`dry_run`) und
  Löschung zählen über dieselbe Funktion.

## D-49: Nacharbeit Review-Runde 11 zu W12 — DSGVO-Hygiene Pseudonym-Mappings (2026-12-02)

- **Verwaiste Mappings:** beim Start und im Cleanup werden Mapping-Dateien gelöscht, deren UUID nicht mehr in der Dokument-Tabelle steht (Dokumente vor W12 gelöscht) — sonst Re-Identifikationsquelle trotz D-45. `cleanup_orphan_mappings()` in `app/pseudonym.py`, aufgerufen in `web.py` (Lifespan) und `cleanup_storage_conn()`
- **Rechte-Reparatur:** `pseudonym/` → `0o700`, vorhandene Mappings → `0o600` (`repair_mapping_permissions()`, Start + Cleanup) — Altbestand vor W12 hatte teils `0o644`
- **Atomares Schreiben:** `save_mapping` per `os.open(..., 0o600)` + tmp + `os.replace` — direkt eingeschränkte Rechte, kein partielles JSON bei Absturz
- Regressionstests `tests/test_nacharbeit_r11.py` (zuerst rot)

## D-50: W14 — PDF-Upload wird barrierefrei remediiert (2026-12-02, Kai: Go für W14, UC 10)

- **Umfang (Kai):** PDFs, die hochgeladen werden, sollen barrierefrei gemacht werden — Ansatz 2 aus W14 (Tagging des vorhandenen PDFs mit pikepdf), nicht Re-Render (der braucht die maschinenlesbare Quelle, das ist W13/UC 9)
- **Remediation** (`remediate_pdf()` in `app/pdfua.py`, beim Upload in `app/api.py`): Dokumenttitel (DocInfo `/Title` + XMP `dc:title`), Sprache (`/Lang` + `dc:language`, Default `de`, vorhandene Sprache gewinnt), `MarkInfo/Marked=true`, `StructTreeRoot` (minimal, falls fehlend), Lesereihenfolge `/Tabs /S` je Seite; XMP `xmp:CreatorTool`. Vollständiges Inhalts-Tagging bleibt W13 vorbehalten
- **Upload:** `detect_format` erkennt `%PDF-`/`.pdf`; `parse_document` liefert ein Dokument mit `source_format="pdf"` (Titel aus den PDF-Metadaten, sonst Dateiname; Organigramm-Parser erst in W13). Die **remediierte** Fassung wird gespeichert; die Upload-Antwort enthält den Prüfbericht (`pdfua`: title/lang/marked/struct_tree/tabs/pages). `GET .../file` liefert `application/pdf`. Ungültige/verschlüsselte PDFs → sanitizierte Fehlermeldung (kein Dateiinhalt)
- **Pseudonymisieren von PDF** erst nach W13 (409 in `/file?pseudo=1` und `POST .../pseudonymize`)
- Tests: `tests/test_pdfua.py` (8: Formaterkennung, Remediation-Marker, vorhandene Sprache, verschlüsselt/ungültig abgelehnt, API Upload+Download+Liste, 409). Gate grün. Doku: 01-anforderungen W14, Handbuch 02/12 de+en, CHANGELOG, STAND

## D-51: Einstellungen + Optionen im UI wie fox_netmap sichtbar (2026-12-02, Kai)

- **Zahnrad im Header** (`#btn-settings`, ⚙ neben dem H/D-Toggle) öffnet die Einstellungen als **Seiten-Panel (Overlay)** — wie fox_netmap (`btn-settings.hdr-settings` + `aside#detail`); die Hauptansicht bleibt sichtbar, Schließen-Button (✕) klappt das Panel zu. Der Einstellungen-Tab in der Navigation öffnet dasselbe Panel
- **Optionen-Toolbar immer sichtbar:** Layout/Farbschema/Suche/Zoom/Export liegt nicht mehr im versteckten `#viewer`, sondern direkt über der Karte; ohne geladenes Dokument sind die Controls deaktiviert (`setToolbarEnabled(false)`), nach Anzeigen wieder aktiv
- UI-DOM +6 Checks (Toolbar sichtbar/deaktiviert ohne Dokument, Zahnrad vorhanden + aktiviert Tab, Toolbar nach Anzeigen aktiv). Gate grün

## D-52: Organisationsmodell der öffentlichen Verwaltung als Vorgabe (2026-12-02, Kai)

- Kais Regelwerk zum Aufbau deutscher Behörden ist Vorgabe für Menschen und KIs im Orgatool:
  `docs/08-organisationsmodell.md`. Bisher nur an den öffentlichen BMDS-Organisationsdaten erprobt
  (D-46). Ergänzt um die nachgeprüften GGO-Stellen (§ 8 Mindestgrößen, § 10 Ausnahme für Stäbe
  und Projektgruppen, § 7 ein Referat je Person), die Variante „Gruppe“ und den Hinweis, dass
  Landes-Geschäftsordnungen andere Richtwerte haben.
- **W16 (umgesetzt, ohne Änderung am Datenformat):** `app/orgmodell.py` leitet aus dem Typ die
  Kategorie nach Abschnitt 6.2 ab; der Typ bleibt unverändert. Bericht: neue Hinweise
  `typ_unbekannt`, `typ_varianten` (Typ als RDF-Klassenname neben der Bezeichnung),
  `ggo_abteilung`, `ggo_unterabteilung` (unter 5 Referaten, nur Bund) sowie `by_kategorie`.
  `doppelte_leitung` ist ein Hinweis statt einer Warnung (Doppelspitze ist zulässig). Fix:
  „Referat ohne Leitung“ traf auch die Referatsgruppe.
- **Bund erkennen:** Solange es kein Träger-Feld gibt, gilt ein Dokument als Bund, wenn Typ oder
  Name einer Wurzel mit „Bundesministerium“ oder „Bundeskanzleramt“ beginnt.
- **W17 (Backlog, braucht Go):** Träger und Behördenstufe, Ebenen-Label je Träger (kommunale
  Abteilung unter dem Amt), Aufsicht und „betreut“ als Relationen, Positionsfelder `vertretung`
  und `bemerkung` mit kontrolliertem Status, KGSt-Kennziffer. Erweitert das Datenformat und
  betrifft JSON, TTL und API v1.

## D-53: UI (2026-12-02, Kai): Schnellauswahl + IDs + gerahmtes oberes Menü

- **Schnellauswahl** neben dem Upload-Bereich: zuerst der letzte freigegebene Stand (Badge), darunter die 2 neuesten Historie-Einträge — je Button Name, Datum, Format, `#ID`; Klick lädt die Karte
- **IDs für alle hochgeladenen Dateien:** Kurzform der UUID (`uuid.slice(0,8)`) als erste Spalte der Historie und in allen Dokument-Selects (Bericht, Vergleich, Pseudonymisieren, Freigabe) — „dann lässt es sich besser unterscheiden"
- **Oberes Menü gerahmt + beschriftet:** Optionen-Toolbar als `menu-frame` (Rand, Label „Optionen“), Zoom-Gruppe bekommt wie die anderen Gruppen `tool-group` + Label
- **Tab-Menü im Header ebenso gerahmt + beschriftet** (`tabs-frame`, Label „Menü“, Kai-Nachschlag per Screenshot): Umrandung um die Nav-Tabs wie beim Optionen-Menü
- **Zahnrad entfernt (Kai nach PR #62):** Es gab weiterhin zwei Einstellungen-Einstiege — der Header-Button `#btn-settings` ist ganz entfernt; einziger Einstieg ist der Nav-Tab „Einstellungen“, der das Seiten-Panel öffnet
- Bericht-Tab geprüft: Auswahl im Doc-Select rendert Befunde/Kennzahlen des gewählten Stands (per `textContent`, „In Karte zeigen“ springt hinein) — plus ID im Select
- **Bericht springt nicht mehr:** Kennzahlen-Box (`#metrics-box`) bleibt beim Select-Wechsel immer sichtbar (statt `hidden` bei fehlenden Metriken jetzt Zeile „Keine Kennzahlen verfügbar“), Inhalt wird erst nach erfolgreichem Fetch ersetzt — kein Layout-Sprung mehr zwischen Ständen mit/ohne Befunde
- UI-DOM-Checks angepasst/erweitert (9 Spalten, ID-Spalte, Menü-Rahmen, Zoom-Label, Schnellauswahl, Bericht-Select mit ID). Gate grün. Doku: Handbuch 02/2 de+en, CHANGELOG, STAND

## D-54: Organisationsmodell Teil 2 — Träger, Ebenen je Träger, Aufsicht, Positionsfelder (2026-12-02, Kai: Go für W17)

- **Datenformat** (alle Felder optional, `docs/08-organisationsmodell.md` Abschnitt 11): an der
  Organisation Träger, Behördenstufe, Bundesland, AGS, Rechtsform; an der Einheit Ebenen-Label und
  KGSt-Kennziffer; am Posten Vertretung und Bemerkung; im Dokument Relationen (betreut, Dienst-,
  Rechts-, Fachaufsicht). JSON mit englischen Schlüsseln und deutschen Aliassen, TTL über lokale
  Prädikatsnamen. Werte bleiben wie geliefert, normiert wird nur zum Prüfen.
- **Ebenen je Träger:** Kommune Verwaltungsspitze (0) → Dezernat (1) → Amt/Fachbereich (2) →
  Fachdienst/Abteilung/Sachgebiet (3), gleiche Zeilen- und Farbnummern wie im Bund, eigene Namen
  in den Kennzahlen. Bund, Land und mittelbar nutzen D-30. Ein Ebenen-Label der Quelle gewinnt vor
  dem Typ. GGO-Hinweise nur für Träger Bund mit Stufe oberste (bzw. ohne Angabe wie D-52).
- **Status:** kontrolliert `besetzt`/`unbesetzt`/`vertreten` als abgeleiteter Wert
  (`status_norm`); der Quelltext bleibt in `status`. Ein Statustext, der eine Rolle oder Bemerkung
  ist, wird zusätzlich `remark`. `is_deputy` (Erreichbarkeit, W4) bleibt unverändert.
- **TTL:** `org:hasUnit` ergänzt fehlendes `org:unitOf`; bei Widerspruch gilt `org:unitOf`. Eine
  Elternangabe, die einen Zyklus schließt, wird verworfen und die Einheit zur Wurzel — vorher
  verschwanden Einheiten im Zyklus aus dem Dokument.
- **„betreut“ abgeleitet** aus dem Namen einer Leitungsfunktion über die Kürzel der Abteilungen;
  eine gleiche explizite Angabe hat Vorrang.
- **Bericht:** `doppelte_id`, `zyklus`, `ttl_widerspruch`, `relation_unbekannt` (Warnungen);
  `relation_art`, `betreut_abgeleitet`, `angabe_unbekannt`, `traeger_unklar`,
  `status_als_bemerkung`, `kuerzel_abweichung`, `person_mehrfach` (Hinweise).
- **Datenschutz:** `deputy` wird wie ein Personenname pseudonymisiert, Namen in `remark` und
  `status` ebenfalls ersetzt.
- **Offen:** Stelle, die sachlich zu einer anderen Organisation gehört (Abschnitt 7) braucht ein
  eigenes Feld; Mindestgröße Referat braucht Stellendaten. Editor-Prüfung und API v1 liefern die
  Felder mit, ohne neue Endpunkte (v1 bleibt read-only, D-40).

## D-55: Bedienung aus Nutzersicht, Teil 1 (2026-12-02, Kai: „Setz beides nacheinander um“)

- Anlass: Durchgang durch die Oberfläche aus Sicht eines neuen Nutzers (Kai, 2026-12-02). Teil 1
  sind die schnellen Punkte, Teil 2 der Umbau (aktuelles Organigramm für alle Tabs, Karte nach
  oben).
- Gesperrte Knöpfe sind sichtbar gesperrt, auch der Hauptknopf (`.btn.primary:disabled`), und
  reagieren nicht auf Hover. Gilt für alle Tabs.
- Der Freigabestatus steht im Verlauf und am Kartentitel, nicht nur im Tab Freigabe.
- Der Upload startet beim Auswählen; der „Hochladen“-Knopf entfällt. Das native Dateifeld ist
  versteckt (nicht fokussierbar), die Dropzone bleibt der eine Bedienknopf.
- Kennzahlen trennen Ebene (D-30, `rank_map`) und Typ; die Bezeichnungen sagen das ausdrücklich.
- Oberflächentexte nutzen „Verlauf“ und keine Variablennamen oder Entwicklerbegriffe; die
  Betriebsdetails stehen im Betriebshandbuch.

## D-56: Bedienung aus Nutzersicht, Teil 2 — ein aktuelles Organigramm für alle Tabs (2026-12-02, Kai: „Setz beides nacheinander um“)

- **Eine Leiste „Aktuelles Organigramm“** oben gilt für alle Tabs; die Auswahl je Tab (Bericht,
  Editor, Pseudonymisieren, Freigabe) und die Schnellauswahl entfallen. Löst die Platzierung der
  Schnellauswahl aus D-53 ab, behält aber ihren Inhalt: freigegebene Stände zuerst, jeder Eintrag
  mit ID. Der Versionsvergleich behält zwei Auswahlfelder, „Neu“ ist das aktuelle Organigramm.
- **Startdokument:** Link (`#doc=`) > zuletzt angesehen (Browser-Speicher, mit try/catch) >
  neuester freigegebener Stand > neuester Eintrag.
- **Platz für die Karte:** mit Organigrammen schrumpft der Upload auf eine Zeile, `h1` und
  Kartentitel sind nur für Screenreader sichtbar (Titel und Status stehen in der Leiste). Die
  einzeilige Optionsleiste gilt ab 1500 px, darunter bricht sie um; der Export ist ab 900 px
  einzeilig (D-53 „zweizeilig“ bleibt für schmale Fenster).
- **Verdeckte Teile:** Schatten am Rand plus Satz unter der Werkzeugleiste (nicht nur Farbe);
  Pfeiltasten verschieben die Karte. „Fenster ausfüllen“ (Kais Vorgabe aus dem Sichtfenster-Fix)
  bleibt unverändert.
- **Beispiele im Image:** `examples/organigramm-beispiel.json` und `examples/kommune-beispiel.json`
  (nur `example.org`, Guard-Test) werden ins Image kopiert. `POST /api/examples/{name}` nimmt nur
  Namen aus einer festen Liste, nie einen Pfad aus der URL; ab Rolle editor wie ein Upload.
  `/api/meta` nennt die vorhandenen Beispiele; fehlen die Dateien, gibt es keine Knöpfe.

## D-57: Ein Tab „Erstellen“ für W13 und W15 (2026-12-02, Kai)

- W13 (Organigramm aus PDF) und W15 (Assistent) bekommen **einen gemeinsamen Menüpunkt
  „Erstellen“** statt je eines eigenen Tabs. Beide erzeugen ein Organigramm aus etwas, das noch
  keines ist, und teilen den Ablauf: Eingabe → Prüfschritt → Speichern in den Verlauf. Das Menü
  wächst so um einen statt um zwei Einträge.
- Einstiege: „Aus PDF“ (W13), „Mit dem Assistenten“ (W15, kommt erst mit W15 dazu). Außerdem nach
  dem Upload eines PDFs ein Hinweis „Organigramm aus diesem PDF auslesen?“ und dieselbe Aktion in
  der PDF-Zeile des Verlaufs.
- Der **Prüfschritt** ist Pflicht (Regel „nie raten“, `docs/08-organisationsmodell.md`
  Abschnitt 8): erkannte Einheiten, Posten und Ebenen als Tabelle, Unsicheres markiert und erst
  nach Bestätigung übernommen. Er gehört nicht in den Editor, weil er eine Tabelle mit
  Markierungen braucht und kein Textfeld; der Editor bleibt für vorhandene JSON-/TTL-Dateien.
- Umsetzung erst mit W13 auf Go von Kai.

## D-58: W13 Organigramm aus PDF, Umsetzung (2026-12-02, Kai: „Setze w13 um“)

- **Reihenfolge der Wege:** erst die eingebettete Quelldatei (PDF/A-3 aus fox_orgtool, D-6),
  unverändert übernommen; sonst Layout-Analyse. Für die Hierarchie zählen nacheinander Kürzel
  (Präfix der Kürzel-Bestandteile), Verbindungslinien (zusammenhängende Linie: Kind oben/seitlich,
  Elternteil unten) und zuletzt die Lage.
- **„Sicher“ nur mit Beleg:** sicher ist eine Einheit nur bei Kürzel-Treffer oder genau einer
  passenden Verbindungslinie (bzw. als oberste Einheit), mit erkanntem Typ und ungekürztem Text.
  Alles nach Lage, bei mehreren Möglichkeiten oder bei Widerspruch Kürzel/Linie ist „unsicher“.
- **Ebenenregeln aus dem Organisationsmodell:** ein Elternteil liegt auf einer höheren Ebene; ein
  Kasten derselben Ebene darüber ist ein Nachbar in einer gestapelten Liste (das Kind bekommt
  dessen Elternteil); unter einem Referat und unter einer Einheit außerhalb der Linie hängt keine
  Linieneinheit. Damit gibt es am Beispiel keine falsch-sicheren Zuordnungen.
- **Nie raten, serverseitig:** `save` lehnt unbestätigte unsichere Einheiten, Verweise auf
  ausgeschlossene Eltern und Zyklen ab. Kein Sammel-Bestätigen in der Oberfläche (aufgehoben durch
  D-107: Knopf „Alle unsicheren bestätigen“; serverseitig gilt „nie raten“ weiter).
- **Keine Personen:** Zeilen unter Name und Typ werden Posten mit Rolle; Personennamen werden nicht
  erkannt (Datenschutz, und eine Rolle ist von einem Namen nicht sicher zu unterscheiden).
- **Bibliothek:** `pdfminer.six` (MIT, reines Python) für Text mit Position und Linien; pikepdf
  (W14) liest die Anhänge. Grenzen 20 Seiten und 2000 Einheiten; Fehler werden bereinigt gemeldet.
- **Speichern** über `app/writer.py` (JSON und TTL, Round-Trip-getestet gegen die Parser).

## D-59: W15 Assistent „Daten → Orga“, Umsetzung (2026-12-02, Kai: „Weiter mit w15“)

- **Ort:** zweiter Einstieg im Tab „Erstellen“ (D-57), Umschalter statt zweier Abschnitte
  untereinander. Der Prüfschritt ist hier eine Prüfung je Schritt plus Abschluss mit
  Konsistenz-Bericht und Vorschau, weil nichts erkannt, sondern alles eingegeben wird.
- **Vorlagen serverseitig** (`app/wizard.py`, `GET /api/create/vorlagen`): Ebenen, Bezeichnungen und
  Leitungsrollen je Träger nach dem Organisationsmodell (Abschnitte 4 und 5). Bund und Land teilen
  die Gliederung (GGO-Prüfungen gelten weiter nur im Bund), Kommune mit Dezernat, Amt/Fachbereich,
  Abteilung/Sachgebiet/Fachdienst; mittelbare Verwaltung schlank mit Abteilung und Referat.
  Unterabteilung ist vorab abgewählt (nur bei sachlicher Notwendigkeit).
- **Ebenen-Label** wird je Linieneinheit mitgeschrieben (z. B. Fachbereich mit Label „Amt“), damit
  Synonyme dieselbe Ebene bekommen (Organisationsmodell 5 und 6.1).
- **Nie raten:** der Assistent ergänzt nur vorgeschlagene Rollen, die der Nutzer sieht und ändern
  kann; keine Personen, keine Beziehungen. Aufsicht und „betreut“ bleiben dem Editor überlassen.
- **Prüfung serverseitig** bei jedem „Weiter“ (`POST /api/create/check`, speichert nichts) und beim
  Speichern; Round-Trip durch Writer und Parser, wie bei W13.
- **Datenschutz:** Eingaben nur im Arbeitsspeicher des Browsers, kein localStorage; Personen sind
  optional und nur, wenn sie veröffentlicht werden dürfen (Hinweis im Schritt).
- **Writer erweitert** um Personen, Kontakt, Anschrift und AGS, die der W13-Import nicht brauchte.

## D-60: PDF-Import für Bundes-Organigramme und Zusatzinformationen (2026-12-03, Kai)

- **Anlass:** Vergleich Original-PDF, Import (W13) und JSON durch Kai. W13 war auf PDFs aus
  fox_orgtool zugeschnitten; Bundes-Organigramme haben einen anderen Kastenaufbau, und der
  Office-Export legt jeden Kasten zusätzlich als unsichtbaren Text ab.
- **Bundesschema:** Kopf fett, Name normal, Person fett. Erkannt nur, wenn der Kasten genau so
  aussieht (fett/normal/fett mit Kopfwort oder Kürzel, oder ein Leitungstitel); sonst gelten die
  bisherigen Regeln. Der Typ aus dem Kürzelmuster gilt als sicher und steht als Grund in der Zeile.
- **Personen** übernimmt der Import jetzt, aber nur von festen Stellen (fette Zeile mit
  Amtsbezeichnung, Leitungskasten, Zusatzblock). Das löst die Aussage aus D-58 „Personen werden
  nicht erkannt“ ab. Sie sind im Prüfschritt sichtbar und werden erst nach Bestätigung gespeichert.
- **Ständige Vertretung** ist ein Posten der Abteilung (wie in der JSON-Quelle), keine Einheit;
  nur bei sicher erkannter Abteilung, sonst bleibt der Kasten als unsichere Zeile.
- **Zuständigkeit:** „(Abteilungen …)“ im Kasten des Staatssekretärs ist Linienunterstellung; bei
  Parlamentarischen Staatssekretären nur Bemerkung, weil sie keine Linienvorgesetzten sind
  (Organisationsmodell). Ihre Verbindung zum Minister folgt als „Anbindung“ (eigene Welle).
- **Zusatzinformationen** aus freiem Text sind immer unsicher und ohne übergeordnete Einheit; erkannt
  über Schlüsselwörter (Beauftragte, Personalrat, Gleichstellung, Datenschutz, Schwerbehinderten-
  vertretung, Korruption u. a.). Andere freie Texte bleiben außen vor.

## D-61: Anbindung freistehender Einheiten (2026-12-03, Kai)

- **Anlass:** Parlamentarische Staatssekretäre und Gremien stehen im Original oben frei, gehören
  aber sichtbar zur Leitung (Darstellung im Who-is-Who: seitlich am Minister). Kai: „eigenes Feld,
  keine Unterstellung“.
- **Umsetzung als Beziehung** `angebunden` im bestehenden Muster aus D-54 (wie „betreut“ und die
  Aufsicht), nicht als Feld an der Einheit: JSON und TTL lesen und schreiben Beziehungen schon,
  der Bericht prüft sie, die Detailansicht zeigt sie.
- **Darstellung:** nur im Baum (auch PDF) seitlich am Ziel mit Linie, über dieselbe Mechanik wie
  Stäbe (D-30). Angebundene Einheiten stehen direkt am Ziel, Stäbe außen. Die übrigen Layouts
  bleiben unverändert.
- **Grenzen:** nur Wurzeln ohne Untereinheiten (seitlich lässt sich kein Teilbaum stellen), nicht
  die Hauptorganisation, keine Ketten, je Einheit eine Anbindung. Verstöße bleiben gespeichert,
  werden aber nicht gezeichnet und als Hinweis gemeldet.

## D-62: Design „Ruhige Werkbank“, Welle 1 App-Hülle (2026-12-03, Kai: „Wir setzen Dein Design um“)

- **Anlass:** Die Oberfläche war über die Wellen gewachsen (Tab-Reihe, gerahmte Gruppen, festes
  Detail-Panel). Kai hat den Entwurf „Ruhige Werkbank“ freigegeben, das Mockup bleibt Referenz.
- **Aufbau:** Seitenleiste mit drei Gruppen statt Tabs, Kopfzeile mit Suche und Export-Menü,
  Karte über die ganze Fläche mit schwebender Ansichtsleiste, Detail-Panel nur bei Auswahl. Die
  bestehenden Tab-Mechanik (`.tab[data-tab]` plus `main > section`) bleibt, damit Tests und
  Deep-Links weiter greifen.
- **Kürzel:** `⌘`+`K` auf macOS, sonst `Strg`+`K` (`metaKey` bzw. `ctrlKey`), Beschriftung je nach
  System und Sprache, `aria-keyshortcuts` gesetzt. Kein Auslösen in Eingabefeldern, Auswahllisten
  und editierbaren Bereichen, damit Texteingaben nicht gestört werden.
- **Schrift:** Inter als Variable Font, nur latin-Teilmenge (48 KB), lokal unter
  `app/static/fonts/` (SIL OFL 1.1). Keine Schrift von Dritten (CSP `font-src 'self'`).
- **Farben:** neue Grundwerte hell/dunkel; jedes Text-/Hintergrundpaar ≥ 4,5:1, Fokus ≥ 3:1,
  abgesichert in `tests/test_ui_tokens.py`.
- **Welle 2** (Stil der Einheiten-Karten in der SVG-Karte, Bericht, Prüfschritt) folgt erst nach
  Go von Kai.

## D-63: Design „Ruhige Werkbank“, Welle 2 Karten, Bericht, Prüfschritt (2026-12-03, Kai: „Go!“)

- **Karten:** Inhalt neu geordnet (Kopfzeile Kürzel und Typ, darunter Name), Geometrie aus dem
  Layout unverändert (gleiche Zeilenzahl). Schatten und Auswahlring als SVG-Filter, damit keine
  Zusatzelemente das Layout verschieben. Nur die Breite der Bildschirm-Karte rechnet die Kopfzeile
  ein; der PDF-Druck behält seine Kästen mit Posten (`with_positions`).
- **Farbschema** färbt Chip bzw. Punkt statt der ganzen Karte, wie im freigegebenen Entwurf. Die
  Paletten sind bereits gegen die Textfarbe geprüft (D-27). Farbe steht nie allein: Typ und Kürzel
  stehen als Text daneben. Dokumentfarben (Schema „aus“) füllen weiter die Karte, dann ohne
  Akzent für die Hauptorganisation (Kontrast).
- **Abweichung vom Entwurf:** Linienfarbe #848E9C hell bzw. #5D6778 dunkel statt #B8C0CC, weil
  Verbindungslinien Struktur tragen und 3:1 brauchen (WCAG 1.4.11). Punktraster im Hintergrund
  nicht übernommen, damit SVG-Export und Druck ruhig bleiben.
- **Bericht:** Kacheln und Balken ergänzen die Tabelle, ersetzen sie nicht (aufklappbar). Der
  Report liefert dafür `unit_code` je Befund.
- **Prüfschritt:** Karten statt Tabelle, Umschalter statt Häkchen. „Nur unsichere zeigen“ ist
  vorgewählt, weil nur diese eine Entscheidung brauchen; der Fortschritt nennt alle Einheiten.
  Weiterhin kein Sammel-Bestätigen (D-58, „nie raten“; aufgehoben durch D-107).

## D-64: Vor Release 1.0.0 — Login-Pflicht, v1 schreibend (Teil), Logo als Tab-Icon (2026-12-03, Kai)

- **Login-Pflicht wie fox_netmap:** Session-Cookie (`orgtool_session`, HttpOnly, SameSite=Lax, 12 h) über Login-Seite `/login` + `POST /api/login`; ohne Session: Seite → 303 `/login`, `/api/*` → 401. Basic Auth bleibt für API-Clients. `ORGT_AUTH_ENABLED` default `true`. Erster Start ohne User-Store: `admin` mit ORGT_AUTH_PASS oder Zufallspasswort-Datei (0600). Logout-Button in der Seitenleiste. Tests `tests/test_login.py`
- **v1-API erste schreibende Endpunkte** (Backlog aus D-40, einzeln und bewusst): `POST /api/v1/documents` (Upload) und `POST /api/v1/documents/{uuid}/pseudonymize`, beide mit Rolle `editor`; Rest bleibt 404/405. Vertrag per OpenAPI gepinnt (`test_nacharbeit_w10.py`, `test_api_v1.py`)
- **Logo als Favicon:** `<link rel="icon" href="/static/logo.svg">`; `favicon.svg` = `logo.svg`
- **Release 1.0.0** (Kai ordnet den Bump an): `__version__ = "1.0.0"`, CHANGELOG `[1.0.0]`, README v1.0.0, Veröffentlichung im Runtipi-Store `foxhole` inkl. Store-Icon (`apps/fox_orgtool/metadata/logo.jpg`)

### D-64-Nacharbeit (2026-12-03, Kai: Login mit ORGT_AUTH_PASS zog nicht nach 1.0.0)

- **Ursache:** erster Start hatte `users.json` mit Zufallspasswort angelegt; der Store gewann danach gegen die Env — `ORGT_AUTH_PASS` griff nicht mehr
- **Fix (analog fox_netmap):** `ensure_default_user` legt den Env-Admin (`ORGT_AUTH_USER`) bei gesetztem `ORGT_AUTH_PASS` im Store an bzw. aktualisiert sein Passwort — auch gegen einen bestehenden Store; ohne Env-Passwort bleibt das Zufallspasswort in `initial-admin-password.txt` (0600). R8-Tests an das Seed-Verhalten angepasst; neuer Regressionstest `test_env_pass_ueberschreibt_bestehenden_store`

## D-65: Zwei UI-Bugs nach 1.0.1 (2026-12-03, Kai mit Screenshots)

- **PDF-Upload zeigt nur den Titel:** Beim Auswählen eines PDF-Dokuments wird jetzt das hochgeladene PDF selbst im Viewer eingebettet (`<embed type="application/pdf" src="/api/documents/{uuid}/file">`, `renderPdfViewer`), die schwebende Layout-Toolbar wird für PDFs ausgeblendet — statt leerer Organigramm-Karte mit großem Titel
- **Auswahl nicht abwählbar:** neuer ✕-Button in der Docbar (`#docbar-clear`, „Auswahl aufheben“) — hebt die Dokumentauswahl auf, klappt die Karte zu und zeigt den Einstieg (Beispiel-Buttons) wieder; `fillCurrentDoc` blendet `first-steps` nur aus, solange ein Dokument ausgewählt ist
- UI-DOM +3 Checks (Abwählen → Karte zu + Einstieg sichtbar; erneut anzeigen → Viewer sichtbar). Gate grün

## D-66: W22 — Export des geprüften Modells als JSON und TTL (2026-12-03, Kai: "Go for W22")

- **Ziel:** ein aus einem PDF ausgelesenes und geprüftes Organigramm als JSON **und** TTL exportieren können (statt nur SVG/PDF/Originaldatei)
- **v0:** neuer Endpunkt `GET /api/documents/{uuid}/export?format=json|ttl` (400 bei anderem Format), `?pseudo=1` liefert die pseudonymisierte Fassung mit `-pseudonymisiert` im Dateinamen; serialisiert über `writer.serialize` — funktioniert für alle Dokumente inkl. PDF-Import (das Quell-PDF bleibt über `/file` erhalten)
- **v1:** Pfad in `V1_READONLY_PATHS` aufgenommen (lesend, eigener Vertrag via OpenAPI-Test gepinnt)
- **UI:** Export-Menü um **JSON** und **TTL** erweitert (echte `<a download>`-Links wie SVG/PDF) + i18n de/en
- **Tests:** `tests/test_export.py` (Round-Trip durch `parse_document`, pseudo ohne Klarnamen, 400, PDF-Dokument, v1-Vertrag 200/405/400), UI-DOM um Menü-Links ergänzt

## D-67: W23 — Treemap als fünftes Layout (2026-12-04, Kai: "D-19 Go")

- **Treemap** als Layout `treemap` (Karte, SVG, PDF, CLI `--layout`, API `?layout=treemap`): Kachel-Fläche proportional zur Blattzahl des Teilbaums (konsistent mit Sunburst), squarified rekursiv (Bruls et al.) — Eltern-Kasten mit Titelband, Kinder liegen im Innenbereich; im SVG/PDF ohne Kanten, Blätter als Karten/Boxen mit Posten inline (PDF)
- Gleiche Interaktion wie die anderen Layouts: Zoom/Pan, Tastatur, aria-label je Einheit, Auswahl/Suche/Versionsvergleich-Markierungen
- Tests: `tests/test_layout_treemap.py` (Kinder liegen innen, Fläche ∝ Blattzahl 1:2, quadratische Kacheln bei gleichen Gewichten, API 200/400, PDF, großes Beispiel); Repro-/PDF-/API-/UI-DOM-Listen auf 5 Layouts erweitert

## D-68: W24 — Physik-Layout „force“ mit Drag&Drop + Treemap-Färbung (2026-12-04, Kai nach W23-Merge)

- **Physik-Variante neben dem Radial** (wie fox_netmap „cose“): Layout `force` — Fruchterman-Reingold serverseitig in `app/layout.py` (`force_layout`), deterministisch (Kreis-Init, feste 300 Iterationen, kein Zufall); gerendert wie Radial (Knoten + gerade Kanten) in Karte, SVG, PDF, CLI, API `?layout=force`
- **Drag&Drop** in Radial/Physik (`app.js`): Knoten per Maus ziehen, Kanten (`line[data-from/to]`) folgen; Klick ohne Ziehen bleibt Auswahl; Zoom-Faktor wird in SVG-Einheiten umgerechnet
- **Bugfix Treemap-Färbung:** Eltern-Kästen blieben bei Farbschema grau — CSS-Regel `.ot-fill-i .ot-tm-parent` (25 % Deckkraft) ergänzt, PDF analog über `_unit_fill`
- Tests: `tests/test_layout_force.py` (Determinismus, alle Einheiten/Kanten, API 200/400, PDF, Drag-Markup), Treemap-Scheme-Test, UI-DOM (Physik-Option, Drag transform + Kante); Layout-Listen auf 6 Layouts

## D-69: W25 — Branding-Profile mit Kontrastprüfung (2026-12-04, Kai: „Also go“)

- **Anlass:** Kai möchte die Oberfläche nach Kriterien einfärben, um ein Branding zu ermöglichen,
  und hat dazu den Web-Styleguide eines Hauses vorgelegt. Vorschau auf der Design-Fläche.
- **Profil statt Farbwähler:** ein JSON-Profil mit festen Rollen (18 je Modus hell und dunkel),
  bis zu 10 Zweigfarben, zwei erlaubten Schriften, Knopfform, App-Name. Die Kriterien sind die
  WCAG-Regeln: jede Rolle wird gegen ihren Grund geprüft (Text 4,5:1, Linien und Fokus 3:1),
  Zweigfarben gegen den Text. Verfehlt ein Paar die Regel, wird nichts gespeichert.
- **Nicht im Repo (Kai):** Hausprofile, Logos und lizenzpflichtige Schriften liegen nur im
  Daten-Volume. Das Repo hat nur die Funktion und ein neutrales Beispielprofil.
- **Schrift:** Eine lizenzpflichtige Hausschrift liegt nicht als Webfont vor (Kai). Mitgeliefert
  werden Inter und Open Sans (beide SIL OFL), mehr Schriften lädt die App nicht.
- **Organigramm auf Wunsch (Kai):** Karte am Bildschirm per Schalter (Standard an), SVG- und
  PDF-Export per zweitem Schalter (Standard aus, Exporte bleiben neutral). Im PDF gelten die
  hellen Rollen; die Hauptorganisation erhält den Akzent nur ohne Farbschema und ohne eigene
  Dokumentfarbe.
- **Sicherheit:** CSS entsteht nur aus geprüften Hex-Werten und festen Schriftnamen, nie aus
  Profiltexten. `/branding.css` und `/branding/logo` sind ohne Login abrufbar (Anmeldeseite);
  beide enthalten keine Organigramm-Daten. Ein SVG-Logo wird mit `sandbox`-CSP und `nosniff`
  ausgeliefert, damit es auch direkt aufgerufen kein Skript ausführt.

## D-70: W26 — Physik-Ansicht überarbeitet (2026-12-04, Kai: „ja“)

- **Anlass:** Kai mit Screenshot der Physik-Ansicht eines echten Plans: freistehende Einheiten am
  Rand, verklumpte Referate, überlagerte Beschriftungen, Tooltip mit Dokumenttitel.
- **Ursachen:** reine Abstoßung ohne Kraft zur Mitte, Abkühlung um 4 % je Schritt (nach etwa 100
  von 300 Schritten eingefroren), Start vom Kreis ohne Hierarchie, Radius nicht berücksichtigt,
  Beschriftung nach der Flächenmitte ausgerichtet (Radial-Logik), kein `<title>` je Knoten.
- **Entscheidung:** Start aus dem Radial-Baum (deterministisch, ohne Verdrehungen), Federn je
  Teilbaum, Kollision, schwache anisotrope Kraft zur Mitte (breiter als hoch, passend zum
  Kartenfenster), Anbindung als Feder, Abstoßung im Raster (O(n) je Schritt), danach paarweises
  Auflösen von Restüberlappungen. Beschriftung serverseitig platziert (8 Richtungen, erst frei von
  Linien, dann nur frei von Texten und Kreisen, sonst Kürzel), damit SVG, PDF und Karte gleich
  aussehen.
- **Bedienung im Client:** federndes Mitziehen nach Graphabstand (Blätter 0,85, verzweigte 0,4,
  abnehmend), Tastatur `Alt`+Pfeile (WCAG 2.1.1), Hervorhebung der Nachbarn, Zurücksetzen.
  Gezogene Positionen gelten nur in der Sitzung; Exporte bleiben bei der berechneten Anordnung.
  Positionen pro Dokument zu speichern wäre ein eigener Schritt.

## D-71: W27 — eine Kennung = eine aktive Sitzung (2026-12-04, Kai: "ja, setzt das bitte um")

- **Verhalten:** neue erfolgreiche Anmeldung beendet alle bisherigen Sessions derselben Kennung (`create_session` in `app/auth.py` räumt alte Tokens des Users auf); neuere Sitzung gewinnt, Sessions anderer Kennungen bleiben unberührt
- **Unverändert:** Basic Auth für API-Clients (immer parallel), 12 h TTL, MAX_SESSIONS 200 global, Sessions im RAM (Neustart kickt alle), Logout beendet nur die eigene Session
- **Tests:** `tests/test_login.py` — Doppel-Login gleicher Kennung: alter Token → 401, neuer → 200; zweite Kennung bleibt bei erneutem Admin-Login gültig
- **Doku:** `docs/03-sicherheit.md` (Auth-Block), CHANGELOG, STAND.md

## D-72: Python 3.14 als gelieferte Version, CI-Matrix 3.14 + 3.15 (2026-12-06, Kai)

- **Basis-Image** auf `python:3.14-slim`: 3.14 ist seit gut einem Jahr stabil, alle Abhängigkeiten
  haben Wheels dafür. 3.15 ist erst seit wenigen Wochen draußen, dort fehlen eher noch Wheels.
- **CI-Matrix = gelieferte Version plus nächste** (`["3.14", "3.15"]`): 3.14 ist Pflicht, 3.15 die
  Vorwarnung. Der 3.15-Job läuft mit `continue-on-error` und ist kein Pflicht-Check, damit eine
  fehlende Wheel-Version für 3.15 den Merge nicht blockiert, aber sichtbar wird.
- `requires-python`, ruff `target-version` und mypy `python_version` ziehen auf 3.14 nach.
- **pip raus aus dem Runtime-Image:** Das neue Basis-Image bringt pip 26.2.2 mit eigenen,
  verwundbaren Kopien von msgpack, urllib3 und setuptools (Trivy 5 × HIGH, Fix nur über ein
  neueres pip). Die App braucht pip zur Laufzeit nicht; Entfernen statt Ausnahme in `.trivyignore`
  verkleinert zugleich die Angriffsfläche.
- Regel für später: Beim nächsten Wechsel des Basis-Images rückt die Matrix mit
  (gelieferte + nächste), die Pflicht-Checks im Ruleset werden im selben Zug angepasst.

## D-73: W28 — Darstellung anpassen und Querbeziehungen zeigen (2026-12-10, Kai: „Fang mit der Welle Darstellung an“)

Anlass: Fragen aus dem Test einer Kollegin (Kästchen im Baum verschieben, Farbe pro Kästchen,
Matrix-Organisation).

- **Reihenfolge als Angabe in der Quelldatei** (`layout.order` bzw. `orgt:reihenfolge`), nicht
  nur als Ziehen in der Sitzung: nur so gilt sie auch im PDF und für alle, die das Dokument
  öffnen. Einheiten mit Angabe kommen vor solchen ohne, dazwischen gilt die Kürzel-Sortierung.
- **Bearbeiten erzeugt eine neue Version.** Vorschau ohne Speichern, dann ein neues Dokument im
  Verlauf (Entwurf). Das Original bleibt unverändert, damit freigegebene Stände (W8) nicht still
  geändert werden. Die Quelldatei wird gezielt ergänzt statt neu geschrieben (JSON-Baum bzw.
  RDF-Graph), alle anderen Angaben bleiben erhalten. TTL wird dabei neu formatiert.
- **Kontrast vor Farbe:** Die Schrift wählt das Tool (dunkel oder weiß, höherer Kontrast).
  Farben, die mit keiner Schrift 4,5:1 erreichen, lehnen Oberfläche und Server ab.
- **Querbeziehungen gestrichelt mit Muster je Art**, nicht nur in Farbe; Richtung im Baum als
  Pfeil, Name und Richtung im Tooltip und in der Detailansicht. Abschaltbar, Export folgt.
- **Keine volle Matrix in dieser Welle.** Eine Einheit hat genau eine übergeordnete Einheit;
  zweite Unterstellung oder Raster-Ansicht erst mit einem konkreten Beispiel.
- **Nicht eindeutige Ersatz-IDs** (Einheiten ohne `id` in JSON) werden abgelehnt statt geraten.
  Die Ersatz-ID selbst bleibt in dieser Welle unverändert, weil Vergleich und Verlauf davon
  abhängen.
- Nebenbei behoben: Dokumentfarben kamen in der Browser-Karte nie an (CSS schlägt
  `fill`-Attribut), Schrift auf eigener Farbe hatte keinen Kontrast.

## D-74: W29 — Pseudonymisieren einstellbar: Vorlage und Klartext für Leitungsposten (2026-12-10, Kai: „Nun die Welle Pseudonymisieren“)

Anlass: Fragen aus dem Test einer Kollegin („Person 55“ als „pseudonymisiert“; Personen ab
Abteilungsleiterebene nicht pseudonymisieren).

- **Vorlage statt fester Bezeichnung**, mit `{n}` für die laufende Nummer. Das gespeicherte
  Mapping bleibt in der kanonischen Form `Person <n>`; die Vorlage gilt nur für die Ausgabe.
  Dadurch bleiben Nummern bei einem Wechsel der Vorlage gleich, und alte Mappings gelten weiter.
  Personen-URIs bleiben nummeriert, damit Personen im TTL-Graphen auch ohne `{n}` getrennt bleiben.
- **Klartext nur für Leitungsposten und ihre Vertretung**, nicht für alle Personen einer
  Einheit: Auf Leitungsebene stehen oft Persönliche Referent:innen oder Sekretariate, deren
  Namen nicht öffentlich sind. Leitung erkennt das Tool an der Rolle; Stäbe, Beauftragte und
  sonstige Einheiten bleiben außen vor. Ebene wie im Schema „Ebenen“ (D-27), mit kommunaler
  Entsprechung.
- **Einmal Klartext, überall Klartext:** Ein Name, der auf einem freigegebenen Posten erscheint,
  wird auch an anderer Stelle nicht pseudonymisiert; ein Pseudonym daneben würde nichts
  schützen, aber die Zuordnung verfälschen.
- **Standard bleibt „alle pseudonymisieren“.** Die Freigabe ist eine Datenschutzentscheidung
  des Hauses und nur für `admin` einstellbar.

## D-75: W30 — Matrix-Organisation als Raster (2026-12-11, Kai: „Erstmal nur das Raster - später gibt es Aufgaben - Go!“)

Anlass: Frage aus dem Kollegentest nach Matrix-Organisationen; Beispiel einer
Programmorganisation von Kai (Schichten × Streams, Programmbüro seitlich).

- **Eigene Angabe statt zweiter Unterstellung.** Jede Einheit behält genau eine übergeordnete
  Einheit; die Matrix beschreibt nur, welche Einheiten sich als Zeilen und Spalten kreuzen.
  So bleiben Baum, Bericht, Vergleich und Pseudonymisierung unverändert gültig.
- **Raster als eigene Ansicht**, nicht als Querbeziehungen: 4 × 5 Kreuzungen wären 20 Linien.
  Im SVG als ARIA-Tabelle (Spalten- und Zeilenköpfe), damit Screenreader das Raster lesen können.
- **Zellen vorerst leer, im Format reserviert** (`cells` mit `row`, `column`, `label`), damit
  Aufgaben später ohne Formatbruch dazukommen.
- **Ordnung:** Matrix-Reihenfolge aus der Datei; eine manuelle Reihenfolge aus der
  Detailansicht (D-73) hat Vorrang. Im Baum stehen Spalten und Zeilen gruppiert.
- Das Beispiel im Repo ist fiktiv; die Vorlage von Kai bleibt außerhalb des Repos.
- Nachtrag (2026-12-11, Kai: „Ja bitte“): Was beim Einlesen der Matrix wegfällt, wird gemeldet
  (Bericht, Editor-Prüfung, Hinweis unter der Karte) statt still verworfen.

## D-76: W31 — Online-Hilfe im Tool (2026-12-12, Kai: „Das Benutzerhandbuch soll als Onlinehilfe existieren“)

- **Umsetzung:** `/help` (de) + `/help/en` rendern `docs/02-benutzerhandbuch*.md` serverseitig (markdown-it-py, commonmark+tables, raw HTML escaped) aus `app/assets/help/` (Spiegel, weil das Image nur `app/` enthält); Link in der Seitenleiste; Login-Pflicht wie die App, STATIC_HEADERS/CSP greifen global
- **Drift-Schutz:** Test `test_help_spiegel_deckt_docs02_ab` vergleicht Spiegel byte-gleich mit docs/02
- **Tests:** `tests/test_help.py` (303 ohne Session, 200 + Inhalt + CSP mit Session, de/en)

## D-77: W32 — Matrix-Ansicht automatisch bei Matrix-Organisation (2026-12-12, Kai: „Wenn bei Organigramm eine Matrixorganisation ausgewählt wird, bitte automatisch auf die Matrixsicht springen“)

- **Verhalten:** Dokument mit `matrix`-Angabe wird in der Ansicht „Matrix“ geöffnet (Default-Wechsel in `syncMatrixOption`, app.js); ohne Matrix weiter Baum; manuelle Layout-Wahl bleibt beim Dokumentwechsel bestehen
- **Test:** UI-DOM `tests/ui_dom_check.mjs` (Auto-Sprung auf layout=matrix)

## D-78: W33 — Assistent kann Matrix-Organisationen erstellen (2026-12-12, Kai: „Frag beim ersten Schritt des Assistenten nach ob es sich um eine Matrixorganisation handelt und wenn ja, dann passe die Schritte dafür an“)

- **Verhalten:** Schritt 1 fragt „Matrix-Organisation (ja/nein)“; bei „ja“ kommt Schritt 6 „Matrix-Raster“ (Titel, verantwortliche Einheit, Zeilen/Spalten als kommagetrennte Einheiten-Schlüssel; Zellen bleiben reserviert leer wie in D-75). Dokument bekommt `matrix`-Angabe und öffnet dank W32 direkt in der Matrix-Ansicht
- **Server:** `build_wizard_document` baut und prüft die Matrix (unbekannte/doppelte Schlüssel, fehlender Owner → WizardError); JSON+TTL-Roundtrip getestet
- **Bugfix aus W30:** gleiche ID durfte bisher nicht zugleich Zeile und Spalte sein (wurde als „mehrfach“ verworfen); jetzt getrennt pro Liste geprüft
- **Tests:** test_wizard.py +3, test_matrix\*.py angepasst, UI-DOM +2; Handbuch Abschnitt 17 de/en
- **Nachtrag (2026-12-12, Fehlermeldung von Kai):** Raster steht vor „Prüfen und speichern“ (Schritt 5 von 6); die Serverprüfung beim Weiterklicken lässt das Raster weg, bis sein Schritt erreicht ist

## D-79: W34 — Zwei Handbücher: Benutzer und Technik (2026-12-12, Kai: „Ich möchte ein Handbuch haben, das auf der einen Seite den Nutzer unterstützt und eines für einen Techniker der das betreut“)

- **Aufbau:** `02-benutzerhandbuch` (Bedienung, Bilder, keine API- oder Umgebungsdetails) und `05-technikhandbuch` (Installation, Betrieb, Konfiguration, API, Formate), jeweils de + en mit gleichen `## N.`-Nummern. `03-sicherheit`, `04-datenschutz`, `06-architektur` und `08-organisationsmodell` bleiben eigene Nachweise und werden aus dem Technikhandbuch verlinkt. `05-betrieb` und `07-benutzerhandbuch-bilder` entfallen
- **Online-Hilfe:** zeigt nur das Benutzerhandbuch (Wahl Kai). Bilder liegen zusätzlich unter `app/assets/help/bilder` (ins Image wird nur `app/` kopiert) und kommen über `/help/bilder/<name>.png` mit fester Namensprüfung; Verweise auf andere Dokumente zeigen auf das Repository
- **Bilder:** PNG-Bildschirmfotos der echten Oberfläche mit den fiktiven Beispielen (`example.org`), 256 Farben; die alten SVG-Exporte entfallen
- **Drift-Schutz:** Tests prüfen Paarigkeit, Spiegel, Bildkopien und dass jede `ORGT_*`-Einstellung im Technikhandbuch steht

## D-80: W35 — Einzeilige Kopfzeile und vollständige Compose-Datei (2026-12-12, Kai: Go für beide Empfehlungen nach W34)

- **Kopfzeile:** Sie darf weiter umbrechen (WCAG 1.4.10 Reflow bis 320 px). Auf Desktop-Breiten brach sie nur, weil Organigramm-Auswahl (560 px) und Suche (360 px) starr waren. In einer umbrechenden Flex-Zeile wird vor dem Schrumpfen umgebrochen; deshalb bekommen beide eine kleine Grundbreite (`18rem` bzw. `14rem`) und wachsen bis zu ihrem Maximum, Buttons brechen nicht um. Gekürzte Titel enden mit „…“, der volle Titel steht im `title` der Auswahl. Gemessen in Chrome: einzeilig bei 1280 und 1440 px in de und en, bei 1024 px nur noch de zweizeilig, bei 320 px kein Überlauf
- **Compose:** Alle Einstellungen stehen mit dem Standard aus `app/config.py` in `x-orgt-env`; Werte aus dem Tab „Einstellungen“ gewinnen weiterhin (D-38). `foxhole` bleibt unverändert (Release-Ablauf)
- **Tests:** Layout-Regeln als CSS-Test (die Gate-Umgebung hat keinen Browser), Tooltip im UI-DOM-Test, Compose-Abdeckung samt Standardwerten

## D-81: W36 — Matrix-Raster im Assistenten zum Anhaken (2026-12-12, Kai: „ja mach das“ auf den Vorschlag, Zeilen und Spalten per Liste zu wählen)

- **Bedienung:** zwei Gruppen (`fieldset` mit `legend` „Zeilen“ und „Spalten“), je ein Kontrollkästchen pro Einheit in Baum-Reihenfolge, eingerückt nach Tiefe, beschriftet mit Name und Kürzel. Interne Schlüssel (`u1` …) sieht niemand mehr, auch nicht in der Auswahl der verantwortlichen Einheit
- **Daten:** Der Browser schickt `matrix_rows`/`matrix_columns` als Listen in Baum-Reihenfolge; Einheiten, die im Schritt „Einheiten“ entfernt wurden, fallen heraus. Server unverändert (verstand Listen schon, D-78)
- **Prüfung:** leere Liste wird im Schritt gemeldet, Fokus auf dem ersten Häkchen; Anhaken nimmt die Fehlermarkierung weg

## D-82: W37 — Deutsche Oberfläche siezt (2026-12-12, Kai: „ja bitte“ auf die Frage, die Oberfläche einheitlich auf „Sie“ umzustellen)

- **Regel:** Alle deutschen Texte der Oberfläche siezen, wie Benutzer- und Technikhandbuch. Kurze Anweisungen ohne Anrede („Bitte prüfen:“, „Bitte den Träger wählen.“) bleiben erlaubt
- **Umfang:** elf Texte in `i18n.js` und ihre Vorbelegungen in `index.html`; Server-Meldungen enthielten keine Du-Form
- **Absicherung:** `tests/test_anrede.py` (Du-Pronomen und Aufforderungen in Du-Form am Satzanfang)

## D-83: W38 — Aufgaben in Matrix-Zellen (2026-12-13, Kai: „Text und verantwortlicher in die Zelle. Gerne in allen drei pflegen“)

- **Modell:** eine Aufgabe je Zelle, `MatrixCell.label` (Text) und `MatrixCell.responsible` (Name der verantwortlichen Person, Freitext). JSON `matrix.cells[]` mit `row`, `column`, `label`, `responsible`; TTL `orgt:zelle` als Knoten mit `orgt:zeile`, `orgt:spalte`, `rdfs:label`, `orgt:zustaendig` (nicht `orgt:verantwortlich`, das ist die Einheit der Matrix). Doppelte Zellen: erste gilt, Meldung im Bericht
- **Anzeige:** Text bis fünf Zeilen, Person darunter; die Zeile des Rasters wächst mit. Gefüllte Zellen durchgezogen, leere gestrichelt. Zelle ist `role="cell"` mit `tabindex="0"`, Aufgabe und Person im `aria-label`
- **Pflege:** Datei; Assistent (Tabelle im Schritt „Matrix-Raster“, Payload `matrix_cells`); Karte über den Weg aus D-73 (`POST …/darstellung[/vorschau]` mit `changes.cells`, neue Version im Entwurf, ab Rolle editor). Text je Feld höchstens 300 Zeichen
- **Datenschutz:** Verantwortliche zählen als Personen der Pseudonymisierung (D-45/D-74); Aufgabentexte werden auf bekannte Namen geprüft

## D-84: W39 — Geschäftsverteilungsplan im Datenmodell (2026-12-14, Kai: „Punkt 1 und 2 finde ich gut – Code möchte ich keinen übernehmen, aber die Datenstruktur“, „übernimm du die vier Wellen Stück für Stück“)

- **Herkunft:** Datenstruktur Aufgabe → Teilaufgaben aus KIRAS (BMUV-Datenlabor, Apache-2.0). Kein Code übernommen. KIRAS speichert Abteilung und Unterabteilung als Text an jedem Referat und nutzt den Namen als Schlüssel; das übernimmt das Tool bewusst nicht
- **Modell:** `OrgDocument.gvpl` (`Gvpl`: `title`, `as_of`, `tasks`), `Task` (`id`, `unit`, `description`, `subtasks`), `Subtask` (`id`, `description`). `unit` ist eine Einheiten-ID dieses Dokuments; der GVPL ist ein eigener Abschnitt neben dem Organigramm wie die Matrix (D-75), nicht verschachtelt in `Unit`. So bleibt ein Organigramm ohne GVPL unverändert gültig, und der GVPL hat einen eigenen Stand
- **Prüfung beim Einlesen:** Aufgaben ohne Text oder ohne Einheit fallen weg; Aufgaben mit unbekannter Einheit bleiben als **verwaist** erhalten (anders als bei der Matrix), weil Aufgaben nach einer Umorganisation neu zugeordnet und nicht still verloren werden sollen. Fehlende oder doppelte IDs werden ersetzt. Obergrenzen 5000/200/2000 (Eingaben begrenzen, Grundschutz). Meldungen in `gvpl_issues`, angezeigt in Bericht und Editor
- **TTL:** `orgt:Geschaeftsverteilungsplan` mit `orgt:aufgabe`, Aufgaben `orgt:Aufgabe` mit `orgt:einheit`, `orgt:kennung`, `rdfs:label`, `orgt:reihenfolge`, `orgt:teilaufgabe`; verwaiste Aufgaben mit `orgt:einheitKennung` (Literal)
- **Personen:** in dieser Welle keine Bearbeiter oder Vertretungen je Aufgabe; Aufgabentexte werden trotzdem auf bekannte Namen pseudonymisiert
- **Folgewellen:** KIRAS-Export (Ebenen aus der Hierarchie berechnet), KIRAS-Import (immer als neues Dokument), lesender Export über `/api/v1`

## D-85: W40 — Export für KIRAS (2026-12-14, Kai: „Können wir das KIRAS Format nicht als ein weiteres Exportformat anbieten?“, Go nach Merge von #120: „weiter mit welle 2“)

- **Format:** `GVPL` von KIRAS (`name`, `abbreviation`, `last_exported`, `units`), je Einheit `name`, `description`, `directorate_general_name/_description`, `directorate_name/_description`, `tasks` mit `description` und `subtasks`. Kein Code von KIRAS; geprüft wurde nur gegen dessen Datenmodelle, außerhalb des Repos
- **Ebenen:** nächste übergeordnete Einheit, deren **Typ** (bzw. Ebenen-Label) die Ebene Abteilung bzw. Unterabteilung/Referatsgruppe festlegt (`type_rank`, Kommune nach D-54). Die abgeleitete Ebene aus `rank_map` zählt nicht: Stäbe, Projektgruppen, Büros und Einheiten ohne Typ sind keine Abteilung. Die Einheit selbst zählt nur, wenn sie Untereinheiten hat (eine Unterabteilung mit eigenen Aufgaben); sonst nennt sich in der Kommune das Sachgebiet, das denselben Rang wie die Abteilung hat, selbst als Unterabteilung (Advisor W40). Grenze: Abteilungen mit unbekanntem Typ (etwa „Zentralabteilung“) zählen erst, wenn `type_rank` sie kennt oder die Quelle ein Ebenen-Label liefert. Die Namen sind im Export Kopien; das ist hier richtig, weil die Datei ein Schnappschuss ist (D-84)
- **Umfang (geändert durch D-94: jetzt alle Einheiten):** alle Einheiten mit mindestens einer Aufgabe, in der Reihenfolge des Organigramms. Einheiten ohne Aufgaben fehlen, weil KIRAS mit ihnen nichts vergleichen kann; verwaiste Aufgaben fehlen, weil sie keiner Einheit zugeordnet sind (der Bericht meldet sie, D-84)
- **Eigenheiten von KIRAS:** Eine leere Teilaufgaben-Liste liest KIRAS als „keine Texte“ und verliert die Aufgabe; deshalb `subtasks: null`. KIRAS ordnet über den Namen zu; gleichnamige Einheiten bekommen alle einen Zusatz, das Kürzel, wenn es unter ihnen eindeutig ist, sonst die ID; trifft ein Zusatz einen vorhandenen Namen, weicht er auf die ID (notfalls mit Zähler) aus. KIRAS nutzt das Kürzel als Dateiname und im URL-Pfad, deshalb wird „/“ durch „-“ ersetzt. Nicht abgefangen, nur dokumentiert: KIRAS zwischenspeichert je Kürzel und `last_exported`, ein zweiter Export am selben Tag wirkt dort erst nach Löschen des Zwischenspeichers; Texte mit „des Referats“ verwirft KIRAS. `last_exported` bleibt ein ISO-Datum (Entscheidung über einen Zeitstempel bei Kai)
- **Nur Export:** kein Speicherformat für Assistent, PDF-Import oder Pseudonymisierung. Mit `pseudo=1` gilt der Export wie die übrigen Exporte für das pseudonymisierte Modell

## D-86: W41 — Import aus KIRAS, Zeitstempel im Export (2026-12-14, Kai: „Zeitstempel einsetzen und go für Welle 3“)

- **Erkennung:** JSON ohne `organisations`, mit `units` und `abbreviation` oder `last_exported`. Alles andere bleibt wie bisher (Organigramm-JSON oder Parse-Fehler). `units` ohne Liste ist ein Parse-Fehler
- **Immer neues Dokument:** Der Upload speichert das Ergebnis als Organigramm-JSON (`<name>.json`), nicht die KIRAS-Datei. So arbeiten Editor, „Darstellung anpassen“ (D-73), Export und Pseudonymisierung ohne Sonderfall. Ein Abgleich mit einem bestehenden Organigramm (umbenannt oder neu?) kommt erst später mit einer Vorschau zum Bestätigen; über Namen allein lässt er sich nicht sicher machen (D-84)
- **Aufbau:** Wurzel aus `name`/`abbreviation` (Typ „Organisation“), Abteilung je `directorate_general_name`, Unterabteilung je Paar aus Abteilung und `directorate_name`, Referat je Einheit; neue IDs `k-a<n>`, `k-u<n>`, `k-r<n>`. Beschreibungen in `purpose`, die erste nicht leere zählt. Trägt eine Einheit den Namen ihrer Unterabteilung, Abteilung oder der Wurzel, hängen ihre Aufgaben dort: So schreibt der Export (D-85) die eigenen Aufgaben einer Ebene, und der Rundlauf Organigramm → KIRAS → Organigramm erhält Einheiten mit Aufgaben, Ebenen und Aufgaben
- **Hinweise statt still verwerfen:** falsche Typen, fehlende Namen, doppelte Einheiten und die GVPL-Prüfung (D-84) landen in `gvpl_issues`. Weil das gespeicherte JSON neu eingelesen wird, gibt der Upload sie als `kiras.notes` zurück und schreibt sie in `document.note`; die Oberfläche zeigt höchstens fünf
- **Zeitstempel (ändert D-85):** `last_exported` = UTC-Zeitstempel `%Y-%m-%dT%H%M%SZ` (ISO 8601, Zeit im Basisformat). KIRAS legt je Kürzel und `last_exported` einen Zwischenspeicher an; mit dem Datum wurde ein zweiter Export am selben Tag ignoriert. Doppelpunkte fehlen, weil KIRAS den Wert in einen Dateinamen schreibt
- **Nacharbeit Advisor (ändert D-85):** Im Export zählt eine Einheit vom Typ Abteilung bzw. Unterabteilung auch ohne Untereinheiten als ihre eigene Ebene, nur ein kommunales Sachgebiet nicht; sonst ging beim Rundlauf eine Ebene verloren, wenn darunter keine Aufgaben stehen. `name` im Export ist der Name der Hauptorganisation statt des Dokumenttitels, damit die eigenen Aufgaben der Wurzel beim Import wieder an der Wurzel hängen. Textfelder mit falschem Typ, abweichende Beschreibungen derselben Ebene und Aufgaben, die mit Teilaufgaben wegfallen, werden gemeldet. Die Beschreibung einer Einheit, die ihrer Ebene entspricht, geht an die Ebene
- **Bericht:** Nach dem Speichern kennt der Bericht die Hinweise nicht mehr (das JSON wird neu eingelesen); sie stehen in der Upload-Meldung, in `kiras.notes` und in `document.note` (höchstens 20, je 200 Zeichen, mit Gesamtzahl)
- **Dateiname:** ohne Pfad, ohne `.json`/`.kiras` (Groß- und Kleinschreibung egal), Umlaute bleiben; leer wird zu `kiras.json`. Abgelegt wird ohnehin unter einem Hash-Namen

## D-87: W42 — Geschäftsverteilungsplan lesend über die API (2026-12-14, Kai: „122 ist gemerged. Go“; vierte und letzte Welle der GVPL-Kampagne)

- **Endpunkt:** `GET /documents/{uuid}/gvpl` in v0 und in der v1-Allowlist (D-40/D-64: v1 lesend, jeder Pfad einzeln aufgenommen). Kein neuer Schreibzugriff; Aufgaben werden weiter über Datei, Upload oder KIRAS-Import gepflegt
- **Antwort:** Aufgaben mit `unit` (ID) und den bei jeder Abfrage aufgelösten `unit_name` und `unit_path`. So bleibt der Verweis über die ID (D-84) der gespeicherte Stand, und andere Systeme sehen trotzdem lesbare Namen ohne eigenen Abgleich. Verwaiste Aufgaben bleiben drin (`orphan: true`, ohne Namen), wie im Bericht
- **Filter `unit`:** nur die eigenen Aufgaben der Einheit, nicht die ihrer Untereinheiten; das ist eindeutig und lässt sich mit `unit_path` clientseitig erweitern. Unbekannte Einheit: 404 wie bei `reachability`. `issues` nur ohne Filter, weil die Hinweise das ganze Dokument betreffen
- **Datenschutz:** `pseudo=1` wie bei Export und Datei; ohne Personen je Aufgabe (D-84) betrifft das Namen in Aufgabentexten und in den Hinweisen, die Aufgabentexte zitieren. Die Pseudonymisierung ersetzt Namen deshalb jetzt auch in `gvpl_issues` und `matrix_issues` (gilt ebenso für den Bericht)
- **Abgrenzung:** Der KIRAS-Export ist unter v1 schon seit W40 erreichbar (`/export` steht in der Allowlist, D-66); er bleibt das Austauschformat für KIRAS, `…/gvpl` die Abfrage für alle übrigen Systeme
- **Nacharbeit Advisor:** Pfade entstehen per Durchlauf durch den Baum (erste Fundstelle wie `doc.find`), nicht über `parent_map`: Bei doppelten Einheiten-IDs gab es sonst falsche Pfade oder eine Endlosschleife (für jeden mit Upload-Recht auslösbar). Die GVPL-Meldung „Aufgabe n nennt keine Einheit“ zitiert keinen Aufgabentext mehr, weil ein abgeschnittener Name nicht pseudonymisiert werden kann. `issues` nur ohne Filter ist per Test gepinnt

## D-88: W43 — Fix Download-Namen und Hänger bei doppelten IDs (2026-12-14, Kai: „Der csv Fehler wird ein fix“, „Hänger mit aufnehmen. Go“)

- **Download-Namen:** eine Funktion `content_disposition` für alle fünf Download-Endpunkte (Datei, Export für JSON, TTL und KIRAS, SVG, PDF, Kennzahlen als CSV) statt fünf Format-Strings. `filename` als ASCII-Ersatz für alte Programme (Umlaute ohne Punkte, Gedanken- und Geviertstrich als „-“, alles übrige „_“), `filename*=UTF-8''…` mit dem vollen Namen (RFC 5987/6266). Steuerzeichen fallen weg (keine Kopf-Injektion), Anführungszeichen und Backslash werden „_“. Gefunden vom Advisor in W41 an `metrics.csv`; dieselbe Ursache hatten Datei, Export, SVG und PDF
- **Doppelte IDs:** Die Ursache lag in `OrgDocument.parent_map`, nicht in den einzelnen Schleifen: Bei doppelten IDs konnte die Abbildung einen Zyklus enthalten (Kind mit der ID der Wurzel; zwei Zweige mit vertauschten IDs). Jetzt bekommt nur die erste Fundstelle einer ID in Baumreihenfolge einen Eintrag, Wurzeln eingeschlossen (wie `find`). Jede ID zeigt damit auf eine ID, deren erste Fundstelle früher liegt, und die Abbildung kann keinen Zyklus enthalten; der Aufwand bleibt linear (eine erste Fassung mit Zyklusprüfung je Eintrag war quadratisch in der Tiefe und ordnete eine später wiederholte Wurzel-ID falsch zu, Advisor W43). Damit sind alle Nutzer sicher (Suche, Erreichbarkeit, KIRAS-Export, Layout, Vergleich, PDF-Import). Die Suche bildet Pfade zusätzlich per Durchlauf durch den Baum, damit gleiche IDs ihren eigenen Pfad behalten (wie `…/gvpl`, D-87). Gefunden vom Advisor in W42

## D-89: W44 — Fix TTL-Export bei doppelten IDs (2026-12-15, Kai: „den ttl fix machen“)

- **Fehler:** `to_ttl` bildete das Subjekt einer Einheit aus `_slug(id)` und warf bei einem zweiten gleichen Subjekt `ValueError("ID doppelt")`; die API antwortete mit 500. Betroffen waren doppelte IDs (erlaubt, der Bericht warnt) und verschiedene IDs mit gleichem Kurznamen. Gefunden vom Advisor in W43
- **Lösung: eindeutige Subjekte statt Ablehnung.** Ein 400 hätte einen Export verweigert, den JSON ohne Weiteres liefert. Erster Durchlauf: Die erste Fundstelle jeder ID bekommt `einheit/<slug>`, sofern der Kurzname frei ist. Zweiter Durchlauf: Wiederholungen und Kurznamen-Kollisionen bekommen `<slug>-2`, `-3` … Weil die ersten Fundstellen vorher reserviert sind, trifft ein Zusatz nie eine echte ID (eine Einheit mit der ID `x-2` behält ihr Subjekt)
- **Verweise:** Beziehungen, Matrix und GVPL zeigen auf die erste Fundstelle, wie `find` und `parent_map` (D-88)
- **Laufzeit:** Der Zähler je Kurzname wird gemerkt, damit viele Wiederholungen derselben ID linear bleiben (20 000 gleiche IDs: vorher 18 s, Hebel für jeden mit Upload-Recht)
- **Folge beim Einlesen:** Die IDs im TTL sind eindeutig; die Wiederholung heißt danach `x-2`. Das ist eine Reparatur, keine Datenänderung an Namen oder Struktur (Rundlauf per Test geprüft)

## D-90: W45 — Geschäftsverteilungsplan bearbeiten, Server (2026-12-15, Kai: „zwei Wellen!“, „Bearbeiter und Admins!“, „Go!“)

- **Zwei Wellen:** erst der Speicherweg auf dem Server (diese Welle), dann die Oberfläche unter „Erstellen“ mit Sprung aus der Detailansicht (nächste Welle). So lässt sich der Server vollständig über Tests abnehmen, bevor die Oberfläche darauf aufsetzt
- **Wie „Darstellung anpassen“ (D-73):** Vorschau ohne Speichern, Speichern als neues Dokument im Status Entwurf (`<name>-gvpl.<ext>`, Titel mit Zusatz „(Geschäftsverteilungsplan bearbeitet)“, nicht doppelt). Das Original bleibt, damit freigegebene Stände nicht still geändert werden; die Freigabe läuft wie gewohnt
- **Ganzer GVPL im Body:** `{"gvpl": {"title", "asOf", "tasks"}}`, nicht einzelne Änderungen. Das hält die Oberfläche einfach (sie hält den ganzen Plan) und den Server eindeutig. Fehlende IDs vergibt das Tool wie beim Einlesen (D-84)
- **Strenger als beim Einlesen:** Beim Einlesen wird korrigiert und gemeldet, damit eine Datei nicht scheitert (D-84). Eine Bearbeitung kommt aus der eigenen Oberfläche; dort ist ein Fehler ein Fehler und wird mit 400 abgelehnt, statt Texte still zu kürzen oder Aufgaben zu verwerfen. Neue Aufgaben brauchen eine Einheit, die es gibt; eine schon verwaiste Aufgabe darf mit derselben ID bleiben, damit Speichern nichts verliert
- **Gezielt in die Quelldatei:** JSON: nur der Block `gvpl` (gleiches Format wie der Export, gemeinsame Funktion `gvpl_to_json`). TTL: Die bisherigen GVPL-Knoten werden so gesammelt, wie der Parser sie liest – ab dem Plan (per Typ) über `aufgabe`/`teilaufgabe`, auch ohne Typ, dazu Blank Nodes darunter –, samt Verweisen darauf entfernt und neu geschrieben; der Plan behält seinen Ort. **Nie gesammelt** werden Strukturknoten (Einheit, Organisation, Posten, Organogramm, Typen wie im Parser): Eine erste Fassung folgte sonst über `orgt:einheit` bis in eine Einheit als Blank Node und löschte sie. Andere Zusatztypen schützen dagegen nicht, sonst bliebe der Text einer Aufgabe mit z. B. `skos:Concept` stehen (beides Advisor W45). Alles andere bleibt; TTL wird dabei wie in D-73 neu formatiert. Grenze: Einheiten als Blank Node haben keine feste ID, Aufgaben an ihnen lassen sich daher nicht bearbeiten (400, nichts geht verloren)
- **Rechte:** ab Bearbeiter (Kai), wie Upload und Darstellung. Nur JSON und TTL (PDF-Quellen: 409, erst als JSON exportieren). `/api/v1` bleibt lesend (D-87)
- **Nebenbei behoben:** `_finish_gvpl` zählte doppelte Einheiten-IDs mit `list.count` je ID (quadratisch, 20 000 Einheiten mit einer doppelten ID: 2,8 s je Upload, seit W39). Jetzt `Counter`, linear; Laufzeittest in `tests/test_gvpl.py`
- **Nacharbeit Advisor:** TTL-Sammlung wie oben, damit gelöschter Text aus fremden Dateien nicht stehen bleibt. Weil TTL je Teilaufgabe rund zehnmal größer wird als der Body, wird die fertige Datei gegen das Upload-Limit geprüft (413), dazu höchstens 20 000 Einträge gesamt und IDs bis 200 Zeichen ohne Steuerzeichen; die Arbeit läuft im Threadpool statt in der Event-Loop. Die Vorschau meldet die Hinweise des neu eingelesenen Stands. Nebenbei linear gemacht: `_finish_matrix` (doppelte IDs) und die Vergabe fehlender IDs in `_gvpl_unique` (Zähler je Präfix; Test zählt Nachschläge statt Sekunden)

## D-91: W46 — Geschäftsverteilungsplan bearbeiten, Oberfläche (2026-12-15, Kai: „Sprung in die Detailsicht“, „Bearbeiter und Admins!“, „merge ist durch - Go!“)

- **Ort:** dritter Weg unter **Erstellen** neben „Aus PDF“ und „Mit dem Assistenten“ (Kai, 2026-12-02: Erstellen bündelt die Wege) plus Sprung aus der Detailansicht einer Einheit. Antwort von Kai „Sprung in die Detailsicht“ so gelesen: Bearbeiten unter Erstellen, erreichbar aus der Detailansicht
- **Ganzer Plan im Browser:** Die Oberfläche hält den vollständigen GVPL und schickt ihn beim Prüfen und Speichern komplett an den Server (D-90). IDs bleiben, wie sie geladen wurden; neue Aufgaben gehen ohne ID, der Server vergibt sie. Einheiten wie bei `find` nach erster Fundstelle (D-88)
- **Bedienung ohne Ziehen:** Sortieren über Knöpfe „Nach oben/Nach unten“ statt Drag & Drop, damit es per Tastatur und Screenreader geht; der Fokus bleibt auf dem Knopf, solange er bedienbar ist, sonst im Feld der Aufgabe. Löschen fragt im Knopf selbst nach („Wirklich löschen?“), wie „Neu beginnen“ im Assistenten, statt mit einem Browser-Dialog
- **Schutz vor Verlust:** Solange Änderungen nicht gespeichert sind, ist die Auswahl des Organigramms gesperrt; „Änderungen verwerfen“ lädt den gespeicherten Stand. Fehler vom Server erscheinen als Meldung, die Eingaben bleiben
- **Rechte und Formate wie D-90:** Bearbeiter und Admins, nur JSON und TTL; sonst ein Hinweis statt des Editors. Leser sehen die Aufgaben weiter in der Detailansicht
- **Nacharbeit Advisor:** Fehler lassen sich zuordnen (WCAG 3.3.1): Leere Texte findet schon der Browser. Meldungen des Servers mit globalem Index („Aufgabe 3“, D-90) werden auf Einheit und Nummer in der Einheit umgerechnet, der Fokus springt ins Feld. Ein Sprung aus einem anderen Organigramm verwirft keine ungespeicherte Arbeit. Er lädt das Dokument genau einmal (vorher zweimal, mit möglichem Wettlauf). Verschobene oder zugeordnete Aufgaben stehen hinter der letzten Aufgabe ihrer Zieleinheit. Der scharfe Löschknopf ändert auch seinen zugänglichen Namen, und nur ein Knopf ist gleichzeitig scharf. Ohne JSON- oder TTL-Dokument erklärt ein Hinweis den leeren Editor. Er weicht dem Editor, sobald ein Dokument da ist. Nach einem Sprachwechsel wird der Editor neu gezeichnet

## D-92: Versionierung nach SemVer (2026-12-12, Kai: „neue Features -> 1.2.0 statt 1.1.5?“)

- **Regel:** Semantic Versioning. MAJOR bei bruchfester Aenderung, MINOR bei neuen rueckwaertskompatiblen Features, PATCH bei Fixes/Doku. Bisherige Praxis (Patch pro Workpackage) wird damit abgelöst
- **Anwendung:** v1.1.5 -> v1.2.0, weil W39-W46 neue Features (GVPL, KIRAS) bringen; release.yml pusht weiterhin semver-pattern Tags

## D-93: Offene Punkte nur in STAND.md (2026-12-15, Kai: „Treemap Layout? CSV Export? Das haben wir doch schon alles“)

- **Anlass:** Abschnitt 5 von `HANDOVER.md` (wird in jede Sitzung geladen) war seit 2026-11-28 nicht gepflegt und führte erledigte Wellen (W4–W8, Treemap) als offen; der Agent hat sie Kai deshalb als nächste Wellen vorgeschlagen
- **Regel:** Offene Punkte, laufende Welle und Wellen-Log stehen nur in `docs/produktionsreife/STAND.md`, Entscheidungen nur in `docs/entscheidungen.md`. `HANDOVER.md` verweist darauf und führt keine eigenen Listen. Vor einem Vorschlag für die nächste Welle wird `STAND.md` gelesen

## D-94: KIRAS-Export mit allen Einheiten (2026-12-15, Kai: „Der Kiras Export ist nicht vollständig“, „Ja!“)

- **Anlass:** Ohne Geschäftsverteilungsplan enthielt die KIRAS-Datei nur den Kopf (`units: []`), mit Plan nur die Einheiten mit Aufgaben (D-85, „Umfang“). Für Kai war die Datei damit unvollständig gegenüber dem JSON-Export
- **Regel (ändert D-85, „Umfang“):** Der Export schreibt alle Einheiten in der Reihenfolge des Organigramms mit berechneter Abteilung und Unterabteilung. Einheiten ohne Aufgaben bekommen `tasks: null`, nie `[]`: Im KIRAS-Datenmodell ist `tasks` optional und Einheiten mit `null` werden beim Abgleich übersprungen, eine leere Liste ergäbe dort ein leeres Array in der Ähnlichkeitsrechnung (geprüft am Datenmodell, außerhalb des Repos). Verwaiste Aufgaben fehlen weiter
- **Namen (Advisor):** Zusätze für gleichnamige Einheiten nur unter Einheiten mit Aufgaben; Einheiten ohne Aufgaben behalten ihren Namen (KIRAS lässt sie aus, gleiche Namen stören dort nicht). Ein Zusatz trifft weiter nie einen echten Namen, auch nicht den einer Einheit ohne Aufgaben. Sonst bekäme ein Referat mit Aufgaben einen neuen Namen, nur weil seine Abteilung gleich heißt, und Abteilung bzw. Wurzel entstünden beim Import doppelt
- **Rundlauf:** Der Import (D-86) liest `tasks: null` schon; Organigramm → KIRAS → Organigramm erhält jetzt alle Einheiten mit Abteilung, Unterabteilung und Aufgaben, die Reihenfolge ordnet der Import nach Ebenen neu (KIRAS ordnet über den Namen zu). Einheiten ohne Abteilung (Leitung, Stäbe, weitere Organisationen) kommen als Referat unter der Wurzel zurück, gleichnamige Abteilungen verschiedener Organisationen werden zusammengelegt. Ein Referat, das wie seine Abteilung oder die Wurzel heißt, geht wie bisher (D-86) in dieser Ebene auf
- **Grenze bleibt:** Das KIRAS-Format kennt nur Einheiten mit Abteilung und Unterabteilung, keine Posten, Personen, Beziehungen, Leitungsebenen oder tiefere Hierarchie. Eine Datei ganz ohne Aufgaben ist gültig, aber KIRAS kann damit nicht abgleichen (Hinweis im Export-Menü)
- **Nachtrag (Kai, 2026-12-15, „Ja die sollen alle rein“):** Weitere Organisationen neben der Hauptorganisation bleiben im KIRAS-Export

## D-95: Doku der Dateiformate, Beispiele per Test geprüft (2026-12-15, Kai: „Kannst Du in der Dokumentation mehr Informationen zum Aufbau der Dateiformate darstellen?“)

- **Inhalt:** `docs/09-dateiformate.md` zeigt Gerüst, Felder und ein durchgehendes Beispiel für JSON, TTL und KIRAS, eine Zuordnungstabelle und die Verluste beim Wechsel. `08-organisationsmodell.md` bleibt die Referenz für optionale Zusatzfelder und verweist darauf
- **Prüfung:** `tests/test_dateiformate_doku.py` liest die Codeblöcke der Seite: Das JSON-Beispiel muss sich einlesen lassen und gleich dem JSON-Export sein; die Verluste aus Abschnitt 7 und die IDs aus 5.4 sind ebenfalls geprüft, das TTL-Beispiel muss zum TTL-Export isomorph sein, das KIRAS-Beispiel gleich dem KIRAS-Export (fester Zeitstempel). So veraltet die Seite nicht unbemerkt
- **Nur Deutsch:** wie `08-organisationsmodell.md`; die englischen Handbücher verlinken mit „(de)“

## D-96: Externe Organisationen an Beziehungen im Export (2026-12-15, Kai: „Ja bitte fixen“)

- **Anlass:** Beim Review der Doku zu den Dateiformaten (D-95) fiel auf: Der JSON-Export ließ `fromLabel`/`toLabel` weg, der TTL-Export ließ Beziehungen, deren eine Seite keine Einheit des Dokuments ist, ganz weg. Betroffen war etwa die Rechtsaufsicht durch den Kreis in `examples/kommune-beispiel.json`
- **JSON:** `fromLabel`/`toLabel` werden geschrieben, wenn ein Name da ist
- **TTL:** Jede Seite außerhalb des Dokuments wird eine Ressource `extern/<kurzname>` mit `rdfs:label`, ohne Klasse (sonst läse der Parser sie als Einheit). Der Kurzname folgt `_slug` (D-89) und trifft weder eine Einheit noch eine andere externe ID, denn eingelesen wird die ID über den lokalen Namen (`D1` neben der Einheit `d1` wird `d1-2`). Der Parser liest solche Ressourcen schon als Organisation außerhalb (D-54)
- **Kurznamen (Advisor):** zwei Durchläufe wie bei den Einheiten (D-89): Eine externe ID, die schon ein freier Kurzname ist, behält ihn; die übrigen bekommen einen Zusatz. Die Vergabe hängt so nicht von der Reihenfolge ab
- **Grenze:** Eine externe Organisation ohne Namen liest der TTL-Parser mit ihrer ID als Namen; die Beziehung bleibt erhalten, aber eine falsche ID (Tippfehler) meldet der Bericht nach dem Weg über TTL nicht mehr als unbekannt. Hat dieselbe externe ID verschiedene Namen, behält TTL den ersten, JSON alle. Ob der Parser unbenannte externe Ressourcen künftig ohne Namen lesen soll (dann wieder mit Warnung, auch bei TTL von Dritten), entscheidet Kai
- **Nachtrag (Kai, 2026-12-15, „Lass es so“):** Der TTL-Parser liest unbenannte externe Organisationen weiter mit ihrer ID als Namen; keine Parser-Änderung. Damit ist die offene Frage oben entschieden

## D-97: W51 — Organigramm und Bericht als Text: Wiki-Text und Markdown (2026-12-18, Kai: „Beides“, Ziel BlueSpice, „Go!“)

- **Formate:** Wiki-Text (MediaWiki-Syntax, `.wiki`, `text/plain`) als Hauptformat für BlueSpice, das MediaWiki-basierte Wiki des Bundes (Zuschlag ITZBund 2026), und Markdown (CommonMark mit Tabellen, `.md`, `text/markdown`) für andere Werkzeuge. BlueSpice versteht Markdown nur über Zusätze; eingefügtes Markdown bliebe Rohtext. Beide entstehen aus denselben Bausteinen (`app/textexport.py`), damit sie inhaltlich gleich bleiben
- **Inhalt Organigramm:** Titel, Version, Freigabestatus, Ersteller, Notiz; Gliederung als verschachtelte Liste (Name fett, Kürzel, Typ; Posten eine Stufe tiefer mit Rolle, Person, abweichendem Status, Vertretung); Beziehungen; Matrix als Tabelle (Zeilen als Zeilenköpfe, Zellen mit Aufgabe und Verantwortlichen, D-83); Geschäftsverteilungsplan je Einheit in Baum-Reihenfolge (D-84). Zweck, Kontakt, Anschrift und Bemerkungen nur mit `details=1` (Kai: „nur auf Wunsch“). Farben und Anordnung bleiben PDF/SVG vorbehalten
- **Inhalt Bericht:** Kennzahlen als Tabelle aus derselben Quelle wie die CSV (`metrics_rows`, CSV unverändert), Befunde nach Warnungen und Hinweisen mit Einheit und Kürzel
- **Maskierung:** Wiki: `& < > [ ] { } | ! ' ~ =` als Zeichenreferenz, `__` (Zauberwörter), `:` direkt vor Text (freie Links wie `http://`, `mailto:`) und Zeichen am Zeilenanfang (`* # : ; -` und Leerzeichen); „Version: 1“ bleibt lesbar. Markdown: Backslash vor Satzzeichen mit Markup-Wirkung sowie Aufzählungszeichen am Anfang. Tests prüfen mit echten Parsern (mwparserfromhell, markdown-it), dass feindliche Namen keine Links, Vorlagen, Signaturen, HTML oder Tabellen erzeugen
- **Datenschutz:** `pseudo=1` pseudonymisiert Organigramm und Bericht wie die übrigen Exporte (auch Verantwortliche in Matrix-Zellen und Aufgabentexte im GVPL)
- **Grenzen:** nur Export, kein Einlesen; keine MediaWiki-XML-Datei für den Seitenimport (bräuchte Administratorrechte im Wiki); in einer echten BlueSpice-Instanz noch nicht ausprobiert

## D-98: Mandantenfähigkeit, Konzept (2026-12-18, Kai: „Beides sollte möglich sein“, „Ein besonderes Augenmerk wird die Trennung zwischen den Mandanten sein“, „go!“)

- **Anlass:** Betrieb bei einem IT-Dienstleister für viele Behörden (Bund 192, Kommunen über 11.000) neben dem Selbstbetrieb. Eine übergreifende Sicht über Behörden ist nicht nötig
- **Entscheidung:** Mandantenfähigkeit in der App mit drei Betriebsformen aus einem Image: A Selbstbetrieb (Standard, wie heute), B viele Mandanten je Container, C eigener Container bei höherem Schutzbedarf. Trennung über Verzeichnis und Datenbank je Mandant, keine gemeinsame Tabelle mit Mandantenspalte; Mandant aus der Adresse, einmal je Anfrage
- **Verwaltung:** Behördenadministrator in der Weboberfläche, Betreiber nur per Kommandozeile ohne Zugriff auf Inhalte; eine Betreiber-Oberfläche wäre eine eigene Entscheidung
- **Anmeldung:** OpenID Connect als Hauptweg, LDAP als Zusatz für den Selbstbetrieb, lokale Konten als Notfallzugang, jeweils an den Mandanten gebunden
- **Nachweise:** Isolationstests über alle Endpunkte in der CI, Guard-Tests, Bedrohungsmodell, Zuordnung zu den Prüfgrundlagen in `docs/10-mandantenfaehigkeit.md`
- **Umfang dieser Welle:** nur das Konzept, kein Code. Umsetzung in fünf weiteren Schritten, jeweils nach Go
- **Nachtrag (2026-12-18, Kai zu den offenen Fragen):** Anmeldung lokal, per OpenID Connect, OAuth 2.0, SAML und AD/LDAP, ohne Rangfolge; Bürgerkonten wie BundID und DeutschlandID bleiben außen vor. Kein Schlüssel je Mandant außerhalb des Betreibers, erst auf Wunsch einer Behörde. Prüfgrundlage Grundschutz++, C5 als Ergänzung, Edition 2023 als Rückfall. Restrisiken trägt jede Behörde selbst, ihre Leitung akzeptiert sie förmlich und dokumentiert; der Dienstleister legt seine Verantwortungsabgrenzung offen und nimmt seine eigenen Restrisiken getrennt an

## D-99: W53 — Mandantenfähigkeit, Kern (2026-12-18, Kai: „Go für den nächsten Schritt“)

- **Umfang:** Schritt 2 aus `docs/10-mandantenfaehigkeit.md`. Neue Einstellung `ORGT_MANDANTEN_MODUS` (`einzeln` Standard, `mehrere`); Modul `app/mandanten.py` mit Register `mandanten.json`, Verzeichnis `mandanten/<kennung>/` je Mandant, Middleware, die den Mandanten einmal je Anfrage aus dem `Host`-Header ermittelt
- **Zugriff:** `get_settings(request)` und `get_conn(request)` liefern Einstellungen und Datenbank des Mandanten; `app.state.settings` und `app.state.conn` gibt es nicht mehr (Guard-Test). Ohne Mandant scheitert eine Anfrage
- **Strenger als das Konzept:** `X-Forwarded-Host` zählt gar nicht, der Proxy muss den `Host` weitergeben; mehrere `Host`-Header ergeben 404
- **Vorgezogen aus Schritt 3**, weil die Trennung sonst nicht hielte: Sitzungen tragen die Kennung des Mandanten; „eine Sitzung je Kennung“ (D-71) gilt nur im eigenen Mandanten; Drosselung je Mandant; der Env-Admin gilt im Modus `mehrere` nirgends; der Modus startet nicht ohne Anmeldung
- **Kommandozeile:** `python -m app mandant liste|anlegen|uebernehmen|sperren|entsperren`; das Startpasswort steht nur in der Datei im Mandantenverzeichnis
- **Nachweis:** `tests/test_mandanten.py`, darunter ein Test über alle Routen mit Dokumentkennung (aus der Routenliste ermittelt, auch `/api/v1`). Gegenprobe: ohne Bindung der Sitzung an den Mandanten oder mit falscher Zuordnung der Adresse scheitern die Tests
- **Offen (Schritt 3 ff.):** Betreiber- und Nutzungsprotokoll, Cookie-Präfix `__Host-`, Löschen eines Mandanten, Limits je Mandant, Anmeldedienste

## D-100: W54 — Mandantenfähigkeit, Konten und Protokolle (2026-12-18, Kai: „go“)

- **Umfang:** Schritt 3 aus `docs/10-mandantenfaehigkeit.md`
- **Einmal-Link statt Startpasswort-Datei:** `mandant anlegen` legt den ersten Administrator ohne Passwort an und gibt `https://<adresse>/einrichten#<schluessel>` aus. Gespeichert ist nur der SHA-256 des Schlüssels in `einrichtung.json` (0600), gültig 72 Stunden, einmal nutzbar, ein Link je Mandant (`einladen` ersetzt ihn). Der Schlüssel steht im Fragment, geht also nicht in Server- oder Proxy-Logs; die Seite entfernt ihn aus der Adresszeile. Passwort beim Einrichten mindestens 12 Zeichen. Einlösen gedrosselt wie die Anmeldung, Vergleich in konstanter Zeit
- **Betreiberprotokoll** im Datenverzeichnis, **Nutzungsprotokoll** je Mandant in Monatsdateien, beide als JSON Lines mit Hash-Kette. Das Nutzungsprotokoll erfasst Anmeldungen (Kennung, IP; unbekannte Namen als „(unbekannt)“), Abmeldungen, Einrichtung und jede erfolgreiche schreibende Anfrage (Methode, Pfad, Status, Kennung), generisch per Middleware, damit neue Endpunkte nicht vergessen werden; Prüfen und Vorschauen ausgenommen. Aufbewahrung wie die Stände. Gilt auch im Modus `einzeln`
- **Kommandozeile:** zusätzlich `einladen`, `adressen`, `loeschen --bestaetigen <kennung>` (nur gesperrte Mandanten), `protokoll [--pruefen]`; Verwaltungsbefehle nur im Modus `mehrere`
- **Cookie:** bei HTTPS `__Host-orgtool_session`, unter HTTPS zählt nur dieses
- **Laufzeit:** Gesperrte oder gelöschte Mandanten schließen ihre Datenbankverbindung beim nächsten Abgleich des Registers; der Abgleich erkennt Änderungen an Zeitstempel und Inode
- **Grenze:** Die Hash-Kette erkennt Änderungen einzelner Zeilen, nicht das Neuschreiben der ganzen Datei

## D-101: W55 — Mandantenfähigkeit, Limits und Sicherung (2026-12-18, Kai: „merge ist durch - go“)

- **Umfang:** Schritt 4 aus `docs/10-mandantenfaehigkeit.md`
- **Limits** im Register je Mandant und als `standard_limits`: `max_documents`, `max_upload_mb` (Obergrenze dessen, was die Behörde einstellt; gekappt wird beim Lesen, ein angehobenes Limit macht den gespeicherten Wert wieder wirksam), `speicher_mb` (alle Dateien des Mandanten; Upload meldet „Speicher voll“, sonst HTTP 507), `anfragen_pro_minute` (alle Benutzer zusammen, nur `/api/`, festes Minutenfenster je Prozess, HTTP 429 mit `Retry-After`). `GET /api/settings` liefert `obergrenzen`; die Oberfläche begrenzt die Felder und zeigt einen Hinweis
- **Sicherung** `mandant sicherung <kennung> --ziel` im laufenden Betrieb: Schnappschuss (Datenbank über die Backup-API von SQLite), `manifest.json` mit Kennung und SHA-256 je Datei, Archiv `0600`, nie ins Datenverzeichnis, nie überschreiben
- **Wiederherstellung** nur in denselben, gesperrten Mandanten; Pfade, Dateitypen und Prüfsummen werden vor dem Austausch des Verzeichnisses geprüft. Danach steigt `generation` im Register
- **Fehler gefunden und behoben:** Wurde ein Mandant gelöscht und mit derselben Kennung neu angelegt, ohne dass dazwischen eine Anfrage kam, nutzte ein laufender Prozess die alte, geöffnete Datenbank weiter (W54). Jetzt hat jeder Registereintrag eine eindeutige `instanz`; ändern sich `instanz` oder `generation`, wird die Datenbank neu geöffnet. Regressionstest `test_geloescht_und_neu_angelegt_ohne_anfrage_dazwischen`

## D-102: W56 — Anmeldedienste OpenID Connect und OAuth 2.0 (2026-12-18, Kai: „Go!“)

- **Umfang:** erster Teil von Schritt 5 aus `docs/10-mandantenfaehigkeit.md`; SAML und AD/LDAP folgen in einer eigenen Welle
- **Ablauf:** Authorization Code Flow mit PKCE; `state` serverseitig mit Mandant (10 Minuten, einmal) und als Cookie am Browser (gegen Login-CSRF); OIDC: Discovery, ID-Token mit JWKS geprüft, nur asymmetrische Verfahren, `iss`/`aud`/`exp`/`iat`/`sub`/`nonce`; OAuth 2.0: Benutzerinfo-Endpunkt
- **Rollen** aus Gruppen, höchste gewinnt, ohne Gruppe kein Zugang; die Rolle steht in der Sitzung, die Sitzung endet, sobald der Dienst aus- oder entfernt wird. Lokale Konten bleiben als Notfallzugang, auf Wunsch nur noch für Administratoren (nur Anmeldeseite, Basic Auth bleibt)
- **SSRF:** Im Modus `mehrere` gibt der Betreiber die Hosts je Mandant frei (`mandant anmeldedienst-hosts`); alle URLs, auch die aus der Discovery, werden bei jedem Aufruf dagegen geprüft. Nur `https`, keine Weiterleitungen, Zeit- und Größenlimit
- **Abhängigkeit:** PyJWT (MIT) für die Token-Prüfung; `cryptography` war schon im Lockfile. HTTP über die Standardbibliothek
- **Nicht umgesetzt:** Single Logout beim Anmeldedienst; Bürgerkonten (BundID) bewusst nicht (Kai)

## D-103: W57 — Anmeldung über SAML 2.0 und AD/LDAP (2026-12-18, Kai: „Go“)

- **Umfang:** zweiter Teil von Schritt 5 aus `docs/10-mandantenfaehigkeit.md`
- **SAML 2.0** als weitere Art des Anmeldedienstes (`art: saml`): AuthnRequest per HTTP-Redirect (unsigniert), Antwort per HTTP-POST an `/api/anmeldung/saml`, Metadaten unter `/api/anmeldung/saml/metadata`. Signaturprüfung mit `signxml` (Apache-2.0); gelesen wird nur der von `signxml` zurückgegebene signierte Teil, genau eine Assertion im ganzen Dokument (gegen Signature Wrapping). Prüfungen: Status, Aussteller, Gültigkeit (2 Minuten Spielraum), Audience, Recipient, `InResponseTo` gegen die eigene, einmalige Anfrage. XML ohne DTD, Entitäten und Netz
- **SAML und Cookies:** Die Antwort kommt seitenübergreifend per POST. Das state-Cookie hat deshalb bei SAML `SameSite=None; Secure` (nur unter HTTPS); der CSRF-Schutz nimmt genau den ACS-Pfad aus. SAML setzt damit HTTPS voraus
- **AD/LDAP** als eigener Verzeichnisdienst neben dem Anmeldedienst (`/api/verzeichnis`): Anmeldung im normalen Formular, wenn kein lokales Konto passt. Nur LDAPS/StartTLS mit Zertifikatsprüfung, Dienstkonto sucht, Benutzer bindet, Filter maskiert, leere Passwörter abgelehnt, Gruppen als DN oder CN. `ldap3` (LGPL-3.0) unverändert als Bibliothek
- **Sitzungen** tragen jetzt die Herkunft (`lokal`, `dienst`, `verzeichnis`); eine Rolle aus Anmeldedienst oder Verzeichnis gilt nur, solange die jeweilige Quelle eingeschaltet ist. „Eine Sitzung je Kennung“ (D-71) gilt je Herkunft
- **Nicht umgesetzt:** verschlüsselte Assertions, signierte AuthnRequests, Single Logout; Basic Auth gegen LDAP

## D-104: W58 — Zwei-Faktor-Anmeldung, Betrieb und Prüfung der Mandantentrennung (2026-12-18, Kai: „Go“)

- **Umfang:** Schritt 6 und der letzte offene Punkt aus Schritt 5 in `docs/10-mandantenfaehigkeit.md`; damit sind alle Schritte des Konzepts umgesetzt
- **Zwei-Faktor (TOTP, RFC 6238)** für lokale Konten, eigene Umsetzung mit der Standardbibliothek (HMAC-SHA1, 6 Stellen, 30 Sekunden, ±1 Zeitschritt, jeder Code einmal), kompatibel mit gängigen Authenticator-Apps. Je Konto freiwillig, für Administratoren empfohlen; keine Pflicht. Basic Auth für Konten mit Zwei-Faktor gesperrt. Zurücksetzen durch einen anderen Administrator oder über einen Einmal-Link des Betreibers. Kein QR-Code (keine zusätzliche Abhängigkeit): Schlüssel zum Abtippen und `otpauth://`-Link
- **Fehler gefunden und behoben:** `ensure_default_user` schrieb den Env-Administrator bei jedem Start mit `ORGT_AUTH_PASS` neu und hätte dabei weitere Felder des Kontos verworfen; jetzt bleiben sie erhalten. Regressionstest `test_neustart_mit_env_passwort_behaelt_zwei_faktor`
- **Betrieb und Prüfung:** neue Seite `docs/11-pruefung-mandantentrennung.md` mit Prüfliste für den Reverse-Proxy (mit Beispiel für nginx), Prüfkatalog für einen Penetrationstest (T1–T20) und Vorlage für die Annahme der Restrisiken je Behörde (R1–R9, Felder nach BSI-Standard 200-3)
- **Konzept nachgeführt:** Status, Schritte 5 und 6, Zuordnung zu Grundschutz++ (BER.5.9, DET.5.4, UMS.1.2)

## D-105: W59 — Betrieb auf Kubernetes (2026-12-19, Kai: „Go“)

- **Anlass:** Frage von Kai, ob der Mandantenbetrieb auf Kubernetes läuft. Ein Dienstleister wird mehrere hundert Kommunen bedienen, nicht alle 11.000
- **Entscheidung:** Skalieren über mehrere Instanzen mit fester Zuordnung der Mandanten (Ingress-Regeln), je Instanz genau ein Pod mit eigenem Volume `ReadWriteOnce`. Kein Umbau für mehrere Replikas (Sitzungen im Speicher, SQLite); erst, wenn ein Betreiber es fordert
- **Lieferung:** Beispiel-Manifeste `deploy/kubernetes/` (Kustomize: Namespace `restricted`, StatefulSet, Service, Ingress, NetworkPolicy, Sicherung als CronJob auf demselben Knoten), Abschnitt „Kubernetes“ im Technikhandbuch de/en mit Umzug eines Mandanten über Sicherung und Wiederherstellung, Prüfliste P11/P12, Restrisiko R10 (Verfügbarkeit)
- **Kein eigener Befehl `mandant umziehen`:** Der Umzug geht mit den vorhandenen Befehlen; ein eigener Befehl lohnt erst bei häufigen Umzügen
- **Fehler gefunden und behoben:** Das Protokoll sperrte nur zwischen Threads. Laufen zwei Prozesse der Kommandozeile gleichzeitig (etwa die nächtliche Sicherung und ein Befehl des Betreibers), konnten beide an dieselbe Zeile anhängen und die Hash-Kette brechen. Jetzt zusätzlich `flock` auf die Datei. Regressionstest `test_protokoll_kette_bleibt_bei_parallelen_prozessen`
- **Tests:** `tests/test_kubernetes.py` prüft Härtung, einen Pod je Instanz, Sicherung auf dem Knoten des Pods, nur Beispieladressen, NetworkPolicy in beide Richtungen und führt das Sicherungsskript gegen die echte Kommandozeile aus

## D-107: W60 — Sammel-Bestätigung im PDF-Prüfschritt (2026-12-19, Kai: „über 200 Elemente bestätigen — warum?“ → „Ja!“ zum Sammel-Knopf)

- **Verhalten:** Knopf „Alle unsicheren bestätigen“ im Prüfschritt bestätigt alle `unsicher` + eingeschalteten Einheiten auf einmal; Einzelbestätigung bleibt; Regel „nie raten“ unverändert (unsichere werden nie automatisch übernommen)
- **Tests:** UI-DOM (Sammel-Knopf vorhanden + idempotent); Handbuch Abschnitt 16 de/en; CHANGELOG
- **Hebt auf:** „Kein Sammel-Bestätigen in der Oberfläche“ aus D-58 (und den Hinweis in D-62). Serverseitig bleibt „nie raten“: `save` lehnt weiterhin unbestätigte unsichere Einheiten ab
- **Nacharbeit (W61, D-108):** Welle von W51 auf W60 umbenannt (W51 war der Text-Export); dessen Entscheidung D-97 war im selben PR versehentlich in D-106 umbenannt worden und heißt wieder D-97. UI-DOM-Test prüft jetzt, dass das Sammel-Bestätigen offene unsichere Einheiten bestätigt und ausgeschlossene nicht

## D-108: W61 — Nacharbeit Betrieb: Befunde aus Test 1, Gateway API, Nummern (2026-12-20, Kai: „Schau dir noch den neusten PR an und dann Go“)

- **Anlass:** Test 1 auf Proxmox (Docker hinter nginx, drei Mandanten): Trennung, Zwei-Faktor, Hash-Kette und Prüfliste P1–P9 bestanden. Gefunden wurden drei Punkte
- **Kommandozeile nur als Eigentümer des Datenverzeichnisses:** `python -m app mandant …` bricht ab, wenn der aufrufende Benutzer nicht dem Datenverzeichnis gehört, und nennt den richtigen Aufruf (`docker compose exec -u 10002:10002 …`). Vorher legte ein Aufruf als root Dateien mit 0600/0700 an, die die Anwendung bis zum nächsten Start nicht lesen konnte. Vor dem ersten Start (kein Datenverzeichnis) greift die Prüfung nicht. Regressionstest `tests/test_betrieb_rechte.py`
- **nginx-Beispiel nach BSI TR-02102-2:** TLS 1.2 nur mit AEAD und Forward Secrecy (GCM, CCM), TLS 1.3 nur mit AES-GCM, Reihenfolge des Servers. testssl.sh fand im Test CBC-Verfahren mit SHA-1, Camellia und ARIA und keine Server-Reihenfolge. Dazu Umleitung auf HTTPS, Abweisen unbekannter Adressen per `ssl_reject_handshake` (das bisherige Beispiel hätte ohne Zertifikat im Standard-Server nicht funktioniert) und `$host` im Zugriffsprotokoll, damit Anfragen einer Behörde zuzuordnen sind
- **Gateway API statt Ingress:** ingress-nginx wird seit März 2026 nicht mehr gepflegt. Das Beispiel nutzt Gateway und HTTPRoute (`gateway.networking.k8s.io/v1`): HTTPS-Route nur für eingetragene Adressen, entfernt `X-Forwarded-Host`; HTTP-Route nur Umleitung. Klasse und Ports hängen vom Controller ab (Traefik in k3s), TLS-Verfahren und Upload-Grenze stellt man am Controller ein
- **Nummern aus #144 korrigiert:** Der Text-Export ist wieder D-97 (war in #144 in D-106 umbenannt), das Sammel-Bestätigen ist W60 (D-107), nicht ein zweites W51. D-106 bleibt unbesetzt, damit die Liste nach Nummern geordnet bleibt (hier stand bis W62 versehentlich „D-108“)
- **Test zu #144 nachgeschärft:** Der UI-DOM-Test prüfte nur, dass der Knopf nichts kaputt macht, wenn schon alles bestätigt ist. Jetzt prüft er, dass offene unsichere Einheiten bestätigt werden, ausgeschlossene nicht, und dass eine wieder aufgenommene Einheit unbestätigt bleibt

## D-109: W62 — Nacharbeit aus Test 1 bis 3 (2026-12-22, Kai: „Go!“)

- **Anlass:** Test 2 (Keycloak: OpenID Connect, OAuth 2.0, SAML, Fälle A1–A14) und Test 3 (AD/LDAP gegen Windows Server 2022, Fälle L1–L14) bestanden. Aus den drei Tests blieben drei Punkte
- **Abgelaufene Sitzung beim Speichern:** `apiJson` leitete bei 401 immer zur Anmeldung um. Beim Speichern gingen so die Eingaben verloren, ohne dass man sah, warum. Jetzt gilt: Bei lesenden Anfragen (GET, HEAD) bleibt die Umleitung; bei schreibenden bleibt die Seite stehen, der Fehler nennt die abgelaufene Sitzung und ein Hinweis (`role="alert"`) bietet die Anmeldung in einem neuen Tab an. Nach dem nächsten erfolgreichen Aufruf verschwindet der Hinweis. Kein Aufbewahren der Formulardaten im Browser-Speicher (Passwörter und Secrets stehen in denselben Formularen). Regressionstest im UI-DOM-Check
- **nginx-Beispiel:** `ssl_conf_command Ciphersuites` auf http-Ebene statt im `server`-Block. nginx übernimmt die Verfahren für TLS 1.3 aus dem Standard-Server, bevor es den Server nach SNI wählt; im Test lief ChaCha20 weiter, bis die Zeile verschoben war. Regressionstest `test_nginx_beispiel_tls13_verfahren_auf_http_ebene`
- **Eigene CA:** Technikhandbuch beschreibt `SSL_CERT_FILE` mit einem Bündel aus Systemzertifikaten und Behörden-CA. Python (OpenID Connect, OAuth 2.0) und `ldap3` (LDAPS, StartTLS) nutzen es; in Test 2 und 3 geprüft (ohne Bündel `certificate verify failed`, mit Bündel Anmeldung möglich). Kein eigener Einstellungsparameter, weil die Standardvariable genügt
- **Freigabe der Hosts:** `mandant anmeldedienst-hosts` ersetzt die ganze Liste. Das stand nicht im Handbuch und hätte im Test fast die Keycloak-Anmeldung abgeschaltet; jetzt dokumentiert, Verhalten bleibt (eine Liste je Aufruf ist eindeutig)
- **Ausnahme im Gate (Kai, 2026-12-22):** pip-audit meldet CVE-2026-137940 in Pillow 13.0.0 (Absturz bei Division oder Modulo in `ImageMath` mit `INT32_MIN` und `-1`). Es gibt noch keinen Fix. Das orgtool ruft `ImageMath` nicht auf; Pillow kommt nur indirekt über reportlab und pikepdf. Die CVE ist im Gate per `--ignore-vuln` ausgenommen. Die Ausnahme fällt, sobald Pillow eine korrigierte Version veröffentlicht (dann Lockfile aktualisieren). Guard `test_audit_ausnahmen_sind_begruendet`: Jede Ausnahme im Gate muss hier stehen
- **Nebenbei:** In D-108 stand „D-108 bleibt unbesetzt“, gemeint war D-106

## D-110: W63 — Abmelden auch beim Anmeldedienst (2026-12-22, Kai: „Dann umsetzen!“)

- **Anlass:** Restrisiko R6. In Test 2 (Fall A6) kam man nach dem Abmelden mit einem Klick auf den Knopf des Anmeldedienstes ohne Passwort wieder hinein, weil die Sitzung beim Dienst weiterlief. An gemeinsam genutzten Rechnern kann so die nächste Person unter fremdem Konto arbeiten
- **Umsetzung:** OpenID Connect RP-Initiated Logout 1.0. `POST /api/logout` beendet die Sitzung im Tool wie bisher und liefert bei Sitzungen über einen OIDC-Anmeldedienst zusätzlich `weiter`: den `end_session_endpoint` aus der Discovery mit `client_id`, `post_logout_redirect_uri` (`https://<adresse>/login`) und `id_token_hint`. Die Oberfläche folgt nur `https://`-Adressen. Der Endpunkt muss wie alle anderen auf einer vom Betreiber freigegebenen Adresse liegen; sonst, oder ohne Endpunkt, bleibt es beim Abmelden im Tool (Warnung im Log)
- **ID-Token:** wird für den `id_token_hint` je Sitzung im Speicher des Servers gehalten (nie im Browser, nie auf der Platte) und fällt mit der Sitzung weg (Abmelden, Ablauf, Verdrängung durch neue Anmeldung). Ohne Hinweis fragt Keycloak vor dem Abmelden nach; mit Hinweis meldet er direkt ab
- **Nicht umgesetzt:** OAuth 2.0 kennt kein standardisiertes Abmelden beim Dienst. SAML Single Logout braucht signierte Anfragen (siehe R9) und eine eigene Gegenstelle; bleibt Restrisiko R6 für SAML und OAuth 2.0, Hinweis an die Beschäftigten
- **Einrichtung:** Beim Dienst muss die Adresse nach dem Abmelden erlaubt sein (Keycloak: „Valid post logout redirect URIs“). Die Einstellungen zeigen sie bei OpenID Connect neben der Rückruf-Adresse. Tests in `tests/test_anmeldedienst.py` (mit, ohne und mit nicht freigegebenem Endpunkt; lokal und OAuth 2.0 ohne Weiterleitung) und im UI-DOM-Check

## D-111: W64 — Runtipi im Technikhandbuch: eigene Einstellungen und mehrere Mandanten (2026-12-22, Kai: „Ja mach das“)

- **Anlass:** Frage von Kai, was beim Betrieb der neuen Version unter Runtipi zu den DNS-Namen zu beachten ist. Das Technikhandbuch nannte für Runtipi nur Store und Update
- **Eigene Einstellungen über `user-config`:** Runtipi führt `runtipi/user-config/<store>/<app>/docker-compose.yml` mit der Compose-Datei des Stores zusammen; die Datei bleibt bei Updates erhalten. Darüber laufen `ORGT_FORWARDED_ALLOW_IPS`, die eigene CA (`SSL_CERT_FILE`, D-109) und der Mandantenmodus. Bewusst kein neues Feld im Runtipi-Formular: die Werte hängen vom Rechner ab (Netz von Traefik, Pfad des Bündels) und betreffen nur Betreiber
- **`ORGT_FORWARDED_ALLOW_IPS` auch im Einzelbetrieb empfohlen:** Ohne den Wert sieht das orgtool als Adresse jedes Besuchers die von Traefik; Protokoll und Sperre nach Fehlversuchen werfen dann alle zusammen. HTTPS erkennt das orgtool schon heute am Kopf `X-Forwarded-Proto`, dafür ist der Wert nicht nötig
- **Mehrere Mandanten:** Runtipi leitet nur einen Namen je App weiter. Weitere Namen brauchen einen zusätzlichen Traefik-Router in der `user-config`; Einstiegspunkt, Resolver und Service werden aus den Labels übernommen, die Runtipi setzt, statt sie im Handbuch festzuschreiben (sie können sich mit Runtipi-Versionen ändern)
- **Guard:** `test_runtipi_abschnitt_passt_zu_compose` prüft, dass Dienst- und Containername der Anleitung zur `docker-compose.yml` passen

## D-112: W65 — Seiten ohne Browser-Cache, Hinweis bei veralteter Seite (2026-12-23, Kai: „W65 umsetzen“)

- **Anlass:** Update-Test von 1.2.4 auf `main` (`30fab3d`): Die Daten waren vollständig erhalten, die Oberfläche zeigte aber „Fehler beim Laden: can't access property "addEventListener", $(...) is null“ und keine Inhalte. Firefox hatte `index.html` von 1.2.4 im Cache und lud das neue `app.js`. Nach Strg+F5 war alles da
- **Ursache:** `/static/*` ging seit jeher mit `Cache-Control: no-cache` hinaus, die Seiten `/`, `/login` und `/einrichten` als `FileResponse` ohne Kopf. Damit darf der Browser sie heuristisch eine Weile ohne Rückfrage aus dem Cache nehmen. Betroffen wäre auch die Anmeldung gewesen: das neue `login.js` liest das Feld für den Zwei-Faktor-Code, das die alte Seite nicht hat, und brach beim Absenden still ab
- **Entscheidung:** (1) Alle drei Seiten mit `Cache-Control: no-cache`. (2) Jede Seite trägt `<meta name="orgtool-seite">`. Fehlt die Kennung, zeigen `app.js` und `login.js` einen Hinweis zum Neuladen, statt abzubrechen; `login.js` schickt die Anmeldung auch ohne Code-Feld ab. (3) Kein Versions-Anhang an den Skript-Adressen (`?v=`): `no-cache` reicht, und die Seiten bleiben statisch
- **Grenze:** Für das Update von 1.2.4 hilft (1) nicht mehr, die alte Seite liegt schon ohne Kopf im Cache. Dafür ist (2) da; zusätzlich Hinweis im CHANGELOG und im Technikhandbuch, den Beschäftigten Strg+F5 anzukündigen
- **Tests:** `tests/test_login.py::test_seiten_mit_no_cache_und_kennung`; UI-DOM: veraltete Seite und veraltete Anmeldeseite (mit Zwei-Faktor-Antwort)

## D-113: W66 — Mandant unter „Abmelden“ (2026-12-23, Kai: „kannst Du noch den Mandanten unter Abmelden einblenden lassen“)

- **Anlass:** Beim Einschalten des Mandantenbetriebs unter Runtipi war in der Oberfläche nicht zu sehen, in welchem Mandanten man gerade arbeitet; nur die Adresszeile verriet es
- **Entscheidung:** `/api/meta` liefert im Modus `mehrere` das Feld `mandant` mit der Kennung, aber nur nach der Anmeldung (im selben Zweig wie `role` und `user`). Die Oberfläche zeigt unter **Abmelden** „Mandant: <Kennung>“, die Kennung als Text. Im Einzelbetrieb fehlt das Feld, die Zeile bleibt ausgeblendet
- **Bewusst nicht:** kein eigener Anzeigename je Mandant im Register. Die Kennung reicht zur Orientierung, ein Anzeigename wäre ein neues Feld in Register und Kommandozeile. Ohne Anmeldung keine Kennung, damit die Anmeldeseite nichts über die Einrichtung verrät
- **Tests:** `tests/test_mandanten.py::test_meta_nennt_mandanten_nach_anmeldung`, `::test_meta_ohne_mandant_im_einzelbetrieb`; UI-DOM: Anzeige mit Kennung als Text, im Einzelbetrieb ausgeblendet

## D-114: W67 — Umstellung auf Mandanten aus dem Quellcode, Befehlsform bei docker run (2026-12-23, Kai: „W67 umsetzen“)

- **Anlass:** Kai hat einen Einzelbetrieb aus dem Quellcode (`git pull && docker compose up -d --build`) auf Mandanten umgestellt. Der Befehl nach dem Muster aus dem Technikhandbuch (W64) brach mit „unbekannter Befehl: python“ ab: Der Entrypoint `fox-entrypoint` ruft `python -m app "$@"` auf, bei `docker run` und `docker compose run` landete `python` deshalb als Unterbefehl. Ohne `python -m app` liefen Übernahme, neuer Mandant und Trennung im Test fehlerfrei
- **Entscheidung:** Technikhandbuch de/en korrigiert und um „Einzelbetrieb auf Mandanten umstellen“ erweitert, mit dem Weg über Docker Compose aus dem Quellcode (`docker compose run --rm --no-deps -u 10002:10002 orgtool mandant uebernehmen …`, Modus über `.env`) und einem Verweis auf den Runtipi-Weg. Die Regel steht dort ausdrücklich: `run` ohne, `exec` mit `python -m app`
- **Bewusst nicht:** Der Entrypoint nimmt ein führendes `python -m app` nicht stillschweigend hin; die Doku ist die Stelle, an der der Fehler entstand. Hinweise zum Betrieb ohne HTTPS-Proxy stehen nicht im Handbuch (Kai: nur der Test brauchte das)
- **Guards:** `tests/test_docs.py::test_docker_run_ohne_doppeltes_python_m_app` (alle Handbücher, Hilfe und README), `::test_technikhandbuch_umstellung_mit_compose_und_runtipi`

## D-115: W68 — Feste ID und Anzeigename je Mandant (2026-12-23, Kai: „Können wir nicht dem Amt eine ID geben und nach außen hin einen Anzeigenamen?“, „Beispielsweise eine UUID“)

- **Anlass:** Ministerien bestehen auf ihrer Schreibweise mit Großbuchstaben, und nach jeder Wahl ändern sich Namen. Die Kennung durfte nur Kleinbuchstaben haben und ließ sich nicht ändern, weil sie Ordnername ist und in Sicherungen und im Betreiberprotokoll steht
- **Entscheidung:** Trennung von ID und Name. Die Kennung bleibt die feste ID mit der bisherigen Regel; ohne Vorgabe vergibt `anlegen` oder `uebernehmen` eine UUID (`--name` ist dann Pflicht). Neu ist das Registerfeld `name`: 1 bis 120 Zeichen, ohne Steuer-, Format- und Zeilentrennzeichen, je Mandant eindeutig (groß/klein egal). `umbenennen` ändert nur den Namen und wirkt ohne Neustart; Protokolleintrag mit altem und neuem Namen. `/api/meta` und die Zeile unter „Abmelden“ zeigen den Namen, ohne eigenen Namen die Kennung. Ersetzt den Punkt „kein Anzeigename“ aus D-113
- **Bewusst nicht:** Die Kennung selbst wird nicht umbenannt (Ordner verschieben, alte Sicherungen tragen die alte Kennung). Befehle nehmen nur die ID, nicht den Namen, damit ein Befehl nach einer Umbenennung nicht den falschen Mandanten trifft. Ein ungültiger Name im Register verwirft nur den Namen, nicht den Mandanten
- **Tests:** `tests/test_mandanten_name.py` (UUID, Pflicht für `--name`, bestehende Kennungen, Umbenennen ohne Neustart, ungültige und doppelte Namen, Liste, Übernahme, Register mit kaputtem Namen)

## D-116: W69 — Organisationsart je Mandant (2026-12-23, Kai: „können wir das Orgtool auch für Unternehmen, VHS etc verwenden?“, „Je Mandant“, „Go! für Welle 69-71“)

- **Anlass:** Das Datenmodell ist offen (Typen sind freie Texte), die Ebenen aber kannten nur Bund/Land (D-30) und Kommune (D-54). In einem Unternehmen oder einer Volkshochschule standen „Geschäftsbereich“, „Team“ oder „Fachbereich“ nur nach dem Aufbau auf ihrer Ebene, Farben und Kennzahlen je Ebene stimmten nicht
- **Entscheidung:** Einstellung `org_art` je Mandant mit `verwaltung` (Standard, bisheriges Verhalten), `unternehmen`, `bildung` und `eigene`. Eigene Tabellen für Unternehmen und Bildung mit denselben Ebenen-Nummern wie die Verwaltung, damit Farben, Zeilen und Kennzahlen dieselbe Logik nutzen; `eigene` gliedert nur nach dem Aufbau. Die Middleware setzt die Art je Anfrage in eine Kontextvariable (`app/orgart.py`), SVG, PDF, Bericht und API v1 brauchen keinen neuen Parameter. Kai hat die Ebenen-Tabelle für Unternehmen und Bildung bestätigt
- **Bewusst nicht:** keine Erkennung der Art aus den Typen (zu fehleranfällig; die Kommunen-Erkennung über den Träger bleibt). Keine Änderung am Dateiformat in dieser Welle; eigene Ebenen im Dokument folgen mit W71. Abteilungs- und Referatszahlen nach GGO gibt es außerhalb von Bund und Land nicht
- **Tests:** `tests/test_orgart.py` (Standard unverändert, Tabellen, eigene Organisation, Stäbe, Kommune, Kennzahlen, Einstellung über die API inkl. Neustart, keine Art nach der Anfrage), UI-DOM (Auswahl, Speichern)

## D-117: W70 — Organisationsart in Texten, Assistent und Beispielen (2026-12-23, Kai: „Go! für Welle 69-71“)

- **Anlass:** Mit W69 stimmen Ebenen und Farben je Organisationsart, aber Texte, Assistent, Bericht und Beispiele sprachen weiter nur die Verwaltung an: „Ihre Behörde“, Pflichtfeld Träger, Hinweise „Träger unklar“ und „Typ unbekannt“ für jedes Team
- **Entscheidung:** Überschreibungen je Art in `i18n.js` (`I18N_ART`, de/en, gleiche Schlüssel); `/api/meta` liefert `org_art` wie Sprache und Farbthema. Vorlagen `unternehmen` und `bildung` im Assistenten (`ART_VORLAGEN`), deren Typen genau die Ebenen der Tabellen aus D-116 treffen (Test). Statt eines Trägers schickt die Oberfläche `org.vorlage`; Angaben der Verwaltung lehnt der Server dann ab. `orgmodell.kategorie` kennt die Typen der Art (Leitung = Organisation, sonst Linie), deshalb gelten sie im Bericht als bekannt und Teamleitungen fallen unter die Klartext-Stufen der Pseudonymisierung. Zwei neue Beispiele (Unternehmen, Volkshochschule, `example.org`), je Art angeboten
- **Bewusst nicht:** Die Anmeldeseite unterscheidet nicht nach Art, sondern ist neutral formuliert; vor der Anmeldung soll sie nichts über die Einrichtung des Mandanten verraten müssen. KIRAS-Export und GGO-Prüfungen bleiben, wie sie sind; sie greifen ohnehin nur bei den Typen der Verwaltung. Freie Ebenen der eigenen Organisation folgen mit W71
- **Tests:** `tests/test_orgart_texte.py` (Kategorien, Bericht, Beispiele auf ihren Ebenen, Vorlagen passend zur Tabelle, Assistent ohne Träger und Ablehnungen, Meta und Beispiele über die API, Beispiele im Image), UI-DOM (Beispiel-Knöpfe, Texte, Assistent, Parität de/en der Überschreibungen)

## D-118: W71 — Eigene Organisation: Ebenen im Assistenten und in der Datei (2026-12-23, Kai: „für die Letzte Gruppe könnte man ja über den Assistenten etwas erstellen lassen. Erst die Ebenen benennen und dann die Einheiten pro Ebene“, „Nenne eigene Ebene lieber eigene Organisation“)

- **Anlass:** Für Vereine, Verbände, Kirchen, Krankenhäuser oder Parteien gibt es keine feste Ebenen-Tabelle. Mit W69 zählte bei der eigenen Organisation nur der Aufbau
- **Entscheidung:** Vorlage `eigene` im Assistenten mit frei benannten Ebenen (bis zu vier unter der Leitung, wie die Stufen des Farbschemas; vorbelegt wie ein Verein). Die Ebenen gehören ins Dokument, nicht in die Einstellung: optionales Feld `document.levels` (JSON) bzw. `orgt:ebenen` (TTL, RDF-Liste). Ein Dokument mit Ebenen hat das Profil `dokument` und wird in jeder Organisationsart und jeder Instanz gleich eingefärbt und gezählt. Typ oder Ebenen-Label einer Einheit ordnen sie einer Ebene zu, Wurzeln bleiben Leitung. Beim Einlesen ist das Feld tolerant (ungültige Einträge fallen weg und werden gemeldet, wie Matrix und GVPL), im Assistenten streng
- **Bewusst nicht:** keine freien Ebenen für Unternehmen und Bildung (dort gelten die Tabellen aus D-116, im Assistenten bleiben Ebenen und Typen wählbar). Keine Umbenennung der Typen bestehender Einheiten, wenn eine Ebene im Assistenten später umbenannt wird. Höchstens vier Ebenen, damit die Farben des Schemas „Ebenen“ reichen
- **Tests:** `tests/test_eigene_ebenen.py` (Prüfung, Rang in jeder Art, Kennzahlen, JSON/TTL hin und zurück, Bericht, Editor, Klartext, Assistent inkl. Ablehnungen), UI-DOM (Ebenen-Editor: vorbelegt, beschriftet, hinzufügen mit Fokus, leere Ebene gemeldet, verschieben, entfernen, Payload)

## D-119: W72 — Organisationsart im Assistenten, Einleitung, Passwörter mit 12 Zeichen (2026-12-23, Kai: „Die Einstellung würde ich unter Erstellen erwarten“, „wie kann man das passwort des notfalladmins ändern?“, „setzt das alles so um und dokumentiere das“)

- **Anlass:** Kai suchte die Organisationsart beim Erstellen, nicht in den Einstellungen. Der Einleitungstext des Assistenten erklärte nicht, was am Ende herauskommt. Der Einmal-Link verlangte 12 Zeichen, das Formular „Benutzer & Rollen“ nur 8, und wie ein IT-Admin das Passwort des Notfall-Admins ändert, stand nirgends zusammenhängend
- **Entscheidung:** Auswahl der Organisationsart ganz oben in Schritt 1, vorbelegt mit der Einstellung des Mandanten und je Organigramm änderbar. Der Assistent speichert die Art in der Datei (`document.orgArt`, `orgt:organisationsart`); sie gilt vor der Voreinstellung (`orgart.art_von`), auch für Bericht und Klartext-Stufen, eigene Ebenen gehen weiter vor. Die Einstellung bleibt als „Organisationsart (Voreinstellung)“, weil sie Texte und hochgeladene Dateien ohne Angabe bestimmt. Einleitungstext nach Kais Vorschlag, ergänzt um TTL und den Verlauf. Eine Mindestlänge `MIN_PASSWORT = 12` für Formular, API und Einmal-Link; Handbücher mit den drei Wegen zum neuen Passwort (Oberfläche, `mandant einladen`, `ORGT_AUTH_PASS`)
- **Bewusst nicht:** Die Organisationsart ist nicht nur noch im Assistenten wählbar, weil Texte und Uploads eine Voreinstellung brauchen. Bestehende kürzere Passwörter bleiben gültig, die Regel gilt beim Setzen. `ORGT_AUTH_PASS` wird nicht auf 12 Zeichen geprüft, damit ein bestehender Betrieb nach dem Update startet; das Handbuch empfiehlt 12
- **Tests:** `tests/test_orgart_dokument.py` (Art der Datei vor der Voreinstellung, Bericht, JSON/TTL, unbekannte Art, Assistent), `tests/test_login.py::test_passwort_mindestens_12_zeichen_ueberall`, UI-DOM (Auswahl vorbelegt und umschaltbar, Einleitung je Art, Passwortfeld); Tests mit kürzeren Passwörtern beim Anlegen verlängert

## D-120: W73 — Anmeldesperre nur nach falschen Zugangsdaten (2026-12-23, Kai: „Go!“ nach dem Fund auf der öffentlichen Instanz)

- **Anlass:** Auf Kais öffentlicher Runtipi-Instanz (1.3.0) war die erste Anmeldung sofort gesperrt (`429`), obwohl im Log kein einziger Fehlversuch stand. Scanner hatten in wenigen Minuten Dutzende Pfade wie `/.env`, `/.git/config`, `/config.json` abgefragt. Die Auth-Middleware zählte jede Anfrage ohne Anmeldung als Fehlversuch; ohne `ORGT_FORWARDED_ALLOW_IPS` kamen alle Anfragen von der IP von Traefik, die nach 20 Aufrufen 15 Minuten gesperrt war, für alle Besucher
- **Entscheidung:** Als Fehlversuch zählt nur, was Zugangsdaten prüft und scheitert: Anmeldung, Code der Zwei-Faktor-Anmeldung, Einmal-Link, Anmeldedienst und ein mitgeschickter Basic-Auth-Kopf mit falschen Daten. Aufrufe ganz ohne Zugangsdaten bekommen wie bisher `401` bzw. die Umleitung zur Anmeldung, zählen aber nicht. Das Technikhandbuch nennt `ORGT_FORWARDED_ALLOW_IPS` für öffentliche Instanzen ausdrücklich und erklärt die Folge, wenn er fehlt
- **Bewusst nicht:** keine eigene Drosselung für Aufrufe ohne Anmeldung (sie liefern nichts aus; Schutz vor Last ist Aufgabe des Proxys). Keine Änderung der Grenzen (5 je Kennung, 20 je IP, 15 Minuten). Der Store `foxhole` bekommt `ORGT_FORWARDED_ALLOW_IPS` nicht in dieser Welle als Formularfeld; Änderungen am Store nur auf Anweisung von Kai
- **Tests:** `tests/test_login.py::test_aufrufe_ohne_anmeldung_sperren_niemanden` (vorher rot: 50 Aufrufe ohne Anmeldung, danach Anmeldung mit 200), `::test_falsche_basic_zugangsdaten_zaehlen_weiter` (5 falsche Basic-Auth-Aufrufe sperren weiter)

## D-121: W74 — Wasserzeichen im PDF (2026-12-24, Kai: „bei Entwürfen automatisch, aber abwählbar und eigener Text ist notwendig. Go!“)

- **Anlass:** Entwürfe sollen im PDF als solche erkennbar sein, damit kein Entwurf als gültiger Stand umläuft.
- **Entscheidung:** `GET /api/documents/{uuid}/pdf?wasserzeichen=…`. Ohne Angabe bekommen Entwurf und In Prüfung „ENTWURF“, freigegebene Stände keins. Leerer Wert schaltet ab, ein eigener Text (eine Zeile, höchstens 60 Zeichen) gilt für jeden Status. Die Oberfläche belegt das Feld je nach Status in der Sprache der Oberfläche vor und schickt den Wert immer mit. Gezeichnet nach dem Inhalt, schräg über die Diagonale, Grau mit 22 % Deckkraft, als Text (durchsuchbar, Vorleser lesen ihn mit). PDF/A-3b erlaubt Transparenz.
- **Bewusst nicht:** kein Wasserzeichen in SVG, Text-Exporten oder der Karte; keine Speicherung des Textes je Organigramm.
- **Tests:** `tests/test_wasserzeichen.py` (Automatik je Status, abwählbar, eigener Text, Grenzen, Transparenz je Seite), UI-Prüfungen „Wasserzeichen: …“ in `tests/ui_dom_check.mjs`.

## D-122: W75 — Zurück in den Einzelbetrieb, Sicherung ausführlicher (2026-12-24, Kai: „Go!“)

- **Anlass:** Frage von Kai, was beim Wechsel vom Mandanten- zurück in den Einzelbetrieb passiert. Antwort vorher: Das orgtool startet leer, die Daten liegen unsichtbar unter `mandanten/<kennung>/`; dokumentiert war nur das Zurückspielen der Sicherung von vor der Umstellung, wobei alles seitdem verloren geht. Dazu die Frage, ob Sicherung und Wiederherstellung dokumentiert sind (ja, aber ohne fertige Befehle für Compose und Runtipi).
- **Entscheidung:** `mandant zurueckholen <kennung> --bestaetigen <kennung>` als Gegenstück zu `uebernehmen`: verschiebt den ganzen Inhalt des Mandantenverzeichnisses ins Datenverzeichnis (atomar per `os.replace`), trägt den Mandanten aus dem Register aus und protokolliert im Betreiberprotokoll. Läuft in beiden Modi, damit es auch nach dem Umstellen der Variablen geht. Bricht ab, wenn im Datenverzeichnis schon Daten liegen (außer dem Nutzungsprotokoll). Ein Nutzungsprotokoll von vor der Umstellung wird zu `protokoll-bis-<zeitpunkt>/`, damit keine Hash-Kette vermischt wird. Weitere Mandanten bleiben liegen und werden genannt.
- **Bewusst nicht:** kein Zusammenführen mehrerer Mandanten in einen Einzelbetrieb; kein Löschen anderer Mandanten; keine Prüfung, ob der Container läuft (wie bei `uebernehmen`, Doku verlangt Stopp).
- **Doku:** Technikhandbuch de/en Abschnitt „Zurück in den Einzelbetrieb“, Befehlsliste; Abschnitt 6 mit Befehlen für Compose und Runtipi, Rechte, Verschlüsselung, Wiederherstellung üben.
- **Tests:** `tests/test_mandant_zurueckholen.py` (Hin und zurück mit Ständen aus beiden Betriebsarten, Altprotokoll, kein Überschreiben, Bestätigung, andere Mandanten, Aufruf im Modus einzeln, Betreiberprotokoll).

## D-123: W76 — Vorschau im Editor (2026-12-24, Kai: „1: So wie Du sagst und 2 - Direkt mit rein“, „Go!“)

- **Anlass:** Im Editor sah man das Ergebnis erst nach „Als Organigramm laden“, also mit einer neuen Version im Verlauf.
- **Entscheidung:** `POST /api/preview` mit dem Body von `/api/check` plus `layout`, `scheme`, `compare`; zeichnet serverseitig wie die Karte (D-13), zählt Befunde (UC 2) und vergleicht mit einem gespeicherten Stand (`compare_documents`, Farben des Versionsvergleichs). Speichert nichts, Rolle Bearbeiten, gleiche Größengrenze. Syntaxfehler als `{ok: false, errors}`; `matrix` ohne Matrix-Angabe fällt auf `tree` zurück. Oberfläche: Vorschau neben dem Textfeld (ab 1100 px, sonst darunter), automatisch nach 1 s Tipp-Pause, ab 500 KB nur per Knopf; bei Fehlern bleibt das letzte Bild ausgegraut mit der Fehlerzeile; veraltete Antworten werden verworfen. Das SVG ist für Vorleser ausgeblendet, der Inhalt steht als Text daneben (Zahlen, Änderungen, Liste der entfernten Einheiten).
- **Bewusst nicht:** kein Physik- und kein Matrix-Layout in der Vorschau; kein Zoom und keine Auswahl in der Vorschau (dafür ist die Karte da); keine Markierung entfernter Einheiten im Bild, weil sie dort fehlen.
- **Tests:** `tests/test_editor_vorschau.py` (SVG ohne Speichern, Syntaxfehler mit Zeile, Layout/Schema, Rückfall Matrix, Änderungen inkl. entfernter Namen, 404 für fremden Stand, Rolle, Größengrenze), UI-Prüfungen „Vorschau: …“.
