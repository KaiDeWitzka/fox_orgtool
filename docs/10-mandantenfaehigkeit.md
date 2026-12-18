# Mandantenfähigkeit: Konzept

Status: **Konzept, noch nicht umgesetzt** (Entscheidung D-98). Diese Seite beschreibt, wie das
orgtool mehrere Behörden in einem Betrieb bedienen soll, ohne dass eine Behörde Daten einer anderen
sehen oder verändern kann. Sie ist die Grundlage für die Umsetzungswellen und für die Prüfung durch
Informationssicherheit und Datenschutz. Code ändert sich mit dieser Seite nicht.

Kurzfassung:

- **Ein Image, drei Betriebsformen:** Selbstbetrieb einer Behörde (wie heute), Betrieb vieler
  Behörden in einem Container beim Dienstleister, eigener Container für Behörden mit höherem
  Schutzbedarf.
- **Trennung in mehreren Schichten**, nicht nur in der Programmlogik: eigenes Verzeichnis und
  eigene Datenbank je Mandant, eigene Konten und Sitzungen, eigene Einstellungen, eigene Protokolle,
  Sicherung und Löschung je Mandant.
- **Zwei Verwaltungsebenen:** Behördenadministrator in der Weboberfläche, Betreiber nur über ein
  Kommandozeilenwerkzeug, ohne Zugriff auf Inhalte.
- **Anmeldung** künftig auch über den Anmeldedienst der Behörde (OpenID Connect als Hauptweg, LDAP
  für den Selbstbetrieb), lokale Konten als Notfallzugang.
- **Nachweise statt Zusicherungen:** Isolationstests in der CI, Bedrohungsmodell, Zuordnung zu den
  Prüfgrundlagen, Checkliste für einen Penetrationstest.

## 1. Begriffe

- **Mandant:** eine Behörde oder sonstige Stelle, die für ihre Daten im Sinne der DSGVO
  verantwortlich ist. Jeder Mandant hat eigene Organigramme, Konten und Einstellungen.
- **Betreiber:** wer den Container betreibt. Im Selbstbetrieb ist das die Behörde selbst, beim
  Dienstleister ist es der Dienstleister als Auftragsverarbeiter (Art. 28 DSGVO).
- **Behördenadministrator:** Konto mit der Rolle `admin` innerhalb eines Mandanten.
- **Mandantenregister:** die Liste der Mandanten mit Kennung, Adressen, Status und Limits. Sie
  enthält keine Inhalte.

## 2. Ausgangslage im Code (Stand v1.2.4)

Heute ist alles instanzweit. Eine Instanz entspricht genau einer Behörde.

| Bereich              | Heute                                                                                        | Fundstelle                            |
| -------------------- | -------------------------------------------------------------------------------------------- | ------------------------------------- |
| Datenablage          | ein Datenverzeichnis `ORGT_DATA_DIR` mit `orgtool.db`, `uploads/`, `pseudonym/`, `branding/` | `app/db.py`, `app/storage.py`         |
| Dokumente            | Tabelle `documents` ohne Mandantenbezug                                                      | `app/db.py`                           |
| Konten und Rollen    | ein Benutzerspeicher `users.json` (PBKDF2), Rollen `view`, `editor`, `admin`                 | `app/users.py`                        |
| Sitzungen            | im Speicher, Schlüssel ist das Token, Wert der Benutzername                                  | `app/auth.py` (`SESSIONS`)            |
| Anmeldedrosselung    | im Speicher, nach Adresse und Benutzername                                                   | `app/security.py`                     |
| Einstellungen        | Umgebungsvariablen `ORGT_*` plus Tabelle `settings` in der einen Datenbank                   | `app/config.py`, `app/db.py`          |
| Branding, Pseudonyme | je Instanz                                                                                   | `app/branding.py`, `app/pseudonym.py` |
| API v1               | ohne Mandantenbezug, Anmeldung per Sitzung oder Basic Auth                                   | `app/api_v1.py`                       |
| Protokolle           | ohne Mandantenkennung                                                                        | `app/logsetup.py`                     |

Der Zugriff auf das Datenverzeichnis ist über zehn Module verteilt (`settings.data_dir`, gut 100
Stellen). Die Umstellung muss deshalb an einer Stelle bündeln, sonst bleibt eine vergessene Stelle
mandantenübergreifend.

## 3. Betriebsformen

Alle drei laufen mit demselben Image. Was gilt, entscheidet die Konfiguration.

| Form | Beschreibung                                               | Für wen                                                    |
| ---- | ---------------------------------------------------------- | ---------------------------------------------------------- |
| A    | Selbstbetrieb, ein Mandant (Standard, Verhalten wie heute) | eine Behörde betreibt das orgtool selbst                   |
| B    | viele Mandanten in einem Container, logisch getrennt       | Dienstleister für viele Behörden mit normalem Schutzbedarf |
| C    | eigener Container je Mandant                               | Behörden mit höherem Schutzbedarf, auch beim Dienstleister |

Form C ist technisch Form A beim Dienstleister. So muss keine Behörde das Restrisiko eines
gemeinsamen Prozesses mittragen, wenn sie es nicht will. Die Wahl zwischen B und C trifft die
Behörde anhand ihres Schutzbedarfs, nicht das orgtool.

Größenordnung laut Kai: im Bund 192 Behörden, bei den Kommunen über 11.000. Form B muss deshalb
mit vielen kleinen Mandanten zurechtkommen, auch verteilt auf mehrere Container (je Container ein
Teil der Mandanten, zugeordnet über den Reverse-Proxy).

## 4. Schutzbedarf

Organigramme sind oft veröffentlicht. Das orgtool hält aber auch, was nicht veröffentlicht ist:

- Entwürfe und frühere Fassungen von Organigrammen und Geschäftsverteilungsplänen,
- Namen, Funktionen, Vertretungen und Kontaktdaten von Beschäftigten (personenbezogene Daten),
- Pseudonym-Zuordnungen,
- Strukturen von Stellen mit Sicherheitsbezug.

Annahme für Form B: Schutzbedarf **normal** in Vertraulichkeit, Integrität und Verfügbarkeit.
Behörden, deren Daten darüber liegen, nutzen Form C. Die Einstufung je Mandant liegt bei der
Behörde und wird im Mandantenregister vermerkt. Die Orientierungshilfe des LDA Bayern hält fest,
dass bei sehr hohem Schutzbedarf eine physische Trennung oder ein Betrieb durch getrennte Stellen
nötig sein kann. Dafür gibt es Form C.

## 5. Bedrohungsmodell

| Nr  | Bedrohung                                                                                    | Gegenmaßnahme (Abschnitt)                                             |
| --- | -------------------------------------------------------------------------------------------- | --------------------------------------------------------------------- |
| T1  | Abruf eines Dokuments eines anderen Mandanten über seine Kennung (UUID erraten oder kennen)  | eigene Datenbank je Mandant, Kennung gilt nur dort (6.2)              |
| T2  | Mandantenverwechslung über einen manipulierten `Host`- oder `X-Forwarded-Host`-Header        | feste Zuordnung Adresse → Mandant, nur vertrauenswürdige Proxys (6.1) |
| T3  | Sitzung oder Cookie von Mandant A wirkt bei Mandant B (gleicher Benutzername)                | Sitzung an Mandant gebunden, Cookie nur für die eigene Adresse (6.4)  |
| T4  | gemeinsamer Zustand im Prozess (Sitzungen, Drosselung, Zwischenspeicher) vermischt Mandanten | jeder Schlüssel enthält die Mandantenkennung (6.4)                    |
| T5  | Pfadmanipulation führt aus dem Mandantenverzeichnis hinaus                                   | Pfade nur aus dem Register, feste Kennungsform (6.2)                  |
| T6  | Behördenadministrator verschafft sich Betreiberrechte                                        | Betreiberrolle existiert in der Weboberfläche nicht (7)               |
| T7  | Betreiber sieht Inhalte                                                                      | keine Funktion dafür, Protokoll, Vertrag; Restrisiko (6.8, 10)        |
| T8  | Anmeldung über den Anmeldedienst von Behörde A wird bei Behörde B angenommen                 | Aussteller und Zielgruppe je Mandant fest geprüft (8)                 |
| T9  | ein Mandant erschöpft Speicher, Rechenzeit oder Anfragen und stört die anderen               | Limits und Drosselung je Mandant (6.7)                                |
| T10 | Protokolle enthalten Inhalte oder Namen anderer Mandanten                                    | Protokolle ohne Inhalte, mit Mandantenkennung, getrennt (6.5)         |
| T11 | Wiederherstellung einer Sicherung vermischt Mandanten oder überschreibt den falschen         | Sicherung und Wiederherstellung je Mandantenverzeichnis (6.6)         |
| T12 | nach dem Löschen eines Mandanten bleiben Daten zurück                                        | Löschen des ganzen Verzeichnisses mit Nachweis (6.6)                  |
| T13 | ein Programmfehler im gemeinsamen Prozess (etwa Codeausführung) erreicht alle Mandanten      | Härtung wie heute, Form C für höheren Schutzbedarf; Restrisiko (10)   |
| T14 | neue Endpunkte werden ohne Mandantenbezug ergänzt                                            | Guard-Test und automatisch erweiterte Isolationstests (9)             |

## 6. Trennungsschichten

### 6.1 Mandant ermitteln

- Der Mandant ergibt sich **einmal je Anfrage** aus der Adresse (`Host`), zum Beispiel
  `behoerde-a.orgtool.example.org`. Grundlage ist das Mandantenregister, exakter Vergleich, keine
  Platzhalter, kein Rückfall auf einen Standardmandanten in Form B.
- Unbekannte Adresse: Antwort 404 ohne Hinweis, ob es den Mandanten gibt.
- `X-Forwarded-Host` und `X-Forwarded-Proto` zählen nur von Proxys aus `ORGT_FORWARDED_ALLOW_IPS`
  (gibt es schon).
- Das Ergebnis liegt danach in einem Mandantenkontext der Anfrage. Kein Teil der App liest die
  Mandantenkennung später noch einmal aus Header, Pfad oder Formular.
- Eine Kennung im Pfad (`/m/<mandant>/…`) ist bewusst nicht vorgesehen: Sie lässt sich leichter
  manipulieren und erschwert die Cookie-Trennung.

### 6.2 Daten

- Je Mandant ein eigenes Verzeichnis `mandanten/<kennung>/` mit eigener `orgtool.db`, `uploads/`,
  `pseudonym/`, `branding/` und eigenem Benutzerspeicher. Es gibt **keine gemeinsame Tabelle** mit
  einer Mandantenspalte.
- Die Kennung hat eine feste Form (Kleinbuchstaben, Ziffern, Bindestrich, höchstens 40 Zeichen).
  Der Pfad wird nur aus dem Register gebildet, nie aus Eingaben der Anfrage.
- Verzeichnisse mit Rechten `0700`, Dateien `0600` (wie heute beim Start-Passwort).
- Alle Module greifen nur noch über den Mandantenkontext auf Daten zu. Ein Guard-Test verbietet
  `settings.data_dir` außerhalb des Kontextmoduls (gleiches Muster wie die Tests für Farben und
  Anrede).
- Das Mandantenregister liegt getrennt von den Mandantendaten und enthält nur Kennung, Adressen,
  Status, Schutzbedarf, Limits und Zeitstempel.

### 6.3 Konfiguration

- Einstellungen je Mandant in seiner Datenbank, wie die heutige Tabelle `settings`.
- Umgebungsvariablen `ORGT_*` sind in Form B nur noch Voreinstellungen. Der Betreiber setzt
  Obergrenzen (Dokumente, Uploadgröße, Speicher, Aufbewahrung); der Mandant wählt darunter.
- Branding, Pseudonym-Vorlage und Aufbewahrungsfrist sind Sache des Mandanten.

### 6.4 Konten und Sitzungen

- Benutzer und Rollen je Mandant. Derselbe Benutzername in zwei Mandanten sind zwei Konten.
- Sitzungen speichern die Mandantenkennung. Eine Sitzung gilt nur, wenn ihr Mandant dem Mandanten
  der Anfrage entspricht.
- Cookie ohne `Domain`-Attribut (gilt dann nur für die eigene Adresse), bei HTTPS mit Präfix
  `__Host-`, weiterhin `HttpOnly` und `SameSite=Lax`.
- Basic Auth für die API prüft nur gegen die Konten des eigenen Mandanten.
- Anmeldedrosselung und Zwischenspeicher führen die Mandantenkennung im Schlüssel.

### 6.5 Protokolle

- Jede Zeile trägt die Mandantenkennung, keine Inhalte und keine Personennamen (wie heute ohne
  Inhalte).
- Getrennt: das **Nutzungsprotokoll** je Mandant (Anmeldungen, Änderungen, Löschungen) und das
  **Betreiberprotokoll** (Aktionen des Betreibers). Das Betreiberprotokoll wird nur angehängt, nie
  geändert; eine Hash-Verkettung macht nachträgliche Änderungen erkennbar.
- Der Behördenadministrator kann das Nutzungsprotokoll seines Mandanten einsehen und herunterladen.

### 6.6 Sicherung, Wiederherstellung, Löschung

- Sicherung und Wiederherstellung je Mandantenverzeichnis, über das Kommandozeilenwerkzeug.
  Eine Wiederherstellung prüft die Kennung in der Sicherung gegen das Ziel.
- Löschen eines Mandanten entfernt das ganze Verzeichnis und den Registereintrag und schreibt einen
  Löschnachweis ins Betreiberprotokoll. Sicherungen des gelöschten Mandanten laufen nach der
  vereinbarten Frist ab.
- Export aller Daten eines Mandanten (für einen Wechsel des Betreibers) als ein Archiv.

### 6.7 Ressourcen

- Limits je Mandant: Anzahl Dokumente, Uploadgröße, Speicherplatz, Anfragen je Minute.
- Ein Mandant über seinem Limit bekommt eine klare Meldung, die anderen merken nichts.

### 6.8 Verschlüsselung

- Grundschutz: Verschlüsselung des Datenträgers durch den Betreiber, TLS am Reverse-Proxy.
- Optional später: ein Schlüssel je Mandant, der nicht beim Betreiber liegt. Erst das würde
  technisch verhindern, dass ein Administrator mit Serverzugang Inhalte liest. Das ist aufwendig
  (Schlüsselverwaltung, Verlust heißt Datenverlust) und eine eigene Entscheidung.

## 7. Rollen und Verwaltung

| Aktion                                                   | Betreiber (Kommandozeile)                      | Behördenadministrator (Web) | Bearbeiten / Lesen |
| -------------------------------------------------------- | ---------------------------------------------- | --------------------------- | ------------------ |
| Mandant anlegen, Adressen zuordnen, sperren, löschen     | ja                                             | nein                        | nein               |
| Limits und Schutzbedarf setzen                           | ja                                             | sieht sie                   | nein               |
| Sicherung, Wiederherstellung, Export eines Mandanten     | ja                                             | Export anfordern            | nein               |
| ersten Administrator einrichten (Einmal-Link)            | ja                                             | nein                        | nein               |
| Notfall: Administratorzugang zurücksetzen                | ja, protokolliert, Mandant wird benachrichtigt | nein                        | nein               |
| Benutzer, Rollen, Anmeldedienst verwalten                | nein                                           | ja                          | nein               |
| Einstellungen, Branding, Pseudonym-Vorlage, Aufbewahrung | nein                                           | ja (innerhalb der Limits)   | nein               |
| Organigramme lesen, hochladen, bearbeiten                | **nein**                                       | ja                          | je nach Rolle      |
| Nutzungsprotokoll des Mandanten einsehen                 | nein                                           | ja                          | nein               |

- Die Betreiberrolle gibt es in der Weboberfläche nicht. Kein Behördenkonto kann durch einen Fehler
  zum Betreiber werden.
- Das Kommandozeilenwerkzeug läuft im Container (`python -m app mandant …`), ist skriptbar für
  eine Bestellstrecke des Dienstleisters und schreibt jede Aktion ins Betreiberprotokoll.
- Eine Weboberfläche für den Betreiber ist nicht Teil dieses Konzepts. Falls ein Dienstleister sie
  braucht: eigener Port oder eigener Dienst, nur im Verwaltungsnetz, Zwei-Faktor-Anmeldung, kein
  Zugriff auf Inhalte; eigene Welle und eigene Entscheidung.
- In Form A ist der Behördenadministrator zugleich Betreiber. Für ihn ändert sich nichts.

## 8. Anmeldung: lokale Konten, OpenID Connect, LDAP

Heute gibt es nur lokale Konten. Vorgesehen:

| Weg            | Einsatz                                  | Bewertung                                                                                                 |
| -------------- | ---------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| OpenID Connect | Hauptweg, vor allem Form B               | orgtool sieht kein Passwort; Zwei-Faktor und Kontosperre regelt die Behörde; je Mandant ein Anmeldedienst |
| LDAP / AD      | Zusatz, vor allem Form A im eigenen Netz | einfach im eigenen Netz; orgtool sieht das Passwort beim Prüfen; beim Dienstleister unhandlich            |
| lokale Konten  | Notfallzugang, kleine Installationen     | bleibt; nach Einführung eines Anmeldedienstes nur noch für ausgewählte Konten                             |
| SAML           | nur bei Bedarf                           | erst prüfen, welche Behörden es brauchen                                                                  |

Regeln:

- **Mandantenbindung:** Je Mandant sind Aussteller (`iss`), Client-Kennung und Zielgruppe (`aud`)
  fest hinterlegt. Ein Token wird nur angenommen, wenn diese Werte zum Mandanten der Anfrage
  passen. Dazu `state`, `nonce` und PKCE.
- **Rollen aus Gruppen:** Der Behördenadministrator ordnet Gruppen des Verzeichnisses den Rollen
  `view`, `editor`, `admin` zu. Ohne passende Gruppe kein Zugang.
- **LDAP nur verschlüsselt** (LDAPS oder StartTLS mit Zertifikatsprüfung), Dienstkonto nur mit
  Leserechten, Prüfung des Passworts per Bind als der Benutzer.
- **Geheimnisse** (Client-Secret, Dienstkonto-Passwort) je Mandant, nie im Protokoll, in der
  Oberfläche nur als „gesetzt“ sichtbar.
- **Keine Anfragen an Dritte:** Die Verbindung geht an den Anmeldedienst der Behörde selbst, nicht
  an Fremde, und ist nur aktiv, wenn der Mandant sie einrichtet. Tests nutzen einen nachgebildeten
  Anmeldedienst, keine echte Gegenstelle.
- Offen: Welche Anmeldedienste Bund und Kommunen tatsächlich einsetzen. Das entscheidet die
  Reihenfolge.

## 9. Nachweise

- **Isolationstests in der CI:** Zwei Mandanten mit Testdaten (`example.org`). Für **jeden**
  Endpunkt der App, ermittelt aus der Routenliste von FastAPI, wird geprüft: Ein Dokument von A ist
  über die Adresse von B nicht erreichbar (404), mit Sitzung von A nicht bei B nutzbar, mit Basic
  Auth von A nicht bei B. Kommt ein Endpunkt hinzu, ist er automatisch im Test.
- **Header-Tests:** falscher, fehlender, doppelter `Host`, `X-Forwarded-Host` von nicht
  vertrauenswürdiger Adresse, Groß- und Kleinschreibung, angehängter Port.
- **Guard-Tests:** kein `settings.data_dir` außerhalb des Kontextmoduls; Sitzungs- und
  Drosselungsschlüssel enthalten die Mandantenkennung.
- **Protokoll-Test:** keine Personennamen und Inhalte in den Protokollen.
- **Dieses Dokument** mit Bedrohungsmodell und Zuordnungstabelle, gepflegt bei jeder Änderung.
- **Checkliste für einen Penetrationstest** (Umsetzungsschritt 6).
- **Restrisiken** (Abschnitt 10) zur Annahme durch jede beteiligte Behörde, wie es die
  Orientierungshilfe des LDA Bayern vorsieht.

## 10. Restrisiken und Grenzen

- **Gemeinsamer Prozess in Form B:** Ein schwerer Programmfehler (etwa Codeausführung) kann alle
  Mandanten des Containers erreichen. Gegenmaßnahmen: Härtung des Images wie heute (nur lesbares
  Dateisystem, eigener Benutzer, keine Rechte), Aufteilung auf mehrere Container, Form C für höheren
  Schutzbedarf.
- **Betreiber mit Serverzugang** kann technisch Dateien lesen. Geregelt wird das organisatorisch
  (Auftragsverarbeitungsvertrag, Protokoll, keine Funktion in der App), technisch ausgeschlossen
  nur mit einem Schlüssel je Mandant außerhalb des Betreibers (6.8).
- **Fehlkonfiguration am Reverse-Proxy** (falsche Adresszuordnung) liegt außerhalb der App. Das
  Technikhandbuch bekommt dafür eine Prüfliste.
- **Runtipi** ist für Form A gedacht. Form B setzt einen Betrieb mit eigenem Reverse-Proxy und
  eigenen Adressen voraus.

## 11. Zuordnung zu den Prüfgrundlagen

Die Tabelle ordnet Anforderungen den Maßnahmen dieses Konzepts zu. Die Anforderungen sind in
eigenen Worten zusammengefasst; maßgeblich ist der Originaltext. Wo der Abgleich mit einzelnen
Anforderungen noch aussteht, steht das in der Spalte „Stand“.

| Quelle                                                         | Anforderung (sinngemäß)                                                                                                         | Maßnahme                      | Nachweis                          | Stand                                     |
| -------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- | ----------------------------- | --------------------------------- | ----------------------------------------- |
| LDA Bayern, OH Mandantenfähigkeit (2012)                       | Abgeschlossenheit: Verarbeitung eines Mandanten greift nicht auf Daten anderer zu; jeder Datensatz gehört genau einem Mandanten | 6.1, 6.2                      | Isolationstests                   | zugeordnet                                |
| LDA Bayern, OH Mandantenfähigkeit                              | eigenes Berechtigungssystem und eigene Rollen je Mandant                                                                        | 6.4, 7, 8                     | Isolationstests, Guard-Tests      | zugeordnet                                |
| LDA Bayern, OH Mandantenfähigkeit                              | eigene Einstellungen zur Protokollierung, getrennte Verwaltungsprotokolle                                                       | 6.5                           | Protokoll-Test                    | zugeordnet                                |
| LDA Bayern, OH Mandantenfähigkeit                              | mandantenübergreifende Verwaltung nur für Einrichtung und Löschung, manipulationssichere Protokolle, enge Rollen                | 7, 6.5                        | Betreiberprotokoll, Rollentabelle | zugeordnet                                |
| LDA Bayern, OH Mandantenfähigkeit                              | Übermittlungen zwischen Mandanten nur geregelt und protokolliert                                                                | keine Übermittlung vorgesehen | Isolationstests                   | zugeordnet                                |
| LDA Bayern, OH Mandantenfähigkeit                              | Risikoanalyse vor Einführung, Nachweis der Trennung, Annahme der Restrisiken durch jede Stelle                                  | 5, 9, 10                      | dieses Dokument                   | zugeordnet                                |
| LDA Bayern, OH Mandantenfähigkeit                              | gemeinsames Datenschutz- und Sicherheitsmanagement, Vorfallsprozess                                                             | organisatorisch, Betreiber    | Betriebsdoku                      | offen (Betreiber)                         |
| BSI C5, OPS-24                                                 | Daten der Kunden bei Speicherung und Verarbeitung getrennt, nach dokumentiertem, risikobasiertem Konzept                        | 6.2, 6.4, dieses Dokument     | Isolationstests                   | zugeordnet (Fassung 2020); C5:2026 prüfen |
| SDM, Baustein 50 „Trennen“ (V1.0)                              | Trennung der Verarbeitungen verschiedener Verantwortlicher entsprechend dem Risiko                                              | 3, 6                          | Isolationstests                   | Abgleich der Einzelmaßnahmen offen        |
| IT-Grundschutz, Edition 2023: OPS.2.3 Nutzung von Outsourcing  | Anforderungen an die Behörde als Kundin eines Dienstleisters                                                                    | 3, 7, 10                      | Betriebsdoku                      | Abgleich der Einzelanforderungen offen    |
| IT-Grundschutz, Edition 2023: OPS.3.2 Anbieten von Outsourcing | Anforderungen an den Dienstleister                                                                                              | 6, 7                          | Isolationstests, Betriebsdoku     | Abgleich der Einzelanforderungen offen    |
| DSGVO Art. 32                                                  | Vertraulichkeit und Integrität, regelmäßige Überprüfung der Wirksamkeit                                                         | 6, 9                          | CI, Penetrationstest              | zugeordnet                                |
| DSGVO Art. 28                                                  | Auftragsverarbeitung beim Dienstleister mit Vertrag                                                                             | 7, 10                         | Vertrag (außerhalb der App)       | Betreiber                                 |

Hinweis zu den Fassungen: Das IT-Grundschutz-Kompendium Edition 2023 ist die zuletzt erschienene
Fassung; das BSI führt Grundschutz++ (BSI-Standard 300-1) seit 2026 schrittweise mit
Übergangsfrist ein. Die Bausteinnamen OPS.2.1 und OPS.3.1 gehören zur Edition 2022. Die Zuordnung
zu Grundschutz++ folgt, wenn feststeht, nach welcher Fassung geprüft wird.

## 12. Umsetzung in Schritten

Wellennummern werden erst beim Start vergeben.

1. **Konzept** (diese Seite).
2. **Kern:** Mandantenregister, Mandantenkontext je Anfrage, Datenzugriff gebündelt, Verzeichnis
   je Mandant, Guard-Test, Isolationstests. Form A bleibt ohne Umstellung lauffähig; vorhandene
   Daten lassen sich per Kommandozeile als ersten Mandanten übernehmen.
3. **Konten und Verwaltung:** Konten und Sitzungen je Mandant, Cookie-Regeln, Kommandozeilenwerkzeug
   für den Betreiber, Betreiberprotokoll, Nutzungsprotokoll.
4. **Einstellungen und Limits:** Obergrenzen des Betreibers, Einstellungen je Mandant, Drosselung
   und Speicherlimits je Mandant, Sicherung und Löschung.
5. **Anmeldedienste:** OpenID Connect, danach LDAP; Gruppen auf Rollen.
6. **Betrieb und Prüfung:** Technikhandbuch (Reverse-Proxy, Adressen, Sicherung), Prüfliste für die
   Proxy-Konfiguration, Checkliste für einen Penetrationstest, Review dieses Dokuments.

## 13. Offene Fragen

- Welche Anmeldedienste setzen Bund und Kommunen ein (OpenID Connect, SAML, nur AD)?
- Soll es einen Schlüssel je Mandant außerhalb des Betreibers geben (6.8)?
- Nach welcher Fassung wird geprüft: Edition 2023, Grundschutz++, C5:2026?
- Wer nimmt beim Dienstleister die Restrisiken für die Behörden an, und in welcher Form?

## Quellen

- LDA Bayern: Orientierungshilfe Mandantenfähigkeit, Version 1.0 vom 11.10.2012,
  <https://www.lda.bayern.de/media/oh_mandantenfaehigkeit.pdf>
- Standard-Datenschutzmodell, Baustein 50 „Trennen“, Version 1.0 vom 06.10.2020,
  <https://www.informationsfreiheit-mv.de/static/DS/Dateien/Datenschutzmodell/Bausteine/SDM-V2.0_Trennen_V1.0.pdf>
- BSI C5, Kriterium OPS-24 (Separation of Datasets in the Cloud Infrastructure)
- BSI IT-Grundschutz-Kompendium Edition 2023, Bausteine OPS.2.3 und OPS.3.2; Grundschutz++
  (BSI-Standard 300-1)
- DSGVO Art. 28 und 32
