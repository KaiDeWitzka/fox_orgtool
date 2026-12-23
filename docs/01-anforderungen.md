# Anforderungen und Use Cases

Ziel: internes Werkzeug, das aus JSON- oder TTL(RDF)-Dateien Publikationsformate eines
Organigramms erzeugt (SVG für Webseiten-Einbettung, PDF für Druck/Dokumentation, später
weitere Formate). Quelle ist der Export des Open-Source-Organigramm-Tools (JSON und
TTL/RDF mit W3C-ORG-Vokabular). Die Use Cases werden in Wellen (W0–W8) abgearbeitet; der
Stand steht in `docs/produktionsreife/STAND.md`.

Übergeordnete Anforderungen: BITV 2.0 / WCAG 2.1 AA (Pflicht), IT-Grundschutz und
Datenschutz (Originaldaten nie ins Repo, Pseudonymisierung als wiederverwendbarer
Schritt), alles dokumentiert, CI mit Sicherheitsscans + SBOM, gehärtetes Docker-Image.

## Welle 1 (W1) — UC 1a: Visualisierung & Darstellung (Kern)

- Upload von JSON/TTL (auch mehrere Dateien, Drag & Drop), History aller Uploads
- Interaktive Web-Version: zoombare SVG-Karte, Klick-Details pro Einheit (Rollen,
  Stellvertretung, Zweck, Kontakt/Adresse), barrierefrei (Tastatur, aria, Kontrast)
- Layouts: Baum (Klassik) + „Indented Tree“ ✅ + Sunburst ✅ + Radial (Node-Link im Kreis, wie Referenzbild) ✅; Treemap ✅ (W23, D-67) + Physik-Layout mit Drag&Drop ✅ (W24, D-68) + Poster-Druck (A0) ✅
- Export: SVG-Datei + PDF (Papierformat aus dem Dokument bzw. wählbar A0–A4)
- H/D-Umschalter für Hell/Dunkel (persistiert, `prefers-color-scheme`-Default)

## Welle 2 (W2) — UC 2: Datenqualität & Prüfung ✅ (erledigt 2026-11-28)

Konsistenz-Report pro Dokument: Referat ohne Leitung, doppelte Leitungsrollen,
Einheiten mit „N.N.“-Markierungen, fehlende Elterndaten (TTL: `org:unitOf` auf
unbekannte Einheit) — als Bericht in der UI und per API.

## Welle 3 (W3) — UC 1b: Version-Vergleich ✅ (erledigt 2026-11-28)

Diff zweier Stände (neue/entfernte Einheiten, Verschiebungen, Umbenennungen, Typ-/Postenwechsel)
als Änderungsbericht (Tab „Versionsvergleich“ + `GET /api/compare?a=&b=`) und farblich markierte
Karte (`/svg?compare=<alt-uuid>`: neu=grün, verschoben=amber, geändert=blau). Einheiten-Match über
stabile `id`, sonst `uri`.

## Welle 4 (W4) — UC 3: Suche & Finden ✅ (erledigt 2026-11-29)

- „Wer ist zuständig für …?“ — serverseitige Volltextsuche über Einheiten + Rollen +
  Zwecke (aktuell clientseitig in der Karte; Ausbau mit Trefferliste + API)
- Kontakt-/Erreichbarkeitsfinder aus `contact`-/`address`-Feldern und
  Stellvertretungs-Ketten (`positionsstatus` „Stellvertretung“/„Ansprechperson“)

## Welle 5 (W5) — UC 4: Auswertungen / Controlling ✅ (erledigt 2026-11-29)

Kennzahlen pro Dokument: Einheiten pro Ebene, Ø Referate pro Abteilung, Vakanzquote
(N.N./unbesetzt), Tiefe/Breite des Baums — als CSV/Excel-Export und im Report.

## Welle 6 (W6) — UC 5: Archivierung & Compliance ✅ (erledigt 2026-11-30)

- PDF/A-3b statt „nur“ PDF (beschlossen): Langzeitarchivierung für Behörden mit XMP-
  Metadaten, eingebettetem sRGB-ICC-Profil, eingebetteten Schriften (TTF) und der
  maschinenlesbaren Quelle (JSON/TTL/CSV) als eingebettete Datei; OCR nur bei Scans nötig
- Pseudonymisierung als wiederverwendbarer Schritt: Personen/Kontakte werden
  deterministisch ersetzt (Mapping serverseitig im Daten-Volume, nie im Repo), Export
  als pseudonymisierte JSON/TTL/SVG/PDF

## Welle 7 (W7) — UC 6: Betrieb & Integration ✅ (erledigt 2026-11-30)

- Versionierte REST-API (`/api/v1/...`) mit stabilem Vertrag für Intranet/Ticketsystem
  (OpenAPI-Schema, Health, Meta); Web-UI und Docker-Build existieren bereits ab W0/W1

## Welle 8 (W8) — UC 7: Freigabeprozess ✅ (erledigt 2026-11-30)

- Einfache Benutzerverwaltung mit Rollen in den Einstellungen (z. B. admin/editor/view)
  auf Basis der bestehenden Auth; Freigabeprozess pro Organigramm
  (Status: Entwurf → in Prüfung → freigegeben), serverseitig erzwungen

## Welle 9 (W9) — UC 8: Syntax-Check & Editor (JSON/TTL)

- Neuer Tab „Editor“ in der Menüleiste: Datei aus der History laden/bearbeiten (Textarea),
  Syntax prüfen (JSON mit Zeile/Spalte, TTL via rdflib + Modell-Check), sauber formatieren
  (JSON indent 2, TTL kanonisch), bearbeitet als neues Organigramm in die History laden
- API: `POST /api/check`, `POST /api/format` (Body `{filename, content}`, ohne Speichern,
  gleiches Größenlimit wie Upload, Fehlermeldungen sanitizert — nie Dateiinhalt/Stacktrace)
- Sicherheit: Fehler-Rendering per textContent (kein HTML), CSRF-Middleware gilt für die
  POSTs; Barrierefreiheit: Textarea mit Label, Status via aria-live, Tastatur bedienbar

## Welle 13 (W13) — UC 9: PDF2JSON & PDF2TTL ✅ (erledigt 2026-12-02, D-58)

- Use Case: ein als PDF vorliegendes Organigramm (z. B. öffentlich verfügbares BMDS-Organigramm,
  siehe D-46) wieder in das maschinenlesbare Quellformat (JSON/TTL) zurückführen — PDF2JSON und
  PDF2TTL als Import-Richtung neben JSON/TTL → SVG/PDF
- Anforderungen (noch zu schärfen): Textextraktion aus dem PDF, Struktur-Erkennung
  (Einheiten, Posten, Hierarchie), Zuordnung zu den bestehenden Parsern/Models; Qualität über
  Konsistenz-Report (UC 2) sichtbar machen; nie still raten — unklare Stellen markieren
- Umsetzung als eigener Wave mit Tests (z. B. öffentliches Beispiel-PDF + erwartetes JSON/TTL)
- **Oberfläche (D-57):** gemeinsamer Tab **„Erstellen“** mit W15, Einstieg „Aus PDF“. Ablauf:
  PDF wählen → **Prüfschritt** (Tabelle der erkannten Einheiten, Posten und Ebenen; unsichere
  Erkennungen markiert und erst nach Bestätigung übernommen, Regel „nie raten“ aus
  `docs/08-organisationsmodell.md`) → als JSON/TTL in den Verlauf speichern. Zusätzliche Einstiege:
  nach dem Upload eines PDFs der Hinweis „Organigramm aus diesem PDF auslesen?“ und dieselbe Aktion
  in der PDF-Zeile des Verlaufs. Der Editor bleibt für vorhandene JSON-/TTL-Dateien zuständig.
- **Umgesetzt (D-58):** `app/pdfimport.py` (eingebettete Quelle, sonst Layout über pdfminer.six:
  Kästen, Kürzel-Hierarchie, Verbindungslinien, Lage), `app/writer.py` (JSON/TTL verlustfrei),
  `POST /api/import/pdf/{uuid}/analyse` und `/save`, Tab „Erstellen“. Tests:
  `tests/test_pdfimport.py`, UI-DOM
- **Nachbesserung (W18, D-60, Kai 2026-12-03):** am öffentlichen BMDS-Organigramm gemessen
  (Datei nur lokal). Bundesschema (Kopf fett, Name, Person fett), Typ aus dem Kürzel, Personen mit
  Amtsbezeichnung, unsichtbare Textebene ignoriert, gestrichelt geteilte Kästen, Ständige
  Vertretung als Posten, Zuständigkeit des Staatssekretärs, „Stand:“ als Version, Fußnote mit
  Stern, Zusatzinformationen aus freiem Text (Beauftragte, Personalrat, Gleichstellung) im
  Prüfschritt. Tests: `tests/test_pdfimport_bund.py`
- **Anbindung freistehender Einheiten (W19, D-61, Kai 2026-12-03):** Beziehung `angebunden`
  (keine Unterstellung), Spalte „Angebunden an“ im Prüfschritt, im Baum seitlich am Ziel mit Linie
  (z. B. Parlamentarische Staatssekretäre am Minister). Tests: `tests/test_anbindung.py`
- Danach möglich (bisher bis nach W13 zurückgestellt): vollständiges Tagging des barrierefreien
  PDFs durch Neu-Rendern aus der Quelle (W14) und Pseudonymisieren von PDFs

## Welle 14 (W14) — UC 10: PDF nachträglich barrierefrei machen ✅ (erledigt 2026-12-02, D-50)

- Use Case: ein bestehendes PDF (z. B. öffentlich veröffentlichtes Organigramm-PDF, D-46 in PR #50)
  nachträglich barrierefrei machen — BITV 2.0 / PDF/UA: Dokumenttitel, Sprache, Lesereihenfolge,
  Strukturbaum (Tags), Alt-Texte
- Ansätze (noch zu wählen): Re-Render aus der maschinenlesbaren Quelle (JSON/TTL), falls
  vorhanden — sauberste Tagging-Qualität; sonst Tagging des vorhandenen PDFs (pikepdf:
  Strukturbaum, MarkInfo, Lang, Title). Ausgabe: barrierefreies PDF + Prüfbericht (veraPDF o. ä.)
- Tests: barrierefreies PDF behauptet Title/Lang/StructTreeRoot/Marked; veraPDF-Check in der CI
  (optional, D-34-Hinweis)

## Welle 16 (W16) — Organisationsmodell: Kategorien + Plausibilitätshinweise ✅ (erledigt 2026-12-02, D-52)

- Vorgabe: `docs/08-organisationsmodell.md`
- Kategorie je Einheit nach Abschnitt 6.2 aus dem Typ, Zählung im Bericht
- Hinweise: unbekannter Typ, Typvarianten, GGO-Richtwerte Abteilung/Unterabteilung (nur Bund);
  doppelte Leitung ist ein Hinweis
- Tests: `tests/test_orgmodell.py`

## Welle 17 (W17) — Organisationsmodell: Träger, Relationen, Positionsfelder ✅ (erledigt 2026-12-02, D-54)

- Organisation mit Träger (Bund/Land/Kommune/mittelbar), Behördenstufe, Bundesland, AGS, Rechtsform
- Ebenen je Träger; Kommune: Verwaltungsspitze → Dezernat → Amt/Fachbereich → Fachdienst/Abteilung/Sachgebiet
- Aufsichtsbeziehung (Dienst-/Rechts-/Fachaufsicht) und Relation „betreut“ (Herkunft „abgeleitet“)
- Positionen: `vertretung`, `bemerkung`, Status kontrolliert `besetzt`/`unbesetzt`/`vertreten`
- Getrennte Felder ID, Kürzel, KGSt-Kennziffer; `hasUnit`/`unitOf` gegenseitig ergänzen, Zyklen auflösen
- Tests: `tests/test_organisationsmodell_w17.py`, UI-DOM Detail-Panel

## Welle 15 (W15) — UC 11: Assistent „Daten → Orga“ (Guided Wizard) ✅ (erledigt 2026-12-02, D-59)

- Use Case: geführter Assistent, der per Frage-Antwort-Dialog die Datenquelle (JSON oder TTL)
  aufbaut — Behörde, Hierarchie-Ebenen, Einheiten, Posten, Personen/Kontakte — und daraus eine
  valide Organigramm-Vorlage erzeugt (die dann als Organigramm gerendert/exportiert wird)
- Umsetzung: zweiter Einstieg „Mit dem Assistenten“ im gemeinsamen Tab **„Erstellen“** (D-57,
  zusammen mit W13) mit Schritt-Dialog, Validierung je Schritt (UC 2/UC 8), Export als JSON/TTL in
  den Verlauf; barrierefrei (Tastatur, aria-live, Labels). Vorgabe für die vorgeschlagenen Ebenen
  und Typen ist das Organisationsmodell (`docs/08-organisationsmodell.md`, D-52/D-54)
- Tests: geführter Durchlauf erzeugt valides JSON/TTL, das der Parser akzeptiert und rendert
- **Umgesetzt (D-59):** `app/wizard.py` (Vorlagen je Träger, Aufbau und Prüfung), Writer um
  Personen/Kontakt/AGS erweitert, `GET /api/create/vorlagen`, `POST /api/create/check` und
  `/save`, fünf Schritte im Tab „Erstellen“ (Organisation, Ebenen, Einheiten, Posten und Kontakt,
  Prüfen und speichern) mit Vorschau. Tests: `tests/test_wizard.py`, UI-DOM

## Welle 20 (W20) — Design „Ruhige Werkbank“, Welle 1: App-Hülle (D-62)

- Seitenleiste in drei Gruppen, Kopfzeile mit Suche (`Strg`/`⌘`+`K`) und Export-Menü, Karte über
  die ganze Fläche mit schwebender Ansichtsleiste, Detail-Panel nur bei Auswahl, Ablegen von
  Dateien im ganzen Fenster
- Grundwerte für Farbe und Schrift (Inter lokal), Kontrast WCAG 2.1 AA in beiden Themes
- Tests: `tests/test_ui_tokens.py`, UI-DOM. Welle 2 (Karten-Stil, Bericht, Prüfschritt) offen

## Welle 21 (W21) — Design „Ruhige Werkbank“, Welle 2: Karten, Bericht, Prüfschritt (D-63)

- SVG-Karte: Einheiten als Karten mit Kürzel-Chip, Typ und Name, Hauptorganisation in
  Akzentfarbe, Schema färbt Chip/Punkt, Auswahl mit Ring, Linien ≥ 3:1
- Bericht: Kennzahl-Kacheln, gruppierte und filterbare Befunde, Balken je Ebene
- Prüfschritt: Karten je Einheit, Fortschritt, Umschalter Bestätigen/Ausschließen, feste Fußleiste
- Tests: `tests/test_karten_stil.py`, `tests/test_report.py`, UI-DOM

## Welle 25 (W25) — Branding-Profile (D-69)

- Einstellungen › Erscheinungsbild: Profil importieren, herunterladen, zurücksetzen; Logo; Name
- Kontrastprüfung je Rolle (Text 4,5:1, Linien und Fokus 3:1) vor dem Speichern
- Organigramm auf Wunsch im Profil: Karte am Bildschirm, SVG- und PDF-Export (eigene Schalter)
- Profile, Logos und Hausschriften nur im Daten-Volume; Open Sans als freie Zweitschrift
- Tests: `tests/test_branding.py`, UI-DOM

## Welle 26 (W26) — Physik-Ansicht überarbeitet (D-70)

- Berechnung aus der Baumanordnung, Federn je Teilbaum, Kollision, Kraft zur Mitte, Anbindungen
- Beschriftung mit Kollisionsprüfung, Tooltip je Einheit, Hauptorganisation in Akzentfarbe
- Bedienung: federndes Ziehen, Zurücksetzen, Nachbarn hervorheben, `Alt`+Pfeile, Einpassen
- Tests: `tests/test_layout_force.py`, UI-DOM

## Welle 28 (W28) — Darstellung anpassen (D-73)

- Reihenfolge je Einheit (nach links/rechts in der Detailansicht), gilt in allen Ansichten und im PDF
- Farbe je Kästchen mit Kontrastprüfung (4,5:1), Schrift automatisch dunkel oder weiß
- Vorschau ohne Speichern, dann neue Version im Verlauf (Original bleibt)
- Querbeziehungen (betreut, Aufsichten) gestrichelt in Karte und PDF, abschaltbar
- Offen: volle Matrix-Organisation (zweite Unterstellung), erst mit konkretem Beispiel
- Tests: `tests/test_darstellung.py`, UI-DOM

## Welle 29 (W29) — Pseudonymisieren einstellbar (D-74)

- Pseudonym-Vorlage mit `{n}` (Standard `Person {n}`), stabile Nummern je Dokument
- Klartext für Leitungsposten und Vertretung bis zu einer wählbaren Ebene (Standard: niemand)
- Gilt für alle pseudonymisierten Fassungen und Exporte (JSON, TTL, SVG, PDF/A)
- Tests: `tests/test_pseudonym_optionen.py`, UI-DOM

## Welle 30 (W30) — Matrix-Organisation als Raster (D-75)

- Angabe `matrix` (Zeilen, Spalten, verantwortliche Einheit) in JSON und TTL
- Ansicht „Matrix“ in Karte, SVG und PDF; Köpfe klickbar, Raster als Tabelle für Screenreader
- Zellen vorerst leer; Aufgaben in Zellen folgen später
- Tests: `tests/test_matrix.py`, UI-DOM

## Welle 34 (W34) — Zwei Handbücher (D-79)

- Benutzerhandbuch für die Arbeit mit der App, mit Bildern, auch als Online-Hilfe
- Technikhandbuch für Installation, Betrieb, Konfiguration und Schnittstellen
- Beide auf Deutsch und Englisch

## Welle 35 (W35) — Kopfzeile und Compose (D-80)

- Kopfzeile auf Desktop-Breiten einzeilig, bei schmalen Fenstern weiter umbrechend
- Alle Einstellungen in `docker-compose.yml`

## Welle 36 (W36) — Matrix-Raster zum Anhaken (D-81)

- Zeilen und Spalten des Rasters im Assistenten per Liste wählen statt Schlüssel einzutippen

## Welle 37 (W37) — Einheitliche Anrede (D-82)

- Deutsche Oberfläche siezt durchgehend, abgesichert durch einen Test

## Welle 38 (W38) — Aufgaben in Matrix-Zellen (D-83)

- Je Zelle eine Aufgabe (Text) und die verantwortliche Person
- Pflege in der Datei (JSON/TTL), im Assistenten und direkt in der Karte
- Anzeige in Karte, SVG und PDF; Pseudonymisierung der Verantwortlichen

## Welle 51 (W51) — Text-Export für Wiki und Markdown (D-97)

- Organigramm und Bericht als Wiki-Text (BlueSpice/MediaWiki) und Markdown exportieren
- Kontakt und Bemerkungen nur auf Wunsch, pseudonymisierter Export möglich

## Welle 52 (W52) — Mandantenfähigkeit, Konzept (D-98)

- Mehrere Behörden in einem Betrieb beim Dienstleister, daneben weiter Selbstbetrieb
- Strikte Trennung der Mandanten, prüfbar für Informationssicherheit und Datenschutz
- Anmeldung über den Anmeldedienst der Behörde (lokal, OpenID Connect, OAuth 2.0, SAML, AD/LDAP)
- Konzept und Umsetzungsschritte: `docs/10-mandantenfaehigkeit.md`

## Welle 53 (W53) — Mandantenfähigkeit, Kern (D-99)

- Modus `mehrere`: Mandant aus der Adresse, Verzeichnis und Datenbank je Mandant
- Benutzer, Sitzungen und Einstellungen je Mandant; Kommandozeile für den Betreiber
- Isolationstests über alle Routen

## Welle 54 (W54) — Mandantenfähigkeit, Konten und Protokolle (D-100)

- Einmal-Link für den ersten Administrator, Seite `/einrichten`
- Betreiberprotokoll und Nutzungsprotokoll mit Hash-Kette, Nutzungsprotokoll im Tab Einstellungen
- Mandanten löschen und Adressen ändern per Kommandozeile; Sitzungscookie `__Host-` bei HTTPS

## Welle 55 (W55) — Mandantenfähigkeit, Limits und Sicherung (D-101)

- Obergrenzen des Betreibers je Mandant und als Standard: Stände, Uploadgröße, Speicher, Anfragen je Minute
- Sicherung und Wiederherstellung je Mandant mit Prüfsummen

## Welle 56 (W56) — Anmeldedienste OpenID Connect und OAuth 2.0 (D-102)

- Anmeldung über den Anmeldedienst der Behörde, Rollen aus Gruppen
- Einrichtung im Tab Einstellungen, Freigabe der Hosts durch den Betreiber

## Welle 57 (W57) — Anmeldung über SAML 2.0 und AD/LDAP (D-103)

- SAML 2.0 als weitere Art des Anmeldedienstes, mit Metadaten des Tools
- AD/LDAP: Anmeldung im normalen Formular mit dem Konto aus dem Verzeichnis der Behörde

## Welle 58 (W58) — Zwei-Faktor-Anmeldung, Betrieb und Prüfung (D-104)

- Zwei-Faktor-Anmeldung mit Authenticator-App für lokale Konten
- Prüfliste Reverse-Proxy, Prüfkatalog Penetrationstest, Vorlage Restrisiken je Behörde

## Welle 59 (W59) — Kubernetes (D-105)

- Beispiel-Manifeste und Anleitung für den Betrieb mehrerer Instanzen auf Kubernetes, Umzug eines Mandanten

## Welle 60 (W60) — PDF-Import: alle unsicheren auf einmal bestätigen (D-107)

- Sammel-Knopf im Prüfschritt; serverseitig weiterhin „nie raten“

## Welle 61 (W61) — Nacharbeit Betrieb (D-108)

- Kommandozeile nur als Eigentümer des Datenverzeichnisses, nginx-Beispiel nach BSI TR-02102-2, Kubernetes mit Gateway API

## Welle 69 (W69) — Organisationsart je Mandant (D-116)

- Verwaltung, Unternehmen, Bildung oder eigene Organisation; Ebenen, Farben und Kennzahlen je Art

## Welle 70 (W70) — Organisationsart in Texten, Assistent und Beispielen (D-117)

- Texte je Art, Vorlagen Unternehmen und Bildung im Assistenten, Beispiele Unternehmen und Volkshochschule, Bericht ohne Träger-Hinweis außerhalb der Verwaltung

## Welle 71 (W71) — Eigene Organisation mit eigenen Ebenen (D-118)

- Ebenen im Assistenten benennen, ordnen und entfernen; Feld `levels` in JSON und TTL

## Welle 72 (W72) — Organisationsart im Assistenten, Einleitung, Passwörter (D-119)

- Art je Organigramm in Schritt 1, in der Datei gespeichert; Einleitung nennt das Ergebnis; Passwörter mindestens 12 Zeichen, Wege zum neuen Passwort dokumentiert

## Welle 73 (W73) — Anmeldesperre nur nach falschen Zugangsdaten (D-120)

- Aufrufe ohne Anmeldung zählen nicht als Fehlversuch; Hinweis auf `ORGT_FORWARDED_ALLOW_IPS` für öffentliche Instanzen
