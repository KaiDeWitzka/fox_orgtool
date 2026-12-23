# Dateiformate: Aufbau von JSON, TTL und KIRAS

Diese Seite zeigt, wie die drei Dateiformate des Tools aufgebaut sind und wie
sie zueinander passen. Alle drei beschreiben dasselbe Organigramm, aber
unterschiedlich vollständig. Ein kleines Beispielministerium zieht sich durch
alle Abschnitte. Die Beispiele prüft ein Test gegen den echten Export
(`tests/test_dateiformate_doku.py`), sie sind also genau das, was das Tool
schreibt und liest.

Weiterführend: alle optionalen Zusatzfelder (Träger, Behördenstufe, Matrix …) in
[Organisationsmodell, Abschnitt 11](08-organisationsmodell.md#11-datenformat-d-54);
Endpunkte und Grenzen für den Betrieb im
[Technikhandbuch, Abschnitt 10](05-technikhandbuch.md#10-dateiformate).

## 1. Überblick

|                                  | JSON                            | TTL (Turtle, RDF)                     | KIRAS                                                |
| -------------------------------- | ------------------------------- | ------------------------------------- | ---------------------------------------------------- |
| Zweck                            | Hauptformat, enthält am meisten | Linked Data nach W3C ORG              | Geschäftsverteilungsplan für KIRAS (BMUV-Datenlabor) |
| Einlesen                         | ja                              | ja                                    | ja, wird als neues Organigramm (JSON) gespeichert    |
| Exportieren                      | ja                              | ja                                    | ja                                                   |
| Hierarchie                       | verschachtelt, beliebig tief    | Verweise `org:unitOf` / `org:hasUnit` | flach; nur Abteilung und Unterabteilung je Einheit   |
| Posten und Personen              | ja                              | ja                                    | nein                                                 |
| Beziehungen, Matrix              | ja                              | ja                                    | nein                                                 |
| Darstellung (Farbe, Reihenfolge) | ja                              | ja                                    | nein                                                 |
| Geschäftsverteilungsplan         | Block `gvpl`                    | `orgt:Geschaeftsverteilungsplan`      | `tasks` je Einheit                                   |
| Einheit wird erkannt an          | `id`                            | lokalem Namen der URI                 | `name`                                               |

## 2. Das gemeinsame Modell

Intern liest das Tool jedes Format in dasselbe Modell ein. So sieht es
schematisch aus:

```text
Dokument             Titel, Stand, Papierformat, Notiz
├── Organisationen   Wurzeln; genau eine ist die Hauptorganisation
│   └── Einheit      ID, Typ, Name, Kürzel, Zweck, Kontakt, Darstellung …
│       ├── Posten   Funktion, Status, Person, Vertretung, Bemerkung
│       └── Einheit  … beliebig tief
├── Beziehungen      betreut, Dienst-/Fach-/Rechtsaufsicht, angebunden (zwischen Einheiten-IDs)
├── Matrix           Zeilen × Spalten aus Einheiten-IDs, Aufgaben je Zelle
└── Geschäftsverteilungsplan
    └── Aufgabe      ID, Einheiten-ID, Text
        └── Teilaufgabe  ID, Text
```

Das Beispiel dieser Seite:

```text
Beispielministerium (BM, Hauptorganisation)       Posten: Minister (Person 1)
└── Zentralabteilung (Z, Abteilung)               Posten: Leitung (N.N.)
    ├── Personal (Z 1, Referat)                   Posten: Referatsleitung (Person 2, Vertretung Person 3)
    │     Aufgabe a-1 „Personalangelegenheiten“
    │       ├── a-1.1 „Einstellungen“
    │       └── a-1.2 „Fortbildung“
    └── Haushalt (Z 2, Referat)                   keine Posten, keine Aufgaben
Beziehung: Beispielministerium betreut Zentralabteilung
```

## 3. JSON

JSON ist das Hauptformat und enthält am meisten. Der Aufbau folgt dem Export des
Open-Source-Organigramm-Tools; das Tool ergänzt eigene Blöcke. Der JSON-Export
schreibt alles, was das Tool darstellt, außer: der Ausrichtung
`suborganizationOrientation` (das Tool leitet sie beim Einlesen neu ab) und dem
Stil `layout.style` (das Tool nutzt ihn nicht) sowie `creator`, `uri` und
`schemaVersion` aus `document`. Die hochgeladene Originaldatei bleibt
unverändert abrufbar.

### 3.1 Gerüst

Pflicht ist nur `organisations` mit mindestens einer Einheit. Alles andere ist
optional (`?`). `[…]` steht für eine Liste. Mit „nur gelesen“ markierte
Schlüssel schreibt der Export nicht.

**Eigene Ebenen (`levels`, D-118):** Legt eine Datei Ebenen fest, stehen Einheiten, deren Typ oder
Ebenen-Label einer Ebene entspricht, auf deren Stufe (1 = erste unter der Leitung), in jeder
Organisationsart und in jeder Instanz gleich. Andere Typen stehen eine Ebene unter der
übergeordneten Einheit, Stäbe auf der Ebene ihrer Einheit. Leere, doppelte, zu lange (über 60
Zeichen) oder mehr als vier Einträge fallen weg und erscheinen als Hinweis in Bericht und Editor.

**Organisationsart (`orgArt`, D-119):** schreibt der Assistent. Sie gilt vor der Voreinstellung des
Mandanten; ein unbekannter Wert wird ignoriert und als Hinweis gemeldet.

```text
{
  document?            Objekt   Titel, Stand, Papier
    title?             Text
    version?           Text     Stand, z. B. 2026-12-15
    paperSize?         Text     A0 … A4 (Vorgabe A0)
    paperOrientation?  Text     landscape | portrait
    note?              Text
    levels?            […]      Ebenen unter der Leitung, von oben nach unten, höchstens 4 (D-118)
    orgArt?            Text     verwaltung | unternehmen | bildung | eigene (D-119, aus dem Assistenten)
    creator?           Text     Urheber (PDF-Autor), nur gelesen
    schemaVersion?     Text     nur gelesen
  organisations        […]      Wurzeln, jede ist eine Einheit (siehe 3.2)
  relations?           […]      Beziehungen (D-54, D-61)
    type               Text     betreut | dienstaufsicht | fachaufsicht | rechtsaufsicht | angebunden
    from, to           Text     Einheiten-IDs oder ID einer Organisation außerhalb; from übt die Aufsicht aus
    origin?            Text     explizit (Vorgabe); abgeleitete Beziehungen schreibt der Export nicht
    fromLabel?, toLabel?  Text  Name einer Organisation außerhalb des Dokuments (D-96)
  matrix?              Objekt   { title, owner, rows, columns, cells }   (D-75)
  gvpl?                Objekt   Geschäftsverteilungsplan (siehe 3.3)    (D-84)
}
```

### 3.2 Einheit und Posten

Eine Einheit enthält ihre Untereinheiten in `organisations` (das Tool liest auch
`departments`, schreibt dort aber immer eine leere Liste). So entsteht die
Hierarchie durch Verschachtelung.

| Schlüssel            | Typ     | Bedeutung                                                                         |
| -------------------- | ------- | --------------------------------------------------------------------------------- |
| `id`                 | Text    | eindeutige ID; Verweise aus Beziehungen, Matrix und GVPL zeigen auf sie           |
| `isMainOrganisation` | ja/nein | nur an der Hauptorganisation                                                      |
| `type`               | Text    | Einheitentyp, z. B. Bundesministerium, Abteilung, Referat, Stab                   |
| `name`, `altName`    | Text    | Name und Kürzel                                                                   |
| `purpose`            | Text    | Zweck oder Zuständigkeit (geht in KIRAS als `description`)                        |
| `positions`          | Liste   | Posten, siehe unten                                                               |
| `organisations`      | Liste   | Untereinheiten (rekursiv)                                                         |
| `contact`, `address` | Objekt  | z. B. `email`, `tel`, `url` bzw. `adr`                                            |
| `layout`             | Objekt  | `order` (Reihenfolge unter Geschwistern), `bgColor` (`#rrggbb`)                   |
| weitere              | Text    | `carrier`, `authorityLevel`, `levelLabel`, `kgstCode` … siehe Organisationsmodell |

Ein Posten:

| Schlüssel        | Typ    | Bedeutung                              |
| ---------------- | ------ | -------------------------------------- |
| `positionType`   | Text   | Funktion, z. B. Referatsleitung        |
| `positionStatus` | Text   | z. B. N.N., Unbesetzt, Stellvertretung |
| `person`         | Objekt | `{ "name": … }`, leer `{}` ohne Person |
| `deputy`         | Text   | Vertretung                             |
| `remark`         | Text   | Bemerkung                              |

### 3.3 Geschäftsverteilungsplan

```text
gvpl
  title?      Text
  asOf?       Text      Stand des Plans
  tasks       […]
    id?         Text    fehlt sie, vergibt das Tool eine
    unit        Text    ID der Einheit (nicht der Name)
    description Text
    subtasks    […]  { id?, description }
```

Die Aufgabe verweist nur auf die **ID** der Einheit. Name, Abteilung und
Unterabteilung stehen allein im Organigramm, eine Umbenennung wirkt so überall
(D-84).

### 3.4 Beispiel

```json
{
  "document": {
    "title": "Beispielministerium",
    "version": "2026-12-15",
    "paperSize": "A0",
    "paperOrientation": "landscape",
    "note": ""
  },
  "organisations": [
    {
      "id": "bm",
      "isMainOrganisation": true,
      "type": "Bundesministerium",
      "name": "Beispielministerium",
      "altName": "BM",
      "positions": [
        { "positionType": "Minister", "person": { "name": "Person 1" } }
      ],
      "departments": [],
      "organisations": [
        {
          "id": "abt-z",
          "type": "Abteilung",
          "name": "Zentralabteilung",
          "altName": "Z",
          "purpose": "Personal, Haushalt, Organisation",
          "positions": [
            {
              "positionType": "Leitung",
              "positionStatus": "N.N.",
              "person": {}
            }
          ],
          "departments": [],
          "organisations": [
            {
              "id": "ref-z1",
              "type": "Referat",
              "name": "Personal",
              "altName": "Z 1",
              "contact": { "email": "z1@example.org" },
              "layout": { "order": 1 },
              "positions": [
                {
                  "positionType": "Referatsleitung",
                  "person": { "name": "Person 2" },
                  "deputy": "Person 3"
                }
              ],
              "departments": [],
              "organisations": []
            },
            {
              "id": "ref-z2",
              "type": "Referat",
              "name": "Haushalt",
              "altName": "Z 2",
              "positions": [],
              "departments": [],
              "organisations": []
            }
          ]
        }
      ]
    }
  ],
  "relations": [
    { "type": "betreut", "from": "bm", "to": "abt-z", "origin": "explizit" }
  ],
  "gvpl": {
    "title": "Geschäftsverteilungsplan",
    "asOf": "2026-12-01",
    "tasks": [
      {
        "id": "a-1",
        "unit": "ref-z1",
        "description": "Personalangelegenheiten",
        "subtasks": [
          { "id": "a-1.1", "description": "Einstellungen" },
          { "id": "a-1.2", "description": "Fortbildung" }
        ]
      }
    ]
  }
}
```

Weitere Schlüssel aus dem Export des Organigramm-Tools (etwa `export`, `uri`,
`logo`) stören beim Einlesen nicht. Größere Beispiele:
`examples/organigramm-beispiel.json`, `examples/gvpl-beispiel.json`,
`examples/matrix-beispiel.json`, `examples/kommune-beispiel.json`.

## 4. TTL (Turtle)

TTL beschreibt dasselbe Organigramm als RDF-Graph: Statt Verschachtelung gibt es
Ressourcen (je Einheit, Posten, Person, Aufgabe eine) und Aussagen zwischen
ihnen. Grundlage ist die W3C-Organisationsontologie (`org:`), ergänzt um ein
eigenes Vokabular (`orgt:`) und das Vokabular des Organigramm-Tools
(`bundorgs:`).

### 4.1 Namensräume

| Präfix                                 | URI                                       | Wofür                                         |
| -------------------------------------- | ----------------------------------------- | --------------------------------------------- |
| `org:`                                 | `http://www.w3.org/ns/org#`               | Einheiten, Posten, Hierarchie (W3C ORG)       |
| `bundorgs:`                            | `https://example.org/vokabular/bundorgs/` | Organigramm, Wurzel, Positionsstatus          |
| `orgt:`                                | `https://example.org/vokabular/orgt#`     | Typen, Darstellung, Beziehungen, Matrix, GVPL |
| `rdfs:`, `skos:`, `vcard:`, `dcterms:` | Standard                                  | Namen, Kürzel, Kontakt, Stand                 |

Klassen sowie die Prädikate aus `bundorgs:` und `orgt:` liest das Tool über
ihren **lokalen Namen** (`contains`, `traeger`, `reihenfolge` …); diese beiden
Namensräume sind frei wählbar, die URIs oben sind nur die Vorgabe beim Export.
`org:`, `rdfs:`, `skos:`, `vcard:` und `dcterms:` müssen die Standard-URIs sein.

### 4.2 Gerüst

```text
<organigramm>  a bundorgs:Organogram ;  rdfs:label Titel ;  dcterms:issued Stand ;  orgt:ebenen ( "…" ) ;  orgt:organisationsart "…"
      │ bundorgs:contains
      ▼
<einheit/bm>   a org:Organization (Hauptorganisation) | org:OrganizationalUnit , orgt:typ-…
      ▲ org:unitOf  (Kind → Eltern)        │ org:hasUnit  (Eltern → Kind)
      │                                    ▼
<einheit/abt-z> …                     <einheit/ref-z1>
      │ org:hasPost
      ▼
<…/posten-1>   a org:Post ;  rdfs:label Funktion ;  bundorgs:positionsstatus … ;  orgt:vertretung …
      │ org:heldBy
      ▼
<…/person>     rdfs:label Name

<gvpl>         a orgt:Geschaeftsverteilungsplan ;  orgt:aufgabe <gvpl/aufgabe-1>
<gvpl/aufgabe-1>  a orgt:Aufgabe ;  orgt:einheit <einheit/ref-z1> ;  orgt:teilaufgabe <…/teil-1>
```

### 4.3 Klassen und Prädikate

| Im Modell                            | In TTL                                                                                                                                                                                                                                            |
| ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Wurzel                               | `bundorgs:Organogram` → `bundorgs:contains` → Einheit                                                                                                                                                                                             |
| Eigene Ebenen (D-118)                | `orgt:ebenen` am `bundorgs:Organogram`: RDF-Liste von Texten, von oben nach unten                                                                                                                                                                 |
| Organisationsart (D-119)             | `orgt:organisationsart` am `bundorgs:Organogram`: Text `verwaltung`, `unternehmen`, `bildung` oder `eigene`                                                                                                                                       |
| Einheit                              | `org:OrganizationalUnit`, Hauptorganisation `org:Organization`                                                                                                                                                                                    |
| ID der Einheit                       | lokaler Name der URI `…/einheit/<kurzname>`; der Export bildet ihn aus der ID (klein, Umlaute als ae/oe/ue/ss, andere Zeichen als „-“, Doppelte mit `-2` …, D-89)                                                                                 |
| Typ                                  | zweite Klasse `orgt:typ-<slug>` mit `rdfs:label` (z. B. „Referat“)                                                                                                                                                                                |
| Name, Kürzel, Zweck                  | `rdfs:label`, `skos:altLabel`, `org:purpose`                                                                                                                                                                                                      |
| Hierarchie                           | `org:unitOf` (Kind → Eltern) und `org:hasUnit` (Eltern → Kind)                                                                                                                                                                                    |
| Kontakt, Adresse                     | `vcard:email`, `vcard:tel`, `vcard:url`, `vcard:adr`                                                                                                                                                                                              |
| Darstellung                          | `orgt:reihenfolge`, `orgt:hintergrundfarbe`                                                                                                                                                                                                       |
| Posten                               | `org:hasPost` → `org:Post` mit `rdfs:label` (Funktion)                                                                                                                                                                                            |
| Funktion, Status, Person, Vertretung | `rdfs:label` (auch `org:role`), `bundorgs:positionsstatus` → `orgt:status-…` mit `rdfs:label`, `org:heldBy` → `rdfs:label`, `orgt:vertretung`, `orgt:bemerkung`                                                                                   |
| Beziehung                            | Prädikat zwischen zwei Ressourcen: `orgt:betreut`, `orgt:dienstaufsicht`, `orgt:fachaufsicht`, `orgt:rechtsaufsicht`, `orgt:angebunden`; eine Organisation außerhalb des Dokuments ist eine Ressource `extern/<kurzname>` mit `rdfs:label` (D-96) |
| Matrix                               | `orgt:Matrix` mit `rdfs:label`, `orgt:verantwortlich` (Einheit), `orgt:zeilen`, `orgt:spalten` (RDF-Listen), `orgt:zelle` → `orgt:zeile`, `orgt:spalte`, `rdfs:label`, `orgt:zustaendig`                                                          |
| Geschäftsverteilungsplan             | `orgt:Geschaeftsverteilungsplan` mit `rdfs:label`, `dcterms:issued` → `orgt:aufgabe` → `orgt:Aufgabe` → `orgt:teilaufgabe`                                                                                                                        |
| Aufgabe                              | `orgt:kennung` (ID), `orgt:einheit` (Einheit; verwaist: `orgt:einheitKennung` mit der ID als Text), `orgt:reihenfolge`, `rdfs:label` (Text)                                                                                                       |

### 4.4 Beispiel

Dasselbe Beispielministerium, wie das Tool es exportiert (zur Lesbarkeit
geordnet, URIs relativ zu `@base`):

```turtle
@base <https://example.org/import/beispielministerium/> .
@prefix bundorgs: <https://example.org/vokabular/bundorgs/> .
@prefix dcterms: <http://purl.org/dc/terms/> .
@prefix org: <http://www.w3.org/ns/org#> .
@prefix orgt: <https://example.org/vokabular/orgt#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix vcard: <http://www.w3.org/2006/vcard/ns#> .

<organigramm> a bundorgs:Organogram ;
    rdfs:label "Beispielministerium"@de ;
    dcterms:issued "2026-12-15" ;
    bundorgs:contains <einheit/bm> .

# Einheiten
<einheit/bm> a org:Organization, orgt:typ-bundesministerium ;
    rdfs:label "Beispielministerium"@de ;
    skos:altLabel "BM" ;
    org:hasPost <einheit/bm/posten-1> ;
    org:hasUnit <einheit/abt-z> ;
    orgt:betreut <einheit/abt-z> .

<einheit/abt-z> a org:OrganizationalUnit, orgt:typ-abteilung ;
    rdfs:label "Zentralabteilung"@de ;
    skos:altLabel "Z" ;
    org:purpose "Personal, Haushalt, Organisation" ;
    org:unitOf <einheit/bm> ;
    org:hasUnit <einheit/ref-z1>, <einheit/ref-z2> ;
    org:hasPost <einheit/abt-z/posten-1> .

<einheit/ref-z1> a org:OrganizationalUnit, orgt:typ-referat ;
    rdfs:label "Personal"@de ;
    skos:altLabel "Z 1" ;
    vcard:email "z1@example.org" ;
    orgt:reihenfolge 1 ;
    org:unitOf <einheit/abt-z> ;
    org:hasPost <einheit/ref-z1/posten-1> .

<einheit/ref-z2> a org:OrganizationalUnit, orgt:typ-referat ;
    rdfs:label "Haushalt"@de ;
    skos:altLabel "Z 2" ;
    org:unitOf <einheit/abt-z> .

# Typen und Status
orgt:typ-bundesministerium rdfs:label "Bundesministerium"@de .
orgt:typ-abteilung rdfs:label "Abteilung"@de .
orgt:typ-referat rdfs:label "Referat"@de .
orgt:status-n-n rdfs:label "N.N."@de .

# Posten und Personen
<einheit/bm/posten-1> a org:Post ;
    rdfs:label "Minister" ;
    org:heldBy <einheit/bm/posten-1/person> .
<einheit/bm/posten-1/person> rdfs:label "Person 1" .

<einheit/abt-z/posten-1> a org:Post ;
    rdfs:label "Leitung" ;
    bundorgs:positionsstatus orgt:status-n-n .

<einheit/ref-z1/posten-1> a org:Post ;
    rdfs:label "Referatsleitung" ;
    org:heldBy <einheit/ref-z1/posten-1/person> ;
    orgt:vertretung "Person 3" .
<einheit/ref-z1/posten-1/person> rdfs:label "Person 2" .

# Geschäftsverteilungsplan
<gvpl> a orgt:Geschaeftsverteilungsplan ;
    rdfs:label "Geschäftsverteilungsplan"@de ;
    dcterms:issued "2026-12-01" ;
    orgt:aufgabe <gvpl/aufgabe-1> .

<gvpl/aufgabe-1> a orgt:Aufgabe ;
    orgt:kennung "a-1" ;
    orgt:einheit <einheit/ref-z1> ;
    orgt:reihenfolge 1 ;
    rdfs:label "Personalangelegenheiten"@de ;
    orgt:teilaufgabe <gvpl/aufgabe-1/teil-1>, <gvpl/aufgabe-1/teil-2> .

<gvpl/aufgabe-1/teil-1> a orgt:Teilaufgabe ;
    orgt:kennung "a-1.1" ;
    orgt:reihenfolge 1 ;
    rdfs:label "Einstellungen"@de .

<gvpl/aufgabe-1/teil-2> a orgt:Teilaufgabe ;
    orgt:kennung "a-1.2" ;
    orgt:reihenfolge 2 ;
    rdfs:label "Fortbildung"@de .
```

Beim Einlesen gilt: Fehlt `bundorgs:contains`, wird jede Einheit ohne Eltern zur
Wurzel. Steht nur `org:unitOf` oder nur `org:hasUnit` da, genügt das für die
Hierarchie. Widersprechen sich beide, gilt `org:unitOf`; der Bericht meldet den
Widerspruch. Größeres Beispiel: `examples/organigramm-beispiel.ttl`.

## 5. KIRAS

KIRAS (BMUV-Datenlabor) schlägt anhand eines Textes vor, welche Einheiten zu
beteiligen sind. Es braucht dafür je Einheit die Aufgaben. Das Format ist flach:
eine Liste von Einheiten, jede kennt nur ihre Abteilung und Unterabteilung. Das
Tool übernimmt nur die Datenstruktur, keinen Code (D-85).

### 5.1 Gerüst

```text
{
  name                               Text     Name der Hauptorganisation
  abbreviation                       Text     Kürzel der Hauptorganisation („/“ wird „-“)
  last_exported                      Text     Zeitstempel UTC, z. B. 2026-12-15T093000Z
  units                              […]      alle Einheiten des Organigramms (D-94)
    name                             Text     Name der Einheit; unter Einheiten mit Aufgaben eindeutig (5.2)
    description                      Text     Zweck (purpose), sonst leer
    directorate_general_name         Text | null   Abteilung
    directorate_general_description  Text | null   Zweck der Abteilung
    directorate_name                 Text | null   Unterabteilung
    directorate_description          Text | null   Zweck der Unterabteilung
    tasks                            […] | null    null: Einheit ohne Aufgaben
      description                    Text
      subtasks                       […] | null    null: keine Teilaufgaben
        description                  Text
}
```

### 5.2 Woher die Werte kommen

| KIRAS                   | Aus dem Organigramm                                                                                                                                                                                     |
| ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `name`, `abbreviation`  | Name und Kürzel der Hauptorganisation                                                                                                                                                                   |
| `units[]`               | jede Einheit, in der Reihenfolge des Organigramms, auch Leitung, Stäbe und weitere Organisationen (Kai, 2026-12-15)                                                                                     |
| `units[].name`          | Name der Einheit; gleichnamige Einheiten mit Aufgaben bekommen das Kürzel als Zusatz, z. B. „Grundsatz (G 1)“, ist es unter ihnen nicht eindeutig, die ID; Einheiten ohne Aufgaben behalten ihren Namen |
| `directorate_general_*` | nächste Einheit darüber vom Typ Abteilung (Kommune: Amt, Fachbereich); die Einheit selbst zählt, wenn sie diesen Typ hat                                                                                |
| `directorate_*`         | nächste Einheit darüber vom Typ Unterabteilung oder Referatsgruppe (Kommune: Abteilung, Fachdienst, Sachgebiet); ein kommunales Sachgebiet zählt für sich selbst nur mit Untereinheiten                 |
| `tasks`                 | Aufgaben des Geschäftsverteilungsplans mit `unit` = ID der Einheit; IDs fallen weg                                                                                                                      |
| `subtasks`              | Teilaufgaben; IDs fallen weg                                                                                                                                                                            |

Für die Ebenen zählt das Ebenen-Label (`levelLabel`), sonst der Typ; „Kommune“
heißt Träger `kommune` an der Hauptorganisation (Organisationsmodell, Abschnitt
11).

`null` statt leerer Listen ist Absicht: KIRAS überspringt Einheiten mit
`tasks: null` beim Abgleich, eine leere Liste ergäbe dort ein leeres Array in
der Ähnlichkeitsrechnung (D-94).

### 5.3 Beispiel

Das Beispielministerium als KIRAS-Datei. Nur „Personal“ hat Aufgaben; die
übrigen Einheiten stehen mit `tasks: null` darin. Posten, Personen, die
Beziehung „betreut“ und die IDs fehlen, weil das Format sie nicht kennt.

```json
{
  "name": "Beispielministerium",
  "abbreviation": "BM",
  "last_exported": "2026-12-15T093000Z",
  "units": [
    {
      "name": "Beispielministerium",
      "description": "",
      "directorate_general_name": null,
      "directorate_general_description": null,
      "directorate_name": null,
      "directorate_description": null,
      "tasks": null
    },
    {
      "name": "Zentralabteilung",
      "description": "Personal, Haushalt, Organisation",
      "directorate_general_name": "Zentralabteilung",
      "directorate_general_description": "Personal, Haushalt, Organisation",
      "directorate_name": null,
      "directorate_description": null,
      "tasks": null
    },
    {
      "name": "Personal",
      "description": "",
      "directorate_general_name": "Zentralabteilung",
      "directorate_general_description": "Personal, Haushalt, Organisation",
      "directorate_name": null,
      "directorate_description": null,
      "tasks": [
        {
          "description": "Personalangelegenheiten",
          "subtasks": [
            { "description": "Einstellungen" },
            { "description": "Fortbildung" }
          ]
        }
      ]
    },
    {
      "name": "Haushalt",
      "description": "",
      "directorate_general_name": "Zentralabteilung",
      "directorate_general_description": "Personal, Haushalt, Organisation",
      "directorate_name": null,
      "directorate_description": null,
      "tasks": null
    }
  ]
}
```

### 5.4 Einlesen einer KIRAS-Datei

Das Tool erkennt eine KIRAS-Datei an `units` zusammen mit `abbreviation` oder
`last_exported` und ohne `organisations`. Daraus baut es ein neues Organigramm
(D-86):

```text
Wurzel „name“ (Kürzel „abbreviation“, Typ Organisation)
└── Abteilung           je verschiedenem directorate_general_name        ID k-a1, k-a2 …
    └── Unterabteilung  je Paar aus Abteilung und directorate_name   ID k-u1, k-u2 …
        └── Referat     je Einheit                                   ID k-r<Position in der Datei>
```

Fehlt die Abteilung, hängt die Unterabteilung direkt unter der Wurzel. Heißt
eine Einheit wie die Ebene direkt darüber (Unterabteilung, sonst Abteilung,
sonst Wurzel), entsteht kein Referat; ihre Aufgaben hängen an dieser Ebene (so
schreibt der Export die eigenen Aufgaben einer Ebene). Im Beispiel aus 5.3 wird
„Zentralabteilung“ so zur Abteilung `k-a1`, „Personal“ und „Haushalt“ werden die
Referate `k-r3` und `k-r4`. `last_exported` wird zum Stand des Organigramms und
des Plans. Einheiten ohne Abteilung, also Leitung, Stäbe und weitere
Organisationen, kommen als Referat direkt unter die Wurzel. Höchstens 5000
Einheiten; fehlerhafte Einträge fallen weg und werden gemeldet.

## 6. Zuordnung zwischen den Formaten

| Im Modell                  | JSON                             | TTL                                                  | KIRAS                                                                        |
| -------------------------- | -------------------------------- | ---------------------------------------------------- | ---------------------------------------------------------------------------- |
| Titel, Stand               | `document.title`, `.version`     | `bundorgs:Organogram` `rdfs:label`, `dcterms:issued` | – (`name` = Hauptorganisation; `last_exported` wird beim Einlesen zum Stand) |
| Papier, Notiz              | `document.paperSize`, `.note` …  | –                                                    | –                                                                            |
| Hauptorganisation          | `isMainOrganisation`             | `org:Organization`                                   | `name`, `abbreviation`                                                       |
| Einheit                    | Objekt in `organisations`        | `org:OrganizationalUnit`                             | Eintrag in `units`                                                           |
| ID                         | `id`                             | lokaler Name der URI                                 | – (Name dient als Schlüssel)                                                 |
| Name, Kürzel               | `name`, `altName`                | `rdfs:label`, `skos:altLabel`                        | `name` (Kürzel nur als Namenszusatz)                                         |
| Typ                        | `type`                           | `orgt:typ-…`                                         | – (bestimmt nur die Ebenen)                                                  |
| Zweck                      | `purpose`                        | `org:purpose`                                        | `description`                                                                |
| Übergeordnete Einheit      | Verschachtelung                  | `org:unitOf` / `org:hasUnit`                         | nur Abteilung und Unterabteilung                                             |
| Posten, Person, Vertretung | `positions`                      | `org:hasPost`, `org:heldBy` …                        | –                                                                            |
| Kontakt, Adresse           | `contact`, `address`             | `vcard:…`                                            | –                                                                            |
| Darstellung                | `layout.order`, `layout.bgColor` | `orgt:reihenfolge`, `orgt:hintergrundfarbe`          | –                                                                            |
| Beziehungen                | `relations`                      | `orgt:betreut` …                                     | –                                                                            |
| Matrix                     | `matrix`                         | `orgt:Matrix`                                        | –                                                                            |
| Eigene Ebenen              | `document.levels`                | `orgt:ebenen`                                        | –                                                                            |
| Organisationsart           | `document.orgArt`                | `orgt:organisationsart`                              | –                                                                            |
| Aufgabe                    | `gvpl.tasks[]`                   | `orgt:Aufgabe`                                       | `units[].tasks[]`                                                            |
| Teilaufgabe                | `subtasks[]`                     | `orgt:Teilaufgabe`                                   | `subtasks[]`                                                                 |
| Aufgabe → Einheit          | `unit` (ID)                      | `orgt:einheit`                                       | steht unter der Einheit                                                      |

## 7. Was beim Wechsel verloren geht

- **JSON → JSON:** Ausrichtung, Stil sowie `creator`, `uri` und `schemaVersion` des Dokuments schreibt der
  Export nicht (Abschnitt 3).
- **JSON → TTL → JSON:** Einheiten, Posten, Beziehungen (auch zu Organisationen
  außerhalb des Dokuments, D-96), Matrix und Geschäftsverteilungsplan bleiben
  erhalten. Nicht in TTL stehen Papierformat, Ausrichtung und Notiz des
  Dokuments, Kontaktangaben außer E-Mail, Telefon und Web sowie Adressfelder
  außer `adr`. Eine Organisation außerhalb des Dokuments steht als Ressource
  `extern/<kurzname>` mit `rdfs:label` darin. Ohne Namen liest das Tool ihre ID
  als Namen; eine Beziehung mit einer falschen ID meldet der Bericht deshalb nach
  dem Weg über TTL nicht mehr als unbekannt. Hat dieselbe externe ID an
  verschiedenen Beziehungen verschiedene Namen, behält TTL den ersten.
  Die Reihenfolge der Matrix-Zellen geht verloren. IDs, die nicht nur aus
  Kleinbuchstaben, Ziffern und „-“ bestehen, ändern sich (aus `Abt_Z` wird
  `abt-z`); Verweise aus Beziehungen, Matrix und Geschäftsverteilungsplan ziehen
  mit.
- **Organigramm → KIRAS:** Es bleiben die Einheiten mit Name, Zweck, Abteilung,
  Unterabteilung und Aufgaben. Es fehlen IDs, Typen, Posten, Personen,
  Beziehungen, Matrix, Darstellung, die Hierarchie unterhalb und oberhalb von
  Abteilung und Unterabteilung sowie Aufgaben ohne Einheit im Organigramm
  (verwaist).
- **KIRAS → Organigramm:** Das neue Organigramm hat nur die Ebenen Wurzel,
  Abteilung, Unterabteilung und Referat (5.4). KIRAS eignet sich deshalb nicht
  als Speicherformat, sondern nur zum Austausch des Geschäftsverteilungsplans.
