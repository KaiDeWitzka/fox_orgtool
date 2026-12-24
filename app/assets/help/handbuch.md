# Benutzerhandbuch

Dieses Handbuch erklärt, wie Sie mit fox_orgtool Organigramme ansehen, prüfen, bearbeiten und
veröffentlichen. Es richtet sich an alle, die mit der Oberfläche arbeiten. Installation, Betrieb,
Schnittstellen und Dateiformate stehen im [Technikhandbuch](05-technikhandbuch.md).

In der App öffnet **Online-Hilfe** unten in der Seitenleiste dieses Handbuch.

## 1. Worum es geht

fox_orgtool macht aus einer Organigramm-Datei eine Karte, die man ansehen, durchsuchen, prüfen
und als PDF oder Bild weitergeben kann. Die Daten bleiben auf Ihrem Server.

Ein paar Begriffe kommen immer wieder vor:

- **Organigramm:** eine hochgeladene Datei (JSON, TTL oder PDF) mit Einheiten und Posten.
- **Stand:** jede hochgeladene oder gespeicherte Fassung. Ändern Sie etwas, entsteht ein neuer
  Stand, der alte bleibt im Verlauf.
- **Einheit:** ein Kästchen im Organigramm, zum Beispiel eine Abteilung oder ein Referat.
- **Posten:** eine Rolle in einer Einheit, etwa die Referatsleitung, mit oder ohne Person.
- **Rollen der Benutzer:** **Lesen** (`view`) darf alles ansehen und exportieren. **Bearbeiten**
  (`editor`) darf zusätzlich hochladen, ändern und zur Prüfung einreichen. **Verwalten**
  (`admin`) darf außerdem freigeben, löschen, Einstellungen ändern und Benutzer anlegen. Knöpfe,
  die Ihre Rolle nicht erlaubt, sind ausgegraut.

## 2. Anmelden und erste Schritte

1. Öffnen Sie die Adresse, die Ihnen die Technik genannt hat, und melden Sie sich mit Ihrer
   Kennung an. Pro Kennung gilt eine Sitzung: Melden Sie sich an einem zweiten Gerät an, endet
   die Sitzung am ersten.
2. Ist der Verlauf noch leer, bietet die Startseite **Beispiel ansehen** an, passend zur
   Organisationsart (Abschnitt 17): ein fiktives Bundesministerium oder eine Beispielstadt, ein
   Unternehmen oder eine Volkshochschule. Ein Beispiel landet wie ein eigener Upload als
   Entwurf im Verlauf und lässt sich wieder löschen.
3. Eigene Dateien laden Sie über **+ Hochladen** oder per Ziehen ins Fenster (Abschnitt 4).
4. Die Karte öffnet sich sofort. Klicken Sie auf eine Einheit, um ihre Details zu sehen.

Nach 12 Stunden ohne neue Anmeldung und nach einem Neustart des Servers müssen Sie sich neu
anmelden. **Abmelden** steht unten in der Seitenleiste.

**Zwei-Faktor-Anmeldung:** Haben Sie für Ihr Konto die Zwei-Faktor-Anmeldung eingerichtet, fragt
die Anmeldeseite nach dem Passwort den sechsstelligen Code aus Ihrer Authenticator-App ab. Jeder
Code gilt nur einmal; ist er abgelaufen, geben Sie den nächsten ein.

**Anmeldedienst Ihrer Behörde:** Hat Ihre Verwaltung einen Anmeldedienst eingerichtet, steht auf
der Anmeldeseite **Mit … anmelden**. Sie melden sich dann dort mit Ihrem dienstlichen Konto an;
welche Rolle Sie im Tool haben, ergibt sich aus Ihren Gruppen. Erscheint „keinen Zugang“, fehlt
Ihnen die passende Gruppe: Wenden Sie sich an Ihre Verwaltung. Beim **Abmelden** werden Sie bei
OpenID Connect auch beim Anmeldedienst abgemeldet und landen danach wieder auf der Anmeldeseite.

**Konto aus dem Verzeichnis Ihrer Behörde (AD/LDAP):** Hat Ihre Verwaltung den Verzeichnisdienst
eingerichtet, melden Sie sich im normalen Anmeldeformular mit Ihrem Windows- bzw.
Verzeichnis-Konto an.

**Erster Zugang über einen Einmal-Link:** Betreibt ein Dienstleister das Tool für mehrere
Behörden, bekommt die Verwaltung Ihrer Behörde einen Link, der auf `/einrichten#…` endet. Öffnen
Sie ihn, legen Sie ein Passwort mit mindestens 12 Zeichen fest und melden Sie sich danach an. Der
Link gilt 72 Stunden und nur einmal; danach stellt der Betreiber bei Bedarf einen neuen aus.

## 3. Die Oberfläche

![Die Oberfläche mit Seitenleiste links, Kopfzeile oben, der Karte im Layout Baum und der Detailansicht eines Referats rechts](screenshots/uebersicht.de.png)

- **Seitenleiste links:** die Bereiche in drei Gruppen. **Ansehen**: Organigramm, Bericht,
  Versionsvergleich. **Erstellen**: Erstellen, Editor, Pseudonymisieren. **Verwalten**: Freigabe,
  Einstellungen. Darunter **Hell / Dunkel**, **Online-Hilfe** und **Abmelden**. Betreibt Ihre
  Verwaltung mehrere Mandanten, steht unter **Abmelden**, in welchem Sie angemeldet sind. In
  schmalen Fenstern rückt die Leiste nach oben.
- **Kopfzeile:** das **aktuelle Organigramm** mit seinem Status, **+ Hochladen**, die **Suche**
  und das Menü **Exportieren**.
- **Karte:** nimmt die ganze Fläche ein. Unten schwebt die **Ansichtsleiste** mit Ansicht,
  Farbschema, Querbeziehungen und Zoom.
- **Detailansicht:** erscheint rechts, sobald Sie eine Einheit wählen, und schließt mit **✕**
  oder `Esc`.
- **Verlauf:** die Tabelle aller Stände steht unter der Karte.

Das aktuelle Organigramm oben gilt für alle Bereiche: Bericht, Editor, Pseudonymisieren und
Freigabe arbeiten immer mit diesem Stand. Wechseln Sie es, bleiben Sie im geöffneten Bereich.

## 4. Organigramme hochladen und auswählen

**Hochladen:** Ziehen Sie eine oder mehrere Dateien irgendwo ins Fenster („Zum Hochladen
loslassen“) oder klicken Sie auf **+ Hochladen**. Der Upload startet sofort. Erlaubt sind
JSON-Exporte, TTL/RDF-Dateien (`.json`, `.ttl`, `.rdf`, `.n3`, `.txt`) und PDF. Wie viele Dateien
und wie groß, legt die Verwaltung fest (üblich: 20 Dateien zu je 25 MB). Fehlerhafte Dateien werden
gemeldet, die übrigen trotzdem gespeichert. Ein PDF wird beim Hochladen barrierefrei aufbereitet;
wie aus einem PDF wieder ein bearbeitbares Organigramm wird, steht in Abschnitt 13.

**KIRAS-Dateien:** Eine Datei aus KIRAS (Geschäftsverteilungsplan des BMUV-Datenlabors) wird beim
Hochladen erkannt und als **neues** Organigramm im JSON-Format gespeichert, auch wenn es schon eines
gibt. Aus den Angaben zu Abteilung und Unterabteilung entsteht die Gliederung, jede Einheit wird
ein Referat mit ihren Aufgaben. Leitung, Stäbe, Posten, Personen und Beziehungen kennt KIRAS
nicht, sie fehlen. Hinweise (etwa Einheiten ohne Namen oder Angaben mit falschem Typ) zeigt die
Meldung nach dem Hochladen; sie stehen außerdem in der Notiz der Datei, nicht aber im Bericht des
neuen Organigramms. Zum Austausch zwischen zwei Installationen dieses Werkzeugs
eignen sich nur JSON und TTL, weil dabei nichts verloren geht.

**Auswählen:** Die Liste **aktuelles Organigramm** oben zeigt zuerst die freigegebenen Stände,
darunter alle übrigen, neueste zuerst, jeweils mit Name, Version, Datum, Format und einer kurzen
ID. Ist der Name zu lang für die Kopfzeile, endet er mit „…“; den vollen Namen sehen Sie,
wenn Sie mit der Maus darauf zeigen. Beim Öffnen der App erscheint das zuletzt angesehene Organigramm, sonst der neueste
freigegebene Stand. **✕** hebt die Auswahl auf.

**Verlauf:** Die Tabelle unter der Karte listet alle Stände mit Status, Format, Zahl der
Einheiten und Posten und dem Datum, an dem der Stand gelöscht wird. Aktionen je Zeile:
**Anzeigen**, **Bearbeiten** (öffnet den Editor), **Pseudonymisieren**, bei PDFs **Auslesen** und
**Löschen** (nur Verwaltung).

**Aufbewahrung:** Stände werden nach einer Frist automatisch gelöscht (üblich: 90 Tage), und es
gibt eine Höchstzahl (üblich: 20). Der **neueste freigegebene Stand** eines Organigramms bleibt
immer erhalten; im Verlauf steht dann „bleibt (aktueller Stand)“. Sichern Sie Stände, die Sie
länger brauchen, als Export (Abschnitt 10).

**Adresse teilen:** Die Adresszeile des Browsers enthält das Organigramm und den geöffneten
Bereich. Wer die Adresse öffnet und angemeldet ist, sieht denselben Stand im selben Bereich.

## 5. Organigramm ansehen

- **Verschieben:** mit der Maus ziehen, scrollen oder mit den Pfeiltasten, wenn die Karte den
  Fokus hat. Ragt die Karte über das Fenster hinaus, zeigt ein Schatten am Rand und ein Hinweis
  oben, in welche Richtung es weitergeht.
- **Zoomen:** Mausrad, die Knöpfe **–** und **+** in der Ansichtsleiste oder die Tasten `+` und
  `-`. Ein Klick auf die Prozentzahl oder die Taste `0` passt die Karte wieder ins Fenster ein.
- **Details:** Einheit anklicken oder mit `Tab` hinspringen und `Eingabe` drücken. Die
  Detailansicht zeigt Typ, Kürzel, Zweck, über- und untergeordnete Einheiten, die Posten mit
  Status (unbesetzt, Vertretung), Kontakt und Anschrift, Beziehungen zu anderen Einheiten und die
  **Erreichbarkeit**: wer die Einheit vertritt, bis hinauf zum ersten besetzten Posten.
- **Aufgaben:** Enthält die Datei einen Geschäftsverteilungsplan, zeigt die Detailansicht unter
  **Aufgaben (Geschäftsverteilungsplan)** die Aufgaben der Einheit mit ihren Teilaufgaben.
  Aufgaben, deren Einheit im Organigramm fehlt (etwa nach einer Umorganisation), gehen nicht
  verloren: Der Bericht meldet sie, damit Sie sie neu zuordnen können. Mit **Aufgaben bearbeiten**
  geht es direkt zum Bearbeiten (Abschnitt 13).
- **Reihenfolge:** Untereinheiten stehen nach Kürzel sortiert („DS I 2“ vor „DS I 10“), sofern
  niemand eine eigene Reihenfolge festgelegt hat (Abschnitt 8).
- **Ebenen im Baum:** Jede Ebene hat ihre eigene Zeile: Leitung, Staatssekretär:innen,
  Abteilung, Unterabteilung oder Referatsgruppe, Referat. In Kommunen: Verwaltungsspitze,
  Dezernat, Amt oder Fachbereich, darunter Abteilung oder Sachgebiet. Stäbe stehen seitlich neben
  der Einheit, zu der sie gehören. Einheiten ohne eigene Untereinheiten stapeln sich platzsparend
  untereinander.

## 6. Ansichten und Farben

In der Ansichtsleiste wählen Sie, wie das Organigramm dargestellt wird:

| Ansicht           | Wofür                                                                                      |
| ----------------- | ------------------------------------------------------------------------------------------ |
| **Baum**          | das klassische Organigramm mit Kästchen und Linien                                         |
| **Indented Tree** | eine Liste mit Einrückung je Ebene, gut für Screenreader und lange Namen                   |
| **Sunburst**      | Ringe von innen nach außen, ein Ring je Ebene; gut für die Größenverhältnisse              |
| **Radial**        | Kreise und Linien rund um die Leitung                                                      |
| **Treemap**       | Kacheln, deren Fläche der Zahl der Einheiten entspricht                                    |
| **Physik**        | ein Netz, dessen Knoten Sie mit der Maus verschieben können                                |
| **Matrix**        | das Raster einer Matrix-Organisation (nur wenn die Datei eine Matrix enthält, Abschnitt 9) |

![Dasselbe Organigramm in der Ansicht Sunburst: Ringe von der Leitung innen bis zu den Referaten außen](screenshots/sunburst.de.png)

**Physik:** Ziehen Sie einen Kreis mit der Maus; verbundene Einheiten gehen federnd mit. Mit der
Tastatur: Einheit fokussieren und `Alt` + Pfeiltaste (mit `Umschalt` in kleinen Schritten).
**Anordnung zurücksetzen** stellt die berechnete Anordnung wieder her. Verschobene Positionen
gelten nur, solange die Seite offen ist; Exporte nutzen die berechnete Anordnung.

**Farbschema:**

- **Aus (Dokumentfarben):** die Farben aus der Datei oder aus Abschnitt 8.
- **Ebenen:** eine Farbe je Ebene. Welche Einheitentypen auf welcher Ebene stehen, hängt von der
  **Organisationsart** in den Einstellungen ab (Abschnitt 17).
- **Zweige:** eine Farbe je Hauptzweig.
- **Typen:** eine Farbe je Einheitentyp.

Alle Farben sind auf Lesbarkeit geprüft und gelten auch für SVG und PDF.

**Querbeziehungen:** „betreut“, Dienst-, Fach- und Rechtsaufsicht erscheinen als gestrichelte
Linien mit eigenem Muster je Art, im Baum mit einem Pfeil zur betreuten oder beaufsichtigten
Einheit. Die Legende steht unter dem Titel. Der Haken **Querbeziehungen** blendet sie aus; Exporte
folgen dieser Einstellung.

**Hell / Dunkel:** Der Schalter in der Seitenleiste wechselt das Farbthema. Ohne eigene Wahl folgt
die App der Einstellung Ihres Betriebssystems.

## 7. Suchen

Klicken Sie in die Suche oben oder drücken Sie `Strg` + `K` (Mac: `⌘` + `K`). Sobald Sie tippen,
wechselt die App zur Karte, hebt passende Einheiten hervor und blendet die übrigen ab. Die Suche
findet Namen, Kürzel, Typen, Zwecke, Rollen, Personen, Vertretungen, Bemerkungen sowie Kontakt-
und Adressangaben. Die Trefferliste unter dem Feld zeigt den Pfad jeder Einheit und das gefundene
Feld; ein Klick wählt die Einheit und rückt sie in die Mitte. Leeren Sie das Feld, ist die Karte
wieder vollständig.

## 8. Darstellung anpassen

Reihenfolge und Farbe einzelner Kästchen ändern Sie direkt in der Detailansicht unter
**Darstellung** (ab Rolle Bearbeiten, für JSON- und TTL-Dateien).

- **Reihenfolge:** **◀ Nach links** und **Nach rechts ▶** tauschen die Einheit mit ihrer
  Nachbarin. In senkrechten Spalten heißt das nach oben oder unten. Die Reihenfolge gilt in allen
  Ansichten, im PDF und in der Matrix.
- **Farbe:** Wählen Sie eine Farbe oder **Farbe entfernen**. Die Schrift wird automatisch dunkel
  oder weiß. Ist eine Farbe mit keiner Schrift gut lesbar (Kontrast unter 4,5:1), wird sie nicht
  übernommen, und der Grund steht darunter. Beim Wählen einer Farbe schaltet das Farbschema auf
  **Aus (Dokumentfarben)**, damit Sie die Farbe sehen.
- **Speichern:** Änderungen erscheinen sofort als Vorschau. Oben in der Karte stehen dann **Als
  neue Version speichern** und **Verwerfen**. Gespeichert wird als neuer Stand mit dem Zusatz
  „Darstellung angepasst“, als Entwurf. Das Original bleibt unverändert.

Erscheint statt der Knöpfe ein Hinweis auf eine **fehlende eindeutige ID**, hat die Einheit in der
Datei keine eigene Kennung. Ergänzen Sie sie im Editor (Abschnitt 14) oder bitten Sie die Person,
die die Datei pflegt.

## 9. Matrix-Organisation

Manche Organisationen kreuzen zwei Linien, zum Beispiel Schichten und Streams eines Programms.
Enthält die Datei eine solche Matrix, öffnet sich das Organigramm gleich in der Ansicht **Matrix**.

![Ansicht Matrix: oben Projekt und operative Projektleitung als Balken, darunter das Raster aus Streams (Spalten) und Schichten (Zeilen); drei Zellen enthalten eine Aufgabe mit verantwortlicher Person](screenshots/matrix.de.png)

- **Oben** stehen die Leitung bis zur verantwortlichen Einheit als Balken, **darunter** das
  Raster mit Spalten- und Zeilenköpfen, **rechts** weitere Einheiten wie ein Programmbüro.
- Köpfe und Balken öffnen wie im Baum die Detailansicht. Screenreader lesen das Raster als
  Tabelle.
- Jede Zelle kann eine **Aufgabe** mit **verantwortlicher Person** enthalten. Beides steht in der
  Zelle, auch im PDF und im SVG. Leere Zellen sind gestrichelt.
- In der Ansicht **Baum** stehen unter der Leitung erst die übrigen Einheiten, dann die Spalten,
  dann die Zeilen.
- Ist die Matrix-Angabe der Datei fehlerhaft, ist die Ansicht **Matrix** gesperrt, und ein
  Hinweis unter der Karte nennt den Grund. Die Einzelheiten stehen im Bericht (Abschnitt 11).

**Aufgabe in der Karte bearbeiten:** Klicken Sie auf eine Zelle oder wählen Sie sie mit der
Tabulatortaste und drücken Sie die Eingabetaste. Die Detailansicht zeigt Aufgabe und verantwortliche
Person. Ab der Rolle Bearbeiten können Sie beides unter **Aufgabe bearbeiten** ändern und mit
**Übernehmen** in die Karte holen. Gespeichert wird wie beim Anpassen der Darstellung (Abschnitt 8)
mit **Als neue Version speichern**: Es entsteht eine neue Version im Entwurf, das Original bleibt.
Lassen Sie beide Felder leer, um eine Zelle zu leeren.

![Die Detailansicht einer Zelle mit Aufgabe und verantwortlicher Person und den Feldern zum Bearbeiten](screenshots/matrix-zelle.de.png)

Aufgaben lassen sich außerdem im Assistenten (Abschnitt 13) und direkt in der Datei pflegen. Wie man
eine Matrix in der Datei beschreibt, steht im Technikhandbuch.

## 10. Exportieren und drucken

![Das geöffnete Menü Exportieren mit Papierformat und den Knöpfen PDF, SVG, JSON, TTL, KIRAS, Wiki-Text und Markdown](screenshots/export.de.png)

Das Menü **Exportieren** oben rechts bietet:

- **PDF:** zum Drucken und Archivieren. Wählen Sie vorher das Papierformat (DIN A4 bis A0). Das
  PDF nutzt die gewählte Ansicht und das Farbschema, zeigt die Posten mit Personen direkt im
  Kästchen und passt das Organigramm auf die Seite; sehr große Organigramme verteilen sich auf
  mehrere Seiten. Es ist ein Archiv-PDF (PDF/A-3b) und enthält die Quelldatei als Anhang.
- **Wasserzeichen im PDF:** Bei Entwürfen und Ständen in Prüfung steht im Feld **Wasserzeichen**
  schon „ENTWURF“. Der Text liegt dann schräg und halb durchsichtig über jeder Seite, damit niemand
  einen Entwurf für den freigegebenen Stand hält. Sie können den Text ändern, etwa in „VS – Nur
  für den Dienstgebrauch“ (höchstens 60 Zeichen), oder das Feld leeren, dann hat das PDF kein
  Wasserzeichen. Bei freigegebenen Ständen ist das Feld leer; ein eigener Text ist trotzdem
  möglich.
- **SVG:** ein Bild in der gewählten Ansicht, zum Einbetten in Webseiten oder Präsentationen. Es
  folgt dem Hell- oder Dunkelmodus des Betrachters.
- **JSON** und **TTL:** das geprüfte Organigramm als Datei, auch für Organigramme, die aus einem
  PDF übernommen wurden.
- **KIRAS:** der Geschäftsverteilungsplan als JSON-Datei für KIRAS, das Werkzeug des
  BMUV-Datenlabors, das zu einem Text die zu beteiligenden Referate vorschlägt. Enthalten sind
  alle Einheiten des Organigramms; Abteilung und Unterabteilung trägt das Tool aus dem
  Organigramm ein. Einheiten ohne Aufgaben stehen ohne Aufgabenliste darin (`tasks: null`), KIRAS
  lässt sie beim Vergleich aus. Posten, Personen, Beziehungen und Darstellung enthält die Datei
  nicht. Gleichnamige Einheiten bekommen das Kürzel als Zusatz, Aufgaben ohne Einheit im
  Organigramm fehlen. Hat das Organigramm keinen Geschäftsverteilungsplan, weist das Menü darauf
  hin; die Datei enthält dann nur die Einheiten und ist für den Abgleich in KIRAS erst mit
  Aufgaben nutzbar. Beim Einlesen einer KIRAS-Datei kommen Leitung, Stäbe und weitere
  Organisationen als Referat unter der obersten Einheit zurück, weil KIRAS nur Abteilung und
  Unterabteilung kennt. Jede Datei trägt die Uhrzeit des Exports, so übernimmt KIRAS auch eine
  zweite Datei vom selben Tag. Texte, die „des Referats“ enthalten, lässt KIRAS beim Vergleich aus.
- **Wiki-Text** und **Markdown:** das Organigramm als gegliederter Text, etwa für eine Wiki-Seite,
  einen Vermerk oder eine E-Mail. Enthalten sind Titel, Version und Freigabestatus, die Gliederung
  als verschachtelte Liste mit Kürzel, Typ und Posten (Rolle, Person, Vertretung), die
  Beziehungen, bei einer Matrix-Organisation das Raster als Tabelle mit den Aufgaben und, falls
  vorhanden, der Geschäftsverteilungsplan. Mit dem Haken **mit Kontakt und Bemerkungen** kommen
  Zweck, Kontaktdaten, Anschrift und Bemerkungen hinzu. Farben und Anordnung enthält der Text
  nicht; dafür gibt es PDF und SVG.
  - **Wiki-Text** ist für **BlueSpice** und andere MediaWiki-Wikis gedacht: Öffnen Sie die
    Wiki-Seite im Quelltext-Bearbeiten, fügen Sie den Inhalt der Datei ein und speichern Sie. Liste
    und Tabellen erscheinen dann wie gewohnt formatiert.
  - **Markdown** passt für andere Werkzeuge, etwa GitLab, Obsidian oder ein Diff-Werkzeug, das zwei
    Stände zeilenweise vergleicht.

  Ein Text-Export lässt sich nicht wieder einlesen; zum Weiterbearbeiten dienen JSON und TTL.

Pseudonymisierte Exporte finden Sie im Bereich **Pseudonymisieren** (Abschnitt 15).

## 11. Bericht und Kennzahlen

![Der Bericht mit Kennzahl-Kacheln, den Befunden nach Warnungen und Hinweisen und den Einheiten je Ebene als Balken](screenshots/bericht.de.png)

Der **Bericht** prüft das aktuelle Organigramm auf Lücken und Widersprüche.

- **Kennzahlen** oben: Einheiten und Tiefe, Posten und unbesetzte Posten, Referate je Abteilung,
  Vakanzquote, Breite. **Alle Kennzahlen als Tabelle** klappt die vollständige Liste auf;
  **Kennzahlen als CSV (für Excel) exportieren** lädt sie als Tabelle herunter.
- **Bericht exportieren** lädt den ganzen Bericht als **Wiki-Text** (für BlueSpice) oder
  **Markdown** herunter: Kennzahlen als Tabelle, darunter die Befunde nach Warnungen und Hinweisen.
- **Befunde** links, erst **Warnungen** (sollten behoben werden), dann **Hinweise** (zur
  Kenntnis), filterbar. Beispiele: Referat ohne Leitung, doppelte Leitungsrollen, unbesetzte
  Posten, Einheiten ohne Posten, doppelte IDs, Beziehungen ins Leere, unbekannte Typen,
  Abteilungen unter dem Richtwert von fünf Referaten, Fehler in der Matrix-Angabe oder in den
  eigenen Ebenen der Datei.
- **In Karte zeigen →** springt zur betroffenen Einheit.
- **Einheiten je Ebene** rechts als Balken.

## 12. Versionen vergleichen

![Der Versionsvergleich mit der Auswahl von altem und neuem Stand](screenshots/vergleich.de.png)

Im **Versionsvergleich** wählen Sie zwei Stände: **Alt (Basis)** und **Neu (Vergleich)**.
Vorbelegt sind das aktuelle Organigramm als neuer Stand und sein Vorgänger. **Vergleichen** listet
neue und entfernte Einheiten, Verschiebungen, Umbenennungen sowie Wechsel bei Typ, Posten, Personen
und Vertretungen. **In Karte markieren** zeigt den neuen Stand mit farbigen Rahmen: grün für neu,
gestrichelt für verschoben, blau für geändert. Entfernte Einheiten stehen nur in der Liste.

## 13. Organigramm erstellen

Der Bereich **Erstellen** bietet zwei Wege, ein Organigramm anzulegen, und einen dritten für den
Geschäftsverteilungsplan.

**Mit dem Assistenten** entsteht ein Organigramm ohne Vorlage, in fünf Schritten. Das Ergebnis ist
eine JSON- oder TTL-Datei im Verlauf: Sie können sie als Organigramm ansehen und exportieren oder um
einen Geschäftsverteilungsplan (außerhalb der Verwaltung: Aufgabenverteilung) ergänzen.

![Der Assistent im ersten Schritt mit den Feldern Name, Kürzel und Träger der Organisation](screenshots/assistent.de.png)

1. **Organisation:** zuerst die **Organisationsart** (Verwaltung, Unternehmen, Bildung, eigene
   Organisation). Sie ist mit der Voreinstellung Ihres Hauses vorbelegt (Abschnitt 17), lässt sich
   für dieses Organigramm ändern und wird mit der Datei gespeichert; Farben und Kennzahlen folgen ihr
   dann überall. Danach Name und Träger (Bund, Land, Kommune, mittelbare Verwaltung), je nach Träger
   weitere Angaben. Bei der Organisationsart Unternehmen oder Bildung gibt es keinen
   Träger und keine Behördenstufe; die Ebenen kommen aus der Vorlage der Art (etwa Bereich,
   Abteilung, Team), dazu optional die Rechtsform. Bei **Eigene Organisation** benennen Sie im
   nächsten Schritt die Ebenen selbst. Ist die Organisation eine Matrix (Abschnitt 9), hier **Matrix-Organisation**
   anhaken.
2. **Ebenen:** welche Ebenen es unter der Leitung gibt; der Assistent schlägt die üblichen vor.
   Bei der eigenen Organisation tragen Sie bis zu vier Ebenen von oben nach unten ein (vorbelegt
   wie bei einem Verein: Ressort, Arbeitskreis), mit **+ Ebene** kommt eine dazu, **↑** schiebt
   eine Ebene nach oben, **Entfernen** nimmt sie heraus. Die Ebenen werden mit dem Organigramm
   gespeichert, Farben und Kennzahlen folgen ihnen auch nach dem Herunterladen.
3. **Einheiten:** mit **+ Untereinheit** aufbauen, dazu Stäbe, Projektgruppen, Gremien.
4. **Posten und Kontakt:** die übliche Leitungsrolle ist vorgeschlagen. Personen nur eintragen,
   wenn die Angabe veröffentlicht werden darf.
5. **Prüfen und speichern:** Zusammenfassung, Hinweise und Vorschau, dann **In den Verlauf
   speichern**.

Bei einer Matrix-Organisation folgt nach **Posten und Kontakt** der Schritt **Matrix-Raster**,
**Prüfen und speichern** wird dann zu Schritt 6. Im Raster geben Sie einen Titel ein, wählen die
verantwortliche Einheit und haken in den Listen **Zeilen** und **Spalten** die Einheiten an, die das
Raster bilden. Die Listen zeigen alle Einheiten aus dem Schritt **Einheiten** mit Kürzel und
eingerückt wie im Baum. Eine Einheit darf in beiden Listen stehen. Darunter erscheint eine Tabelle
mit den gewählten Zeilen und Spalten: Tragen Sie dort je Zelle eine **Aufgabe** und die
**verantwortliche Person** ein. Beides ist freiwillig, leere Zellen bleiben leer.

![Der Schritt Matrix-Raster mit den Listen Zeilen und Spalten und darunter der Tabelle für die Aufgaben je Zelle](screenshots/assistent-matrix.de.png)

Jeder Schritt wird vor dem Weitergehen geprüft. Die Eingaben liegen nur im Browser; Neuladen der
Seite verwirft sie.

**Aus PDF** liest ein hochgeladenes PDF wieder als Organigramm ein (im Verlauf: **Auslesen**):

1. **Auslesen:** Stammt das PDF aus fox_orgtool, wird die eingebettete Quelldatei übernommen.
   Sonst liest das Werkzeug Kästen, Linien und Kürzel.
2. **Prüfen:** Jede Einheit erscheint als Karte mit Sicherheit und Grund. **Nur unsichere zeigen**
   ist vorgewählt. Felder lassen sich korrigieren, Einheiten ausschließen.
3. **Bestätigen und speichern:** Jede unsichere Einheit muss bestätigt oder ausgeschlossen
   werden; geraten wird nie. Bei vielen unsicheren Einheiten (W60): **Alle unsicheren bestätigen**
   bestätigt alle auf einmal. Danach **Bestätigte Fassung speichern** als JSON oder TTL.

Personen übernimmt das Werkzeug nur aus festen Stellen im Kasten, etwa der fetten Zeile mit
Amtsbezeichnung.

### Geschäftsverteilungsplan bearbeiten

Unter **Geschäftsverteilungsplan** (außerhalb der Verwaltung **Aufgabenverteilung**) legen Sie die Aufgaben der Einheiten an und ändern sie. Am
schnellsten geht es aus der Detailansicht einer Einheit mit **Aufgaben bearbeiten** (bzw.
**Aufgaben anlegen**, wenn sie noch keine hat): Das Werkzeug öffnet diesen Bereich mit der Einheit.

- **Links** stehen alle Einheiten mit der Zahl ihrer Aufgaben; **Einheit suchen** filtert die
  Liste. **Rechts** stehen die Aufgaben der gewählten Einheit mit ihren Teilaufgaben.
- **Aufgabe hinzufügen** und **Teilaufgabe hinzufügen** legen ein neues Feld an, der Cursor steht
  gleich darin. **Nach oben** und **Nach unten** sortieren; das geht auch per Tastatur, der Fokus
  bleibt auf dem Knopf.
- Über **Einheit** ordnen Sie eine Aufgabe einer anderen Einheit zu. **Löschen** fragt einmal nach:
  Erst der zweite Druck löscht.
- **Verwaiste Aufgaben**, deren Einheit im Organigramm fehlt, stehen in einem eigenen Abschnitt.
  Ordnen Sie sie einer Einheit zu oder löschen Sie sie.
- **Prüfen** zeigt, ob der Plan so gespeichert werden kann. **Als Entwurf speichern** legt ihn als
  neuen Stand im Verlauf an (Status Entwurf, Freigabe wie gewohnt); das Original bleibt
  unverändert. **Änderungen verwerfen** lädt den gespeicherten Stand neu.
- Solange Änderungen nicht gespeichert sind, lässt sich das Organigramm oben nicht wechseln.

Bearbeiten dürfen Bearbeiter und Admins. Organigramme aus einem PDF übernehmen Sie dafür zuerst als
JSON oder TTL (**Aus PDF**).

## 14. Datei im Editor bearbeiten

![Der Editor mit dem Inhalt der JSON-Datei und den Knöpfen Syntax prüfen, Formatieren und Als Organigramm laden](screenshots/editor.de.png)

Der **Editor** zeigt die Datei des aktuellen Organigramms als Text. **Aktuelles Organigramm
laden** holt sie neu; ein Bereichswechsel verwirft Ihre Änderungen nicht.

- **Syntax prüfen:** prüft die Datei und das Organigramm darin und zeigt Fehler mit Zeile und
  Spalte. Warnungen (etwa zu einer Matrix-Angabe) erscheinen gelb; die Datei ist trotzdem gültig.
  Gespeichert wird dabei nichts.
- **Formatieren:** rückt JSON sauber ein bzw. ordnet TTL. Kommentare in TTL gehen dabei verloren.
- **Als Organigramm laden:** speichert den Inhalt als neuen Stand und zeigt ihn in der Karte.

### Vorschau

Neben dem Textfeld (auf schmalen Bildschirmen darunter) zeigt die **Vorschau**, wie das
Organigramm nach dem Laden aussehen wird. Sie erneuert sich etwa eine Sekunde, nachdem Sie aufhören
zu tippen; gespeichert wird dabei nichts.

- **Layout und Farbschema** wählen Sie über der Vorschau; vorbelegt sind die Werte der Karte.
- **Änderungen markieren:** Neue Einheiten sind grün umrandet, verschobene gelb gestrichelt,
  umbenannte oder sonst geänderte blau, wie im Versionsvergleich. Entfernte Einheiten stehen unter
  der Vorschau als Liste. Verglichen wird mit dem Organigramm, das Sie in den Editor geladen haben.
- Unter der Überschrift stehen die Zahl der Einheiten, der Befunde aus dem Bericht und der
  Änderungen.
- **Fehler in der Datei:** Die letzte gültige Vorschau bleibt ausgegraut stehen, darüber steht
  die Zeile mit dem Fehler. Sobald die Datei wieder gültig ist, wird die Vorschau aktuell.
- **Große Dateien** (über 500 KB) erneuern Sie mit **Vorschau aktualisieren**, damit das Tippen
  flüssig bleibt.

## 15. Pseudonymisieren

![Der Bereich Pseudonymisieren mit der geltenden Regel und den drei Schritten Organigramm wählen, Fassung ansehen und Exportieren](screenshots/pseudonym.de.png)

Pseudonymisieren ersetzt Personennamen, bevor ein Organigramm den Kreis der Berechtigten verlässt.

1. **Organigramm wählen:** Es gilt das aktuelle Organigramm.
2. **Pseudonymisierte Fassung ansehen:** **In den Verlauf laden und ansehen** legt eine Kopie an
   und zeigt sie in der Karte.
3. **Exportieren:** Quelldatei, SVG, PDF, Wiki-Text oder Markdown direkt pseudonymisiert
   herunterladen, ohne Eintrag im Verlauf.

Dieselbe Person bekommt im selben Organigramm immer dasselbe Pseudonym („Person 1“, „Person 2“ …),
auch in Vertretungen, Bemerkungen, E-Mail-Adressen und bei den Verantwortlichen in Matrix-Zellen. Ein pseudonymisiertes PDF enthält nur die
pseudonymisierte Quelldatei. Die Zuordnung bleibt auf dem Server und wird mit dem Organigramm
gelöscht.

Oben im Bereich steht die geltende Regel: wie die Pseudonyme heißen und ob Leitungsposten im
Klartext bleiben. Beides legt die Verwaltung unter **Einstellungen** fest (Abschnitt 17).

## 16. Freigabe

![Der Bereich Freigabe mit der Liste der Organigramme, ihrem Status und den Knöpfen für den nächsten Schritt](screenshots/freigabe.de.png)

Jedes Organigramm durchläuft **Entwurf → in Prüfung → freigegeben**.

- **In Prüfung einreichen:** ab Rolle Bearbeiten.
- **Freigeben** und **Zurück auf Entwurf:** nur Verwaltung.

Es sind nur die Knöpfe aktiv, die im aktuellen Status und mit Ihrer Rolle möglich sind. Der
Status steht auch oben neben dem Organigramm und im Verlauf. Freigegebene Stände stehen in der
Auswahl oben zuerst, und der neueste freigegebene Stand wird nie automatisch gelöscht.

## 17. Einstellungen

![Die Einstellungen mit den Gruppen Allgemein, Daten und Limits und Pseudonymisieren](screenshots/einstellungen.de.png)

Die **Einstellungen** darf nur die Verwaltung ändern. **Speichern** übernimmt alle Gruppen.

- **Allgemein:** Farbthema (automatisch, hell, dunkel), Sprache (Deutsch, Englisch) und
  **Organisationsart (Voreinstellung)**. Sie gilt für die Texte, für hochgeladene Organigramme ohne
  eigene Angabe und als Vorbelegung im Assistenten; dort wählen Sie die Art je Organigramm
  (Abschnitt 13). Die Organisationsart legt fest, welche Einheitentypen auf welcher Ebene
  stehen. Das wirkt auf das Farbschema „Ebenen“, die Zeilen im Baum und die Einheiten je Ebene im
  Bericht:

  | Organisationsart          | Ebenen von oben nach unten                                          |
  | ------------------------- | ------------------------------------------------------------------- |
  | Verwaltung, Bund und Land | Leitung, Staatssekretär:innen, Abteilung, Unterabteilung, Referat   |
  | Verwaltung, Kommune       | Verwaltungsspitze, Dezernat, Amt/Fachbereich, Fachdienst/Sachgebiet |
  | Unternehmen               | Unternehmensleitung, Bereich/Ressort, Abteilung, Team/Gruppe        |
  | Bildung                   | Leitung, Fachbereich/Fakultät, Programmbereich/Institut, Team       |
  | Eigene Organisation       | die im Assistenten benannten Ebenen; ohne sie nur der Aufbau        |

  Typen, die eine Art nicht kennt, stehen eine Ebene unter ihrer übergeordneten Einheit; Stäbe
  stehen auf der Ebene ihrer Einheit. Außerhalb der Verwaltung sprechen die Texte von Ihrem
  Unternehmen, Ihrer Einrichtung oder Ihrer Organisation statt von der Behörde, der Assistent fragt
  keinen Träger ab, die Beispiele passen zur Art, und der Bericht meldet weder einen fehlenden Träger
  noch die Typen der Art als unbekannt. Die Einstellung gilt für alle Organigramme Ihres Hauses.
  Referate je Abteilung zählt der Bericht nur in Bund und Land.

- **Daten & Limits:** Größe und Zahl der Dateien je Upload, Aufbewahrungsfrist und Höchstzahl der
  Stände. Löscht eine kleinere Frist oder Höchstzahl sofort Stände, fragt die App vorher mit der
  Anzahl nach. Betreibt ein Dienstleister das Tool für mehrere Behörden, kann er Obergrenzen
  setzen; sie stehen dann unter den Feldern. Ist der Speicher Ihrer Behörde voll, meldet der
  Upload **Speicher voll**; löschen Sie alte Stände oder fragen Sie den Betreiber.
- **Pseudonymisieren:** die Vorlage für Pseudonyme (`Person {n}`; `{n}` ist die laufende Nummer,
  ohne `{n}` heißen alle gleich) und **Im Klartext lassen**: niemanden (Standard) oder
  Leitungsposten bis zu einer Ebene. Persönliche Referent:innen, Sekretariate, Stäbe und
  Beauftragte bleiben immer pseudonymisiert. Welche Ebene im Klartext bleiben darf, entscheidet
  Ihr Haus (Datenschutz).
- **Erscheinungsbild:** ein Branding-Profil in den Hausfarben importieren, ein Logo hochladen und
  festlegen, ob die Karte und die Exporte eingefärbt werden. Jedes Profil wird vor dem Übernehmen
  auf Kontrast geprüft; die Prüftabelle zeigt, was fehlt.
- **Zwei-Faktor-Anmeldung (Ihr Konto):** für alle lokalen Konten. **Einrichten** zeigt einen
  Schlüssel (auf dem Smartphone auch als Link direkt in die App); tragen Sie ihn in Ihrer
  Authenticator-App ein und bestätigen Sie mit dem aktuellen Code. Abschalten geht nur mit einem
  gültigen Code. Für die Verwaltung dringend empfohlen. Danach funktioniert für dieses Konto keine
  Anmeldung per Basic Auth mehr.
- **Benutzer & Rollen:** Kennungen anlegen und löschen und ihre Rolle festlegen. Für eine
  bestehende Kennung setzen Sie hier auch ein neues Passwort: Namen und neues Passwort eintragen,
  Rolle wählen, speichern. Passwörter haben mindestens 12 Zeichen. Die letzte
  Verwaltungskennung lässt sich nicht löschen. Bei Kennungen mit Zwei-Faktor-Anmeldung steht
  **Zwei-Faktor zurücksetzen**, etwa wenn ein Smartphone verloren ging.
- **Anmeldedienst:** Anmeldung über den Anmeldedienst Ihrer Behörde (OpenID Connect, OAuth 2.0
  oder SAML 2.0) einrichten: Adresse, Client-ID und Secret, die Felder für Benutzername und Gruppen und
  welche Gruppen welche Rolle bekommen. Die angezeigte Rückruf-Adresse tragen Sie beim
  Anmeldedienst ein, bei OpenID Connect auch die Adresse nach dem Abmelden. Lokale Konten bleiben als Notfallzugang; auf Wunsch nur noch für die
  Verwaltung. Bei mehreren Behörden muss der Betreiber die Adresse des Dienstes vorher freigeben.
- **Verzeichnisdienst (AD/LDAP):** Adresse des Verzeichnisses (nur verschlüsselt), Dienstkonto
  mit Leserechten, Suchbasis und Suchfilter sowie welche Gruppen welche Rolle bekommen (als DN
  oder nur der Name der Gruppe). Gilt, wenn kein lokales Konto passt.
- **Nutzungsprotokoll:** die letzten Anmeldungen und Änderungen in Ihrer Behörde mit Zeit,
  Kennung und Aktion, darunter **Protokoll herunterladen** für alle aufbewahrten Einträge. Die
  Statuszeile zeigt, ob das Protokoll unversehrt ist. Meldet sie eine gebrochene Kette, wurde die
  Datei verändert: Informieren Sie die Informationssicherheit. Das Protokoll wird so lange
  aufbewahrt wie die Stände (Aufbewahrungsfrist).

Adresse, Anmeldung und Speicherort des Servers stellt die Technik ein; sie stehen hier nicht.

## 18. Tastatur und Barrierefreiheit

| Taste                    | Wirkung                                           |
| ------------------------ | ------------------------------------------------- |
| `Tab` / `Umschalt`+`Tab` | zum nächsten / vorigen Element, auch zu Einheiten |
| `Eingabe`                | Einheit öffnen, Knopf auslösen                    |
| `Esc`                    | Detailansicht, Menü oder Trefferliste schließen   |
| Pfeiltasten              | Karte verschieben (Fokus auf der Karte)           |
| `+` / `-` / `0`          | vergrößern / verkleinern / einpassen              |
| `Strg`+`K` (Mac `⌘`+`K`) | zur Suche                                         |
| `Alt`+Pfeiltasten        | Einheit in der Ansicht Physik verschieben         |

Die Oberfläche erfüllt WCAG 2.1 AA und BITV 2.0: alles ist per Tastatur bedienbar, der Fokus ist
sichtbar, Texte und Linien haben genug Kontrast, Statusmeldungen werden vorgelesen, Einheiten
tragen ihren vollen Namen für Screenreader, und „Bewegung reduzieren“ des Systems wird beachtet.
Für Screenreader eignet sich die Ansicht **Indented Tree** am besten. Die Seite lässt sich auf 200 %
vergrößern.

## 19. Häufige Fragen

**Wie ändere ich das Passwort einer Kennung, auch des Notfall-Admins?** Als Administrator unter
**Einstellungen → Benutzer & Rollen** Namen und neues Passwort (mindestens 12 Zeichen) eintragen,
die Rolle wählen und speichern. Die Zwei-Faktor-Anmeldung bleibt dabei bestehen. Kommt niemand mehr
als Administrator hinein, setzt der Betrieb das Passwort zurück (Technikhandbuch, Abschnitt 4).

**Ein Knopf ist ausgegraut.** Ihre Rolle erlaubt die Aktion nicht, oder der Status passt nicht
(Freigabe). Wenden Sie sich an die Verwaltung.

**Nach einem Update erscheint „Die Seite stammt noch aus der vorigen Version“.** Ihr Browser zeigt
noch die alte Seite aus seinem Zwischenspeicher. Laden Sie die Seite einmal mit Strg+F5 neu (Mac:
Cmd+Umschalt+R).

**Ich wurde abgemeldet.** Sie haben sich mit derselben Kennung an einem anderen Gerät oder Browser
angemeldet, die Sitzung ist nach 12 Stunden abgelaufen oder der Server wurde neu gestartet.
Geschieht das beim Speichern, bleiben Ihre Eingaben stehen und oben erscheint ein Hinweis: Melden
Sie sich über den Link in einem neuen Tab an und speichern Sie danach im alten Tab erneut.

**Ein Stand ist verschwunden.** Er ist über die Aufbewahrungsfrist oder Höchstzahl gefallen
(Abschnitt 4). Nur der neueste freigegebene Stand bleibt sicher erhalten.

**Eine Datei wird abgelehnt.** Die Meldung nennt den Grund, etwa ein Fehler im JSON mit Zeile oder
eine zu große Datei. Im Editor zeigt **Syntax prüfen** die genaue Stelle.

**Die Ansicht Matrix ist gesperrt.** Die Datei enthält keine oder eine fehlerhafte Matrix-Angabe.
Der Hinweis unter der Karte und der Bericht nennen den Grund.

**Die Knöpfe zur Darstellung fehlen.** Die Einheit hat in der Datei keine eindeutige ID, oder das
Organigramm ist ein PDF. Siehe Abschnitt 8.

**Eine Farbe wird nicht übernommen.** Auf ihr wäre weder dunkle noch weiße Schrift gut lesbar.
Wählen Sie eine hellere oder dunklere Farbe.

**Weitere Fragen** zur Installation, zu Schnittstellen und Dateiformaten beantwortet das
[Technikhandbuch](05-technikhandbuch.md).
