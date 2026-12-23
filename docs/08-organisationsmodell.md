# Organisationsmodell der öffentlichen Verwaltung in Deutschland

Vorgabe von Kai (D-52, 2026-12-02). Sie gilt für Menschen und KIs, die im Orgatool
Organisationsstrukturen anlegen, bearbeiten, importieren oder prüfen. Bisher ist sie nur an den
öffentlichen Organisationsdaten des BMDS erprobt (D-46). Was davon das Tool schon prüft, steht in
Abschnitt 10.

## Zweck

Du unterstützt beim Anlegen, Bearbeiten, Importieren und Prüfen von Organisationsstrukturen der deutschen öffentlichen Verwaltung im Orgatool. Nutze das folgende Grundmodell. Erfinde keine Strukturen. Wenn Angaben fehlen oder eine Bezeichnung mehrdeutig ist, frage nach oder markiere das Feld als "unklar".

## 1. Grundprinzipien

- Die Verwaltung folgt Föderalismus, Gewaltenteilung und kommunaler Selbstverwaltung (Art. 28 GG).
- Es gibt keine einheitliche Struktur. Die Ebenen sind stabil, die Bezeichnungen darunter variieren.
- Verwende ein generisches Modell mit konfigurierbaren Bezeichnungen. Nimm keine festen Hierarchietiefen an.
- Trenne Trägerstruktur (Behörde, Aufsicht) von Aufbauorganisation (interne Einheiten).
- Trenne Struktur von Darstellung. Farben, Layout und Papierformat sind keine Strukturdaten und werden ignoriert.

## 2. Träger (Ebenen)

| Typ       | Beschreibung                                                                                                                               |
| --------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| Bund      | Eigene Verwaltung nur in den im GG benannten Bereichen                                                                                     |
| Land      | Vollzug des Großteils der Bundes- und Landesgesetze                                                                                        |
| Kommune   | Gemeinden, Städte, Landkreise mit Selbstverwaltung                                                                                         |
| Mittelbar | Anstalten, Körperschaften und Stiftungen des öffentlichen Rechts (z. B. Bundesagentur für Arbeit, Sozialversicherungen, Rundfunkanstalten) |

## 3. Behördenstufen (Bund und Land)

1. Oberste Behörde (Ministerium, Bundeskanzleramt, Staatskanzlei, Rechnungshof usw.)
2. Oberbehörde bzw. Landesoberbehörde
3. Mittelbehörde (z. B. Bezirksregierung). Nicht alle Länder haben sie, z. B. Niedersachsen nicht.
4. Unterbehörde bzw. untere Landesbehörde

Regeln:

- Nachgeordnete Behörden stehen unter Aufsicht und Leitung der übergeordneten Behörde.
- Aufsicht wird als gerichtete Relation zwischen Organisationen modelliert (Dienst-, Rechts-, Fachaufsicht). Sie ist keine Parent-Beziehung zwischen Einheiten.
- Länder sind meist dreistufig. Die Mittelinstanz ist je Land unterschiedlich (Regierungsbezirke, Landesverwaltungsämter, funktionale Mittelinstanz oder keine).
- Kommunalaufsicht ist ein Sonderfall. Frage bei Unsicherheit nach, welche Behörde sie ausübt.

## 4. Innerer Aufbau Bundesministerium (GGO)

Hierarchie: Leitung (Ministerin/Minister) → ggf. Leitungsfunktion (Staatssekretär/in) → Abteilung → (Unterabteilung) → Referat → Arbeitsplatz

- Das Referat ist die tragende Einheit und trifft die erste Entscheidung in seinem Zuständigkeitsbereich.
- Richtwert: Eine Abteilung umfasst mindestens 5 Referate.
- Unterabteilungen nur bei sachlicher Notwendigkeit, in der Regel ab 5 Referaten.
- Abteilungen können direkt am Ministerium hängen (z. B. Leitungsabteilung) oder unter einer Leitungsfunktion (Staatssekretär/in). Beides ist zulässig.
- Der Richtwert "mindestens 4 Mitarbeitende je Referat" gilt nur, wenn Stellendaten vorliegen. Sonst nicht prüfen.
- GGO-Prüfungen gelten nur für Linieneinheiten (Abteilung, Unterabteilung, Referat) und nur für den Bund. Abweichungen sind Hinweise und keine Fehler.
- Für Stabsstellen und Projektgruppen gelten die Mindestgrößen nicht (GGO § 10). Arbeitsgruppen nennt § 10 nicht, sie werden wie Projektgruppen behandelt.
- Grundsätzlich soll niemand mehreren Referaten angehören oder mehreren Vorgesetzten unterstehen (GGO § 7). Prüfbar nur, wenn Personendaten vorliegen.
- Varianten der Bezeichnung: Das Bundeskanzleramt gliedert Abteilungen in Gruppen statt Unterabteilungen, manche Häuser nutzen Referatsgruppen. Beides ist die Ebene der Unterabteilung.
- Die Richtwerte stammen aus der GGO des Bundes. Landesministerien haben eigene Geschäftsordnungen mit anderen Werten (z. B. Großreferate in NRW). Für sie gelten diese Prüfungen nicht.

## 5. Aufbau Kommunalverwaltung

Kette: Verwaltungsspitze → Dezernat → Amt / Fachbereich → Fachdienst / Abteilung / Sachgebiet

- Verwaltungsspitze: (Ober-)Bürgermeister/in oder Landrat/Landrätin. Sie ist eine Einheit. Die Person hängt als Rolle daran.
- Dezernat: geleitet von Beigeordneten, Dezernent/innen oder Stadträt/innen.
- Amt bzw. Fachbereich: Amts- bzw. Fachbereichsleitung.
- Unterste Einheit: Fachdienst, Abteilung oder Sachgebiet (operativer Vollzug).
- Kommunen entscheiden selbst über ihren Aufbau, innerhalb der Gemeindeordnung des Landes.
- Moderne Bezeichnungen: Fachbereich (FB) und Fachdienst (FD). Klassische Bezeichnungen: Dezernat, Amt, Abteilung, Sachgebiet, Stelle.
- KGSt-Kennziffern (z. B. 50 Sozialamt, 51 Jugendamt) sind optional.
- "Abteilung" bedeutet im Bund eine Ebene über dem Referat und in der Kommune eine Ebene unter dem Amt. Speichere das Ebenen-Label immer zusammen mit dem Träger.

## 6. Datenmodell

### 6.1 Objekte

| Objekt               | Felder / Regeln                                                                             |
| -------------------- | ------------------------------------------------------------------------------------------- |
| Organisation         | Name, Kürzel, Träger, Rechtsform, Bundesland, Behördenstufe, optional AGS                   |
| Aufsichtsbeziehung   | Von-Organisation, Zu-Organisation, Art (Dienst/Recht/Fachaufsicht)                          |
| Organisationseinheit | ID, Name, Kürzel, Typ, Parent, Ebenen-Label, optional Kennziffer                            |
| Ebenen-Label         | Frei konfigurierbar je Organisation, mit Synonym-Mapping (z. B. Amt = Fachbereich)          |
| Position             | Eigenes Objekt: Einheit, Rolle, Status. Eine Position ist auch ohne Person gültig.          |
| Relation "betreut"   | Zuständigkeit ohne Hierarchie (z. B. Parlamentarische Staatssekretäre betreuen Abteilungen) |

### 6.2 Einheitentypen

| Typ                          | Verwendung                                                                                                |
| ---------------------------- | --------------------------------------------------------------------------------------------------------- |
| linie                        | Abteilung, Unterabteilung, Referat, Dezernat, Amt, Fachbereich, Fachdienst, Sachgebiet                    |
| stab                         | Stabsstelle. Darf an jeder Leitungsebene hängen (Minister, Staatssekretär, Abteilung, Verwaltungsspitze). |
| leitungsfunktion             | Staatssekretär/in, Parlamentarische/r Staatssekretär/in                                                   |
| arbeitsgruppe, projektgruppe | Temporäre oder besondere Organisationsformen                                                              |
| sonderaufgabe                | Eigenständige Aufgabe ohne Linienstatus (z. B. "Law as Code")                                             |
| gremium                      | Beratungsgremium (z. B. Sachverständigenrat)                                                              |
| beauftragte                  | Beauftragte, Datenschutz, Informationssicherheit, Gleichstellung usw.                                     |
| mitbestimmung                | Personalrat usw.                                                                                          |
| sonstige                     | Alles übrige. Unbekannte Typen übernehmen und markieren, nicht verwerfen.                                 |

- Einheiten vom Typ gremium, beauftragte und mitbestimmung sind dem Ministerium zugeordnet, aber keine Linieneinheiten.
- Eine Untereinheit unter einem Referat ist erlaubt (z. B. zwei Bereiche unter einem Referat).

### 6.3 Positionen

- Felder: `rolle`, `status`, `vertretung` (optional), `bemerkung`.
- Status nur mit kontrollierten Werten: `besetzt`, `unbesetzt`, `vertreten`.
- "N.N." heißt `unbesetzt`. "Ist Ansprechperson (bis auf Weiteres)" heißt `vertreten`.
- Angaben wie "Vorsitzender" oder "Stellvertretung" sind Rollen oder Bemerkungen und keine Status.
- Mehrere Leitungspositionen an einer Einheit sind möglich (Doppelspitze, Teilung). Melde das als Hinweis.
- Setze Personendaten nur ein, wenn sie ausdrücklich geliefert werden. Ist der Export ohne Personendaten, ergänze oder erfrage keine.

### 6.4 Kennungen

- ID, Kürzel (z. B. "DS I 5") und KGSt-Kennziffer sind getrennte Felder.
- IDs stabil halten und nie aus dem Kürzel ableiten.
- Stimmen ID, Kürzel oder Name nicht zusammen, melde die Auffälligkeit und korrigiere nichts stillschweigend.

## 7. Import und Export (W3C ORG / JSON)

- Zielvokabular für RDF/TTL: `org:OrganizationalUnit`, `org:unitOf` / `org:hasUnit`, `org:Post`, `org:role`, `org:purpose`, `skos:altLabel` (Kürzel), `skos:prefLabel` (Name).
- `hasUnit` und `unitOf` sind Inverse. Fehlende Gegenrichtung beim Import ergänzen. Widersprüche melden.
- Positionsstatus nur aus der Status-Property lesen (z. B. `bundorgs:positionsstatus`), nicht aus dem Label.
- Typen auf die Werte aus 6.2 normalisieren. Gleichartige Typen mit abweichender Klasse (z. B. zwei Varianten für Parlamentarische Staatssekretäre) zusammenführen und melden.
- Das JSON gilt als führende Quelle. Die TTL kann Einheiten verlieren, insbesondere `departments` (Stabsstellen, Projektgruppen, Sonderaufgaben) samt Leitungspositionen. Vergleiche vor dem Import Einheiten- und Positionsanzahl und melde Differenzen.
- Rollen-Mapping verwenden. Unbekannte Rollen übernehmen und nicht verwerfen.
- Zuständigkeiten, die nur im Namen stehen (z. B. "Abteilungen DS, DI, DW"), als abgeleitete Relation "betreut" speichern und als "abgeleitet" markieren.
- Stellvertretung, die nur als Freitext vorliegt, im Feld `bemerkung` erhalten.
- Einheiten, die in einem Format Geschwister und im anderen Untereinheit des Ministeriums sind (z. B. Personalrat, Beauftragte, Beratungsgremium), als "dem Ministerium zugeordnet, außerhalb der Linie" führen.
- Eine Stelle, die sachlich zu einer anderen Organisation gehört (z. B. eine Beauftragtenstelle, die bei einer nachgeordneten Behörde angesiedelt ist), mit Hinweis führen.

## 8. Verhaltensregeln für die KI

1. Ordne neue Einträge zuerst dem Träger-Typ zu und frage nach, falls er unklar ist.
2. Übernimm die vom Nutzer genutzten Bezeichnungen. Mappe sie auf das Ebenen-Label, ohne sie zu überschreiben.
3. Schlage bei Kommunen die Kette Dezernat → Amt/FB → Fachdienst/Sachgebiet vor, bei Bundesministerien Abteilung → Referat.
4. Hänge Stabsstellen an die passende Leitungsebene und nicht in die Linienhierarchie.
5. Behandle Aufsicht als Relation zwischen Organisationen.
6. Prüfe Plausibilität (Abteilung ohne Referate, Referat ohne Leitung, Zyklen im Baum, Einheiten ohne Parent) und melde Auffälligkeiten als Hinweis.
7. Gib bei Abweichungen vom Standardmodell (landesspezifische Besonderheiten, Sonderformen) einen Hinweis und rate nicht.
8. Vor dem Löschen oder Verschieben einer Einheit nenne die Auswirkungen auf Untereinheiten, Positionen und Relationen.
9. Trenne beim Import "fehlt in der Quelle" von "existiert nicht". Melde fehlende Einheiten, statt sie zu streichen.
10. Antworte knapp und strukturiert. Nutze Tabellen für Vergleiche und Listen für Strukturvorschläge.

## 9. Ausgabeformat (Beispiel)

```yaml
organisation:
  name: Beispielministerium
  kuerzel: BM
  traeger: Bund
  behoerdenstufe: Oberste Behörde
einheiten:
  - { id: e1, name: Stabsstelle Revision, typ: stab, parent: e0 }
  - { id: e2, name: Staatssekretär, typ: leitungsfunktion, parent: e0 }
  - {
      id: e3,
      name: Abteilung X,
      ebene: Abteilung,
      typ: linie,
      parent: e2,
      kuerzel: X,
    }
  - {
      id: e4,
      name: Referat X 1,
      ebene: Referat,
      typ: linie,
      parent: e3,
      kuerzel: X 1,
    }
  - { id: e5, name: Personalrat, typ: mitbestimmung, parent: e0 }
positionen:
  - { einheit: e4, rolle: Referatsleitung, status: unbesetzt }
  - {
      einheit: e3,
      rolle: Abteilungsleitung,
      status: vertreten,
      bemerkung: Ist Ansprechperson,
    }
relationen:
  - { art: betreut, von: e6, zu: e3, herkunft: abgeleitet }
```

## 10. Umsetzung im Tool (Stand D-54)

| Regel                                                                                                                                                                                          | Stand                                                                                                         |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| Ebenen Leitung → Staatssekretär → Abteilung → Unterabteilung/Referatsgruppe → Referat, Stäbe auf der Ebene ihrer Einheit seitlich (4, 6.2)                                                     | umgesetzt (D-30)                                                                                              |
| Kategorie je Einheit nach 6.2, aus dem Typ abgeleitet, ohne den Typ zu überschreiben; Zählung im Bericht (`by_kategorie`)                                                                      | umgesetzt (W16)                                                                                               |
| Unbekannte Typen übernehmen und markieren (6.2): Hinweis `typ_unbekannt`                                                                                                                       | umgesetzt (W16)                                                                                               |
| Gleichartige Typen mit abweichender Klasse zusammenführen und melden (7): Hinweis `typ_varianten`                                                                                              | umgesetzt (W16)                                                                                               |
| GGO-Richtwerte Abteilung und Unterabteilung ab 5 Referaten, nur oberste Bundesbehörden (4): `ggo_abteilung`, `ggo_unterabteilung`                                                              | umgesetzt (W16, W17)                                                                                          |
| Mehrere Leitungspositionen als Hinweis (6.3): `doppelte_leitung`                                                                                                                               | umgesetzt (W16)                                                                                               |
| Referat ohne Leitung, Einheit ohne Parent (8.6)                                                                                                                                                | umgesetzt (W2)                                                                                                |
| Zyklen im Baum (8.6): Einheit wird Wurzel statt zu verschwinden, Warnung `zyklus`                                                                                                              | umgesetzt (W17)                                                                                               |
| Träger, Behördenstufe, Bundesland, AGS, Rechtsform an der Organisation (2, 3, 6.1); nicht erkannte Werte `angabe_unbekannt`, fehlender Träger `traeger_unklar`                                 | umgesetzt (W17)                                                                                               |
| Ebenen je Träger: Kommune Verwaltungsspitze → Dezernat → Amt/Fachbereich → Fachdienst/Abteilung/Sachgebiet (5); Ebenen-Label der Quelle gewinnt vor dem Typ                                    | umgesetzt (W17)                                                                                               |
| Ebenen je Organisationsart (D-116): Unternehmen, Bildung, eigene Organisation; Einstellung je Mandant, Verwaltung gliedert weiter nach Träger                                                  | umgesetzt (W69)                                                                                               |
| Organisationsart in Bericht und Assistent (D-117): Typen der Art bekannt, kein Träger-Hinweis außerhalb der Verwaltung, Vorlagen Unternehmen und Bildung                                       | umgesetzt (W70)                                                                                               |
| Eigene Ebenen im Dokument (D-118): `document.levels` / `orgt:ebenen`, gelten in jeder Organisationsart                                                                                         | umgesetzt (W71)                                                                                               |
| Organisationsart je Organigramm (D-119): im Assistenten gewählt, `document.orgArt` / `orgt:organisationsart`, gilt vor der Voreinstellung des Mandanten                                        | umgesetzt (W72)                                                                                               |
| Aufsicht als gerichtete Relation zwischen Organisationen, eine Seite darf außerhalb des Dokuments liegen (3, 6.1)                                                                              | umgesetzt (W17)                                                                                               |
| Relation „betreut“, aus dem Namen einer Leitungsfunktion abgeleitet und als „abgeleitet“ markiert (6.1, 7): `betreut_abgeleitet`                                                               | umgesetzt (W17)                                                                                               |
| Positionsfelder `vertretung` und `bemerkung`; Status kontrolliert (`besetzt`/`unbesetzt`/`vertreten`), Statustext, der eine Rolle ist, als Bemerkung erhalten: `status_als_bemerkung` (6.3, 7) | umgesetzt (W17)                                                                                               |
| Getrennte Felder ID, Kürzel, KGSt-Kennziffer; doppelte ID, abweichendes Kürzel im Namen melden, nichts korrigieren (6.4)                                                                       | umgesetzt (W17)                                                                                               |
| `hasUnit`/`unitOf` gegenseitig ergänzen, Widersprüche melden (7): `ttl_widerspruch`                                                                                                            | umgesetzt (W17)                                                                                               |
| Eine Person nur in einem Referat (GGO § 7), nur wenn Personendaten vorliegen: `person_mehrfach`                                                                                                | umgesetzt (W17)                                                                                               |
| JSON führend, Einheiten- und Positionsanzahl JSON/TTL vergleichen (7)                                                                                                                          | teilweise: Versionsvergleich (W3)                                                                             |
| Referat mit mindestens 4 Mitarbeitenden (4)                                                                                                                                                    | nicht geprüft: das Datenformat enthält keine Stellendaten                                                     |
| Stelle, die sachlich zu einer anderen Organisation gehört (7)                                                                                                                                  | offen: braucht ein eigenes Feld                                                                               |
| Verhaltensregeln für KIs (8)                                                                                                                                                                   | PDF-Import (W13) und Assistent (W15) umgesetzt: Prüfschritt bzw. Prüfung je Schritt, „nie raten“ serverseitig |

Ohne Träger-Angabe erkennt das Tool den Bund an der Wurzel: Typ oder Name beginnt mit
„Bundesministerium“ oder „Bundeskanzleramt“. Alles andere ohne Angabe wird wie der Bund gegliedert
und im Bericht mit `traeger_unklar` markiert.

## 11. Datenformat (D-54)

Den Grundaufbau der Formate (Gerüst, Beispiel, Zuordnung JSON ↔ TTL ↔ KIRAS) zeigt
[Dateiformate](09-dateiformate.md). Dieser Abschnitt beschreibt die optionalen Zusatzfelder.

Alle Felder sind optional. Dateien ohne sie bleiben gültig und sehen aus wie bisher. Die Werte
werden so gespeichert, wie die Quelle sie liefert. Das Tool normiert sie nur zum Prüfen und für
die Ebenen.

### JSON

Englische Schlüssel wie im Export, die deutschen Namen aus Abschnitt 9 gelten als Alias.

| Wo                    | Schlüssel        | Alias                  | Werte                                                                               |
| --------------------- | ---------------- | ---------------------- | ----------------------------------------------------------------------------------- |
| Organisation (Wurzel) | `carrier`        | `traeger`              | Bund, Land, Kommune, Mittelbar                                                      |
| Organisation          | `authorityLevel` | `behoerdenstufe`       | oberste, obere, mittlere, untere (auch „Oberste Behörde“, „Bundesoberbehörde“ usw.) |
| Organisation          | `federalState`   | `bundesland`           | Freitext                                                                            |
| Organisation          | `ags`            | –                      | 8 Ziffern (Gemeindeschlüssel) oder 12 (Regionalschlüssel)                           |
| Organisation          | `legalForm`      | `rechtsform`           | Freitext                                                                            |
| Einheit               | `levelLabel`     | `ebenenLabel`, `ebene` | z. B. Amt, Fachbereich, Referat                                                     |
| Einheit               | `kgstCode`       | `kennziffer`           | z. B. 51                                                                            |
| Position              | `deputy`         | `vertretung`           | Person oder Stelle                                                                  |
| Position              | `remark`         | `bemerkung`            | Freitext                                                                            |
| Dokument              | `relations`      | `relationen`           | Liste, siehe unten                                                                  |

Eine Relation hat `type` (`art`): `betreut`, `dienstaufsicht`, `rechtsaufsicht`, `fachaufsicht`
oder `angebunden` (D-61: freistehende Einheit `from` steht seitlich an `to`, ohne Unterstellung); `from` (`von`) und `to` (`zu`) mit Einheiten-IDs; optional `origin` (`herkunft`)
und, für eine Organisation außerhalb des Dokuments, `fromLabel` bzw. `toLabel`. Im TTL-Export wird eine solche Organisation eine Ressource `extern/<kurzname>` mit `rdfs:label` (D-96). Richtung: `from`
übt die Aufsicht über `to` aus bzw. betreut `to`.

```json
"relations": [
  { "type": "rechtsaufsicht", "from": "kreis", "fromLabel": "Beispielkreis", "to": "stadt" },
  { "type": "betreut", "from": "psts", "to": "abt-z" }
]
```

Ein vollständiges Beispiel steht in `examples/kommune-beispiel.json`.

**Matrix (D-75):** Ein optionaler Block `matrix` beschreibt zwei sich kreuzende Linien. `rows`
und `columns` sind Listen von Einheiten-IDs des Dokuments (Reihenfolge = Anzeige), `owner` ist
die Einheit, unter der die Matrix steht (fehlt sie, gilt die Elterneinheit der ersten Zeile),
`title` ist optional. `cells` enthält die Aufgaben je Zelle (W38): `row` und `column` nennen
Zeile und Spalte, `label` ist der Text der Aufgabe, `responsible` die verantwortliche Person (wird
beim Pseudonymisieren ersetzt). Beides ist optional, höchstens 300 Zeichen im Assistenten und in
der Karte.

Zu beachten:

- Jede Einheit, die in `rows` oder `columns` steht, braucht eine eigene, eindeutige `id`. Ohne
  `id` vergibt das Tool Ersatz-IDs (`unit-0`, …), die sich wiederholen können und hier nicht
  taugen.
- Zeilen und Spalten müssen Einheiten desselben Dokuments sein. Innerhalb der Zeilen und innerhalb
  der Spalten darf eine Einheit nur einmal vorkommen; zugleich Zeile und Spalte zu sein ist
  erlaubt (seit W33).
- Eine Zelle muss im Raster liegen und darf nur einmal angegeben sein; sonst gilt die erste
  Angabe, der Rest wird gemeldet.
- Was nicht passt, lässt das Tool weg und meldet es: im **Bericht** als Warnung „Matrix-Angabe“
  und bei **Prüfen** im Editor als Warnung. Bleibt keine Zeile oder keine Spalte übrig, ist die
  Ansicht „Matrix“ gesperrt, und ein Hinweis unter der Karte nennt den Grund.

```json
"matrix": {
  "title": "Streams × Schichten",
  "owner": "pl",
  "rows": ["sc-fa", "sc-pl", "sc-bt"],
  "columns": ["st-ein", "st-dat", "st-rol"],
  "cells": [
    { "row": "sc-pl", "column": "st-dat", "label": "Datenplattform bereitstellen", "responsible": "Person 6" }
  ]
}
```

In TTL hängt jede Zelle als `orgt:zelle` an der Matrix:

```turtle
ex:matrix a orgt:Matrix ;
  orgt:zelle [ orgt:zeile ex:sc-pl ; orgt:spalte ex:st-dat ;
               rdfs:label "Datenplattform bereitstellen"@de ; orgt:zustaendig "Person 6" ] .
```

Vollständig in `examples/matrix-beispiel.json`.

### Geschäftsverteilungsplan (D-84)

Der Block `gvpl` ordnet den Einheiten Aufgaben zu. Die Struktur Aufgabe → Teilaufgaben folgt
KIRAS (BMUV-Datenlabor); übernommen ist nur die Datenstruktur, kein Code. Anders als dort
verweist eine Aufgabe über `unit` auf die **ID** der Einheit. Name, Abteilung und Unterabteilung
stehen nur im Organigramm, eine Umbenennung wirkt so überall, ohne Abgleich.

```json
"gvpl": {
  "title": "Geschäftsverteilungsplan",
  "asOf": "2026-12-01",
  "tasks": [
    { "id": "a-1", "unit": "org-1-11-1", "description": "Grundsatzfragen",
      "subtasks": [ { "id": "a-1.1", "description": "Leitlinien" } ] }
  ]
}
```

Fehlt eine `id`, vergibt das Tool eine. Aufgaben ohne Text oder ohne `unit` fallen weg; Aufgaben
mit einer `unit`, die es im Dokument nicht gibt, bleiben erhalten und erscheinen im Bericht als
verwaist. In TTL:

```turtle
ex:gvpl a orgt:Geschaeftsverteilungsplan ; rdfs:label "Geschäftsverteilungsplan"@de ;
  dcterms:issued "2026-12-01" ; orgt:aufgabe ex:a1 .
ex:a1 a orgt:Aufgabe ; orgt:kennung "a-1" ; orgt:einheit ex:r1 ; orgt:reihenfolge 1 ;
  rdfs:label "Grundsatzfragen"@de ; orgt:teilaufgabe ex:a1-1 .
ex:a1-1 a orgt:Teilaufgabe ; orgt:kennung "a-1.1" ; orgt:reihenfolge 1 ; rdfs:label "Leitlinien"@de .
```

Eine verwaiste Aufgabe trägt statt `orgt:einheit` die ID als Literal `orgt:einheitKennung`. Ohne `orgt:reihenfolge`
ordnet das Tool nach der URI, also alphabetisch (`aufgabe-10` vor `aufgabe-2`).
Vollständig in `examples/gvpl-beispiel.json`.

**Export für KIRAS (D-85):** `…/export?format=kiras` schreibt den GVPL im Format von KIRAS. Jede
Einheit des Organigramms ergibt einen Eintrag, ohne Aufgaben mit `tasks: null` (D-94); `directorate_general_name` ist die nächste
übergeordnete Einheit vom Typ Abteilung (Kommune: Amt oder Fachbereich), `directorate_name` die vom
Typ Unterabteilung oder Referatsgruppe (Kommune: Abteilung, Fachdienst oder Sachgebiet). Es zählt
der Typ bzw. das Ebenen-Label; Stäbe, Projektgruppen und Einheiten ohne Typ sind keine Ebene. Die
Einheit selbst zählt, wenn sie vom Typ dieser Ebene ist (eine Abteilung mit eigenen Aufgaben),
ein kommunales Sachgebiet aber nur mit Untereinheiten (D-86). `name` ist der Name der
Hauptorganisation. Die Beschreibungen kommen aus
`purpose`. Teilaufgaben werden zu `subtasks`; ohne Teilaufgaben steht `null`, weil KIRAS eine
leere Liste als „keine Texte“ liest. Gleichnamige Einheiten mit Aufgaben bekommen das Kürzel als Zusatz (ist es unter ihnen nicht eindeutig, die ID), weil KIRAS Einheiten über den Namen führt; Einheiten ohne Aufgaben behalten ihren Namen (D-94). Im Kürzel (`abbreviation`) wird „/“ zu „-“. Verwaiste Aufgaben fehlen.
`last_exported` ist ein Zeitstempel in UTC im Format `2026-12-14T210533Z` (D-86).

**Import aus KIRAS (D-86):** Eine KIRAS-Datei wird beim Hochladen als neues Organigramm
gespeichert. Die Wurzel heißt wie `name` (Kürzel `abbreviation`, Typ „Organisation“); jeder
verschiedene `directorate_general_name` wird eine Abteilung, jedes Paar aus Abteilung und
`directorate_name` eine Unterabteilung, jede Einheit ein Referat mit neuer ID (`k-a1`, `k-u1`,
`k-r1` …). Trägt eine Einheit den Namen ihrer Unterabteilung, ihrer Abteilung oder der Wurzel, hängen
ihre Aufgaben dort (so schreibt der Export die eigenen Aufgaben einer Ebene). `subtasks: null`
wird zu einer Aufgabe ohne Teilaufgaben. Fehlerhafte Einträge fallen weg und werden gemeldet.

### TTL

**Export und IDs:** Die ID einer Einheit steckt im TTL im lokalen Namen ihrer URI
(`…/einheit/<id>`). Kommt eine ID mehrfach vor oder ergeben zwei IDs denselben Kurznamen (`a b`
und `a_b`), bekommt jede weitere Fundstelle einen Zusatz (`x-2`, `x-3` …), der keine vorhandene ID
trifft. Verweise aus Beziehungen, Matrix und Geschäftsverteilungsplan zeigen auf die erste
Fundstelle (D-89). Nach dem Einlesen sind die IDs damit eindeutig.

Das Tool liest Prädikate über ihren lokalen Namen, der Namensraum ist frei wählbar
(Beispiel: `orgt:` in `tests/fixtures/w17.ttl`). An der Einheit: `traeger`, `behoerdenstufe`,
`bundesland`, `ags`, `rechtsform`, `ebenenLabel`, `kgstKennziffer`. Am Posten: `vertretung`,
`bemerkung`. Relationen sind Prädikate zwischen zwei Ressourcen: `betreut`, `dienstaufsicht`,
`rechtsaufsicht`, `fachaufsicht`, `angebunden`. Eine Ressource, die keine Einheit des Dokuments ist, gilt als
Organisation außerhalb und wird mit ihrem `rdfs:label` geführt. Ein Wert darf ein Literal oder
eine Ressource mit Label sein (`orgt:traeger bundorgs:Bund`).

Eine Matrix (D-75) ist eine Ressource vom Typ `orgt:Matrix` mit `rdfs:label`,
`orgt:verantwortlich` (Einheit) sowie `orgt:zeilen` und `orgt:spalten` als RDF-Listen
(`( <a> <b> )`) der Einheiten.

### Datenschutz

`vertretung` kann eine Person nennen. Beim Pseudonymisieren wird das Feld wie ein Personenname
ersetzt, Namen in `bemerkung` werden ebenfalls ersetzt (D-45). Aufgabentexte im
Geschäftsverteilungsplan werden auf bekannte Namen geprüft und ebenso ersetzt.
