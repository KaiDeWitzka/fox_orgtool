# Benutzerhandbuch

fox_orgtool v0.1.0 — internes Werkzeug zum Publizieren von Organigrammen aus JSON/TTL-Dateien.

Bebilderte Einführung mit Screenshots und Beispielen: [docs/07-benutzerhandbuch-bilder.md](07-benutzerhandbuch-bilder.md).

## 1. Hochladen (Upload)

Dateien an eine beliebige Stelle des Fensters ziehen (beim Ziehen erscheint der Hinweis „Zum
Hochladen loslassen“), in die Dropzone im Tab **Organigramm** ziehen oder in der Kopfzeile auf
**+ Hochladen** bzw. in der Dropzone auf **Dateien auswählen** klicken. Der Upload startet sofort nach der Auswahl, einen eigenen „Hochladen“-Knopf
gibt es nicht mehr. Mehrere Dateien auf einmal sind möglich (max. 20 pro Upload, je max. 25 MB,
konfigurierbar). Akzeptiert werden JSON-Exporte und TTL/RDF-Dateien (`.json`, `.ttl`,
`.rdf`, `.n3`, `.txt`). Ungültige Dateien werden mit Fehlermeldung gemeldet, gültige
werden trotzdem gespeichert.

## 2. Verlauf

Oben auf jeder Seite steht die Leiste **Aktuelles Organigramm** (D-56). Sie gilt für alle Tabs:
Karte, Bericht, Editor, Pseudonymisieren, Freigabe und als „Neu“ im Versionsvergleich. Wer dort
wechselt, sieht im offenen Tab sofort den anderen Stand; eine eigene Auswahl je Tab gibt es nicht
mehr. Die Adresse im Browser enthält Organigramm und offenen Tab (`#doc=…&tab=editor`); Neuladen
oder ein geteilter Link öffnet denselben Tab wieder. Die Liste zeigt zuerst die **freigegebenen** Stände, darunter den ganzen Verlauf (neueste
zuerst), jeweils mit Name, Version, Datum, Format und **ID** (Kurzform der UUID, auch in der ersten
Spalte der Tabelle). Daneben steht der Freigabestatus.

Beim Aufruf öffnet sich automatisch ein Organigramm: das aus dem Link (`#doc=`), sonst das zuletzt
angesehene, sonst der neueste freigegebene Stand, sonst der neueste Eintrag. Sobald es
Organigramme gibt, schrumpft der Upload-Bereich auf eine Zeile, damit die Karte weit oben beginnt.
Ist der Verlauf leer, bieten zwei Knöpfe **Beispiel ansehen** ein pseudonymes Bundesministerium
oder eine Beispielstadt an (`POST /api/examples/bund` bzw. `/kommune`; ein Beispiel wird wie ein
Upload als Entwurf in den Verlauf gelegt).

Die Tabelle **Verlauf: hochgeladene Organigramme** steht unterhalb der Karte und listet Uploads mit
ID, Titel, Version, **Freigabestatus** (Entwurf, in Prüfung, freigegeben), Format, Einheiten, Posten, Zeitpunkt und **Löschung am** (Auto-Löschung nach
`ORGT_RETENTION_DAYS`, Default 90 Tage). Es werden immer die letzten 5 Einträge angezeigt,
der Rest ist per Scroll erreichbar; insgesamt werden maximal `ORGT_MAX_DOCUMENTS` (Default 20) Organigramme vorgehalten — älteste werden beim Upload/Start automatisch inkl. Datei
gelöscht. Aktionen pro Zeile: **Anzeigen** (lädt die Karte), **Löschen**.

## 3. Karte (Ansicht)

Die Karte nutzt die volle Bildschirmbreite.

- **Zoom:** Mausrad über der Karte, Plus/Minus-Tasten (Fokus auf der Karte) oder die
  Zoom-Buttons; die Prozent-Anzeige (oder die Taste 0) setzt auf „Fenster ausfüllen“ zurück.
  **Pan:** Ziehen mit der Maus, Scrollen oder die **Pfeiltasten** (Fokus auf der Karte). Ragt die
  Karte über das Fenster hinaus, zeigt ein Schatten am Rand und ein Satz unter der Werkzeugleiste,
  in welcher Richtung es weitergeht. Beim Laden, bei Layout-/Farbschema-Wechsel und bei geänderter
  Fenstergröße füllt die Karte das Sichtfenster immer aus: Ein hohes Organigramm nutzt die
  volle Breite (vertikal scrollen), ein flaches die volle Höhe (horizontal scrollen).
  Verkleinern ist bis zur Gesamtansicht möglich; die Karte steht dann mittig, und das
  Sichtfenster trägt den Kartenhintergrund, sodass keine leere Fläche entsteht.
- **Details:** Einheit anklicken oder mit `Tab` fokussieren und `Eingabe` drücken — rechts über
  der Karte öffnet sich das Detail-Panel (nur bei Auswahl, sonst nutzt die Karte die ganze
  Fläche; schließen mit **×** oder `Esc`). Es zeigt Name, Typ, Kurzname, Zweck, übergeordnete/untergeordnete Einheiten,
  Posten (Rolle, Person, Status-Badge: N.N./unbesetzt = orange, Stellvertretung = grün)
  sowie Adresse und Kontakt.
- **Layout:** „Baum“ (klassisches Organigramm, kompakte Kästchen — wenig Scrollen),
  „Indented Tree“ (eingerückte Liste), **„Sunburst“** (Ringe: eine Ebene pro Ring, Winkelanteil
  nach Anzahl der Untereinheiten), **„Radial“** (Node-Link im Kreis: Wurzel innen, eine
  Kreisbahn pro Ebene, Kanten als Linien — wie das Referenzbild) oder **„Treemap“** (W23/D-67:
  Kacheln, Fläche proportional zur Blattzahl des Teilbaums, squarified rekursiv — Eltern als
  Kasten mit Titelband um ihre Kinder) oder **„Physik“** (W24/D-68: Knoten stoßen sich ab,
  Kanten ziehen an — serverseitig gerechnet; in Radial/Physik lassen sich Knoten per Maus
  ziehen und schieben, die Kanten folgen; Einzelheiten in Abschnitt 20). Alle Layouts sind serverseitig
  gerendert, zoomen/pannen und sind per Tastatur bedienbar. (eingerückte Liste mit großzügigem Zeilenabstand, auch für Screenreader
  gut geeignet). Einheiten mit `suborganizationOrientation: "vertical"` im Quelldokument
  stapeln ihre Untereinheiten im Baum **untereinander** statt nebeneinander — der Baum
  bleibt dadurch schmal und wird tiefer. Einheiten **ohne eigene Untereinheiten**
  (z. B. Beauftragtenstelle B1, Beratungsgremium G1 aus dem Beispiel) werden im Baum in einer Spalte rechts daneben
  untereinander gestapelt statt nebeneinander — das spart zusätzlich Breite. Dasselbe
  gilt für **Top-Level-Einheiten ohne eigene Untereinheiten** (sie sind eigene Wurzeln
  in der Datei, z. B. Beauftragtenstelle B1, Organisationseinheit O3): Sie stapeln sich in
  einer Spalte rechts neben der Hauptorganisation. **Vertikal gestapelte Spalten** stehen
  zentriert direkt unter dem Elternteil und werden mit einer **geraden Mittellinie durch
  die Lücken** zwischen den Kästchen verbunden (wie im Ziel-PDF); Blatt-Spalten rechts
  und der Indented Tree nutzen Spine-Linien (vertikale Linie neben den Kästchen mit kurzen
  Zubringern) — so überlappen sich Linien nicht und laufen nie durch Kästchen. Lange Namen
  oder IDs werden hart umgebrochen, damit der Text immer in das Kästchen passt
  (abgeschnittener Text endet mit „…“). Beim **Sunburst** steht die Bezeichnung (Kurzname/Code,
  z. B. „DS I 1“, sonst der Name) immer lesbar **im Kästchen entlang seiner Längsseite**: breite
  Segmente tragen den Text gebogen entlang des Bogens, schmale Segmente gerade entlang des
  Radius (rechte Hälfte von innen nach außen, linke von außen nach innen gelesen — nie
  kopfüber). Die Schrift wird auf die Dicke des Segments verkleinert und der Text auf seine
  Länge gekürzt („…“); die Ringhöhe passt sich dem längsten Code an. Nur Segmente, in die
  selbst die Mindestschrift (7 px) nicht passt, bleiben unbeschriftet — Details per Klick oder
  Tastatur, für Screenreader trägt jedes Segment den vollen Namen.
- **Ebenen im Baum:** Jede Ebene hat eine eigene Zeile — Leitung (Minister/in, Direktor/in,
  Präsident/in), Staatssekretär/in und Parlamentarische/r Staatssekretär/in, Abteilung,
  Unterabteilung/Referatsgruppe, Referat. Eine Abteilung direkt unter der Leitung steht damit
  auf derselben Zeile wie die Abteilungen unter dem Staatssekretär (ihr Verbinder läuft durch
  die freie Zeile darüber), Referate stehen nie auf der Zeile einer Abteilung oder
  Unterabteilung. **Stäbe** (Stab, Stabsstelle) stehen auf der Ebene der Einheit, der sie
  zugeordnet sind, **seitlich** daneben (abwechselnd rechts/links) und sind waagerecht
  verbunden. Einheiten ohne Ebenen-Typ (Projektgruppe, Arbeitsgruppe, Sonstige …) stehen
  eine Ebene unter ihrer übergeordneten Einheit.
- **Farbschema:** „Aus“ (Dokumentfarben), „Ebenen“ (eine Farbe je Ebene wie oben; Stäbe in der Farbe ihrer Einheit), „Zweige“
  (Farbe pro Top-Level-Zweig) oder „Typen“ (eigene Farbe pro Einheitentyp — Abteilung,
  Unterabteilung, Referatsgruppe, Referat usw.). Ein gewähltes Schema ersetzt die
  Dokumentfarben; „Aus“ zeigt sie — kontrastgeprüfte Paletten, hell/dunkel
  automatisch. Gilt für die Karte, den SVG-Export und das PDF.
- **Reihenfolge:** Untereinheiten werden natürlich nach ihrem Kurzname/Code sortiert
  (z. B. „DS I 1“ vor „DS I 2“ vor „DS I 10“, dann nach Name) — wie im Ziel-PDF. Die
  Hauptorganisation steht immer oben bzw. links.
- **Suche:** Eingabe im Suchfeld (serverseitige Volltextsuche über Einheiten, Kurzname, Typ,
  Zweck, URI, Posten-Rollen/-Personen/-Status sowie Kontakt- und Adressfelder) hebt passende
  Einheiten in der Karte hervor, dimmt den Rest und zeigt eine Trefferliste mit Anzahl,
  Pfad und gematchten Feldern. Klick auf einen Treffer selektiert die Einheit in der Karte und
  scrollt sie in die Mitte. Das Detail-Panel zeigt zusätzlich die Erreichbarkeit: Kontakt/Adresse
  der Einheit und die Stellvertretungs-Kette nach oben bis zum ersten echten Amtsinhaber
  (API: `GET /api/documents/{uuid}/search?q=…`, `GET /api/documents/{uuid}/reachability?unit=…`).
  Das Suchfeld steht in der Kopfzeile; `Strg`+`K` (macOS: `⌘`+`K`) springt von überall hinein
  und öffnet dafür den Tab Organigramm. Ein Klick ins Suchfeld allein wechselt den Tab nicht,
  erst die Eingabe eines Suchbegriffs zeigt die Karte. Die Trefferliste klappt unter dem Feld auf. Layout,
  Farbschema und Zoom sitzen in der schwebenden Ansichtsleiste unten in der Karte (Abschnitt 18).

## 4. Export

- **SVG:** Download der aktuellen Ansicht als standalone SVG-Datei — immer mit dem aktuell gewählten Layout und Farbschema (eigenes Hell/Dunkel
  über `prefers-color-scheme` bzw. `data-theme` am `<svg>`-Element).
- Beides steckt im Menü **Exportieren** rechts in der Kopfzeile (öffnet mit Klick, schließt mit
  `Esc` oder Klick daneben).
- **PDF:** DIN-Format wählen (DIN A4 bis DIN A0) und **PDF** klicken — das PDF nutzt immer das aktuell gewählte Layout (Baum, Indented Tree, Sunburst, Radial, Treemap, Physik); — vorbelegt ist das
  Papierformat des Dokuments (Default A0 landscape); die Skalierung passt den Baum auf die
  gewählte Seite an (fit-to-page, bei sehr großen Bäumen mehrere Seiten; bis 160 Einheiten
  eine Seite; die verfügbare Fläche wird voll ausgenutzt — auf A0 wird hoch-, auf A4 heruntergerechnet, Seitenrand ca. 10 mm). Im PDF stehen **Posten inline im Kästchen** (Person + Rolle, bis zu 2 Posten)
  wie im Ziel-PDF; in der interaktiven Karte genügt ein Klick für die Details.
- **JSON / TTL (W22, D-66):** das geprüfte Modell als JSON oder TTL herunterladen — auch für per PDF importierte Organigramme (deren Quell-PDF bleibt über `/file` erhalten). Sinnvoll z. B., um ein aus einem PDF ausgelesenes und geprüftes Ergebnis als JSON **und** TTL weiterzugeben. API: `GET /api/documents/{uuid}/export?format=json|ttl`.
- Originaldatei: `GET /api/documents/{uuid}/file`.

## 5. Hell/Dunkel (H/D)

Der Schalter **Hell / Dunkel** unten in der Seitenleiste wechselt zwischen hellem und dunklem
Modus, mit `aria-pressed` für Screenreader. Die Wahl wird in `localStorage` gespeichert; ohne Wahl
folgt die App dem Betriebssystem (`prefers-color-scheme`). Die Organigramm-Karte folgt dem
Schalter mit (auch wenn er vom Betriebssystem abweicht); eine exportierte SVG-Datei folgt
weiter der Systemeinstellung des Betrachters. Beide Modi erfüllen WCAG 2.1 AA
(Kontrast ≥ 4,5:1).

## 6. REST-API

| Methode | Pfad                                       | Beschreibung                       |
| ------- | ------------------------------------------ | ---------------------------------- |
| GET     | `/api/health`                              | Healthcheck                        |
| GET     | `/api/meta`                                | Name + Version                     |
| GET     | `/api/documents`                           | History (Liste)                    |
| POST    | `/api/documents`                           | Upload (multipart `files[]`)       |
| GET     | `/api/documents/{uuid}`                    | geparstes Modell (JSON)            |
| GET     | `/api/documents/{uuid}/svg?layout=`        | SVG (alle Layouts)                 |
| GET     | `/api/documents/{uuid}/pdf?paper=`         | PDF/A-3b (A0–A4, ?layout=&scheme=) |
| GET     | `/api/documents/{uuid}/file`               | Originaldatei                      |
| GET     | `/api/documents/{uuid}/export?format=`     | Modell als JSON/TTL (W22, D-66)    |
| GET     | `/api/documents/{uuid}/report`             | Konsistenz-Report + Kennzahlen     |
| GET     | `/api/documents/{uuid}/metrics`            | Kennzahlen (JSON)                  |
| GET     | `/api/documents/{uuid}/metrics.csv`        | Kennzahlen (CSV/Excel)             |
| GET     | `/api/documents/{uuid}/search?q=`          | Volltextsuche (UC 3)               |
| GET     | `/api/documents/{uuid}/reachability?unit=` | Erreichbarkeitsfinder (UC 3)       |
| POST    | `/api/documents/{uuid}/pseudonymize`       | pseudonymisierte Version (UC 5)    |
| DELETE  | `/api/documents/{uuid}`                    | löschen                            |

`svg`, `pdf`, `file` und `export` akzeptieren `?pseudo=1` für pseudonymisierte Exporte (UC 5).

OpenAPI-Schema: `/api/openapi.json`. **Versionierter Vertrag v1:** `/api/v1/...` (eigenes Schema `/api/v1/openapi.json`, Health oeffentlich, Auth/CSRF gelten) — seit W10 **nur lesend** (D-40/D-42): eigener Router mit expliziter GET-Liste (health, meta, documents, …/svg, …/pdf, …/file, …/export, …/report, …/metrics, …/metrics.csv, …/search, …/reachability, compare); Schreibzugriffe liefern 404/405. v0 bleibt der volle Vertrag (D-35, korrigiert in D-42). In `GET /documents` (v0 und v1) ist `expires_at` beim aktuellen freigegebenen Stand je Organigramm `null`, sonst ein Zeitstempel (D-48).

## 7. Barrierefreiheit

Skip-Link („Zum Inhalt springen"), sichtbarer Fokus (3px-Rahmen), alle interaktiven
Elemente per Tastatur erreichbar (die Karte lässt sich mit den Pfeiltasten verschieben),
gesperrte Knöpfe sichtbar gesperrt, SVG-Knoten als `role="button"` mit `tabindex="0"` und
`aria-label`, Statusmeldungen über `aria-live`, `prefers-reduced-motion` wird respektiert,
Texte skalieren bis 200 % ohne Umbruch-Probleme.

## 8. Datenschutz-Hinweis

Hochgeladene Dateien bleiben lokal im Daten-Volume des Containers (`./data`). Im Repo
und in Logs landen keine Originaldaten; die Beispieldateien in `examples/` sind
pseudonymisiert. Siehe [docs/04-datenschutz.md](docs/04-datenschutz.md).

## 9. Bericht (Konsistenz-Report)

Der Tab **Bericht** gilt für das aktuelle Organigramm (Name und Version stehen über der
Überschrift). Oben stehen fünf Kennzahl-Kacheln (Einheiten mit Tiefe, Posten mit unbesetzten,
Ø Referate je Abteilung, Vakanzquote, Breite), darunter links die **Befunde**, nach Schwere
gruppiert (erst Warnungen, dann Hinweise) und über **Alle / Warnungen / Hinweise** filterbar,
rechts **Einheiten je Ebene** als Balken mit Zahl. Jeder Befund zeigt Kürzel, Einheit, Prüfung
und Detail: **Referat ohne Leitung**,
**doppelte Leitungsrolle**, **N.N.-Markierung**, **fehlende Elterndaten** (TTL:
`org:unitOf` auf unbekannte Einheit), **Einheit ohne Posten**. Über **In Karte zeigen →**
springst du direkt zur markierten Einheit in der Karte. API:
`GET /api/documents/{uuid}/report`.

Dazu kommen Hinweise aus dem [Organisationsmodell](08-organisationsmodell.md) (D-52):
**Unbekannter Typ** (der Typ passt zu keiner Kategorie und wird trotzdem übernommen),
**Typvarianten** (gleichartige Typen, einer davon als RDF-Klassenname, typisch nach TTL-Import)
und, nur für Bundesministerien, **Abteilung bzw. Unterabteilung unter GGO-Richtwert** (weniger
als 5 Referate). Das sind Hinweise, keine Fehler. Eine doppelte Leitungsrolle ist ebenfalls ein
Hinweis, weil Doppelspitzen zulässig sind. Unter `by_kategorie` zählt der Report die Einheiten je
Kategorie (Linie, Stab, Leitungsfunktion, Gremium, Beauftragte usw.).

Unter **Alle Kennzahlen als Tabelle** (aufklappbar) stehen die **Kennzahlen** (UC 4) vollständig: Einheiten gesamt, Posten
gesamt, Tiefe/Breite des Baums, **Einheiten auf Ebene …** je D-30-Ebene mit Namen (z. B. Leitung, Abteilung, Referat — dieselben Ebenen wie Farbschema und Baum, W10/R4; tiefer liegende Einheiten heißen „unter Referat“), dazu **Einheiten vom Typ Abteilung** bzw. **vom Typ Referat** exakt nach Typ. Beide Zahlen können verschieden sein: Auf der Abteilungsebene stehen auch Einheiten anderer Typen (Referatsgruppe/Stabsreferat zählen nicht als Referat), Ø Referate pro
Abteilung, vakante Posten und Vakanzquote. Über **„Kennzahlen als CSV (für Excel) exportieren“**
lädtst du sie als CSV (UTF-8-BOM, Semikolon — öffnet direkt in Excel; `?sep=comma` optional).
API: `GET /api/documents/{uuid}/metrics` (JSON), `GET /api/documents/{uuid}/metrics.csv`
(CSV); die Kennzahlen stehen auch im Report unter `metrics`.

## 10. Editor (Syntax-Check & Formatieren)

Im Tab **Editor** (eigener Button in der Menüleiste) steht die Datei des aktuellen Organigramms
(„Bearbeiten“ im Verlauf oder Auswahl oben; **Aktuelles Organigramm laden** lädt sie neu). Ein
Tabwechsel überschreibt ungespeicherte Änderungen nicht. Du kannst den Inhalt direkt im Textfeld
bearbeiten:

- **Syntax prüfen**: `POST /api/check` mit `{filename, content}` — prüft JSON (mit
  Zeile/Spalte) bzw. TTL (rdflib) und danach das Organigramm-Modell; Fehler werden als
  Text (nie als HTML) mit Zeile/Spalte angezeigt, erfolgreich geprüfte Dateien melden
  Einheiten/Posten. Beim Prüfen wird **nichts gespeichert**.
- **Formatieren**: `POST /api/format` — JSON sauber eingerückt (2 Leerzeichen), TTL kanonisch
  per rdflib (Prefixe geordnet; Achtung: Kommentare im TTL gehen dabei verloren).
- **Als Organigramm laden**: schickt den bearbeiteten Inhalt als neuen Upload
  (`POST /api/documents`) — es entsteht eine **neue Version in der History**, die Karte
  wechselt automatisch darauf.

## 11. Versionsvergleich

Im Tab **Versionsvergleich** wählst du zwei Stände aus dem Verlauf („Alt (Basis)“ vs. „Neu
(Vergleich)“). Vorbelegt sind das gerade angesehene Organigramm als „Neu“ und der vorige Stand
desselben Organigramms als „Alt“; gibt es nur einen Stand, ist **Vergleichen** gesperrt. Dann und klickst **Vergleichen**: Der Änderungsbericht listet
**neue/entfernte Einheiten, Verschiebungen, Umbenennungen, Typ- und Postenwechsel** (Rolle/Person/
Status) mit Detail. **In Karte markieren** zeigt den neuen Stand in der Karte mit farbigen
Rahmen: grün = neu, amber gestrichelt = verschoben, blau = geändert; entfernte Einheiten
erscheinen nur im Bericht. API: `GET /api/compare?a=<uuid>&b=<uuid>`,
`GET /api/documents/{uuid}/svg?compare=<alt-uuid>`. Einheiten werden über die stabile `id`
verglichen, sonst über die `uri`.

## 12. PDF/A & Pseudonymisieren

- **PDF hochladen & barrierefrei (W14, D-50):** `.pdf`-Dateien lassen sich wie JSON/TTL hochladen (Datei-Select akzeptiert `.pdf`). Beim Upload wird das PDF mit pikepdf **barrierefrei remediiert** (BITV 2.0/PDF/UA-Grundlagen): Dokumenttitel (DocInfo + XMP), Sprache (`/Lang`, Default `de`), `MarkInfo/Marked`, Strukturbaum (`StructTreeRoot`, falls fehlend) und Lesereihenfolge (`/Tabs /S` je Seite). Gespeichert und als `/file` geliefert wird die remediierte Fassung (`application/pdf`); die Upload-Antwort enthält den Prüfbericht (`pdfua`). Ungültige oder verschlüsselte PDFs werden mit sanitizierter Meldung abgelehnt. Vollständiges Inhalts-Tagging folgt mit W13 (Re-Render aus der maschinenlesbaren Quelle); Pseudonymisieren von PDFs ebenfalls erst nach W13 (409).
- **PDF/A-3b (D-6):** Der PDF-Export ist jetzt archivtauglich: XMP-Metadaten (`pdfaid:part=3`, `conformance=B`), sRGB-ICC-OutputIntent, eingebettete TTF-Schriften (Vera statt Standard-14), PDF 1.7, keine Verschlüsselung — und die maschinenlesbare Quelldatei (JSON/TTL) ist als Attachment mit `AFRelationship=Source` eingebettet (nur PDF/A-3 erlaubt beliebige Anhänge). Digital erzeugte PDFs sind textbasiert, OCR ist nur bei Scans nötig. API: `GET /api/documents/{uuid}/pdf` (liefert PDF/A-3b).
- **Pseudonymisieren:** drei Schritte im Tab (D-56): **1. Organigramm wählen** — es gilt das aktuelle Organigramm oben (im Verlauf öffnet **„Pseudonymisieren“** den Tab mit dieser Datei); **2. Pseudonymisierte Fassung ansehen** — **„In den Verlauf laden und ansehen“** speichert eine pseudonymisierte Kopie (`POST /api/documents/{uuid}/pseudonymize`) und zeigt sie gleich in der Karte; **3. Exportieren** — direkt pseudonymisiert herunterladen, ohne Eintrag im Verlauf: Quelldatei (`/file?pseudo=1`, als `<name>-pseudonymisiert.<ext>` im Quellformat), SVG (`/svg?pseudo=1`), PDF/A (`/pdf?pseudo=1`). Personen werden deterministisch ersetzt („Person 1“, „Person 2", … in sha256-Reihenfolge der Namen — stabil pro Dokument, aber nicht alphabetisch, W9), Personen-URIs auf `example.org/pseudo/...` abgebildet; das Mapping liegt serverseitig im Daten-Volume (`{data_dir}/pseudonym/<uuid>.json`) und nie im Repo. Die pseudonymisierte Quelldatei lädtst du als `<name>-pseudonymisiert.<ext>` im Format der Quelle (JSON/TTL). **W9 (Review R5):** Ersetzung längste Namen zuerst plus Namens-Slugs — E-Mail-Adressen wie `erika.beispiel@…` werden zu `person-1@…`, keine Namensreste; TTL/RDF wird graph-basiert pseudonymisiert (rdflib: Personen-Labels und -URIs), nicht nur per Literal; und ein pseudonymisiertes PDF (`/pdf?pseudo=1`) bettet **nur die pseudonymisierte Quelldatei** als Attachment ein (`<name>-pseudonymisiert.<ext>`) — nie das Original mit Klarnamen (Release-Blocker, D-40). **Prozess (D-45):** Pseudonymisieren darf
  ab Rolle `editor` (kein Vier-Augen-Schritt nötig, da Exporte seit W9 keine Klarnamen mehr enthalten);
  das Mapping gilt pro Dokument und wird mit dem Dokument gelöscht (manuell und bei Auto-Löschung),
  das Verzeichnis `pseudonym/` im Daten-Volume ist nur für die App-UID lesbar (`chmod 700/600`).
- **Pseudonym und Klartext einstellen (W29, D-74):** unter **Einstellungen › Pseudonymisieren**
  (nur `admin`), wirkt auf alle pseudonymisierten Fassungen und Exporte. Der Tab zeigt die
  geltende Regel.
  - **Pseudonym:** Vorlage mit `{n}` für die laufende Nummer, z. B. `Person {n}` (Standard) oder
    `pseudonymisiert {n}`. Ohne `{n}` heißen alle Personen gleich, dann ist nicht mehr
    erkennbar, dass eine Person mehrere Posten hat. Erlaubt sind Buchstaben, Ziffern,
    Leerzeichen und `.,:()/+-`, höchstens 40 Zeichen. Die Nummern bleiben je Dokument gleich,
    auch wenn die Vorlage wechselt; Personen-URIs bleiben nummeriert.
  - **Im Klartext lassen:** Niemanden (Standard), Leitung, bis Staatssekretär:in bzw. Dezernat,
    bis Abteilungsleitung bzw. Amtsleitung oder bis Unterabteilungs- und
    Referatsgruppenleitung. Es zählt die Ebene der Einheit wie im Farbschema „Ebenen“
    (Abschnitt 15). Im Klartext bleiben nur Leitungsposten und ihre Vertretung (Rollen mit
    Leitung, Leiter, Minister, Staatssekretär, Präsident, Direktor, Bürgermeister, Landrat,
    Beigeordnete, Dezernent oder Vertreter) in Linien- und Leitungseinheiten. Persönliche
    Referent:innen, Sekretariate, Stäbe und Beauftragte bleiben pseudonymisiert. Wer auf einem
    solchen Posten im Klartext steht, steht im ganzen Dokument im Klartext, auch in Bemerkungen
    und Kontaktangaben.
  - Welche Ebene im Klartext bleiben darf, entscheidet das Haus (Datenschutz). Standard ist,
    alle zu pseudonymisieren.

## 13. Freigabeprozess

Tab **Freigabe** (vor „Einstellungen“): Status pro Organigramm — **Entwurf → in Prüfung →
freigegeben**, serverseitig erzwungen (`POST /api/documents/{uuid}/status`; ungueltige
Transition → 409). „In Prüfung einreichen“ ab Rolle **editor**, „Freigeben“ und „Zurück auf
Entwurf“ nur **admin**. Nur die Knöpfe, die im aktuellen Status und mit deiner Rolle möglich
sind, sind aktiv; gesperrte Knöpfe sind blass dargestellt. Die Tabelle listet alle Organigramme
mit Status-Badge; der Status steht außerdem im Verlauf und neben dem Titel der Karte. Gilt identisch
fuer `/api/v1`.

## 14. Einstellungen

Tab **Einstellungen** hat zwei gerahmte Gruppen (wie fox_netmap, D-38):

- **Allgemein / Daten & Limits:** Laufzeit-Einstellungen als Formular — Theme
  (`auto`/`hell`/`dunkel`), Sprache (de/en), max. Upload-Größe (MB), max. Dateien pro Upload,
  Historie löschen nach (Tagen), max. Organigramme in der Historie. **Speichern** sendet
  `PATCH /api/settings` (nur **admin**, sonst 403; ungültige Werte → 422) und persistiert in
  der `settings`-Tabelle im Daten-Volume — beim nächsten Start gewinnt der gespeicherte Wert
  gegenüber der Umgebung. `GET /api/settings` liefert ausschließlich diese Felder, nie
  Secrets oder Container-Variablen. Theme/Sprache wirken sofort (H/D-Schalter bzw. UI-Sprache).
  **W10/R9:** Senken von Retention/Cap fragt vorher nach — `PATCH /api/settings?dry_run=1`
  liefert `would_delete`, die UI bestätigt mit der Zahl; die Auto-Löschung läuft nur noch bei
  Upload und Start, nicht bei jedem Listenaufruf (kein Datenverlust ohne Bestätigung).
  **Aktueller Stand (D-48):** Je Organigramm (gleicher Titel) bleibt der **neueste
  freigegebene** Stand von Aufbewahrungsfrist und Obergrenze verschont, auch über die Frist
  hinaus. Alles andere fällt automatisch raus: ältere freigegebene Stände, Entwürfe und Stände
  in Prüfung. Wird ein neuerer Stand freigegeben, rückt er nach, und der bisherige fällt unter
  die normale Frist. Die Obergrenze gilt nur für die übrigen Stände; geschützte zählen nicht mit.
  In der Historie steht beim geschützten Stand „bleibt (aktueller Stand)“ statt eines
  Löschdatums. Von Hand löschen kann ein Admin jeden Stand. Limits gedeckelt: max. 64 MB pro Datei, 20 Dateien pro Upload
  (Container `mem_limit: 512m`).
  **Container-Einstellungen** (Host, Port, Datenverzeichnis, Auth, Proxy-Vertrauen:
  `ORGT_HOST`, `ORGT_PORT`, `ORGT_DATA_DIR`, `ORGT_AUTH_*`, `ORGT_FORWARDED_ALLOW_IPS`) bleiben
  Umgebungsvariablen und werden im Tab nicht angeboten (Hinweis im Formular, siehe
  `.env.example` und docs/05-betrieb.md).
- **Benutzer & Rollen** (nur mit `ORGT_AUTH_ENABLED=true`, nur für **admin** sichtbar):
  Benutzer verwalten — `view` (nur Lesen), `editor` (plus Upload/Bearbeiten/Einreichen),
  `admin` (plus Löschen/Freigeben/User-Verwaltung). API: `GET/POST/DELETE /api/users` (admin
  only; letzter admin nicht löschbar). User-Store mit pbkdf2-Hashes liegt im Daten-Volume
  (`{data_dir}/users.json`), nie im Repo und nie Klartext in API/Logs. Ohne Store greift der
  Env-Fallback (`ORGT_AUTH_USER`/`ORGT_AUTH_PASS`, Rolle admin).

## 15. Organisationsmodell (Behörde, Kommune, Aufsicht)

Die Vorgabe dazu steht in [docs/08-organisationsmodell.md](08-organisationsmodell.md) (D-52,
D-54). Quelldateien dürfen zusätzliche Angaben enthalten, alle optional:

- **An der Organisation:** Träger (Bund, Land, Kommune, mittelbar), Behördenstufe, Bundesland,
  Gemeindeschlüssel (AGS) und Rechtsform. Bei einer **Kommune** gliedert das Tool nach
  Verwaltungsspitze → Dezernat → Amt/Fachbereich → Fachdienst/Abteilung/Sachgebiet. Eine
  kommunale Abteilung steht damit im Baum, im Farbschema „Ebenen“ und in den Kennzahlen unter dem
  Amt. Abteilungs- und Referatszahlen des Bundes zeigen die Kennzahlen dann als „—“.
- **An der Einheit:** Ebenen-Label (gewinnt vor dem Typ) und KGSt-Kennziffer.
- **Am Posten:** Vertretung und Bemerkung. Ein Statustext wie „Stellvertretung“ oder
  „Vorsitzender“ ist kein Status; er bleibt stehen und wird zusätzlich als Bemerkung geführt.
- **Beziehungen außerhalb der Linie:** Dienst-, Rechts- und Fachaufsicht sowie „betreut“. Eine
  Aufsicht darf auf eine Organisation außerhalb des Dokuments zeigen, etwa die Kommunalaufsicht
  durch den Kreis. Steht eine Zuständigkeit nur im Namen einer Leitungsfunktion („Parlamentarische
  Staatssekretärin (Abteilungen A und B)“), legt das Tool die Beziehung an und markiert sie als
  abgeleitet.
- **Anbindung** (`angebunden`, D-61): Eine freistehende Einheit, etwa eine Parlamentarische
  Staatssekretärin, ein Gremium oder Beauftragte, steht im Baum seitlich neben der Einheit, an die
  sie angebunden ist, und ist mit ihr durch eine Linie verbunden, wie ein Stab. Sie ist dieser
  Einheit nicht unterstellt: Bericht, Kennzahlen und Ebenen zählen sie weiter als eigene Wurzel. Das
  gilt nur für Einheiten ohne übergeordnete Einheit und ohne eigene Untereinheiten, nicht für die
  Hauptorganisation und nicht als Kette; sonst meldet der Bericht „Anbindung nicht gezeichnet“. Im
  PDF bleibt die Einheit auf der Seite ihres Ziels. Die übrigen Layouts zeigen sie weiter frei.

Im Detail-Panel der Karte erscheinen diese Angaben, wenn die Quelle sie liefert, dazu die
Beziehungen der gewählten Einheit. Die Suche findet auch Vertretung und Bemerkung, der
Versionsvergleich meldet einen Wechsel der Vertretung. Der Bericht prüft die Angaben (unter
anderem doppelte IDs, Zyklen, Beziehungen ins Leere, Widerspruch zwischen `org:unitOf` und
`org:hasUnit`, abweichende Kürzel); in TTL wird eine fehlende Richtung von `org:unitOf` bzw.
`org:hasUnit` ergänzt. Beispiel: `examples/kommune-beispiel.json`. Beim Pseudonymisieren wird
die Vertretung wie ein Personenname ersetzt.

## 16. Erstellen: Organigramm aus einem PDF (W13)

Im Tab **Erstellen** (D-57) wird aus einem PDF wieder ein maschinenlesbares Organigramm (JSON
oder TTL). Das PDF muss vorher im Tab Organigramm hochgeladen sein. Nach dem Upload eines PDFs
bietet die Statuszeile **Organigramm aus diesem PDF auslesen** an, im Verlauf hat jede PDF-Zeile
die Aktion **Auslesen**.

1. **Auslesen.** Enthält das PDF die eingebettete Quelldatei (alle PDFs aus fox_orgtool), wird
   sie unverändert übernommen: **Quelldatei übernehmen**. Sonst liest das Werkzeug das Layout:
   Text im Kasten ergibt Name, Typ, Kürzel und Posten; die übergeordnete Einheit kommt aus den
   Kürzeln („Referat DS I 5“ unter „Unterabteilung DS I“), sonst aus den Verbindungslinien,
   zuletzt aus der Lage auf der Seite.
2. **Prüfen.** Ein Balken zeigt, wie viele Einheiten schon geprüft sind. Jede Einheit steht als
   Karte mit **Sicherheit** und Grund und den Feldern Name, Typ, Kürzel, Übergeordnet und
   Angebunden an. Vorgewählt ist **Nur unsichere zeigen**. Im Feld **Angebunden an** lässt sich eine freistehende Einheit (ohne übergeordnete Einheit) an eine
   andere anbinden, siehe Abschnitt 15. **Unsicher**
   ist eine Einheit, wenn ihre übergeordnete Einheit nur aus der Lage geschlossen wurde, mehrere
   Verbindungen möglich waren, Kürzel und Linie sich widersprechen, der Typ nicht erkannt oder der
   Text im PDF gekürzt ist. Die Felder lassen sich in der Karte korrigieren; **Ausschließen** nimmt
   eine Einheit heraus (**Wieder aufnehmen** macht das rückgängig).
3. **Bestätigen und speichern.** Jede unsichere Einheit wird einzeln mit **Bestätigen** bestätigt
   oder ausgeschlossen; einen Sammel-Knopf gibt es bewusst nicht (Regel „nie raten“). Die Leiste
   am unteren Rand nennt, was noch offen ist. Erst dann ist **Bestätigte Fassung speichern** möglich, als JSON oder TTL. Der Server prüft das noch einmal.
   Das neue Organigramm liegt als Entwurf im Verlauf und öffnet sich in der Karte.

**Organigramme aus der Bundesverwaltung** haben einen festen
Kastenaufbau: oben fett das Kürzel oder das Typwort („Abteilung S“, „SB I 2“, „Stabstelle“), darunter
der Name, darunter fett die Person mit Amtsbezeichnung. Das Werkzeug liest das so:

- Der **Typ** kommt aus dem Kopfwort oder dem Kürzel („S 1“ ist ein Referat, „SB I“ eine
  Unterabteilung), die **Person** nur aus der fetten Zeile mit Amtsbezeichnung (MinDir, MinR, RD,
  ORR, TB …). „N.N.“ wird zum unbesetzten Posten, ein Stern mit Fußnote („\* Ansprechperson bis
  auf Weiteres“) zur Bemerkung am Posten.
- Leitungskästen (Minister, Staatssekretär, Parlamentarische Staatssekretäre) liefern Titel, Person,
  „Pers. Ref.“ und die Zuständigkeit „(Abteilungen …)“. Beim Staatssekretär stehen die genannten
  Abteilungen sicher unter ihm; bei Parlamentarischen Staatssekretären ist das nur eine Bemerkung.
- Eine **gestrichelte Linie** quer durch einen Kasten trennt zwei Einheiten. Der Kasten **Ständige
  Vertretung der Abteilungsleitung** wird ein Posten der Abteilung, keine eigene Einheit.
- Unsichtbarer Text, den Office beim PDF-Export zusätzlich ablegt, wird ignoriert; umbrochene
  Wörter werden zusammengesetzt („Parlaments-“ und „angelegenheiten“), „Stand: TT.MM.JJJJ“ wird
  die Version.

**Zusatzinformationen.** Freier Text ohne Kasten zu Beauftragten, Personalrat, Gleichstellung,
Datenschutz und Ähnlichem erscheint als eigene Karte mit dem Hinweis **Zusatzinformation**, immer
unsicher und ohne übergeordnete Einheit. Einträge wie „Beauftragter für den Datenschutz - RD …“
oder „ORR … (Vors.)“ werden zu Posten mit Rolle und Person.

Personen übernimmt das Werkzeug nur von diesen festen Stellen; alles andere bleibt Rollen-Text.
Grenzen: höchstens 20 Seiten und 2000 Einheiten je PDF. API: `POST
/api/import/pdf/{uuid}/analyse` (Vorschlag, speichert nichts) und `POST /api/import/pdf/{uuid}/save`
(`{format, title, version, units}` oder `{embedded: true}`), beide ab Rolle editor.

## 17. Erstellen: Organigramm mit dem Assistenten (W15)

Im Tab **Erstellen** führt **Mit dem Assistenten** in fünf Schritten zu einem neuen Organigramm,
ohne dass eine Datei vorliegen muss. Vorgeschlagene Ebenen, Bezeichnungen und Leitungsrollen
kommen aus dem Organisationsmodell (Abschnitt 15). Der Assistent ergänzt nichts, was du nicht
einträgst. Jeder Schritt wird geprüft, bevor es weitergeht; Fehler stehen oben im Kasten
**Bitte prüfen**, der Cursor springt in das betroffene Feld.

1. **Organisation.** Name und Träger sind Pflicht (Bund, Land, Kommune, mittelbare Verwaltung).
   Hake außerdem **Matrix-Organisation** an, wenn das Organigramm als Matrix dargestellt werden
   soll (W33): Dann folgt nach den Einheiten ein sechster Schritt **Matrix-Raster** mit Titel,
   verantwortlicher Einheit sowie Zeilen und Spalten (Schlüssel der Einheiten, kommagetrennt).
   Je nach Träger kommen Behördenstufe (Bund, Land), Bundesland (Land, Kommune), Gemeindeschlüssel
   (Kommune) oder Rechtsform (mittelbar) dazu. Titel und Version sind vorbelegt.
2. **Ebenen.** Die Ebenen unter der Leitung, etwa im Bund Leitungsfunktion, Abteilung,
   Unterabteilung und Referat, in der Kommune Dezernat, Amt und Sachgebiet. Pflichtebenen sind fest
   gesetzt; Unterabteilungen sind zunächst abgewählt, weil sie nur bei sachlicher Notwendigkeit
   vorgesehen sind. Wo es mehrere Bezeichnungen gibt (Amt oder Fachbereich), wählst du eine.
3. **Einheiten.** **+ Untereinheit** legt eine Einheit direkt darunter an, mit dem Typ der
   nächsten Ebene vorgewählt. Stabsstellen, Projektgruppen, Beauftragte, Gremien und Personalrat
   lassen sich an jeder Einheit anlegen. **Entfernen** nimmt die Einheit mit allen Untereinheiten
   heraus und lässt sich rückgängig machen. Kürzel müssen eindeutig sein.
4. **Posten und Kontakt.** Je Einheit ist die übliche Leitungsrolle vorgeschlagen (z. B.
   Referatsleitung). Status nur besetzt, unbesetzt oder vertreten. Personen nur eintragen, wenn die
   Angabe veröffentlicht werden darf; ein Posten ohne Person ist gültig. Dazu optional E-Mail,
   Telefon, Webadresse und Anschrift.
5. **Prüfen und speichern.** Zusammenfassung, Hinweise aus dem Konsistenz-Bericht (zum Beispiel
   weniger als fünf Referate je Abteilung im Bund) und eine Vorschau. **In den Verlauf speichern**
   legt das Organigramm als JSON oder TTL als Entwurf ab und öffnet es in der Karte.

Die Eingaben liegen nur im Speicher des Browsers, nicht in einem lokalen Speicher; ein Neuladen
der Seite verwirft sie. **Neu beginnen** fragt einmal nach. Beziehungen außerhalb der Linie
(Aufsicht, „betreut“) legt der Assistent nicht an, dafür gibt es den Editor. API: `GET
/api/create/vorlagen`, `POST /api/create/check` (prüft, speichert nichts) und `POST
/api/create/save`, alle ab Rolle editor.

## 18. Oberfläche (Design „Ruhige Werkbank“, W20)

Seit W20 (D-62) hat die App eine ruhige, sachliche Hülle:

- **Seitenleiste links:** die Bereiche in drei Gruppen, **Ansehen** (Organigramm, Bericht,
  Versionsvergleich), **Erstellen** (Erstellen, Editor, Pseudonymisieren) und **Verwalten**
  (Freigabe, Einstellungen). Unten der Hinweis, dass alle Daten lokal bleiben, und der Schalter
  **Hell / Dunkel**. In schmalen Fenstern (unter 900 px) rückt die Seitenleiste nach oben.
- **Kopfzeile:** das aktuelle Organigramm mit Status, **+ Hochladen**, die Suche mit Kürzel
  `Strg`+`K` (auf dem Mac `⌘`+`K`; im Feld wird das passende Kürzel angezeigt) und das Menü
  **Exportieren** (Papierformat, PDF/A, SVG). Das Kürzel greift nicht, solange der Fokus in einem
  Eingabefeld liegt, damit es Texteingaben nicht stört.
- **Karte:** nimmt die ganze Fläche ein. Unten mittig schwebt die **Ansichtsleiste** mit Layout,
  Farbschema und Zoom. Das Detail-Panel erscheint nur, wenn eine Einheit gewählt ist.
- **Schrift und Farben:** Inter, lokal mitgeliefert (keine Schrift von fremden Servern), und
  neue Grundwerte für hell und dunkel. Alle Text- und Fokusfarben sind auf Kontrast geprüft
  (WCAG 2.1 AA, Test `tests/test_ui_tokens.py`).
- **Karten (W21):** Jede Einheit ist eine Karte mit Kopfzeile aus Kürzel und Typ (klein, in
  Großbuchstaben) und dem Namen darunter. Die Hauptorganisation steht in der Akzentfarbe. Ein
  Farbschema färbt den Kürzel-Chip (ohne Kürzel einen Punkt), nicht die ganze Karte; eigene
  Dokumentfarben füllen weiter die Karte. Die gewählte Einheit hat einen Akzentrand mit weichem
  Ring. Linien erreichen mindestens 3:1 Kontrast. Der PDF-Druck behält seine Kästen mit Posten.
- **Bericht und Prüfschritt (W21):** Kennzahl-Kacheln, gruppierte Befunde und Balken je Ebene
  (Abschnitt 9); im Prüfschritt eine Karte je Einheit mit fester Fußleiste (Abschnitt 16).
- **Bewegung:** Panels und Menüs blenden in 150–200 ms ein. Ist im System „Bewegung reduzieren“
  gesetzt, wird nur überblendet.

## 19. Erscheinungsbild: Branding-Profile (W25)

Unter **Einstellungen › Erscheinungsbild** lässt sich die Oberfläche in den Farben eines Hauses
einfärben (nur admin).

- **Profil importieren (.json):** Das Profil legt für hell und dunkel je 18 Farbrollen fest
  (Hintergrund, Fläche, Seitenleiste, Text, Akzent, Hauptknopf, Fehler, Linien, Fokus usw.),
  dazu bis zu 10 Zweigfarben für die Farbschemata, die Schrift (Inter oder Open Sans), die
  Knopfform (abgerundet oder Pille) und den Namen in der Seitenleiste.
- **Prüfung vor dem Speichern:** Jede Farbe wird gegen ihren Grund geprüft: Text 4,5:1, Linien
  und Fokus 3:1 (WCAG 2.1 AA). Verfehlt ein Paar die Regel, wird das Profil **nicht**
  übernommen; die Prüftabelle zeigt, welches Paar fehlt und wie viel.
- **Profil herunterladen:** liefert das aktive Profil, ohne Profil den Standard als Vorlage zum
  Anpassen. Ein neutrales Beispiel liegt in `examples/branding-beispiel.json`.
- **Logo:** SVG oder PNG, bis 512 KB, erscheint in der Seitenleiste und auf der Anmeldeseite.
- **Organigramm einfärben:** „Organigramm am Bildschirm im Profil einfärben“ (Standard an) färbt
  Karten, Linien und Auswahl; „Auch SVG- und PDF-Export einfärben“ (Standard aus) gilt für die
  Exporte. Beide Schalter werden mit **Speichern** übernommen. Im PDF gelten die hellen Farben
  des Profils.
- **Auf Standard zurücksetzen** entfernt das Profil; das Logo bleibt, bis es eigens entfernt
  wird.

Profile, Logos und Hausschriften bleiben im Daten-Volume (`./data/branding/`) und gehören nicht ins
Repo.

## 20. Physik-Ansicht (W26)

Die Physik-Ansicht (Layout **Physik**) zeigt das Organigramm als Netz: Einheiten als Kreise,
Unterstellungen als Linien. Seit W26 (D-70):

- **Aufgeräumt von Anfang an:** Die Berechnung startet aus der Baumanordnung, dadurch verdrehen
  sich die Äste nicht. Referate liegen als Stern um ihre (Unter-)Abteilung, größere Teilbäume
  bekommen mehr Abstand. Kreise überlappen sich nicht. Freistehende Einheiten bleiben nah bei der
  Hauptorganisation, angebundene Einheiten (Abschnitt 15) liegen bei ihrem Ziel und sind
  gestrichelt verbunden.
- **Beschriftung:** steht auf der vom Elternknoten abgewandten Seite und weicht anderen Texten,
  Kreisen und Linien aus. Fehlt der Platz, erscheint das Kürzel. Der volle Name steht im Tooltip
  beim Überfahren. Die Hauptorganisation steht in der Akzentfarbe.
- **Einpassen:** Die Karte passt beim Öffnen ganz ins Fenster.
- **Nachbarn:** Überfahren, Fokus oder Auswahl einer Einheit hebt ihre direkten Nachbarn und
  Linien hervor, der Rest tritt zurück.
- **Verschieben:** Knoten mit der Maus ziehen; verbundene Einheiten gehen federnd mit (Referate
  stärker als verzweigte Einheiten). Mit der Tastatur: Einheit fokussieren und `Alt`+Pfeiltasten
  (mit `Umschalt` in kleinen Schritten). **Anordnung zurücksetzen** in der Ansichtsleiste stellt
  die berechnete Anordnung wieder her. Verschobene Positionen gelten nur in dieser Sitzung;
  SVG- und PDF-Export nutzen die berechnete Anordnung.

## 21. Darstellung anpassen (W28)

Reihenfolge und Farbe einzelner Kästchen lassen sich direkt in der Karte ändern, ohne die Datei
im Editor zu bearbeiten (D-73). Das geht für JSON und TTL ab der Rolle `editor`.

- **Reihenfolge:** Einheit anklicken, in der Detailansicht unter **Darstellung** auf
  **◀ Nach links** oder **Nach rechts ▶**. Die Einheit tauscht den Platz mit ihrer Nachbarin
  unter derselben übergeordneten Einheit. In senkrechten Spalten heißt das nach oben oder unten.
  Ohne Angabe gilt wie bisher die Sortierung nach Kürzel (D2 vor D10). Die Reihenfolge gilt in
  allen Ansichten und im PDF. In der Datei steht sie als `layout.order` (JSON) bzw.
  `orgt:reihenfolge` (TTL).
- **Farbe:** unter **Farbe** eine Farbe wählen oder **Farbe entfernen**. Die Schrift wird
  automatisch dunkel oder weiß, je nachdem, was besser lesbar ist. Erreicht keine von beiden
  4,5:1 (WCAG 2.1 AA), wird die Farbe nicht übernommen und der Grund angezeigt. Eigene Farben
  erscheinen mit dem Farbschema **Aus (Dokumentfarben)**, das beim Wählen einer Farbe
  eingestellt wird. In der Datei steht sie als `layout.bgColor` bzw. `orgt:hintergrundfarbe`.
- **Speichern:** Änderungen erscheinen sofort als Vorschau, gespeichert wird noch nichts. Oben in
  der Karte steht dann **Als neue Version speichern** und **Verwerfen**. Gespeichert wird als
  neues Dokument im Verlauf (Status Entwurf, Titel mit dem Zusatz „Darstellung angepasst“). Das
  Original bleibt unverändert, auch wenn es freigegeben ist.
- **Eindeutige IDs:** Einheiten ohne eigene `id` bekommen beim Einlesen eine Ersatz-ID, die sich
  wiederholen kann. Für solche Einheiten zeigt die Detailansicht einen Hinweis statt der Knöpfe.
  Abhilfe: im Tab **Editor** jeder Einheit eine `id` geben.
- **Querbeziehungen:** „betreut“, Dienst-, Fach- und Rechtsaufsicht (Abschnitt 15) zeichnet die
  Karte als gestrichelte Linie mit eigenem Muster je Art, im Baum mit Pfeil zur betreuten bzw.
  beaufsichtigten Einheit. Die Legende steht unter dem Titel, Name und Richtung auch im Tooltip
  und in der Detailansicht. Der Schalter **Querbeziehungen** in der Ansichtsleiste blendet sie
  aus, SVG- und PDF-Export folgen der Einstellung. Beziehungen zu Einheiten außerhalb des
  Dokuments erscheinen nur in der Detailansicht. Eine Einheit hat weiter genau eine
  übergeordnete Einheit; eine volle Matrix-Organisation mit zwei Unterstellungen bildet das Tool
  nicht ab.
- **Farben aus der Datei:** Seit W28 erscheinen Dokumentfarben (`layout.bgColor`) auch in der
  Karte im Browser. Vorher zeigte sie nur das PDF, weil die Kartenfarbe aus dem Stylesheet sie
  überdeckte.

## 22. Matrix-Organisation (W30)

Manche Organisationen kreuzen zwei Linien, etwa Schichten (Zeilen) und Streams (Spalten) einer
Programmorganisation (D-75). Das Tool zeigt das als Raster.

- **Angabe in der Datei:** ein Block `matrix` mit Zeilen und Spalten als Einheiten-IDs, siehe
  `docs/08-organisationsmodell.md` und `examples/matrix-beispiel.json`. Zeilen und Spalten sind
  normale Einheiten des Dokuments (mit Posten, Kürzel, Farbe). Jede davon braucht eine eigene,
  eindeutige `id`. Ohne diese Angabe ändert sich nichts.
- **Fehler in der Angabe:** Unbekannte, mehrfach vergebene oder doppelt genannte IDs lässt das
  Tool weg und meldet sie im Bericht (Warnung „Matrix-Angabe“) und bei **Prüfen** im Editor.
  Bleibt keine Zeile oder Spalte übrig, ist die Ansicht „Matrix“ gesperrt, und ein Hinweis
  unter der Karte nennt den Grund.
- **Ansicht „Matrix“:** in der Ansichtsleiste wählbar, sobald das Dokument eine Matrix hat. Ein
  Hinweis unter der Karte weist darauf hin. Oben stehen die Leitung bis zur verantwortlichen
  Einheit als Balken, darunter das Raster mit Spalten- und Zeilenköpfen, rechts die übrigen
  Einheiten unter der Leitung (z. B. ein Programmbüro). Köpfe und Balken sind wie im Baum
  anklickbar und mit der Tastatur erreichbar; Screenreader lesen das Raster als Tabelle.
- **Zellen:** vorerst leer. Die Datei kann schon Zellen mit `row`, `column` und `label` führen;
  Aufgaben in den Zellen kommen in einer späteren Welle.
- **Reihenfolge:** wie in der Datei. **◀ Nach links** / **Nach rechts ▶** in der Detailansicht
  (Abschnitt 21) verschiebt auch Spalten und Zeilen im Raster.
- **Baum:** Unter der verantwortlichen Einheit stehen erst die übrigen Einheiten, dann die
  Spalten, dann die Zeilen, nicht mehr gemischt.
- **Export:** SVG und PDF in der Ansicht „Matrix“ (PDF immer auf einer Seite), JSON und TTL
  behalten die Angabe.
