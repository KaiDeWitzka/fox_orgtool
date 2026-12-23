# Mandantenfähigkeit: Konzept

Status: **alle Schritte umgesetzt**: Kern (W53, D-99), Konten/Protokolle (W54, D-100),
Limits/Sicherung (W55, D-101), Anmeldedienste (W56, D-102; W57, D-103), Zwei-Faktor sowie
Betrieb und Prüfung (W58, D-104), Kubernetes (W59, D-105). Konzept: D-98. Prüfung im Betrieb:
[Prüfung der Mandantentrennung](11-pruefung-mandantentrennung.md).
Diese Seite beschreibt, wie das
orgtool mehrere Behörden in einem Betrieb bedienen soll, ohne dass eine Behörde Daten einer anderen
sehen oder verändern kann. Sie ist die Grundlage für die Umsetzungswellen und für die Prüfung durch
Informationssicherheit und Datenschutz. Betrieb: [Technikhandbuch](05-technikhandbuch.md),
Abschnitte 3 und 11.

Kurzfassung:

- **Ein Image, drei Betriebsformen:** Selbstbetrieb einer Behörde (wie heute), Betrieb vieler
  Behörden in einem Container beim Dienstleister, eigener Container für Behörden mit höherem
  Schutzbedarf.
- **Trennung in mehreren Schichten**, nicht nur in der Programmlogik: eigenes Verzeichnis und
  eigene Datenbank je Mandant, eigene Konten und Sitzungen, eigene Einstellungen, eigene Protokolle,
  Sicherung und Löschung je Mandant.
- **Zwei Verwaltungsebenen:** Behördenadministrator in der Weboberfläche, Betreiber nur über ein
  Kommandozeilenwerkzeug, ohne Zugriff auf Inhalte.
- **Anmeldung** wahlweise lokal, per OpenID Connect, OAuth 2.0, SAML oder AD/LDAP, je Mandant
  einstellbar und an den Mandanten gebunden. Bürgerkonten wie BundID bleiben außen vor.
- **Prüfgrundlage** ist Grundschutz++, ergänzt um C5; wo Grundschutz++ nichts hergibt, gilt die
  Edition 2023 des IT-Grundschutz-Kompendiums.
- **Nachweise statt Zusicherungen:** Isolationstests in der CI, Bedrohungsmodell, Zuordnung zu den
  Prüfgrundlagen, Checkliste für einen Penetrationstest.

## 1. Begriffe

- **Mandant:** eine Behörde oder sonstige Stelle, die für ihre Daten im Sinne der DSGVO
  verantwortlich ist. Jeder Mandant hat eigene Organigramme, Konten und Einstellungen.
- **Betreiber:** wer den Container betreibt. Im Selbstbetrieb ist das die Behörde selbst, beim
  Dienstleister ist es der Dienstleister als Auftragsverarbeiter (Art. 28 DSGVO).
- **Behördenadministrator:** Konto mit der Rolle `admin` innerhalb eines Mandanten.
- **Mandantenregister:** die Liste der Mandanten mit Kennung, Anzeigename, Adressen, Status und Limits. Sie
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
- `X-Forwarded-Host` zählt für die Zuordnung gar nicht, auch nicht von vertrauenswürdigen Proxys
  (umgesetzt in W53, strenger als die erste Fassung). Der Proxy gibt den `Host` unverändert
  weiter. `X-Forwarded-Proto` zählt wie bisher nur von Proxys aus `ORGT_FORWARDED_ALLOW_IPS`.
- Mehr als ein `Host`-Header: 404.
- Das Ergebnis liegt danach in einem Mandantenkontext der Anfrage. Kein Teil der App liest die
  Mandantenkennung später noch einmal aus Header, Pfad oder Formular.
- Eine Kennung im Pfad (`/m/<mandant>/…`) ist bewusst nicht vorgesehen: Sie lässt sich leichter
  manipulieren und erschwert die Cookie-Trennung.

### 6.2 Daten

- Je Mandant ein eigenes Verzeichnis `mandanten/<kennung>/` mit eigener `orgtool.db`, `uploads/`,
  `pseudonym/`, `branding/` und eigenem Benutzerspeicher. Es gibt **keine gemeinsame Tabelle** mit
  einer Mandantenspalte.
- Die Kennung hat eine feste Form (Kleinbuchstaben, Ziffern, Bindestrich, höchstens 40 Zeichen)
  und ändert sich nie; ohne Vorgabe ist sie eine UUID. Der Pfad wird nur aus dem Register gebildet,
  nie aus Eingaben der Anfrage. Nach außen steht ein Anzeigename, der nie in Pfade eingeht und nach
  einer Wahl geändert werden kann (W68).
- Verzeichnisse mit Rechten `0700`, Dateien `0600` (wie heute beim Start-Passwort).
- Alle Module greifen nur noch über den Mandantenkontext auf Daten zu: `get_settings(request)` und
  `get_conn(request)` liefern Einstellungen (mit dem Verzeichnis des Mandanten) und Datenbank des
  Mandanten der Anfrage. Einen app-weiten Zustand für Einstellungen oder Datenbank gibt es nicht
  mehr; ein Guard-Test verbietet ihn. Fehlt der Mandant, scheitert die Anfrage, statt auf einen
  anderen zurückzufallen. (Umgesetzt in W53; die erste Fassung sah einen Guard gegen
  `settings.data_dir` vor, der passt nicht mehr, weil die Einstellungen selbst je Mandant sind.)
- Das Mandantenregister liegt getrennt von den Mandantendaten und enthält nur Kennung, Anzeigename,
  Adressen, Status, Schutzbedarf, Limits und Zeitstempel.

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
- Kein Schlüssel je Mandant außerhalb des Betreibers (Entscheidung Kai, 2026-12-18). Er käme erst,
  wenn eine Behörde ihn ausdrücklich wünscht. Erst so ein Schlüssel würde technisch verhindern,
  dass ein Administrator mit Serverzugang Inhalte liest; er ist aufwendig (Schlüsselverwaltung,
  Verlust heißt Datenverlust).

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

## 8. Anmeldung

Heute gibt es nur lokale Konten. Vorgesehen sind fünf Wege, ohne Rangfolge (Entscheidung Kai,
2026-12-18). Jeder Mandant wählt einen oder mehrere.

| Weg            | Typischer Einsatz                                       | Hinweise                                                                                                                                                    |
| -------------- | ------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| lokal          | Notfallzugang, kleine Installationen                    | wie heute; nach Einrichtung eines Anmeldedienstes nur noch für ausgewählte Konten                                                                           |
| OpenID Connect | IAM-Systeme wie Keycloak                                | orgtool sieht kein Passwort; Zwei-Faktor und Kontosperre regelt die Behörde                                                                                 |
| OAuth 2.0      | Anbieter ohne OpenID Connect                            | OAuth 2.0 regelt Berechtigungen, nicht die Identität; die Identität kommt aus einem Benutzerinfo-Endpunkt des Anbieters, dessen Felder der Mandant zuordnet |
| SAML           | ältere oder föderierte Anmeldedienste                   | Assertions signiert, Zielgruppe und Gültigkeit geprüft                                                                                                      |
| AD / LDAP      | Verzeichnisdienst im Netz der Behörde, vor allem Form A | orgtool sieht das Passwort beim Prüfen; beim Dienstleister braucht es eine Netzverbindung zum Verzeichnis                                                   |

Nicht vorgesehen sind Bürgerkonten wie BundID oder DeutschlandID. Sie dienen der Anmeldung von
Bürgerinnen und Bürgern, nicht von Beschäftigten (Entscheidung Kai, 2026-12-18).

Regeln für alle Wege:

- **Mandantenbindung:** Je Mandant sind Anbieter, Client-Kennung und Zielgruppe fest hinterlegt
  (bei OpenID Connect `iss` und `aud`, bei SAML Entity-ID und Audience). Eine Anmeldung wird nur
  angenommen, wenn diese Werte zum Mandanten der Anfrage passen. Bei OpenID Connect und OAuth 2.0
  dazu `state` und PKCE, bei OpenID Connect zusätzlich `nonce`.
- **Rollen aus Gruppen:** Der Behördenadministrator ordnet Gruppen des Anmeldedienstes oder
  Verzeichnisses den Rollen `view`, `editor`, `admin` zu. Ohne passende Gruppe kein Zugang.
- **LDAP nur verschlüsselt** (LDAPS oder StartTLS mit Zertifikatsprüfung), Dienstkonto nur mit
  Leserechten, Prüfung des Passworts per Bind als der Benutzer.
- **Notfallzugang:** Mindestens ein lokales Konto je Mandant bleibt, damit ein Ausfall des
  Anmeldedienstes die Behörde nicht aussperrt (Grundschutz++ BER.3.18).
- **Zwei-Faktor:** für weitreichende Berechtigungen (Behördenadministrator) vorgesehen
  (Grundschutz++ BER.5.9); bei Anmeldediensten leistet das der Dienst der Behörde, bei lokalen
  Konten das orgtool selbst.
- **Geheimnisse** (Client-Secret, Dienstkonto-Passwort, Signaturschlüssel) je Mandant, nie im
  Protokoll, in der Oberfläche nur als „gesetzt“ sichtbar.
- **Keine Anfragen an Dritte:** Die Verbindung geht an den Anmeldedienst der Behörde selbst, nicht
  an Fremde, und ist nur aktiv, wenn der Mandant sie einrichtet. Tests nutzen nachgebildete
  Anmeldedienste, keine echte Gegenstelle.
- Für Keycloak gibt es in der Grundschutz++-Bibliothek des BSI eine eigene Komponentendefinition.
  Behörden, die Keycloak nutzen, können ihre Seite damit prüfen.

## 9. Nachweise

- **Isolationstests in der CI:** Zwei Mandanten mit Testdaten (`example.org`). Für **jeden**
  Endpunkt der App, ermittelt aus der Routenliste von FastAPI, wird geprüft: Ein Dokument von A ist
  über die Adresse von B nicht erreichbar (404), mit Sitzung von A nicht bei B nutzbar, mit Basic
  Auth von A nicht bei B. Kommt ein Endpunkt hinzu, ist er automatisch im Test.
- **Header-Tests:** unbekannter und doppelter `Host`, `X-Forwarded-Host` wird nicht beachtet,
  Groß- und Kleinschreibung, angehängter Port, abschließender Punkt.
- **Guard-Tests:** kein app-weiter Zustand für Einstellungen oder Datenbank; Sitzungen und
  Drosselung sind an den Mandanten gebunden (Tests in `tests/test_mandanten.py`).
- **Protokoll-Tests:** keine Inhalte in den Protokollen, kein Einmal-Link im Betreiberprotokoll,
  kein vertippter Name im Nutzungsprotokoll, Hash-Kette erkennt Ändern, Löschen und Einfügen
  (`tests/test_mandanten_konten.py`). Das Nutzungsprotokoll enthält bewusst Kennung und
  IP-Adresse der handelnden Person (Abschnitt 6.5, Datenschutz-Doku).
- **Dieses Dokument** mit Bedrohungsmodell und Zuordnungstabelle, gepflegt bei jeder Änderung.
- **Checkliste für einen Penetrationstest** (Umsetzungsschritt 6).
- **Restrisiken** (Abschnitt 10) als Grundlage für die Entscheidung jeder beteiligten Behörde.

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

### 10.1 Wer Restrisiken annimmt

Der Dienstleister nimmt Restrisiken nicht für die Behörden an (Festlegung Kai, 2026-12-18):

- **Jede Behörde trägt ihr eigenes Restrisiko.** Ihre Leitung akzeptiert es förmlich, vorbereitet
  und dokumentiert durch den Informationssicherheitsbeauftragten (BSI-Standard 200-3;
  Grundschutz++ UMS.1.2). Eine Auslagerung überträgt Risiken nur teilweise, nämlich soweit sie
  vertraglich beim Dienstleister liegen.
- **Form der Akzeptanz:** Datum, benannte Entscheiderin oder benannter Entscheider, Begründung,
  Gültigkeitsdauer, Bezug auf das einzelne Risiko; Wiedervorlage zu einem festen Termin. Eine
  Akzeptanz ersetzt keine erforderliche Schutzmaßnahme, rechtliche Mindestanforderungen sind zu
  erfüllen.
- **Grundlage der Entscheidung:** dieses Dokument mit den Restrisiken oben, die
  Verantwortungsabgrenzung des Dienstleisters und, bei einem Cloud-Dienst, sein C5-Prüfbericht.
  Ihn auszuwerten ist Sache der Behörde. Bundesbehörden fordern C5 nach dem Mindeststandard zur
  Nutzung externer Cloud-Dienste ein.
- **Aufgabe des Dienstleisters:** offenlegen, was er abdeckt und was bei der Behörde bleibt,
  Sicherheitsvorfälle melden, seine eigenen Restrisiken gegenüber seiner eigenen Leitung annehmen.
  Das ist ein getrennter Vorgang.
- **Beitrag des orgtool:** Es liefert die technischen Nachweise (Abschnitt 9) und eine Vorlage der
  Restrisiken, die eine Behörde in ihre Entscheidung übernehmen kann (Umsetzungsschritt 6).

## 11. Zuordnung zu den Prüfgrundlagen

Prüfgrundlage ist **Grundschutz++** (Entscheidung Kai, 2026-12-18), ergänzt um **C5**. Wo sich
in Grundschutz++ keine passende Anforderung findet, gilt als Rückfall die **Edition 2023** des
IT-Grundschutz-Kompendiums. Datenschutzrechtlich kommen DSGVO, die Orientierungshilfe des LDA
Bayern und das Standard-Datenschutzmodell hinzu.

Die Anforderungen sind in eigenen Worten zusammengefasst, maßgeblich ist der Originaltext. Die
Grundschutz++-Kennungen stammen aus dem Anwenderkatalog der Stand-der-Technik-Bibliothek des BSI
(Stand 2026-12-18). Der Katalog wird laufend veröffentlicht; die Kennungen können sich ändern,
eindeutig ist die UUID je Anforderung im Katalog. Die Spalte „Stufe“ gibt die Sicherheitsstufe aus
dem Katalog an (normal-SdT oder erhöht).

### 11.1 Grundschutz++

| Kennung    | Titel                                | Stufe      | Anforderung (sinngemäß)                                                                    | Maßnahme  | Nachweis                                                                                  |
| ---------- | ------------------------------------ | ---------- | ------------------------------------------------------------------------------------------ | --------- | ----------------------------------------------------------------------------------------- |
| KONF.6.6.1 | Mandantenfähigkeit                   | normal-SdT | eine Anwendung für mehrere Mandanten hat je Mandant eine eigene Berechtigungskonfiguration | 6.4, 7, 8 | Isolationstests, Guard-Tests                                                              |
| KONF.15.1  | Begrenzung des Speicherplatzes       | erhöht     | Speicherplatz je Konto oder Mandant begrenzen                                              | 6.7       | Test der Limits                                                                           |
| BES.4.5.2  | Mandantentrennung                    | erhöht     | Behörde vereinbart beim Outsourcing eine festgelegte Mandantentrennung                     | 3, 6      | dieses Dokument (Vertragsgrundlage)                                                       |
| BES.7.4.11 | Dokumentierte Mandantentrennung      | erhöht     | Behörde dokumentiert die beim Dienstleister umgesetzte Mandantentrennung                   | 6, 11     | dieses Dokument                                                                           |
| BES.6.2    | Löschung von Daten                   | normal-SdT | Löschung aller Daten beim Dienstleister für den Fall der Kündigung vereinbaren             | 6.6       | Löschnachweis im Betreiberprotokoll                                                       |
| DET.3.1    | Protokollierung in Anwendungen       | normal-SdT | sicherheitsrelevante Ereignisse in der Anwendung protokollieren                            | 6.5       | Protokoll-Test                                                                            |
| PERS.2.3   | Rollentrennung                       | normal-SdT | unvereinbare Aufgaben auf getrennte Rollen verteilen                                       | 7         | Rollentabelle                                                                             |
| KONF.4.1   | Anbindung an Verzeichnisdienst       | normal-SdT | IT-Systeme an einen Verzeichnisdienst anbinden                                             | 8         | Tests mit nachgebildetem Dienst                                                           |
| BER.3.18   | Notfallzugang                        | erhöht     | Notfallzugangskonten einrichten                                                            | 8         | lokales Konto bleibt                                                                      |
| BER.5.9    | Mehr-Faktor für weitreichende Rechte | normal-SdT | Mehr-Faktor-Authentisierung für weitreichende Berechtigungen                               | 8         | Zwei-Faktor für lokale Konten (W58); bei Anmeldedienst/Verzeichnis der Dienst der Behörde |
| TEST.3.1   | Sicherheitstest                      | normal-SdT | vor wesentlichen Änderungen die Einhaltung der Sicherheitsanforderungen testen             | 9         | Isolationstests in der CI                                                                 |
| DET.5.4    | Regelmäßige Penetrationstests        | erhöht     | Abwehrfähigkeit regelmäßig durch Penetrationstests prüfen                                  | 9         | Prüfkatalog in `11-pruefung-mandantentrennung.md`                                         |
| UMS.1.2    | Bewertung des Restrisikos            | normal-SdT | das Restrisiko aus nicht umgesetzten Anforderungen festlegen                               | 10        | Vorlage in `11-pruefung-mandantentrennung.md`                                             |

Gesucht wurde im Katalog nach Mandant, Trennung, Verzeichnisdienst, Notfallzugang,
Mehr-Faktor, Protokollierung, Löschung, Penetrationstest und Restrisiko. Weitere passende
Anforderungen (etwa zu Sitzungen oder zur Protokollierung administrativer Zugriffe) fanden sich
dabei nicht; dort gilt der Rückfall auf die Edition 2023.

### 11.2 Ergänzende Grundlagen

| Quelle                                        | Anforderung (sinngemäß)                                                                                                         | Maßnahme                      | Nachweis                          | Stand                                     |
| --------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- | ----------------------------- | --------------------------------- | ----------------------------------------- |
| BSI C5, OPS-24                                | Daten der Kunden bei Speicherung und Verarbeitung getrennt, nach dokumentiertem, risikobasiertem Konzept                        | 6.2, 6.4, dieses Dokument     | Isolationstests                   | zugeordnet (Fassung 2020); C5:2026 prüfen |
| LDA Bayern, OH Mandantenfähigkeit (2012)      | Abgeschlossenheit: Verarbeitung eines Mandanten greift nicht auf Daten anderer zu; jeder Datensatz gehört genau einem Mandanten | 6.1, 6.2                      | Isolationstests                   | zugeordnet                                |
| LDA Bayern, OH Mandantenfähigkeit             | eigenes Berechtigungssystem und eigene Rollen je Mandant                                                                        | 6.4, 7, 8                     | Isolationstests, Guard-Tests      | zugeordnet                                |
| LDA Bayern, OH Mandantenfähigkeit             | eigene Einstellungen zur Protokollierung, getrennte Verwaltungsprotokolle                                                       | 6.5                           | Protokoll-Test                    | zugeordnet                                |
| LDA Bayern, OH Mandantenfähigkeit             | mandantenübergreifende Verwaltung nur für Einrichtung und Löschung, manipulationssichere Protokolle, enge Rollen                | 7, 6.5                        | Betreiberprotokoll, Rollentabelle | zugeordnet                                |
| LDA Bayern, OH Mandantenfähigkeit             | Übermittlungen zwischen Mandanten nur geregelt und protokolliert                                                                | keine Übermittlung vorgesehen | Isolationstests                   | zugeordnet                                |
| LDA Bayern, OH Mandantenfähigkeit             | Risikoanalyse vor Einführung, Nachweis der Trennung, Annahme der Restrisiken durch jede Stelle                                  | 5, 9, 10                      | dieses Dokument                   | zugeordnet                                |
| LDA Bayern, OH Mandantenfähigkeit             | gemeinsames Datenschutz- und Sicherheitsmanagement, Vorfallsprozess                                                             | organisatorisch, Betreiber    | Betriebsdoku                      | offen (Betreiber)                         |
| SDM, Baustein 50 „Trennen“ (V1.0)             | Trennung der Verarbeitungen verschiedener Verantwortlicher entsprechend dem Risiko                                              | 3, 6                          | Isolationstests                   | Abgleich der Einzelmaßnahmen offen        |
| DSGVO Art. 32                                 | Vertraulichkeit und Integrität, regelmäßige Überprüfung der Wirksamkeit                                                         | 6, 9                          | CI, Penetrationstest              | zugeordnet                                |
| DSGVO Art. 28                                 | Auftragsverarbeitung beim Dienstleister mit Vertrag                                                                             | 7, 10                         | Vertrag (außerhalb der App)       | Betreiber                                 |
| Edition 2023: OPS.2.3, OPS.3.2 (nur Rückfall) | Nutzung und Anbieten von Outsourcing                                                                                            | 3, 6, 7, 10                   | Betriebsdoku                      | nur wo Grundschutz++ nichts hergibt       |

## 12. Umsetzung in Schritten

Wellennummern werden erst beim Start vergeben.

1. **Konzept** (diese Seite).
2. **Kern** (erledigt, W53, D-99): Mandantenregister, Mandantenkontext je Anfrage,
   Datenzugriff gebündelt, Verzeichnis je Mandant, Guard-Test, Isolationstests. Form A bleibt
   ohne Umstellung lauffähig; vorhandene Daten lassen sich per Kommandozeile als ersten Mandanten
   übernehmen. Vorgezogen aus Schritt 3, weil die Trennung sonst nicht hielte: Benutzer und
   Sitzungen je Mandant, Drosselung je Mandant, kein Env-Admin im Modus `mehrere`, eine
   Grundform der Kommandozeile (`liste`, `anlegen`, `uebernehmen`, `sperren`, `entsperren`).
3. **Konten und Verwaltung** (erledigt, W54, D-100): Cookie-Präfix `__Host-`, Einmal-Link für
   den ersten Administrator (ersetzt die Datei mit dem Startpasswort), Löschen und Adressen ändern
   per Kommandozeile, Betreiberprotokoll und Nutzungsprotokoll mit Hash-Kette, Nutzungsprotokoll im
   Tab Einstellungen. Das Nutzungsprotokoll gilt auch im Modus `einzeln`.
4. **Einstellungen und Limits** (erledigt, W55, D-101): Obergrenzen des Betreibers je Mandant und
   als Standard (Höchstzahl der Stände, Uploadgröße, Speicherplatz, Anfragen je Minute),
   Sicherung und Wiederherstellung je Mandant mit Prüfsummen; Löschen kam schon mit W54.
   Ein laufender Prozess erkennt gelöschte, neu angelegte und wiederhergestellte Mandanten an
   einer eindeutigen Kennung je Anlage und einer Generation und öffnet die Datenbank neu.
5. **Anmeldedienste:** OpenID Connect und OAuth 2.0 (W56, D-102), SAML 2.0 und AD/LDAP (W57,
   D-103) erledigt, mit Gruppen auf Rollen, Freigabe der Hosts durch den Betreiber (gegen SSRF)
   und „lokal nur Administratoren“. Zwei-Faktor für lokale Konten (W58, D-104).
6. **Betrieb und Prüfung** (erledigt, W58, D-104): Technikhandbuch, Prüfliste für den
   Reverse-Proxy, Prüfkatalog für einen Penetrationstest und Vorlage für die Annahme der
   Restrisiken in [Prüfung der Mandantentrennung](11-pruefung-mandantentrennung.md); Review
   dieses Dokuments (Zuordnungstabelle nachgeführt).

## 13. Offene Punkte

Die Fragen aus der ersten Fassung hat Kai am 2026-12-18 beantwortet (Abschnitte 6.8, 8, 10.1, 11).
Offen bleiben:

- Abgleich mit den Einzelmaßnahmen von SDM Baustein 50 und mit C5:2026.
- Bei OAuth 2.0 ohne OpenID Connect gibt es kein einheitliches Format für die Identität. Welche
  Anbieter das betrifft, klärt sich mit der ersten Behörde, die diesen Weg braucht.

## Quellen

- LDA Bayern: Orientierungshilfe Mandantenfähigkeit, Version 1.0 vom 11.10.2012,
  <https://www.lda.bayern.de/media/oh_mandantenfaehigkeit.pdf>
- Standard-Datenschutzmodell, Baustein 50 „Trennen“, Version 1.0 vom 06.10.2020,
  <https://www.informationsfreiheit-mv.de/static/DS/Dateien/Datenschutzmodell/Bausteine/SDM-V2.0_Trennen_V1.0.pdf>
- BSI Grundschutz++, Anwenderkatalog in der Stand-der-Technik-Bibliothek,
  <https://github.com/BSI-Bund/Stand-der-Technik-Bibliothek> (Stand 2026-12-18)
- BSI-Standard 200-3 (Risikoanalyse, Risikoakzeptanz)
- BSI C5, Kriterium OPS-24 (Separation of Datasets in the Cloud Infrastructure)
- BSI IT-Grundschutz-Kompendium Edition 2023, Bausteine OPS.2.3 und OPS.3.2 (Rückfall)
- DSGVO Art. 28 und 32
