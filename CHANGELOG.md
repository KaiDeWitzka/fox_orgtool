# Changelog

## [Unreleased]

### Geändert

- CI (W77, D-125): Dependabot schlägt neue Versionen der GitHub Actions monatlich in einem gemeinsamen PR vor. Bestehende SHA-Pins bleiben erhalten; Kai prüft und merged.

## [1.5.0] — 2026-12-24

### Neu

- Vorschau im Editor (W76, D-123): Neben dem Textfeld zeigt der Editor, wie das Organigramm nach dem Laden aussieht, mit wählbarem Layout und Farbschema. Sie erneuert sich eine Sekunde nach dem Tippen (über 500 KB per Knopf), markiert Änderungen gegenüber dem geladenen Stand wie der Versionsvergleich, listet entfernte Einheiten und nennt die Zahl der Befunde. Bei Syntaxfehlern bleibt die letzte gültige Vorschau ausgegraut stehen. Neuer Endpunkt `POST /api/preview` (speichert nichts, Rolle Bearbeiten)
- Tests: `tests/test_editor_vorschau.py`, UI-Prüfungen „Vorschau: …“ in `tests/ui_dom_check.mjs`

### Doku: Barrierefreiheit (D-124)

- Neu: `docs/12-barrierefreiheit.md` + `.en.md` – rechtlicher Rahmen (BITV 2.0 → EN 301 549 V3.2.1 → WCAG 2.1 AA; Ausblick EN 301 549 V4.1.1 / WCAG 2.2, online geprüft 2026-12-24), Umsetzungsstand mit Test-Nachweisen (UI-DOM/ARIA, test_colors, PDF/UA) und offene Punkte (Screenreader-Test, BITV-Erklärung/Feedback)

## [1.4.0] — 2026-12-23

### Neu

- PDF-Wasserzeichen (W74, D-121): Entwürfe und Stände in Prüfung bekommen im PDF automatisch „ENTWURF“ schräg und halb durchsichtig über jede Seite. Im Menü Exportieren lässt sich der Text ändern (etwa „VS – Nur für den Dienstgebrauch“, höchstens 60 Zeichen) oder abwählen; die API nimmt `wasserzeichen=` entgegen. Der Text ist echter Text im PDF, kein Bild
- Tests: `tests/test_wasserzeichen.py`, UI-Prüfungen in `tests/ui_dom_check.mjs`
- Zurück in den Einzelbetrieb (W75, D-122): `mandant zurueckholen <kennung> --bestaetigen <kennung>` holt einen Mandanten aus `mandanten/<kennung>/` zurück ins Datenverzeichnis, mit allen Ständen, Benutzern und Einstellungen. Bisher startete das orgtool nach dem Zurückstellen von `ORGT_MANDANTEN_MODUS` leer, weil die Daten unsichtbar im Mandantenverzeichnis lagen. Bricht ab, statt vorhandene Daten zu überschreiben; ein altes Nutzungsprotokoll bleibt als `protokoll-bis-<zeitpunkt>/` erhalten
- Technikhandbuch: neuer Abschnitt „Zurück in den Einzelbetrieb“ (Compose und Runtipi); Sicherung mit fertigen Befehlen für Compose und Runtipi, Rechte nach dem Zurückspielen, Verschlüsselung und regelmäßiges Üben der Wiederherstellung
- Tests: `tests/test_mandant_zurueckholen.py`

## [1.3.1] — 2026-12-23

### Behoben

- Anmeldesperre (W73, D-120): Aufrufe ohne Anmeldung, etwa von Scannern auf `/.env` oder `/.git/config`, zählten als Fehlversuch. Nach 20 davon war die IP 15 Minuten gesperrt; hinter Traefik ohne `ORGT_FORWARDED_ALLOW_IPS` also alle Besucher, obwohl niemand ein falsches Passwort eingegeben hatte. Jetzt zählen nur mitgeschickte, falsche Zugangsdaten. Das Technikhandbuch weist deutlicher auf `ORGT_FORWARDED_ALLOW_IPS` hin
- Tests: `tests/test_login.py::test_aufrufe_ohne_anmeldung_sperren_niemanden`, `::test_falsche_basic_zugangsdaten_zaehlen_weiter`

## [1.3.0] — 2026-12-19

### Neu

- Organisationsart im Assistenten (W72, D-119): Schritt 1 beginnt mit der Auswahl der Organisationsart, vorbelegt mit der Voreinstellung des Mandanten und je Organigramm änderbar. Die Art wird als `document.orgArt` (JSON) bzw. `orgt:organisationsart` (TTL) gespeichert und gilt vor der Voreinstellung, auch für Bericht und Klartext-Stufen. Die Einstellung heißt jetzt „Organisationsart (Voreinstellung)“. Der Einleitungstext des Assistenten nennt das Ergebnis (JSON- oder TTL-Datei im Verlauf, als Organigramm oder um Geschäftsverteilungsplan bzw. Aufgabenverteilung ergänzt)
- Passwörter (W72, D-119): Das Formular „Benutzer & Rollen“ und `POST /api/users` verlangen wie der Einmal-Link mindestens 12 Zeichen (vorher 8). Benutzer- und Technikhandbuch beschreiben, wie Administratoren das Passwort einer Kennung und des Notfall-Admins ändern (Oberfläche, `mandant einladen`, `ORGT_AUTH_PASS`)
- Tests: `tests/test_orgart_dokument.py`, `tests/test_login.py::test_passwort_mindestens_12_zeichen_ueberall`, UI-DOM
- Eigene Organisation mit eigenen Ebenen (W71, D-118): Im Assistenten benennt die eigene Organisation bis zu vier Ebenen unter der Leitung (vorbelegt wie ein Verein: Ressort, Arbeitskreis), ordnet und entfernt sie. Die Ebenen stehen als `document.levels` (JSON) bzw. `orgt:ebenen` (TTL) in der Datei und bestimmen dort Farben, Zeilen und Kennzahlen, in jeder Organisationsart und jeder Instanz gleich. Ungültige Einträge fallen weg und erscheinen als Hinweis „Ebenen-Angabe“ in Bericht und Editor; Leitungen dieser Ebenen fallen unter die Klartext-Stufen
- Tests: `tests/test_eigene_ebenen.py`, UI-DOM
- Organisationsart in Texten, Assistent und Beispielen (W70, D-117): Außerhalb der Verwaltung sprechen die Texte von Unternehmen, Einrichtung oder Organisation statt von der Behörde, „Geschäftsverteilungsplan“ heißt „Aufgabenverteilung“, die Klartext-Stufen der Pseudonymisierung tragen die Ebenen der Art. Der Assistent hat Vorlagen für Unternehmen (Bereich, Abteilung, Team) und Bildung (Fachbereich, Programmbereich, Team) ohne Träger und Behördenstufe. Neue Beispiele Unternehmen und Volkshochschule; „Beispiel ansehen“ zeigt die Beispiele der Art. Der Bericht meldet außerhalb der Verwaltung keinen fehlenden Träger und die Typen der Art nicht als unbekannt. Die Anmeldeseite ist neutral formuliert („Anmeldedienst Ihrer Organisation“)
- Tests: `tests/test_orgart_texte.py`, UI-DOM
- Organisationsart je Mandant (W69, D-116): neue Einstellung **Organisationsart** (`org_art`, `ORGT_ORG_ART`) mit Verwaltung (Standard, wie bisher), Unternehmen, Bildung und eigener Organisation. Sie legt fest, welche Einheitentypen auf welcher Ebene stehen: Farbschema „Ebenen“, Zeilen im Baum, Kennzahlen je Ebene, SVG, PDF und API v1. Unternehmen: Unternehmensleitung → Bereich/Ressort → Abteilung → Team/Gruppe; Bildung: Leitung → Fachbereich/Fakultät → Programmbereich/Institut → Team; eigene Organisation: nur der Aufbau. Abteilungs- und Referatszahlen nur für Bund und Land. Benutzerhandbuch, Online-Hilfe und Technikhandbuch (de/en) beschreiben die Einstellung
- Tests: `tests/test_orgart.py`, UI-DOM
- Feste ID und Anzeigename je Mandant (W68, D-115): Die Kennung bleibt die feste ID (Ordner, Sicherung, Protokoll, Befehle); ohne Vorgabe vergibt `mandant anlegen --name "…"` eine UUID. Der Anzeigename darf Großbuchstaben, Leerzeichen und Umlaute haben und steht unter „Abmelden“ und in `mandant liste` (an der Konsole mit Kopfzeile ID, Name, Status, Adressen; Skripte lesen weiter Spalte 1 als ID). Nach einer Wahl ändert `mandant umbenennen <id> --name "…"` nur den Namen, ohne Daten zu verschieben. Auch `uebernehmen` nimmt `--name`. Bestehende Kennungen bleiben gültig
- Tests: `tests/test_mandanten_name.py`
- Mandant unter „Abmelden“ (W66, D-113): Im Modus `mehrere` steht unten in der Seitenleiste unter **Abmelden**, in welchem Mandanten man angemeldet ist (Kennung, z. B. „Mandant: amt-a“). `/api/meta` nennt die Kennung nur nach der Anmeldung (Feld `mandant`); im Einzelbetrieb bleibt die Zeile weg
- Tests: `tests/test_mandanten.py` (Kennung nur nach Anmeldung und nur im Modus `mehrere`), UI-DOM
- Abmelden auch beim Anmeldedienst (W63, D-110): Wer über OpenID Connect angemeldet ist, wird beim Abmelden zusätzlich beim Anmeldedienst abgemeldet (RP-Initiated Logout über den `end_session_endpoint` der Discovery, nur auf freigegebenen Adressen). Vorher genügte nach dem Abmelden ein Klick auf „Mit … anmelden“, um ohne Passwort wieder hineinzukommen (Test 2, Fall A6). Die Adresse nach dem Abmelden steht in den Einstellungen und wird beim Dienst eingetragen. Das ID-Token liegt nur im Speicher des Servers. Restrisiko R6 gilt nur noch für SAML und OAuth 2.0
- Betrieb (W61, D-108): Kubernetes-Beispiel auf Gateway API umgestellt (`deploy/kubernetes/gateway.yaml` statt `ingress.yaml`), weil ingress-nginx seit März 2026 nicht mehr gepflegt wird; nginx-Beispiel in `docs/11-pruefung-mandantentrennung.md` mit TLS-Verfahren nach BSI TR-02102-2, Umleitung auf HTTPS, Abweisen unbekannter Adressen ohne Zertifikat und Host im Zugriffsprotokoll
- Knopf **„Alle unsicheren bestätigen“** im Prüfschritt des PDF-Imports (W60, D-107): bestätigt alle als unsicher markierten (und eingeschalteten) Einheiten mit einem Klick statt einzeln — gedacht für Organigramme mit 200+ Elementen (gemeldet von Kai). Regel „nie raten“ bleibt: unsichere Einheiten werden weiterhin erst nach Bestätigung übernommen, bleiben aber als unsicher markiert sichtbar
- Kubernetes (W59, D-105): Beispiel-Manifeste in `deploy/kubernetes/` für den Mandantenbetrieb (gehärteter Pod, Gateway API, NetworkPolicy, nächtliche Sicherung) und Anleitung im Technikhandbuch, auch zum Umzug eines Mandanten zwischen Instanzen
- Zwei-Faktor-Anmeldung für lokale Konten (W58, D-104): Einrichten im Tab **Einstellungen** mit einer Authenticator-App (TOTP), Code-Abfrage auf der Anmeldeseite, Zurücksetzen durch einen Administrator; Basic Auth für solche Konten gesperrt
- Neue Seite [Prüfung der Mandantentrennung](docs/11-pruefung-mandantentrennung.md): Prüfliste für den Reverse-Proxy, Prüfkatalog für einen Penetrationstest, Vorlage für die Annahme der Restrisiken
- Tests: `tests/test_zwei_faktor.py` (RFC-6238-Testvektoren, Einmaligkeit, Ablauf über die API), UI-DOM
- Anmeldung über SAML 2.0 und AD/LDAP (W57, D-103): SAML als weitere Art des Anmeldedienstes (Signaturprüfung mit `signxml`, Schutz gegen Signature Wrapping, Metadaten unter `/api/anmeldung/saml/metadata`, setzt HTTPS voraus); AD/LDAP als Verzeichnisdienst im Tab **Einstellungen** (`/api/verzeichnis`), Anmeldung im normalen Formular, nur LDAPS/StartTLS
- Abhängigkeiten `signxml` (mit `lxml`) und `ldap3`
- Tests: `tests/test_saml.py` (signierte Antworten, Wrapping, XXE, Wiedereinspielen), `tests/test_verzeichnis.py` (Verzeichnis im Speicher, Filter-Injection, leeres Passwort), UI-DOM
- Anmeldung über den Anmeldedienst der Behörde (W56, D-102): OpenID Connect und OAuth 2.0 mit PKCE, Rollen aus Gruppen, Knopf „Mit … anmelden“ auf der Anmeldeseite, Einrichtung im Tab **Einstellungen** (`/api/anmeldedienst`), lokale Konten als Notfallzugang (auf Wunsch nur für Administratoren). Im Modus `mehrere` gibt der Betreiber die Hosts frei: `python -m app mandant anmeldedienst-hosts`
- Abhängigkeit PyJWT für die Prüfung der ID-Token
- Tests: `tests/test_anmeldedienst.py` (nachgebildeter Anmeldedienst mit eigenem Schlüssel), UI-DOM (Einstellungen Anmeldedienst)
- Mandantenfähigkeit, Limits und Sicherung (W55, D-101): `python -m app mandant limits` setzt Obergrenzen je Mandant oder als Standard (Höchstzahl der Stände, Uploadgröße, Speicherplatz, API-Anfragen je Minute), wirksam ohne Neustart; der Tab Einstellungen zeigt sie. `mandant sicherung` und `mandant wiederherstellen` sichern einen Mandanten im laufenden Betrieb als Archiv mit Prüfsummen und spielen es nur in denselben, gesperrten Mandanten zurück
- Tests: `tests/test_mandanten_limits.py`, UI-DOM (Obergrenzen)

### Behoben

- Technikhandbuch (W67, D-114): Der Befehl `docker run … <image> python -m app mandant uebernehmen` im Abschnitt Runtipi brach mit „unbekannter Befehl: python“ ab, weil der Entrypoint des Images `python -m app` selbst davorsetzt. Richtig ist `… <image> mandant uebernehmen`. Neuer Abschnitt „Einzelbetrieb auf Mandanten umstellen“ für Docker Compose aus dem Quellcode und für Runtipi (de/en), der Compose-Weg im Test durchgespielt. Guard `tests/test_docs.py::test_docker_run_ohne_doppeltes_python_m_app`
- Leere Seite nach einem Update (W65, D-112): Die Seiten `/`, `/login` und `/einrichten` gingen ohne `Cache-Control` hinaus. Nach dem Update nahm der Browser die alte Seite aus dem Cache und das neue Skript; die Oberfläche brach mit „Fehler beim Laden: … $(...) is null“ ab, die Anmeldung reagierte nicht (gefunden im Update-Test von 1.2.4). Jetzt `no-cache` wie bei den Skripten. Zusätzlich tragen alle Seiten eine Kennung; fehlt sie, zeigen Oberfläche und Anmeldeseite „Die Seite stammt noch aus der vorigen Version. Bitte mit Strg+F5 neu laden.“ statt abzubrechen. **Beim Update von 1.2.4:** Browser können die alte Seite noch im Cache haben; Beschäftigte einmal Strg+F5 drücken lassen
- Speichern bei abgelaufener Sitzung (W62, D-109): Die Oberfläche leitete sofort zur Anmeldung um, die Eingaben im Formular gingen ohne Hinweis verloren (gefunden in Test 3, Einstellungen zum Verzeichnisdienst). Jetzt bleibt die Seite stehen, das Formular meldet die abgelaufene Sitzung und oben erscheint ein Hinweis mit Link zur Anmeldung in einem neuen Tab; danach lässt sich erneut speichern. Beim Lesen bleibt die Umleitung
- nginx-Beispiel in `docs/11-pruefung-mandantentrennung.md`: `ssl_conf_command` für TLS 1.3 stand im `server`-Block und wirkte dort nicht; jetzt auf http-Ebene (in Test 1 bestätigt: danach nur AES-GCM unter TLS 1.3) (W62, D-109)
- Kommandozeile `python -m app mandant …` als falscher Benutzer (etwa `docker compose exec` ohne `-u 10002:10002`, also als root): legte Dateien an, die die Anwendung nicht lesen konnte; jetzt Abbruch mit Hinweis auf den richtigen Aufruf (W61, D-108). Technikhandbuch nennt den Aufruf mit `-u`
- Nummern: Die Entscheidung zum Text-Export heißt wieder D-97 (war versehentlich D-106), das Sammel-Bestätigen ist W60 statt eines zweiten W51 (W61, D-108)
- Protokolle: Zwei gleichzeitige Prozesse der Kommandozeile konnten die Hash-Kette brechen; jetzt Dateisperre zwischen Prozessen (W59, D-105)
- Env-Administrator: Beim Start mit `ORGT_AUTH_PASS` gingen weitere Felder des Kontos verloren; betraf die neue Zwei-Faktor-Anmeldung (W58, D-104)
- Mandant gelöscht und mit derselben Kennung neu angelegt, ohne Anfrage dazwischen: Der laufende Prozess nutzte die alte Datenbank weiter (W55, D-101)
- Mandantenfähigkeit, Konten und Protokolle (W54, D-100): Einmal-Link `/einrichten` für den ersten Administrator eines Mandanten (72 Stunden, einmal nutzbar) statt einer Datei mit Startpasswort; Betreiberprotokoll und Nutzungsprotokoll je Mandant mit Hash-Kette; Nutzungsprotokoll im Tab **Einstellungen** und über `GET /api/protokoll` (nur Administratoren, auch im Modus `einzeln`); `python -m app mandant einladen|adressen|loeschen|protokoll`; Sitzungscookie bei HTTPS mit Präfix `__Host-`
- Tests: `tests/test_mandanten_konten.py`, UI-DOM (Nutzungsprotokoll)
- Mandantenfähigkeit, Kern (W53, D-99): Mit `ORGT_MANDANTEN_MODUS=mehrere` bedient ein Container mehrere Behörden. Die Adresse (`Host`) bestimmt den Mandanten; jeder hat ein eigenes Verzeichnis mit Datenbank, Uploads, Pseudonym-Zuordnungen, Branding, Benutzern, Sitzungen und Einstellungen. Unbekannte und gesperrte Adressen bekommen 404. Verwaltung per `python -m app mandant liste|anlegen|uebernehmen|sperren|entsperren`. Standard bleibt `einzeln` mit unverändertem Verhalten
- Tests: `tests/test_mandanten.py` (Isolation über alle Routen mit Dokumentkennung, Sitzung, Basic Auth, Host-Varianten, Register, Kommandozeile, Guard)

### Doku

- Technikhandbuch de/en, Abschnitt Runtipi (W64, D-111): eigene Einstellungen über `runtipi/user-config/foxhole/fox_orgtool/docker-compose.yml`, `ORGT_FORWARDED_ALLOW_IPS` auf das Netz von Traefik, eigene CA, Befehle für den Betreiber per `docker exec`; mehrere Mandanten mit DNS-Namen je Behörde, zusätzlichem Traefik-Router, Zertifikaten und Rückruf-Adressen; Wechsel eines bestehenden Einzelbetriebs. Guard `test_runtipi_abschnitt_passt_zu_compose`
- Technikhandbuch de/en (W62, D-109): eigene CA der Behörde über `SSL_CERT_FILE` mit CA-Bündel für OpenID Connect, OAuth 2.0 und LDAPS (in Test 2 und 3 geprüft); `mandant anmeldedienst-hosts` ersetzt die Liste, alle Hosts in einem Aufruf angeben. Benutzerhandbuch de/en: Verhalten bei abgelaufener Sitzung beim Speichern
- Benutzerhandbuch de/en (Einmal-Link, Nutzungsprotokoll), Technikhandbuch de/en (Protokolle, Kommandozeile), Datenschutz (Nutzungsprotokoll), Sicherheit (Grenze der Hash-Kette)
- Technikhandbuch de/en: Abschnitt „Mehrere Behörden (Mandanten)“, Einstellung `ORGT_MANDANTEN_MODUS`, Kommandozeile `mandant`; Konzept `10-mandantenfaehigkeit.md` mit Stand und Abweichungen

### Sicherheit

- pip-audit: CVE-2026-137940 in Pillow 13.0.0 (`ImageMath`) vorerst ausgenommen, weil es keinen Fix gibt und das orgtool `ImageMath` nicht nutzt; die Ausnahme fällt mit dem nächsten Pillow-Update. Neuer Guard: jede Ausnahme im Gate braucht eine Begründung in den Entscheidungen (W62, D-109)
- Image: `login.defs` und `passwd` (shadow-utils) werden in der korrigierten Version 1:4.17.5-0+deb13u1 installiert, weil das Basis-Image noch 1:4.17.4-2 mit CVE-2026-150246 (HIGH) mitbringt. Das Trivy-Gate der CI hatte den Fund am 2026-12-18 gemeldet; Regressionstest in `tests/test_image.py`

### Neu

- Organigramm und Bericht als Text exportieren (W51, D-97): **Wiki-Text** für BlueSpice und andere MediaWiki-Wikis (Wiki des Bundes) und **Markdown** für andere Werkzeuge. Das Organigramm enthält Titel, Version, Freigabestatus, die Gliederung als verschachtelte Liste mit Kürzel, Typ und Posten, die Beziehungen, die Matrix als Tabelle mit Aufgaben und den Geschäftsverteilungsplan; auf Wunsch (`details=1`, Haken im Menü) auch Zweck, Kontakt, Anschrift und Bemerkungen. Der Bericht enthält die Kennzahlen als Tabelle und die Befunde nach Warnungen und Hinweisen. Alle Texte werden maskiert, damit Namen keine Links, Vorlagen, Signaturen oder HTML erzeugen. Pseudonymisiert im Bereich **Pseudonymisieren**; über `/api` und `/api/v1` (`…/export?format=wiki|md`, `…/report/export?format=wiki|md`)
- Tests: `tests/test_textexport.py` (11, geprüft mit dem MediaWiki-Parser `mwparserfromhell` als Testabhängigkeit und markdown-it), UI-DOM (Export-Menü, Bericht, Pseudonymisieren); Handbücher de/en, neues Bild des Export-Menüs

### Doku

- Konzept [Mandantenfähigkeit](docs/10-mandantenfaehigkeit.md) (W52, D-98): drei Betriebsformen (Selbstbetrieb, viele Behörden in einem Container, eigener Container bei höherem Schutzbedarf), Trennung in mehreren Schichten (Verzeichnis und Datenbank je Mandant, Konten, Sitzungen, Einstellungen, Protokolle, Sicherung und Löschung), Rollen Betreiber und Behördenadministrator, Anmeldung lokal, per OpenID Connect, OAuth 2.0, SAML und AD/LDAP, Bedrohungsmodell, Isolationstests, wer Restrisiken annimmt, Zuordnung zu Grundschutz++ (Prüfgrundlage), C5, LDA-Orientierungshilfe, SDM und DSGVO. Noch kein Code

## [1.2.4] — 2026-12-15

### Behoben

- Beziehungen zu Organisationen außerhalb des Dokuments (etwa die Rechtsaufsicht durch einen Kreis) überstehen den Export (W50, D-96): Der JSON-Export schreibt `fromLabel`/`toLabel`, der TTL-Export schreibt die Beziehung mit einer Ressource `extern/<kurzname>` und deren Namen. Bisher fehlte im JSON der Name und im TTL die ganze Beziehung

### Doku

- Neue Seite [Dateiformate](docs/09-dateiformate.md) (W49, D-95): schematischer Aufbau von JSON, TTL und KIRAS an einem durchgehenden Beispiel, Zuordnungstabelle zwischen den Formaten und was beim Wechsel verloren geht. Die Beispiele prüft `tests/test_dateiformate_doku.py` gegen den echten Export. Veraltete Stelle zum KIRAS-Umfang in `08-organisationsmodell.md` korrigiert

### Behoben

- KIRAS-Export enthält alle Einheiten des Organigramms (W48, D-94). Bisher standen nur Einheiten mit Aufgaben darin, ohne Geschäftsverteilungsplan war `units` leer. Einheiten ohne Aufgaben haben `tasks: null`, das KIRAS beim Vergleich auslässt; der Rundlauf Organigramm → KIRAS → Organigramm erhält so auch Einheiten ohne Aufgaben (Leitung, Stäbe und weitere Organisationen kommen als Referat unter der Wurzel zurück). Gleichnamige Einheiten bekommen nur unter Einheiten mit Aufgaben einen Zusatz. Hinweis im Export-Menü angepasst

### Doku

- Kampagnenstand und Chat-Übergabe nachgeführt (W47, D-93): `STAND.md` auf v1.2.0, W46 erledigt; `HANDOVER.md` verweist für offene Punkte und Entscheidungen nur noch auf `STAND.md` und `docs/entscheidungen.md`, statt eine veraltete Liste zu führen

## [1.2.0] — 2026-12-12

### W46: Geschäftsverteilungsplan bearbeiten, Oberfläche (D-91)

- **Neu:** Unter **Erstellen** gibt es den dritten Weg **Geschäftsverteilungsplan**: links die Einheiten mit der Zahl ihrer Aufgaben und einer Suche, rechts die Aufgaben der gewählten Einheit mit Teilaufgaben. Aufgaben anlegen, ändern, sortieren, einer anderen Einheit zuordnen und löschen; verwaiste Aufgaben in einem eigenen Abschnitt zum Neuzuordnen
- **Sprung aus der Detailansicht (Kai):** **Aufgaben bearbeiten** bzw. **Aufgaben anlegen** an einer Einheit öffnet den Bereich mit dieser Einheit
- **Speichern wie bei der Darstellung:** **Prüfen** fragt den Server ohne zu speichern, **Als Entwurf speichern** legt einen neuen Stand an (D-90), **Änderungen verwerfen** lädt neu. Solange Änderungen offen sind, lässt sich das Organigramm nicht wechseln
- **Barrierefreiheit:** Sortieren per Knopf und Tastatur, der Fokus bleibt auf dem Knopf oder springt ins passende Feld; jedes Feld hat ein Label, Knöpfe nennen ihre Aufgabe („Aufgabe 2 nach oben“), Meldungen laufen über eine Live-Region, Löschen fragt einmal nach (kein Browser-Dialog). Alle Texte als Text, nie als HTML; Deutsch und Englisch
- Nur für Bearbeiter und Admins bei JSON und TTL; sonst erklärt ein Hinweis, warum
- Benutzerhandbuch de/en (Abschnitte 5 und 13)
- Tests: UI-DOM (48 Prüfungen, darunter Fokus, Rückfrage, HTML-Schutz, verwaiste Aufgaben, PDF-Quelle, Leserolle, Fehler vom Server mit Zuordnung zur Einheit, leerer Text ohne Serveraufruf, Sprung ohne doppeltes Laden)

### W45: Geschäftsverteilungsplan bearbeiten, Server (D-90)

- **Neu:** `POST /api/documents/{uuid}/gvpl` speichert einen bearbeiteten Geschäftsverteilungsplan als **neuen Entwurf** im Verlauf, `POST …/gvpl/vorschau` zeigt das Ergebnis ohne zu speichern (mit Name und Pfad je Aufgabe und Hinweisen). Original und freigegebene Stände bleiben unverändert, wie bei „Darstellung anpassen“ (D-73). Die Oberfläche folgt in der nächsten Welle
- **Gezielt statt neu geschrieben:** In JSON wird nur der Block `gvpl` ersetzt (oder angelegt), in TTL nur die GVPL-Angaben im Graphen; Matrix, Darstellung, Beziehungen und alles andere bleiben erhalten. Verweise bei doppelten IDs gehen auf die erste Fundstelle (D-88)
- **Strenge Prüfung:** Anders als beim Einlesen wird nichts still gekürzt oder verworfen. Falsche Typen, leere Texte, überschrittene Grenzen, doppelte IDs und Einheiten, die es nicht gibt, lehnt der Server mit 400 ab; eine schon verwaiste Aufgabe darf mit ihrer ID bleiben. Fehlende IDs vergibt das Tool
- **Rechte und Grenzen:** ab Bearbeiter (Kai), nur für JSON und TTL (sonst 409), nicht unter `/api/v1`. Body und fertige Datei höchstens so groß wie ein Upload (413), IDs höchstens 200 Zeichen ohne Steuerzeichen, zusammen höchstens 20 000 Aufgaben und Teilaufgaben; die Arbeit läuft außerhalb der Event-Loop
- **TTL von außen:** Alle bisherigen GVPL-Angaben fallen weg, auch Aufgaben ohne Typ und Blank Nodes, damit gelöschter Text nicht in der Datei bleibt; der Plan behält seinen Ort
- Technikhandbuch de/en (Abschnitte 9 und 10)
- **Behoben nebenbei:** Drei Stellen beim Einlesen waren quadratisch: die Prüfung auf doppelte Einheiten-IDs bei GVPL und Matrix (20 000 Einheiten mit einer doppelten ID: rund 3 s je Upload) und die Vergabe fehlender Aufgaben-IDs (1000 × 200 Teilaufgaben ohne ID: 3,1 s). Jetzt linear
- Tests: `tests/test_gvpl_bearbeiten.py` (45), Laufzeit in `tests/test_gvpl.py` und `tests/test_matrix_aufgaben.py`; `tests/conftest.py` setzt das globale Login-Throttle vor jedem Test zurück (sonst summierten sich Fehlversuche über die Suite, und Login-Tests bekamen 429)

### W44: Fix TTL-Export bei doppelten IDs (D-89)

- **Behoben:** `GET …/export?format=ttl` (auch mit `pseudo=1`) endete mit Serverfehler 500, wenn eine Einheiten-ID mehrfach vorkam oder zwei IDs denselben Kurznamen ergaben (`a b` und `a_b`). Jetzt bekommt jede weitere Fundstelle im TTL einen eindeutigen Zusatz (`x-2`, `x-3` …), der keine vorhandene ID trifft; Verweise aus Beziehungen, Matrix und Geschäftsverteilungsplan zeigen auf die erste Fundstelle wie überall im Tool (D-88)
- Format-Doku `08-organisationsmodell.md` (Abschnitt TTL)
- Tests: `tests/test_ttl_doppelte_ids.py` (9)

### W43: Fix Download-Namen und Hänger bei doppelten IDs (D-88)

- **Behoben:** `GET …/metrics.csv` endete mit Serverfehler, wenn der Dateiname Zeichen außerhalb von Latin-1 enthielt (etwa „–“). Dasselbe galt für Datei, Export, SVG und PDF, wenn Titel oder Version solche Zeichen hatten. Alle Downloads nennen den Namen jetzt als ASCII-Ersatz in `filename` und vollständig in `filename*` (RFC 6266); Steuerzeichen, Anführungszeichen und Backslash fallen heraus
- **Behoben:** Bei doppelten Einheiten-IDs (etwa ein Kind mit der ID der Wurzel) hingen Suche, Erreichbarkeit und KIRAS-Export in einer Endlosschleife, die den Speicher füllte. `parent_map` berücksichtigt jetzt nur die erste Fundstelle jeder ID (wie `find`, Wurzeln eingeschlossen) und kann damit keinen Zyklus mehr enthalten; die Suche zeigt den Pfad jeder Fundstelle
- Technikhandbuch de/en (Abschnitt 9)
- Tests: `tests/test_download_namen.py` (15), `tests/test_doppelte_ids.py` (14); vier bestehende Tests prüfen den Kopf jetzt ohne den neuen Zusatz `filename*`

### W42: Geschäftsverteilungsplan lesend über die API (D-87)

- **Neu:** `GET /api/v1/documents/{uuid}/gvpl` (auch unter `/api`) liefert den Geschäftsverteilungsplan für andere Systeme: jede Aufgabe mit ID, Einheiten-ID, aktuellem Namen und Pfad der Einheit, Kennzeichen für verwaiste Aufgaben und Teilaufgaben, dazu Titel, Stand, Zählungen und Hinweise
- **Filter:** `unit=<id>` liefert nur die eigenen Aufgaben einer Einheit (unbekannte ID: 404), `pseudo=1` pseudonymisiert wie die Exporte. Pfade entstehen per Durchlauf durch das Organigramm (erste Fundstelle bei doppelten IDs, kein Hänger)
- **Datenschutz:** Hinweise zum GVPL zitieren keinen Aufgabentext mehr, und die Pseudonymisierung ersetzt Namen jetzt auch in den Hinweisen zu GVPL und Matrix (Bericht und API)
- **Vertrag:** v1 bleibt lesend bis auf Upload und Pseudonymisieren; der neue Pfad ist in der Allowlist und im OpenAPI-Schema gepinnt. Den KIRAS-Export gibt es unter v1 schon seit W40 (`…/export?format=kiras`)
- Technikhandbuch de/en (Abschnitte 9 und 10)
- Tests: `tests/test_gvpl_api.py` (15), v1-Vertrag in `tests/test_api_v1.py` und `tests/test_nacharbeit_w10.py`

### W41: Import aus KIRAS, Zeitstempel im KIRAS-Export (D-86)

- **Neu:** Eine hochgeladene KIRAS-Datei wird erkannt und immer als **neues** Organigramm im JSON-Format gespeichert. Aus den Angaben zu Abteilung und Unterabteilung entsteht die Gliederung, jede Einheit wird ein Referat mit ihren Aufgaben und einer neuen ID; eigene Aufgaben einer Abteilung oder Unterabteilung hängen an dieser Ebene
- **Hinweise:** Einträge und Textfelder mit falschem Typ, Einheiten ohne Namen, doppelte Einheiten und abweichende Beschreibungen derselben Ebene werden gemeldet, in der Meldung nach dem Hochladen (höchstens fünf, als Text) und in der Notiz der Datei; die API liefert sie als `kiras.notes`. Grenze: 5000 Einheiten
- **Bewusst nicht enthalten:** Leitung, Stäbe, Posten, Personen und Beziehungen kennt KIRAS nicht. Hin und zurück bleiben Einheiten mit Aufgaben, Ebenen und Aufgaben erhalten
- **Export angepasst:** Eine Abteilung oder Unterabteilung mit eigenen Aufgaben nennt sich auch ohne Untereinheiten als ihre Ebene (kommunales Sachgebiet ausgenommen); `name` ist der Name der Hauptorganisation statt des Dokumenttitels. Beides hält den Rundlauf stabil
- **Geändert (Kai):** `last_exported` im KIRAS-Export ist jetzt ein Zeitstempel in UTC (`2026-12-14T210533Z`, ohne Doppelpunkte wegen des Dateinamens bei KIRAS). KIRAS übernimmt damit auch einen zweiten Export vom selben Tag
- Handbücher de/en (Abschnitte 4 und 10, Technikhandbuch Abschnitt 10), Format-Doku `08-organisationsmodell.md`
- Tests: `tests/test_kiras_import.py` (37), `tests/test_kiras_export.py` (Zeitstempel), UI-DOM (Meldung nach dem Hochladen)

### W40: Export für KIRAS (D-85)

- **Neu:** Im Menü **Exportieren** liefert **KIRAS** den Geschäftsverteilungsplan als JSON im Format von KIRAS (BMUV-Datenlabor), API `GET /api/documents/{uuid}/export?format=kiras`, Datei `….kiras.json`
- **Ebenen aus dem Organigramm:** Abteilung und Unterabteilung (Kommune: Amt bzw. Abteilung, Fachdienst oder Sachgebiet) berechnet der Export aus der Hierarchie; es zählt der Typ der übergeordneten Einheiten, Stäbe, Projektgruppen und Einheiten ohne Typ sind keine Ebene. Eine Umbenennung erscheint im nächsten Export ohne Abgleich
- **Verträglich mit KIRAS:** Aufgaben ohne Teilaufgaben stehen mit `subtasks: null`, damit KIRAS den Aufgabentext liest; gleichnamige Einheiten bekommen das Kürzel (sonst die ID) als Zusatz, weil KIRAS über den Namen zuordnet; die Namen sind immer eindeutig. Im Kürzel wird „/“ zu „-“. Gegen die Datenmodelle von KIRAS geprüft
- **Bewusst nicht enthalten:** Posten, Personen, Beziehungen, Darstellung und verwaiste Aufgaben. KIRAS ist nur Exportformat, Assistent und PDF-Import speichern weiter JSON oder TTL
- Ohne Geschäftsverteilungsplan weist das Menü darauf hin; die Datei ist dann gültig, aber ohne Einheiten
- Handbücher de/en (Abschnitt 10, Technikhandbuch Abschnitte 9 und 10), Format-Doku `08-organisationsmodell.md`
- Tests: `tests/test_kiras_export.py` (23), UI-DOM (Exportmenü, Hinweis ohne GVPL, Sprachwechsel)

### W39: Geschäftsverteilungsplan im Datenmodell (D-84)

- **Neu:** Ein Organigramm kann einen Geschäftsverteilungsplan (GVPL) mitbringen: Aufgaben je Einheit mit Teilaufgaben, eigener Titel und Stand. Die Struktur folgt KIRAS (BMUV-Datenlabor), übernommen ist nur die Datenstruktur, kein Code
- **Verweis über die ID:** Eine Aufgabe nennt nur die ID ihrer Einheit. Name, Abteilung und Unterabteilung stehen allein im Organigramm, eine Umbenennung wirkt überall ohne Abgleich
- **Datei:** JSON-Block `gvpl` (`title`, `asOf`, `tasks` mit `id`, `unit`, `description`, `subtasks`); TTL `orgt:Geschaeftsverteilungsplan` mit `orgt:aufgabe`/`orgt:teilaufgabe`. Export als JSON und TTL behält den GVPL verlustfrei
- **Prüfung:** Fehlende IDs vergibt das Tool. Aufgaben ohne Text oder Einheit und Einträge mit falschem Typ fallen weg, doppelte IDs werden ersetzt, verwaiste Aufgaben (Einheit fehlt) bleiben erhalten; diese Korrekturen meldet der Bericht und der Editor. Grenzen: 5000 Aufgaben, 200 Teilaufgaben, 2000 Zeichen je Text
- **Karte:** Die Detailansicht einer Einheit zeigt ihre Aufgaben und Teilaufgaben
- **Datenschutz:** Aufgabentexte werden beim Pseudonymisieren auf bekannte Namen geprüft
- Beispiel `examples/gvpl-beispiel.json`; Handbücher de/en (Abschnitt 5, Technikhandbuch Abschnitt 10), Format-Doku `08-organisationsmodell.md`
- Tests: `tests/test_gvpl.py` (20), UI-DOM (Detailansicht)

## [1.1.4] — 2026-12-14

### W38: Aufgaben in Matrix-Zellen (D-83)

- **Neu:** Jede Zelle einer Matrix-Organisation kann eine Aufgabe mit verantwortlicher Person enthalten. Beides steht in der Zelle, in der Karte, im SVG und im PDF; die Zeile wächst mit dem Text. Screenreader lesen Aufgabe und Person mit vor
- **Pflege in der Datei:** JSON `matrix.cells` mit `row`, `column`, `label`, `responsible`; TTL `orgt:zelle` mit `orgt:zeile`, `orgt:spalte`, `rdfs:label`, `orgt:zustaendig`. Export behält die Aufgaben; doppelte Zellen meldet der Bericht
- **Pflege im Assistenten:** Im Schritt **Matrix-Raster** erscheint unter den Listen eine Tabelle Zeilen × Spalten mit je einem Feld für Aufgabe und verantwortliche Person
- **Pflege in der Karte:** Zelle anklicken oder per Tastatur öffnen, unter **Aufgabe bearbeiten** ändern, mit **Übernehmen** in die Vorschau holen und mit **Als neue Version speichern** sichern; das Original bleibt
- **Datenschutz:** Verantwortliche Personen werden wie alle Namen pseudonymisiert (Kopie, Exporte, Quelldatei JSON und TTL)
- Beispiel `examples/matrix-beispiel.json` mit drei fiktiven Aufgaben; Handbücher de/en (Abschnitte 9, 13, 15; Technikhandbuch Abschnitt 10), Format-Doku `08-organisationsmodell.md` (auch: Einheit darf zugleich Zeile und Spalte sein, seit W33); neue Bilder `matrix-zelle`, erneuerte Bilder mit saubererer Farbreduzierung
- Tests: `tests/test_matrix_aufgaben.py` (13), UI-DOM (Karte und Assistent)

## [1.1.3] — 2026-12-12

### W37: Oberfläche siezt durchgehend (D-82)

- **Geändert:** Die deutschen Texte der Oberfläche siezen jetzt einheitlich, wie das Benutzerhandbuch. Elf Texte duzten bisher (Hinweise im Bereich **Erstellen**, im Assistenten, beim Auslesen von PDFs und beim Branding-Profil sowie die Meldungen im Schritt **Matrix-Raster**)
- Deutsche Bilder vom Assistenten im Handbuch erneuert
- Tests: `tests/test_anrede.py` prüft alle deutschen Texte in `i18n.js`, `index.html` und `login.html` auf Du-Pronomen und Aufforderungen in Du-Form

### Doku: Benutzerhandbuch auf Stand v1.1.2

- Alle Bildschirmfotos neu (Version 1.1.2, einzeilige Kopfzeile); neues Bild vom Schritt **Matrix-Raster** mit den Listen zum Anhaken (W36), de und en, auch in der Online-Hilfe
- Abschnitt 4: lange Namen in der Auswahl oben enden mit „…“, der volle Name erscheint beim Zeigen mit der Maus (W35)
- Kleinkorrekturen: Schließen-Knopf als „✕“ wie in der Oberfläche, einheitlich „Sie“ im Matrix-Absatz

### W36: Matrix-Raster im Assistenten zum Anhaken (D-81)

- **Neu:** Im Schritt **Matrix-Raster** wählt man Zeilen und Spalten in zwei Listen zum Anhaken statt interne Schlüssel wie `u1, u2` einzutippen. Die Listen zeigen alle Einheiten in Baum-Reihenfolge, eingerückt und mit Kürzel; eine Einheit darf in beiden stehen. Die verantwortliche Einheit erscheint ebenfalls mit Kürzel statt Schlüssel
- Fehlt eine Auswahl, meldet der Schritt das und setzt den Fokus auf das erste Häkchen der Liste
- Tests: UI-DOM (+5: Listen, Beschriftung und Einrückung, Kürzel, Reihenfolge, Erhalt beim Zurückgehen, Fehlermarkierung); Handbuch Abschnitt 13 de/en

### Fix: Assistent mit Matrix-Organisation (Nachtrag zu W33, D-78)

- Mit angehakter **Matrix-Organisation** meldete schon Schritt 1 „Zeilen der Matrix fehlt“, weil die Serverprüfung beim Weiterklicken das Raster mitprüfte. Das Raster wird jetzt erst ab seinem eigenen Schritt geprüft; fehlende Zeilen oder Spalten meldet der Schritt selbst
- Das **Matrix-Raster** steht jetzt vor **Prüfen und speichern** (Schritt 5 von 6), damit Vorschau und Speichern am Ende kommen; vorher lag es dahinter
- Kontrollkästchen neben seiner Beschriftung, Hinweis per `aria-describedby`; Umlaute in den Texten des Rasters korrigiert
- Tests: UI-DOM (+6, ganzer Ablauf mit Matrix), Handbuch Abschnitt 13 de/en

### W35: Einzeilige Kopfzeile, vollständige Compose-Datei (D-80)

- **Fix:** Die Kopfzeile bleibt ab 1280 px Breite auf Deutsch und Englisch einzeilig (vorher brachen „Exportieren“ bzw. Suche in eine zweite Zeile um). Organigramm-Auswahl und Suche passen ihre Breite an, lange Titel enden mit „…“, der volle Titel steht im Tooltip. Bei schmalen Fenstern bricht die Kopfzeile weiter um, bei 320 px ohne Überlauf
- **Fix:** `docker-compose.yml` reicht jetzt alle `ORGT_*`-Einstellungen mit ihrem Standard durch (es fehlten Aufbewahrung, Höchstzahl, Branding und Pseudonymisierung)
- Handbuchbilder mit der neuen Kopfzeile erneuert
- Tests: `tests/test_kopfzeile.py` (Layout-Regeln), UI-DOM (Tooltip), `test_compose_reicht_alle_einstellungen_durch`

### W34: Zwei Handbücher – Benutzer und Technik (D-79)

- **Benutzerhandbuch neu** (`docs/02-benutzerhandbuch.md` + `.en.md`): aufgabenorientiert in 19 Abschnitten von der Anmeldung bis zu häufigen Fragen, mit 11 aktuellen Bildschirmfotos je Sprache (fiktive Beispieldaten), ohne Technikdetails. Das bisherige bebilderte Handbuch (`07-benutzerhandbuch-bilder`) ist darin aufgegangen
- **Technikhandbuch neu** (`docs/05-technikhandbuch.md` + `.en.md`, ersetzt `05-betrieb.md`): Installation (Compose, Runtipi, lokal), erste Anmeldung, alle `ORGT_*`-Einstellungen mit Vorrang Tab vor Umgebung, Benutzer und Sitzungen, Datenablage und Aufbewahrung, Sicherung, Aktualisierung, Fehlersuche mit HTTP-Codes, REST-API v0/v1, Dateiformate, Kommandozeile, Sicherheit im Betrieb, Repo-Pflege
- **Online-Hilfe zeigt Bilder:** `/help/bilder/<name>.png` liefert die Handbuchbilder aus (nur feste Namen, Login-Pflicht); Verweise auf andere Dokumente führen ins Repository
- Tests: Paarprüfung de/en für beide Handbücher, Technikhandbuch nennt jede Einstellung, Bilder vorhanden und sprachrichtig, keine Verweise auf entfernte Dokumente, Bild-Route (Auslieferung, Namensprüfung, Login)

### W33: Assistent erstellt Matrix-Organisationen (D-78)

- **Neu:** Schritt 1 des Assistenten fragt **Matrix-Organisation (ja/nein)**; bei „ja“ folgt ein sechster Schritt **Matrix-Raster** (Titel, verantwortliche Einheit, Zeilen/Spalten als Einheiten-Schlüssel). Das erzeugte Dokument enthält die `matrix`-Angabe und öffnet automatisch in der Matrix-Ansicht (W32)
- **Fix (W30-Nacharbeit):** Dieselbe Einheit darf zugleich Matrix-Zeile und -Spalte sein; doppelt zählt nur innerhalb derselben Liste (TTL-Roundtrip-Test hat den Bug aufgedeckt)
- Tests: `tests/test_wizard.py` (+3), Matrix-Regressionstests angepasst; UI-DOM (+2 Schritte-Checks); Handbuch Abschnitt 17

## [1.1.2] — 2026-12-12

## [1.1.1] — 2026-12-12

### W31: Online-Hilfe im Tool (D-76)

- **Neu:** `/help` (de) und `/help/en` rendern das komplette Benutzerhandbuch (docs/02, gespiegelt nach `app/assets/help/`) direkt in der App — Link unten in der Seitenleiste; Login-Pflicht wie der Rest, CSP-konform (serverseitiges Rendering mit markdown-it-py, kein Inline-JS)
- Tests: `tests/test_help.py` (Login-Pflicht, Rendering de/en, Spiegel-Deckung docs/02); Handbuch de/en nennt die Hilfe

### W32: Matrix-Dokument oeffnet automatisch in der Matrix-Ansicht (D-77)

- **Neu:** Hat das ausgewaehlte Organigramm eine `matrix`-Angabe, springt die Karte automatisch auf die Ansicht **Matrix** (statt Baum); ohne Matrix-Angabe weiter Baum. Manuelle Wahl bleibt beim Wechsel zu einem anderen Dokument erhalten
- UI-DOM: Auto-Sprung-Check in `tests/ui_dom_check.mjs`

## [1.1.0] — 2026-12-10

### Fix: Matrix-Angabe wird geprüft statt still verworfen (D-75)

- Unbekannte, mehrfach vergebene oder doppelt genannte IDs, eine unbekannte verantwortliche Einheit, Zellen außerhalb des Rasters und eine Angabe, die kein Objekt ist, fielen bisher kommentarlos weg; die Ansicht „Matrix“ war dann ohne Begründung gesperrt. Jetzt meldet sie der **Bericht** (Warnung „Matrix-Angabe“, ohne Kartenknopf), **Prüfen** im Editor (Warnungen, Status bleibt OK) und ein Hinweis unter der Karte, wenn die Ansicht deshalb gesperrt ist. Auch TTL-Listen mit unbekannten Einheiten werden gemeldet
- Doku: eindeutige `id` als Voraussetzung (Organisationsmodell, Handbuch de/en Abschnitt 22)
- Tests: `tests/test_matrix_pruefung.py` (13), UI-DOM (+3)

### W30: Matrix-Organisation als Raster (D-75)

- **Neu: Angabe `matrix`** in JSON (`rows`, `columns`, `owner`, `title`, `cells` reserviert) und TTL (`orgt:Matrix` mit `orgt:zeilen`/`orgt:spalten` als RDF-Listen, `orgt:verantwortlich`). Export in JSON und TTL behält sie; ohne Angabe ändert sich nichts
- **Neu: Ansicht „Matrix“** (`layout=matrix` für SVG und PDF, CLI `--layout matrix`): Leitung als Balken, Raster mit Spalten- und Zeilenköpfen als ARIA-Tabelle, leere Zellen, übrige Einheiten des Owners seitlich; PDF auf einer Seite. Nur für Dokumente mit Matrix (sonst HTTP 400, in der Oberfläche gesperrt), Hinweis unter der Karte
- Baum: unter dem Owner erst übrige Einheiten, dann Spalten, dann Zeilen; manuelle Reihenfolge (D-73) gilt auch im Raster
- Beispiel `examples/matrix-beispiel.json` (fiktiv)
- Tests: `tests/test_matrix.py` (18), UI-DOM (+4)

## [1.0.9] — 2026-12-10

### Fix: Tab bleibt beim Wechsel des Organigramms

- Wer oben ein anderes Organigramm wählte, landete in Safari im Tab Organigramm, etwa aus dem Editor heraus. Laut Bildschirmaufnahme lud Safari dabei die Seite neu, und beim Laden startete die App immer im Tab Organigramm. Jetzt:
  - Die Adresse (`#doc=<uuid>&tab=<tab>`) wird per `history.replaceState` gesetzt statt per `location.hash`: keine Fragment-Navigation, kein Eintrag im Browser-Verlauf je Wechsel.
  - Der offene Tab steht mit in der Adresse und wird beim Laden wiederhergestellt (auch beim Neuladen und bei Links).
  - Die Suche wechselt erst beim Tippen eines Begriffs zur Karte, nicht schon beim Fokus; `Strg`+`K` springt weiter direkt dorthin.
- Regressionsprüfungen im UI-DOM-Test (+6)

## [1.0.8] — 2026-12-06

### W29: Pseudonymisieren einstellbar (D-74)

- **Neu: Pseudonym-Vorlage** (`ORGT_PSEUDONYM_VORLAGE`, Einstellungen › Pseudonymisieren): z. B. `pseudonymisiert {n}` statt fest `Person {n}`; ohne `{n}` heißen alle gleich. Das Mapping bleibt kanonisch (`Person <n>`), Nummern und Personen-URIs bleiben je Dokument stabil
- **Neu: Klartext für Leitungsposten** bis zu einer Ebene (`ORGT_PSEUDONYM_KLARTEXT_BIS`: `keine` (Standard), `leitung`, `sts`, `abteilung`, `unterabteilung`). Nur Leitungsposten und ihre Vertretung in Linien- und Leitungseinheiten; Persönliche Referent:innen, Sekretariate, Stäbe und Beauftragte bleiben pseudonymisiert. Gilt für Karte, SVG, PDF/A, Quelldatei (JSON und TTL) und die Fassung im Verlauf
- Pseudonymisieren-Tab zeigt die geltende Regel; Einstellungsfelder prüfen die Vorlage (Server und Formular)
- Tests: `tests/test_pseudonym_optionen.py` (26), UI-DOM (+3)

### Image

- Dockerfile: `libc6`/`libc-bin` mit Fix-Version installiert (CVE-2026-136270 HIGH, Fix 2.41-12+deb13u6; Trivy-Image-Gate). Test: `tests/test_image.py`

### W28: Darstellung anpassen (D-73)

- **Neu: Reihenfolge je Einheit.** In der Detailansicht **◀ Nach links** / **Nach rechts ▶** tauscht die Einheit mit ihrer Nachbarin; gespeichert als `layout.order` (JSON) bzw. `orgt:reihenfolge` (TTL), gilt in allen Ansichten und im PDF. Ohne Angabe bleibt die Sortierung nach Kürzel
- **Neu: Farbe je Kästchen** per Farbwahl in der Detailansicht, mit Kontrastprüfung (WCAG 2.1 AA, 4,5:1); die Schrift wird automatisch dunkel oder weiß. Gespeichert als `layout.bgColor` bzw. `orgt:hintergrundfarbe`
- **Vorschau, dann neue Version:** Änderungen erscheinen sofort in der Karte (`POST /api/documents/{uuid}/darstellung/vorschau`, speichert nichts); **Als neue Version speichern** legt ein neues Dokument im Verlauf an (`POST /api/documents/{uuid}/darstellung`, Entwurf, ab Rolle `editor`). Das Original bleibt unverändert; alle anderen Angaben der Quelldatei bleiben erhalten
- **Neu: Querbeziehungen in der Karte.** „betreut“, Dienst-, Fach- und Rechtsaufsicht als gestrichelte Linie mit eigenem Muster je Art (Baum mit Pfeil, Indented, Radial, Physik, PDF), Legende und Tooltip; Schalter **Querbeziehungen** in der Ansichtsleiste, `?rels=0` für SVG und PDF
- **Fix:** Dokumentfarben (`layout.bgColor`) erschienen in der Karte im Browser nie, weil die Karten-CSS das `fill`-Attribut überdeckte (nur das PDF zeigte sie). Jetzt per CSS-Variable je Einheit, in allen Ansichten
- **Fix:** Auf eigener Farbe blieb die Schrift in der Themenfarbe, im Dunkelmodus also hell auf hellem Kästchen; im PDF dunkel auf dunklem. Jetzt Schrift nach Kontrast (SVG und PDF)
- JSON- und TTL-Export schreiben Farbe und Reihenfolge mit
- Tests: `tests/test_darstellung.py` (35), UI-DOM (+15)

## [1.0.7] — 2026-12-06

### Python 3.14 (D-72)

- **Basis-Image** `python:3.14-slim` statt `3.12-slim` (Debian Trixie wie bisher), weiterhin per Digest gepinnt (`sha256:f57c4c23…0a604`, aus dem CI-Build aufgelöst)
- **pip aus dem Runtime-Image entfernt:** pip 26.2.2 des Basis-Images bringt eigene Kopien von msgpack 1.1.2, urllib3 2.7.0 und setuptools 70.3.0 mit (Trivy: 5 × HIGH). Mit pip fällt auch das `ensurepip`-Bündel weg (wie in fox_netmap), der Build bricht ab, falls pip bleibt. Die App läuft aus dem venv ohne pip; der Docker-Job prüft, dass im fertigen Image kein pip mehr steckt. Tests: `tests/test_image.py`
- **CI-Matrix** = gelieferte Version plus nächste: `test (3.14)` ist Pflicht, `test (3.15)` läuft als Vorwarnung mit (`continue-on-error`) und blockiert nicht; Release-Workflow auf 3.14
- `requires-python >= 3.14`, ruff `target-version = "py314"`, mypy `python_version = "3.14"`; `uv.lock` neu aufgelöst (keine Versionswechsel, nur die Einträge für 3.12/3.13 entfallen)
- ruff (UP037): 11 Typangaben ohne Anführungszeichen, unter 3.14 werden Annotationen verzögert ausgewertet (PEP 649)
- Ruleset-Vorlage `.github/rulesets/protect-main.json`: Pflicht-Check `test (3.14)` statt `test (3.12)`/`test (3.13)`

## [1.0.6] — 2026-12-04

### W27: eine Kennung = eine aktive Sitzung (D-71)

- **Neu:** Jeder erfolgreiche Login beendet alle bisherigen Sessions derselben Kennung (neuere Anmeldung gewinnt); andere Kennungen bleiben unberührt. Basic Auth für API-Clients ist unberührt
- Tests: `tests/test_login.py` (+2: alte Session derselben Kennung → 401, andere Kennung bleibt gültig)

## [1.0.5] — 2026-12-04

### W26: Physik-Ansicht überarbeitet (D-70)

- **Berechnung:** Start aus der Baumanordnung statt vom Kreis, Federlänge je Teilbaum, Kollision mit Knotenradius, schwache Kraft zur Mitte, Anbindungen (D-61) als Feder zum Ziel, lineares Auslaufen statt Einfrieren nach etwa 100 Schritten; Abstoßung über ein Raster nur in der Nähe (300 Einheiten in 0,5 s statt 4,5 s). Fläche passt sich dem Inhalt an
- **Fix:** freistehende Einheiten wurden an den Rand gedrückt und stauchten den Baum; Kreise überlappten; Beschriftung richtete sich nach der Mitte der Fläche und überlagerte sich; beim Überfahren erschien der Dokumenttitel statt der Einheit; die Karte ragte beim Öffnen nach unten hinaus
- **Beschriftung** auf der vom Elternknoten abgewandten Seite mit Kollisionsprüfung gegen Texte, Kreise und Linien, Kürzel als Ersatz; Tooltip je Einheit; Hauptorganisation in Akzentfarbe; Anbindungen gestrichelt (auch im PDF)
- **Bedienung:** Nachbarn gehen beim Ziehen federnd mit, **Anordnung zurücksetzen**, Hervorhebung der direkten Nachbarn bei Überfahren, Fokus und Auswahl, Verschieben per `Alt`+Pfeiltasten, Karte passt beim Öffnen ganz ins Fenster
- Tests: `tests/test_layout_force.py` (keine Überlappung, freistehende nah, Beschriftungen ohne Überlappung und in der Fläche, Tooltip/Akzent, Anbindung, Laufzeit, leeres Dokument), UI-DOM (federndes Ziehen, Tastatur, Nachbarn, Zurücksetzen, Einpassen). Doku: Handbuch de+en Abschnitt 20

### W25: Branding-Profile mit Kontrastprüfung (D-69)

- **Neu:** Einstellungen › **Erscheinungsbild**: Branding-Profil als JSON importieren, herunterladen (ohne Profil als Vorlage) und auf Standard zurücksetzen; Logo (SVG oder PNG) hochladen; Name in der Seitenleiste und im Fenstertitel aus dem Profil
- **Kontrastprüfung:** jede Farbe hat eine Rolle (18 je Modus) und wird beim Speichern gegen ihren Grund geprüft, Text 4,5:1, Linien und Fokus 3:1, Zweigfarben gegen den Text. Ein Profil, das eine Regel verfehlt, wird nicht übernommen; die Gründe stehen in der Prüftabelle
- **Organigramm farbig auf Wunsch:** Schalter „Organigramm am Bildschirm im Profil einfärben“ (`ORGT_BRAND_MAP`, an) und „Auch SVG- und PDF-Export einfärben“ (`ORGT_BRAND_EXPORT`, aus); Export-API `?brand=1`. Im PDF Zweigfarben, Linien und Hauptorganisation aus dem Profil
- **Schrift Open Sans** lokal (SIL OFL 1.1) als zweite Schrift für Profile; Hauptknopf und Knopfform (`rounded`/`pill`) als eigene Rollen
- Profil und Logo liegen nur im Daten-Volume (`branding/`), nie im Repo; Beispiel `examples/branding-beispiel.json`
- API: `GET/PUT/DELETE /api/branding`, `POST /api/branding/check`, `PUT/DELETE /api/branding/logo`, `GET /branding.css`, `GET /branding/logo` (beide ohne Login, für die Anmeldeseite; SVG-Logo mit `sandbox`-CSP)
- Tests: `tests/test_branding.py` (35), UI-DOM für Import, Ablehnung, Logo, Export-Links und Zurücksetzen

### W24: Physik-Layout „force“ + Drag&Drop; Treemap färbt sich (D-68)

- **Neu:** Layout **Physik** (`force`, wie fox_netmap „cose“): Fruchterman-Reingold serverseitig, deterministisch — Karte, SVG, PDF, CLI, API `?layout=force`; **Drag&Drop**: in Radial/Physik Knoten mit der Maus ziehen, Kanten folgen (Klick ohne Ziehen bleibt Auswahl)
- **Fix:** Treemap-Eltern-Kasten färbt sich bei Farbschema jetzt dezent mit (CSS-Regel fehlte); PDF analog
- Tests: `tests/test_layout_force.py` (Determinismus, Vollständigkeit, SVG/PDF/API, Drag-Markup), Treemap-Scheme-Test, UI-DOM um Physik-Option + Drag-Checks; Layout-Listen auf 6 Layouts

### W23: Treemap-Layout (D-67, Go von Kai für D-19)

- **Neu:** Layout **Treemap** (`?layout=treemap` in Karte, SVG, PDF und CLI `--layout`) — Kacheln, Fläche proportional zur Blattzahl des Teilbaums (wie Sunburst), squarified rekursiv; Eltern als Kasten mit Titelband um ihre Kinder, Blätter als Karten. Gleiche Interaktion/a11y wie der Baum (Tastatur, aria-label, Auswahl/Suche/Vergleich)
- `LAYOUTS` + CLI-`choices` um `treemap` erweitert; UI-Layout-Select + i18n de/en
- Tests: `tests/test_layout_treemap.py` (Geometrie: Kinder innen, Fläche ∝ Blattzahl, quadratische Kacheln, API/SVG/PDF, großes Beispiel); bestehende Layout-Listen (repro/pdf/api/UI-DOM) auf 5 Layouts erweitert

### W22: Export als JSON + TTL (D-66)

- **Neu:** `GET /api/documents/{uuid}/export?format=json|ttl` exportiert das geprüfte Modell als JSON oder TTL — auch für per PDF importierte Organigramme; `?pseudo=1` pseudonymisiert (Dateiname mit `-pseudonymisiert`)
- Export-Menü um **JSON**- und **TTL**-Links erweitert (de/en); v1-API um den lesenden Pfad `…/export` ergänzt (Vertrag per OpenAPI-Test gepinnt)
- Tests: `tests/test_export.py` (Round-Trip, Pseudo, 400, v1 200/405), UI-DOM

## [1.0.2] — 2026-12-03

### UI-Fixes (2026-12-03, D-65)

- **PDF-Upload:** ausgewähltes PDF wird selbst im Viewer angezeigt (`<embed>` auf `/file`), statt nur Titel über leerer Karte; Layout-Toolbar für PDFs ausgeblendet
- **Abwählen:** ✕-Button in der Dokumentleiste hebt die Auswahl auf und zeigt den Einstieg (Beispiele) wieder
- UI-DOM +3 Checks. Gate grün. Doku: D-65

## [1.0.1] — 2026-12-03

- **Fix (D-64-Nacharbeit, Kai):** `ORGT_AUTH_PASS` greift auch gegen einen bestehenden User-Store — `ensure_default_user` seedet/aktualisiert den Env-Admin im Store (wie fox_netmap); nach dem ersten Start mit Zufallspasswort zieht ein geaendertes Env-Passwort jetzt trotzdem. Regressionstest `tests/test_login.py::test_env_pass_ueberschreibt_bestehenden_store`
- **CI:** `npm ci` im Gate mit Fetch-Retries gegen Registry-Timeouts (EIDLETIMEOUT)

## [1.0.0] — 2026-12-03 — erstes Release (Kai)

- **Login-Pflicht** auf der Webseite wie fox_netmap (D-64): Session-Cookie über Login-Seite (`/login`, `/api/login`), Basic Auth bleibt für API-Clients; ohne Anmeldung Seite → 303 `/login`, API → 401. Erster Start ohne User-Store legt `admin` an (ORGT_AUTH_PASS oder Zufallspasswort in `initial-admin-password.txt`, 0600). `ORGT_AUTH_ENABLED` default jetzt `true`
- **API v1 erste schreibende Endpunkte** (D-64): `POST /api/v1/documents` (Upload) und `POST /api/v1/documents/{uuid}/pseudonymize` — einzeln freigegeben, Rolle editor nötig; Vertrag per OpenAPI-Test gepinnt
- **Logo als Browser-Tab-Icon** (`<link rel="icon" href="/static/logo.svg">`, favicon.svg = logo.svg)
- Alle bisherigen Unreleased-Einträge (D-48 … D-63: W13–W21, Design „Ruhige Werkbank“, Bedienung, Organisationsmodell) sind in diesem Release enthalten

### Design „Ruhige Werkbank“, Welle 2: Karten, Bericht, Prüfschritt (2026-12-03, W21, D-63)

- **Karten in der SVG-Karte:** Kopfzeile mit Kürzel-Chip und Typ (klein, Großbuchstaben), Name darunter, linksbündig; Rundung 12, feiner Rand und leichter Schatten. Hauptorganisation in Akzentfarbe. Ein Farbschema färbt den Chip (ohne Kürzel einen Punkt), nicht mehr die ganze Karte; Dokumentfarben füllen weiter die Karte
- **Auswahl** mit Akzentrand und weichem Ring; Linien mit mindestens 3:1 Kontrast (WCAG 1.4.11), daher etwas kräftiger als im Entwurf
- **Kartenbreite** rechnet die Kopfzeile ein, damit der Typ nicht unnötig gekürzt wird (nur Bildschirm-Karte; PDF-Druck unverändert)
- **Bericht:** Untertitel mit Organigramm und Version, fünf Kennzahl-Kacheln, Befunde nach Warnungen und Hinweisen gruppiert mit Filter, Kürzel je Befund (`unit_code` im Report), „Einheiten je Ebene“ als Balken, volle Kennzahlentabelle zum Aufklappen
- **Prüfschritt:** Fortschrittsbalken (`role="progressbar"`), eine Karte je Einheit mit sichtbar beschrifteten Feldern, **Ausschließen** / **Wieder aufnehmen** und **Bestätigen** (Umschalter mit `aria-pressed`, Fokus bleibt), „Nur unsichere zeigen“ vorgewählt, feste Fußleiste mit offenem Stand und Speichern
- **Fix:** `Esc` schließt das Detail-Panel auch, wenn der Fokus auf der gewählten Einheit in der Karte liegt (Regressionstest im UI-Check)
- Alte Fußzeile entfernt (doppelte Angabe zur Seitenleiste; ließ am Seitenende die Seitenleiste mitrutschen)
- Tests: `tests/test_karten_stil.py` (22), `tests/test_report.py` (Kürzel), UI-DOM für Bericht und Prüfschritt. Doku: Handbuch Abschnitte 9, 16, 18 de+en, bebildertes Handbuch mit neuen Bildern, Architektur

### Design „Ruhige Werkbank“, Welle 1: App-Hülle (2026-12-03, W20, D-62)

- **Seitenleiste** mit drei Gruppen (Ansehen, Erstellen, Verwalten) statt der Tab-Reihe; unten Hinweis „Daten bleiben lokal“ und Schalter **Hell / Dunkel**
- **Kopfzeile:** aktuelles Organigramm mit Status, **+ Hochladen**, Suche mit Kürzel `Strg`+`K` (macOS `⌘`+`K`, Beschriftung passend zum System, greift nicht in Eingabefeldern) und Menü **Exportieren** (Papierformat, PDF/A, SVG)
- **Karte** über die ganze Fläche, **schwebende Ansichtsleiste** (Layout, Farbschema, Zoom) unten mittig; das **Detail-Panel** erscheint nur bei Auswahl und schließt mit × oder `Esc`
- **Dateien überall ablegen:** Ziehen ins Fenster zeigt „Zum Hochladen loslassen“
- **Grundwerte** für Farbe hell/dunkel neu, Schrift **Inter** lokal eingebettet (SIL OFL 1.1, keine Fremd-Server); Bewegung 150–200 ms, bei „Bewegung reduzieren“ nur Überblendung
- Tests: `tests/test_ui_tokens.py` (Kontrast aller Text- und Fokusfarben in beiden Themes, Schrift lokal), UI-DOM für Navigation, Kürzel, Export-Menü und Detail-Panel. Doku: Handbuch Abschnitte 1, 3, 4, 5 und neu 18 de+en, Architektur, Sicherheit, THIRD_PARTY

### Anbindung freistehender Einheiten (2026-12-03, W19, D-61)

- **Neue Beziehungsart `angebunden`** (JSON `relations`, TTL-Prädikat `angebunden`): eine freistehende Einheit, etwa eine Parlamentarische Staatssekretärin, ein Gremium oder Beauftragte, steht im Baum seitlich neben ihrem Ziel und ist mit ihm durch eine Linie verbunden, wie ein Stab (D-30)
- **Keine Unterstellung:** Die Einheit bleibt Wurzel; Bericht, Kennzahlen und Ebenen ändern sich nicht. Angebundene Einheiten stehen direkt am Ziel, Stäbe weiter außen
- Gilt nur für Wurzeln ohne Untereinheiten, nicht für die Hauptorganisation und nicht als Kette; sonst Hinweis „Anbindung nicht gezeichnet“ im Bericht
- **Prüfschritt:** neue Spalte „Angebunden an“, wählbar für Einheiten ohne übergeordnete Einheit; der Server prüft Ziel und Regeln beim Speichern
- **PDF:** angebundene Einheiten bleiben auf der Seite ihres Ziels; Seiten-Unterdokumente tragen jetzt auch ihre Beziehungen
- Tests: `tests/test_anbindung.py` (7), UI-DOM erweitert. Doku: Handbuch Abschnitte 15 und 16 de+en, Organisationsmodell, Architektur, Anforderungen

### PDF-Import für Bundes-Organigramme und Zusatzinformationen (2026-12-03, W18, D-60)

- **Bundesschema im Kasten:** Kopf fett (Kürzel oder Typwort), Name normal, Person fett mit Amtsbezeichnung. Der Typ kommt aus dem Kopfwort oder dem Kürzel („S 1“ = Referat, „SB I“ = Unterabteilung), „Stabstelle“ (mit einem s) wird zur Stabsstelle und steht damit wieder seitlich neben ihrer Einheit
- **Personen** nur aus festen Stellen: fette Zeile mit Amtsbezeichnung, mehrere Personen in einer Zeile getrennt, „N.N.“ als unbesetzter Posten, Zusatzfunktion unter der Person als eigener Posten
- **Leitungskästen:** Titel, Person, „Pers. Ref.“ und Zuständigkeit „(Abteilungen …)“; beim Staatssekretär hängen die genannten Abteilungen sicher unter ihm, bei Parlamentarischen Staatssekretären nur als Bemerkung
- **Unsichtbare Textebene** (Darstellungsmodus 3, Office-Export) wird ignoriert: keine Dubletten mehr in den Posten
- **Gestrichelte Linie** quer durch einen Kasten trennt zwei Einheiten; **Ständige Vertretung der Abteilungsleitung** wird Posten der Abteilung statt eigener Einheit
- **Silbentrennung** zusammengesetzt, **„Stand: TT.MM.JJJJ“** als Version, **Fußnote mit Stern** als Bemerkung am Posten
- **Zusatzinformationen:** freier Text zu Beauftragten, Personalrat, Gleichstellung, Datenschutz und Ähnlichem erscheint im Prüfschritt als eigene, unsichere Zeile mit Hinweis „Zusatzinformation“; Einträge werden Posten mit Rolle und Person
- Prüftabelle zeigt Posten mit Person, Status und Bemerkung; Speichern übernimmt sie (Status nur besetzt, unbesetzt, vertreten)
- Leeres Strichmuster („[] 0 d“) gilt nicht mehr als gestrichelt
- Gemessen am öffentlichen BMDS-Organigramm (nur lokal): vorher 17 von 82 Typen, 299 Posten davon 79 Dubletten; jetzt 84 Einheiten mit Typ bis auf 2, 102 Posten mit 100 Personen, 11 unsicher (oberste Ebene ohne Linien und die 3 Zusatzblöcke)
- Tests: `tests/test_pdfimport_bund.py` (10, nachgebautes PDF mit erfundenen Namen), UI-DOM erweitert. Doku: Handbuch Abschnitt 16 de+en, Sicherheit, Architektur, Anforderungen

### W15: Assistent „Daten → Orga“ im Tab „Erstellen“ (2026-12-02, D-59)

- **Zweiter Einstieg im Tab „Erstellen“** (D-57): Umschalter „Aus PDF“ / „Mit dem Assistenten“
- **Fünf Schritte:** Organisation (Name, Träger, je nach Träger Behördenstufe, Bundesland, Gemeindeschlüssel oder Rechtsform), Ebenen, Einheiten als Baum, Posten und Kontakt, Prüfen und speichern
- **Vorschläge aus dem Organisationsmodell:** Ebenen, Bezeichnungen und Leitungsrollen je Träger (Bund/Land, Kommune, mittelbar); „+ Untereinheit“ wählt den Typ der nächsten Ebene vor; Ebenen-Label für Synonyme (Fachbereich = Amt); Unterabteilung zunächst abgewählt
- **Prüfung je Schritt:** Pflichtfelder im Browser, danach der Server (kontrollierte Werte, eindeutige Schlüssel und Kürzel, Eltern, Zyklen, Längen); Fehler oben gesammelt, Fokus ins Feld. Im letzten Schritt Hinweise aus dem Konsistenz-Bericht und eine SVG-Vorschau
- **Speichern** als JSON oder TTL in den Verlauf (Entwurf), danach öffnet sich die Karte. Nichts wird ergänzt, Personen nur, wenn eingetragen; keine Ablage im Browser
- **Writer:** schreibt jetzt auch Personen, Kontakt, Anschrift und den Gemeindeschlüssel (JSON und TTL), Round-Trip getestet
- API: `GET /api/create/vorlagen`, `POST /api/create/check`, `POST /api/create/save` (ab Rolle editor; Body-Größe vor dem Parsen geprüft)
- Barrierefreiheit: Schrittliste mit `aria-current="step"`, Fehlerkasten `role="alert"`, `aria-invalid`, Beschriftungen per `aria-labelledby` aus dem Namensfeld, Vorschau ohne Tabstopps; Animation nur ohne `prefers-reduced-motion`
- E-Mail-Prüfung ohne Regex (linear, CodeQL `py/polynomial-redos`)
- Tests: `tests/test_wizard.py` (10), UI-DOM +16. Doku: Handbuch Abschnitt 17 de+en, Sicherheit, Architektur, Anforderungen, Organisationsmodell, README

### W13: Organigramm aus PDF auslesen, Tab „Erstellen“ (2026-12-02, D-58)

- **Neuer Tab „Erstellen“** (D-57) mit dem Einstieg „Aus PDF“; zusätzlich nach dem Upload eines PDFs „Organigramm aus diesem PDF auslesen“ und die Aktion „Auslesen“ in jeder PDF-Zeile des Verlaufs
- **Auslesen:** PDFs aus fox_orgtool liefern die eingebettete Quelldatei unverändert. Fremde PDFs über das Layout: Text je Kasten ergibt Name, Typ, Kürzel und Posten; die Hierarchie kommt aus Kürzeln („DS I 5“ unter „DS I“), dann aus den Verbindungslinien, zuletzt aus der Lage. Umbrochene Namen werden zusammengesetzt, gestapelte Listen richtig zugeordnet
- **Prüfschritt:** Tabelle mit Sicherheit und Grund je Einheit, Korrektur von Name, Typ, Kürzel und übergeordneter Einheit, Ausschließen von Zeilen. Unsichere Einheiten werden einzeln bestätigt (kein Sammel-Knopf); der Server lehnt Unbestätigtes, ausgeschlossene Eltern und Zyklen ab
- **Speichern** als JSON oder TTL über den neuen Writer (`app/writer.py`), der sich verlustfrei wieder einliest; das Ergebnis liegt als Entwurf im Verlauf
- Am gerenderten Beispiel (84 Einheiten, ohne Quelle): 78 Zuordnungen richtig, keine falsche als „sicher“ markiert
- API: `POST /api/import/pdf/{uuid}/analyse`, `POST /api/import/pdf/{uuid}/save` (ab Rolle editor). Grenzen: 20 Seiten, 2000 Einheiten
- **Härtung:** neue Dateien liegen als `uploads/<uuid><endung>`, der Originalname von außen fließt nicht mehr in den Pfad (er steht nur in der Datenbank, ältere Einträge bleiben lesbar); der Name eingebetteter Quellen stammt aus dem PDF (CodeQL `py/path-injection`). Regressionstest `tests/test_storage_paths.py`
- Neue Abhängigkeit: `pdfminer.six` (MIT; zieht `cryptography` für verschlüsselte PDFs nach)
- Tests: `tests/test_pdfimport.py` (17), UI-DOM +12. Doku: Handbuch Abschnitt 16 de+en, Sicherheit, Architektur, Anforderungen, Organisationsmodell, README

### Doku: Tab „Erstellen“ für W13/W15 festgelegt, Test-Store entfernt (2026-12-02, D-57)

- W13 (Organigramm aus PDF) und W15 (Assistent) bekommen einen gemeinsamen Menüpunkt „Erstellen“ mit Pflicht-Prüfschritt; Konzept in D-57 und `docs/01-anforderungen.md`, Umsetzung erst mit W13
- Der frühere Test-Store für Runtipi ist entfallen: Apps gehen direkt nach `foxhole` (D-12, Betrieb, Übergabe, Stand angepasst)
- `STAND.md`: W14 als erledigt geführt (stand noch unter Backlog)

### Bedienung Teil 2: aktuelles Organigramm für alle Tabs, Karte nach oben (2026-12-02, D-56)

- **Aktuelles Organigramm** als eine Leiste oben für alle Tabs (Karte, Bericht, Editor, Pseudonymisieren, Freigabe, „Neu“ im Vergleich); ersetzt die Schnellauswahl und die fünf Auswahlfelder je Tab. Inhalt wie die Schnellauswahl (D-53): freigegebene Stände zuerst, jeder Eintrag mit ID, daneben der Status
- **Fix:** beim Aufruf blieb die Karte leer, obwohl Organigramme im Verlauf lagen. Jetzt öffnet sich das Organigramm aus dem Link, sonst das zuletzt angesehene, sonst der neueste freigegebene Stand
- **Karte nach oben:** Upload schrumpft auf eine Zeile, sobald es Organigramme gibt; Überschrift und Kartentitel nur noch für Screenreader (stehen in der Leiste). Bei 1366 px beginnt die Karte bei 432 statt rund 650 px, bei 1920 px bei 339; Optionen ab 1500 px in einer Zeile, Export ab 900 px einzeilig
- **Verdeckte Kartenteile** zeigt ein Schatten am Rand und ein Satz, wo es weitergeht. Neu: Verschieben mit den Pfeiltasten (vorher nur mit der Maus, WCAG 2.1.1)
- **Pseudonymisieren** in drei Schritten (wählen, ansehen, exportieren); „In den Verlauf laden und ansehen“ zeigt die neue Fassung gleich in der Karte
- **Beispiel ansehen** bei leerem Verlauf: pseudonymes Bundesministerium oder Beispielstadt (`POST /api/examples/{bund|kommune}`, ab Rolle editor). Die beiden Beispieldateien kommen dafür ins Image (`Dockerfile`, `.dockerignore`)
- Editor lädt beim Tabwechsel nur neu, wenn ein anderes Organigramm aktuell ist (ungespeicherte Änderungen bleiben)
- Tests: `tests/test_bedienung.py` (Beispiele, Pfade, Image), UI-DOM +11 (Start, Leiste, leerer Verlauf, Beispiel, Schritte, Kartenhinweis)

### Bedienung: schnelle Verbesserungen aus der Nutzersicht (2026-12-02, D-55)

- **Fix:** gesperrte Knöpfe sind jetzt als gesperrt erkennbar (blass, Cursor „nicht erlaubt“). Vorher sah ein gesperrtes „Freigeben“ aus wie der aktive Hauptknopf
- Freigabestatus als Spalte im Verlauf und als Kennzeichen neben dem Kartentitel
- Upload: kein separater „Hochladen“-Knopf mehr (der Upload startet beim Auswählen), deutscher Dateiknopf „Dateien auswählen“ statt des Browser-Knopfs „Choose Files“
- Kennzahlen: Ebene und Typ eindeutig benannt („Einheiten auf Ebene Abteilung“ vs. „Einheiten vom Typ Abteilung“); Einheiten unterhalb des Referats heißen „unter Referat“ statt „Ebene 5“. CSV entsprechend
- Versionsvergleich: vorbelegt mit dem angesehenen Organigramm und seinem vorigen Stand; mit nur einem Stand gesperrt und mit Hinweis
- Texte: Erklärtext im Bericht auf die heutigen Prüfungen gebracht; einheitlich „Verlauf“ statt „History/Historie“; Fachjargon (Variablennamen, „serverseitig“, „Repo“) aus den Hinweisen entfernt
- Tests: `tests/test_ui_styles.py` (vorher rot), `tests/test_metrics.py` (vorher rot), UI-DOM +8

### Organisationsmodell Teil 2: Träger, Ebenen je Träger, Aufsicht, Positionsfelder + Arbeitsprotokoll: laufende Nummern erst vor dem Push (2026-12-02, D-54, W17)

- **Neue optionale Felder** in JSON und TTL (`docs/08-organisationsmodell.md` Abschnitt 11): Träger, Behördenstufe, Bundesland, AGS, Rechtsform, Ebenen-Label, KGSt-Kennziffer, Vertretung, Bemerkung und Relationen (betreut, Dienst-, Rechts-, Fachaufsicht; Aufsicht auch nach außen). Beispiel `examples/kommune-beispiel.json`
- **Kommune:** Verwaltungsspitze → Dezernat → Amt/Fachbereich → Fachdienst/Abteilung/Sachgebiet in Baum, Farbschema „Ebenen“ und Kennzahlen. Fix: eine kommunale Abteilung stand auf der Ebene des Amts darüber
- **TTL:** `org:hasUnit` wird ausgewertet (vorher ignoriert, die Einheit stand als eigene Wurzel); Widerspruch zu `org:unitOf` wird gemeldet. Fix: Einheiten in einem `org:unitOf`-Zyklus verschwanden aus dem Dokument, jetzt stehen sie als Wurzel mit Warnung
- „betreut“ wird aus dem Namen einer Leitungsfunktion abgeleitet und als abgeleitet markiert; ein Statustext wie „Stellvertretung“ wird zusätzlich als Bemerkung geführt
- **Bericht:** neue Prüfungen `doppelte_id`, `zyklus`, `ttl_widerspruch`, `relation_unbekannt`, `relation_art`, `betreut_abgeleitet`, `angabe_unbekannt`, `traeger_unklar`, `status_als_bemerkung`, `kuerzel_abweichung`, `person_mehrfach`; GGO-Hinweise nur bei oberster Bundesbehörde
- Detail-Panel zeigt die neuen Angaben und die Beziehungen der Einheit; Suche findet Vertretung/Bemerkung; Versionsvergleich meldet einen Wechsel der Vertretung
- **Datenschutz:** die Vertretung wird beim Pseudonymisieren wie ein Personenname ersetzt
- Tests: `tests/test_organisationsmodell_w17.py` (23, drei Regressionstests vorher rot), UI-DOM +4. Doku: D-54, Handbuch Abschnitt 15 de+en, 08-organisationsmodell, Anforderungen, STAND
- `UEBERGABE.md` 9.7 und `CLAUDE.md`: D-, W- und Review-Nummern erst direkt vor dem Push vergeben, bis dahin ein Platzhalter (9.7); bei Kollision nummeriert der spätere PR um, Abschnitte werden nie zusammengeführt
- Guard in `tests/test_docs.py`: D-Nummern eindeutig, neueste zuletzt, kein übrig gebliebener Platzhalter (hätte die doppelte D-48 aus #53/#54 im Gate gestoppt)

### Organisationsmodell der Verwaltung als Vorgabe (2026-12-02, D-52, W16)

- Neue Vorgabe `docs/08-organisationsmodell.md` (Kais Regelwerk, ergänzt um nachgeprüfte GGO-Stellen). Bisher nur an den öffentlichen BMDS-Daten erprobt
- `app/orgmodell.py`: Kategorie je Einheit nach Abschnitt 6.2 (Linie, Stab, Leitungsfunktion, Arbeits-/Projektgruppe, Sonderaufgabe, Gremium, Beauftragte, Mitbestimmung, Sonstige), aus dem Typ abgeleitet; der Typ selbst bleibt unverändert
- Bericht: neue Hinweise `typ_unbekannt`, `typ_varianten`, `ggo_abteilung`, `ggo_unterabteilung` (unter 5 Referaten, nur Bund) und Zählung `by_kategorie`; `doppelte_leitung` ist jetzt ein Hinweis statt einer Warnung
- Fix: „Referat ohne Leitung“ traf über den Teilstring „referat“ auch die Referatsgruppe
- Tests: `tests/test_orgmodell.py` (Regressionstest Referatsgruppe vorher rot). Doku: Handbuch de+en, Anforderungen W16/W17, README

### UI: Schnellauswahl, Datei-IDs und gerahmtes oberes Menü (2026-12-02, D-53)

- **Schnellauswahl** neben dem Upload: letzter freigegebener Stand (Badge) + 2 neueste Historie-Einträge als Buttons mit Name, Datum, Format und `#ID`; Klick lädt die Karte
- **IDs** (UUID-Kurzform) als erste Spalte der Historie und in allen Dokument-Selects (Bericht, Vergleich, Pseudonymisieren, Freigabe)
- **Oberes Menü** (Optionen-Toolbar) mit Umrandung und Beschriftung „Optionen“; Zoom-Gruppe mit Label wie die übrigen Gruppen
- **Tab-Menü im Header** (Organigramm, Bericht, …) ebenfalls mit Umrandung und Beschriftung „Menü“ (`tabs-frame`)
- **Zahnrad-Button im Header entfernt** (Kai: zwei Einstellungen-Buttons) — einziger Einstieg ist der Nav-Tab „Einstellungen" (öffnet das Seiten-Panel)
- **Bericht-Tab:** Kennzahlen-Box bleibt beim Wechsel des ausgewählten Stands sichtbar (keine Layout-Sprünge mehr; bei fehlenden Metriken Hinweiszeile)
- UI-DOM-Checks erweitert. Gate grün. Doku: D-53, Handbuch 02/2 de+en, STAND

### UI: Einstellungen + Optionen wie fox_netmap sichtbar (2026-12-02, D-51)

- Zahnrad-Button (`#btn-settings`) im Header öffnet die Einstellungen als Seiten-Panel (Overlay, Vorbild fox_netmap `aside#detail`); Hauptansicht bleibt sichtbar, ✕ schließt das Panel — der Nav-Tab tut dasselbe
- Optionen-Toolbar (Layout, Farbschema, Suche, Zoom, Export) ist immer sichtbar — nicht mehr erst nach dem Upload im `#viewer`; ohne geladenes Dokument deaktiviert, danach aktiv
- UI-DOM-Checks +6. Gate grün. Doku: D-51, STAND

### W14: PDF-Upload wird barrierefrei remediiert (2026-12-02, D-50)

- **Upload:** `.pdf`-Dateien werden akzeptiert (`detect_format` erkennt `%PDF-`/`.pdf`); `parse_document` liefert ein Dokument mit `source_format="pdf"` (Titel aus den PDF-Metadaten, sonst Dateiname). Organigramm-Parsing von PDFs bleibt W13 (UC 9)
- **Remediation** (`app/pdfua.py::remediate_pdf`, beim Upload in `app/api.py`): Dokumenttitel (DocInfo `/Title` + XMP `dc:title`), Sprache (`/Lang` + `dc:language`, Default `de`, vorhandene Sprache gewinnt), `MarkInfo/Marked=true`, `StructTreeRoot` (minimal, falls fehlend), Lesereihenfolge `/Tabs /S` je Seite. Die **remediierte Fassung** wird gespeichert; die Upload-Antwort enthält den Prüfbericht (`pdfua`: title/lang/marked/struct_tree/tabs/pages)
- `GET /api/documents/{uuid}/file` liefert PDFs als `application/pdf`; Datei-Select in der UI akzeptiert `.pdf`; ungültige/verschlüsselte PDFs → sanitizierte Fehlermeldung (kein Dateiinhalt im Client). Pseudonymisieren von PDFs liefert 409 (erst nach W13)
- Tests: `tests/test_pdfua.py` (8). Gate grün. Doku: D-50, 01-anforderungen W14, Handbuch 02/12 de+en, STAND

### Aktueller Stand bleibt, der Rest fällt automatisch raus (2026-12-02, D-48)

- Auto-Löschung (Aufbewahrungsfrist `retention_days` und Obergrenze `max_documents`): Je Organigramm (gleicher Titel, ohne Groß/Klein- und Leerraum-Unterschiede) bleibt der **neueste freigegebene** Stand erhalten, auch über die Frist hinaus. Ältere freigegebene Stände, Entwürfe und Stände in Prüfung fallen wie bisher automatisch raus. Löst D-42 („freigegeben ist kein Löschschutz“) ab
- Die Obergrenze gilt nur für die übrigen Stände, geschützte zählen nicht mit (sonst würde ein neuer Upload sofort wieder gelöscht, sobald so viele Organigramme geschützt sind wie die Obergrenze erlaubt). In der Historie steht beim geschützten Stand „bleibt (aktueller Stand)“ statt eines Löschdatums (`expires_at: null`)
- Vorschau (`PATCH /api/settings?dry_run=1` → `would_delete`) und Löschung nutzen dieselbe Funktion (`_doomed` in `app/api.py`); die Rückfrage in den Einstellungen nennt die Ausnahme
- `expires_at` in `GET /documents` (v0 und v1) ist beim geschützten Stand `null`. `ORGT_MAX_DOCUMENTS` per Umgebung braucht jetzt mindestens 1 wie im Einstellungen-Tab (mit 0 wurde jeder Upload sofort gelöscht)
- Tests: `tests/test_aktueller_stand.py` (Cap, Retention, je Organigramm, ohne Freigabe kein Schutz, Vorschau = Löschung; vor der Änderung 4 von 5 rot), `tests/test_nacharbeit_w10.py` an D-48 angepasst. Doku: Handbuch 02/07 de+en, Betrieb, Datenschutz

### Nacharbeit Review-Runde 11 zu W12 — DSGVO-Hygiene Pseudonym-Mappings (2026-12-02, D-49)

- **Verwaiste Mappings entfernt:** beim Start und im Cleanup werden `pseudonym/<uuid>.json`-Dateien gelöscht, deren UUID nicht mehr in der Dokument-Tabelle steht (`cleanup_orphan_mappings` in `app/pseudonym.py`, aufgerufen in `web.py`-Lifespan und `cleanup_storage_conn`) — Dokumente, die vor W12 gelöscht wurden, hinterließen sonst Re-Identifikations-Mappings (D-45)
- **Rechte repariert:** `pseudonym/` auf `0o700`, vorhandene Mapping-Dateien auf `0o600` (`repair_mapping_permissions`, ebenfalls Start + Cleanup)
- **Atomar + direkt 0o600:** `save_mapping` schreibt per `os.open(..., 0o600)` in eine tmp-Datei und `os.replace` (wie `users.json`) — nie Umask-Rechte, kein halbes JSON bei Absturz
- Tests: `tests/test_nacharbeit_r11.py` (3, zuerst rot: Orphan-Entfernung beim Start, Rechte-Reparatur, atomar/600). Gate grün. Doku: D-49, CHANGELOG, STAND

## [0.4.2] — 2026-12-01

Release nach der Produktionsreife-Kampagne (W0–W12, Review-Runden R2–R10 erledigt, Release-Blocker D-40 behoben und bestätigt). Highlights: Suche & Erreichbarkeit, Kennzahlen, PDF/A-3b + gehärtete Pseudonymisierung, versionierte read-only API v1, Freigabeprozess mit Rollen, Laufzeit-Einstellungen, DSGVO-Mapping-Löschung, reproduzierbare SVG, bebildertes Handbuch.

### W12: Pseudonymisierungs-Prozess festgelegt (D-45) + DSGVO-Fix Mapping-Löschung (2026-12-01)

- **Prozess (Kai, D-45):** `editor` darf pseudonymisieren (kein Vier-Augen-Schritt — seit W9 keine Klarnamen mehr in pseudonymisierten Exporten); Mapping **pro Dokument**; externe Nutzung via v1 bleibt Backlog (D-40)
- **DSGVO:** Pseudonym-Mapping wird mit dem Dokument gelöscht — manuell (`DELETE /api/documents/{uuid}`) und bei Auto-Löschung (`cleanup_storage_conn`); `pseudonym/`-Verzeichnis `chmod 700`, Mapping-Datei `chmod 600` (`delete_mapping` in `app/pseudonym.py`)
- Tests: `tests/test_nacharbeit_w12.py` (3, zuerst rot: Mapping-Löschung manuell + Auto-Loeschung, chmod 700/600). Gate grün. Doku: D-45, 04-datenschutz, Handbuch de/en §12, CHANGELOG, STAND

### Logo (2026-12-01)

- Neues Logo „Fuchskopf mit Organigramm“ (Kai: Variante B aus den Logo-Entwürfen): `app/static/logo.svg`, in der Kopfzeile vor dem Namen (dekorativ, `alt=""`), im README; `favicon.svg` ersetzt das bisherige blaue Organigramm-Symbol, dazu `apple-touch-icon.png` (180 px). SVGs mit `role="img"` und `<title>`, ohne Skripte oder externe Verweise. Siehe D-44
- Tests: `tests/test_logo.py` (vor der Änderung rot)

### W11: Nacharbeit Review R10 + Handbuch-Parität auf Nummern (2026-12-01, D-43)

- **R10/1 reproduzierbare SVG-Ausgabe:** `app/layout.py` — `for parent in sorted(cols)` (Set-Iteration war PYTHONHASHSEED-abhängig); Regressionstest `tests/test_repro.py` rendert alle 4 Layouts in Subprozessen mit `PYTHONHASHSEED=1/2` und fordert byte-gleiche SVGs. Screenshots neu generiert (`organigramm-baum.svg` byte-geändert, `organigramm-radial.svg` ergänzt)
- **R10/2 Handbuch 07 de/en:** §3 Radial-Bild + „vier Ansichten“; §5/§7: mit `?pseudo=1` bettet das PDF/A nur die pseudonymisierte Quelle ein (W9/D-41); §9: dry_run-Rückfrage, `freigegeben` kein Löschschutz (D-42), Limits 64 MB/20 Dateien; §10: curl-Hinweis `-u user:pass` bei Auth, v1 nur lesend (D-42)
- **Parität auf Nummern (Kai, D-43):** in allen Handbuch-Paaren (02, 07) de/en gleiche Abschnitts-Nummern (`## 1.` …), en-Überschriften auf Englisch übersetzt; `tests/test_docs.py` prüft Nummern-Parität + dass die en-Überschriften übersetzt sind
- Gate grün (inkl. neuem Repro-Test), Doku: CHANGELOG, D-43, STAND, review R10 erledigt, ARCHIV

### W10: Nacharbeit Review R4 + R7 + R9 (2026-12-01, D-42)

- **R4 (Metriken):** `app/metrics.py` — Referate/Abteilungen exakt nach D-30-Typ via `colors.type_rank` (Referatsgruppe/Stabsreferat zählen nicht als Referat); „pro Ebene" über `colors.rank_map()` mit Ebenennamen (Leitung/Staatssekretär\*innen/Abteilung/UAL-RG/Referat), Tiefe/Breite bleiben Baum-Kennzahlen; CSV-Button ehrlich „CSV (für Excel)“ (i18n de/en). Fixture `tests/fixtures/metriken.json`
- **R7 (D-40, v1 nur lesend):** `app/api_v1.py` registriert nicht mehr den v0-Router, sondern eine explizite GET-Allowlist (`V1_READONLY_PATHS`: health, meta, documents, …/svg, …/pdf, …/file, …/report, …/metrics, …/metrics.csv, …/search, …/reachability, compare); Schreibzugriffe → 404/405 (auch `/settings`, `/users`, `/…/status`, `/…/pseudonymize`). Vertragstest pinnt die exakte Pfadmenge; Docstring + D-35 korrigiert; v0 unverändert
- **R9 (Settings):** `PATCH /api/settings?dry_run=1` → `would_delete` (Vorschau ohne Seiteneffekt); Auto-Löschung (Retention/Cap) läuft nicht mehr bei jedem `GET /documents`, sondern nur bei Upload und Start (`cleanup_storage_conn` in web.py) — gesenkte Limits löschen nichts ohne Bestätigung; UI fragt mit der Zahl nach (confirm). `freigegeben` ist **kein** Löschschutz (Kai, D-42). Limits gedeckelt: `max_upload_mb` max 64, `max_files_per_request` max 20 (mem_limit 512m, Datei wird voll gelesen). D-38 ergänzt: GET /settings ohne Rollen-Check (nur non-secret), 422-statt-ignorieren ist bewusste Abweichung zu fox_netmap
- Tests: `tests/test_nacharbeit_w10.py` (6, zuerst rot) + Anpassungen test_metrics/test_api_v1/test_settings/test_freigabe; UI-DOM +3 (dry_run vor PATCH, Abbruch ohne confirm, Ebenenname, CSV-Label). Gate grün. Doku: Handbuch de/en §6/§9/§14, 05-betrieb, .env.example, README de/en, CHANGELOG, D-42, STAND, review R4/R7/R9 erledigt, ARCHIV

### W9: Nacharbeit Review R5 + R8 — Release-Blocker behoben (2026-12-01, D-40/D-41)

- **R5/1 (kritisch, Datenschutz):** `GET /pdf?pseudo=1` bettet nicht mehr die Original-Quelldatei ein, sondern nur die pseudonymisierte Kopie (`_pseudo_raw` in `app/api.py`, Attachment-Name `<name>-pseudonymisiert.<ext>`); Regressionstest öffnet das PDF per pikepdf und prüft das Attachment. `/file?pseudo=1` nutzt denselben Pfad
- **R5/2–4:** `app/pseudonym.py` — Ersetzung längste Namen zuerst (keine Reste wie „Person 1-Lang“), Namens-Slugs inklusive (E-Mail `erika.beispiel@…` → `person-1@…`, URI-Slugs), Namen werden in allen JSON-Stringwerten ersetzt; TTL/RDF graph-basiert per rdflib (Personen-Labels → Pseudonym, Personen-URIs → `example.org/pseudo/...`); Person-N-Nummerierung pro Dokument stabil über sha256-Reihenfolge (nicht alphabetisch)
- **R8/1+2 (Aussperren):** `POST /api/users` lehnt ab (409), wenn der Store danach keinen admin mehr enthält — erster Store-User ohne Admin sperrt den Env-Admin nicht mehr aus, letzter Admin kann sich nicht selbst herabstufen (wie beim Löschen)
- **R8/3+Hinweise:** unbekannte Rolle fail-closed (`RANK.get(role, 0)` statt 3); `require_role` steht wieder nach dem Docstring (`/api/check`, `/api/format`); `users.json` wird mit `chmod 600` geschrieben; Dummy-PBKDF2 bei unbekanntem User (keine User-Enumeration per Antwortzeit)
- Tests: `tests/test_nacharbeit_w9.py` (9, zuerst rot: PDF-Attachment, längste Namen zuerst, E-Mail-Slug, TTL-Graph, sha256-Nummerierung, 409×2, fail-closed, chmod 600). Gate grün. Doku: Handbuch de/en §12, 04-datenschutz, CHANGELOG, D-41, STAND, review R5/R8 → erledigt, ARCHIV

### Bebildertes Benutzerhandbuch mit Beispielen (2026-12-01, D-39)

- Neues Doku-Paar `docs/07-benutzerhandbuch-bilder.md` / `.en.md` (identische `##`-Überschriften, per `tests/test_docs.py` gepinnt): bebilderte Führung durch alle Tabs — Schnellstart mit `examples/`, Oberfläche, Layouts, Suche, Export, Bericht/Kennzahlen, PDF/A & Pseudonymisieren, Freigabeprozess, Einstellungen, API/CLI-Beispiele, Barrierefreiheit
- Bilder als SVG unter `docs/screenshots/` (gitignore-Ausnahme, D-39): `organigramm-baum/indented/sunburst.svg` (echte Exporte des Beispieldokuments via CLI) + handgezeichnetes `freigabeprozess.svg` (Status-Flow mit Rollen, `title`/`desc` für BITV). Alle Bilder mit Alt-Text; ausschließlich `example.org`-Beispieldaten (Guard `tests/test_no_real_data.py`)
- Querverweise: README de/en Doku-Index, Handbuch de/en §-Einleitung. Doku: CHANGELOG, D-39, STAND, review Runde 10

### Einstellungen-Tab wie fox_netmap: Laufzeit-Einstellungen via GET/PATCH /api/settings (2026-12-01, D-38)

- **Zentrales Schema** `app/settings_schema.py` (Vorbild fox*netmap): jedes `ORGT*_`-Feld mit Typ/Grenzen/Choices + Flags `exposed`/`patchable`. Container-Betrieb (`data*dir`, `host`, `port`, `auth*_`, `forwarded_allow_ips`) ist `exposed=False, patchable=False` und bleibt reine Umgebungsvariable — Kai: alles, was nicht fuer den Container-Betrieb gebraucht wird, liegt im Einstellungen-Tab
- **Laufzeit-Einstellungen** (`lang`, `theme`, `max_upload_mb`, `max_files_per_request`, `retention_days`, `max_documents`): `GET /api/settings` liefert nur diese Felder (nie Secrets/Container-Variablen); `PATCH /api/settings` ist admin-only (403), validiert (422 bei Typ/Grenzen/Choices, Container-Felder und unbekannte Keys abgewiesen), wirkt sofort im Laufzeit-Objekt (v0 und v1 teilen es) und persistiert in der neuen `settings`-Tabelle im Daten-Volume (`apply_stored_settings` in `app/config.py`, beim Start gewinnt Gespeichertes vor Umgebung). Auch unter `/api/v1/settings` gespiegelt; `/api/meta` liefert `lang`/`theme` als Server-Defaults
- **UI:** Tab Einstellungen mit gerahmten Gruppen (`fieldset.st-group`, wie fox*netmap): Allgemein (Theme auto/hell/dunkel, Sprache de/en) + Daten & Limits (Upload-MB, Dateien/Upload, Retention-Tage, Historie-Cap) + Hinweis, dass Container-Variablen nur per Umgebung gesetzt werden; Speichern = PATCH, Theme/Sprache wirken sofort (H/D-Schalter, UI-Sprache, localStorage); Formular fuer Nicht-Admins deaktiviert. Benutzer-Verwaltung (W8) bleibt als eigene Gruppe darunter. i18n de/en (`st*\*`)
- Tests: `tests/test_settings.py` (5, zuerst rot: GET nur app-Felder, PATCH persistiert + sofort wirksam (413 bei > Limit) + Restart-Persistenz, 422-Validierung + Container-Felder abgewiesen, admin-only 403/401 + GET lesend, v1-Spiegel), `/settings` in v1-Pin; UI-DOM +6 Checks (Fieldsets, Befuellung aus GET, Freischaltung admin, Env-only-Hinweis, PATCH on submit, ok-Meldung). Gate gruen. Doku: Handbuch de/en §14, 05-betrieb, .env.example, D-38, STAND, review Runde 9

### W8 / UC 7: Freigabeprozess + Benutzer/Rollen (2026-11-30)

- **Freigabeprozess pro Organigramm** (serverseitig erzwungen): Status `entwurf` → `in_pruefung` → `freigegeben` via `POST /api/documents/{uuid}/status`; ungueltige Transition → 409. Rollen: einreichen ab `editor`, freigeben/zurueck nur `admin`. Neuer Tab **„Freigabe“** (vor „Einstellungen“) mit Status-Tabelle + Aktions-Buttons; Status auch in History/GET document sichtbar. Gilt auch fuer `/api/v1` (gleiches Mount, gleiche Guards)
- **Benutzer & Rollen** (`app/users.py`): User-Store mit pbkdf2-Hashes im Daten-Volume (`{data_dir}/users.json`, nie im Repo, nie Klartext in API/Logs); ohne Store Env-Fallback (ORGT_AUTH_USER/PASS = admin), Store gewinnt sobald Eintraege existieren. API `GET/POST/DELETE /api/users` (admin only, letzter admin nicht loeschbar). Rollen-Guards: view = nur GET; editor = + Upload/Check/Format/Pseudonymisieren/Status einreichen; admin = + Loeschen/Freigeben/User-Verwaltung. Auth-Middleware setzt `request.state.user/role`; `/api/meta` liefert `role`/`user`. Tab **„Einstellungen“** (jetzt aktiv) mit User-Verwaltung
- Tests: `tests/test_freigabe.py` (3 Tests, vorher rot: Status-Flow + Rollen + v1, Rollen-Guards auf mutierenden Endpunkten, Users-API + Env-Fallback + kein Klartext im Store); UI-DOM +7 Checks (Tab-Reihenfolge Freigabe vor Einstellungen, Status-Tabelle/-Badge, Status-POST, Einstellungen aktiv + User anlegen). Gate gruen. Doku: Anforderungen W8, Handbuch de/en §13/§14, D-36, STAND

### W7 / UC 6: versionierte REST-API `/api/v1` mit stabilem Vertrag (2026-11-30)

- Eigene FastAPI-Sub-App unter `/api/v1` (`app/api_v1.py`), eigenes OpenAPI-Schema unter `/api/v1/openapi.json`; registriert exakt denselben Router wie v0 (Präfix wandert von `api.router` zum `include_router(..., prefix="/api")` in `web.py`) — Antwort-Shapes sind per Konstruktion identisch, Änderungen an v0 ändern v1 nicht implizit (D-35)
- Vertrag: Health, Meta, Documents (List/Upload/Get/Delete), SVG, PDF/A-3b, File, Report (inkl. Kennzahlen), Metrics (JSON/CSV), Search, Reachability, Compare, Pseudonymize. Auth/CSRF/Security-Header der Haupt-App gelten auch fürs Mount; `/api/v1/health` analog zu `/api/health` öffentlich (`PUBLIC_PATHS`)
- v0 (`/api/...`) bleibt unverändert verfügbar (Rückwärtskompatibilität); Web-UI nutzt weiter v0
- Tests: `tests/test_api_v1.py` (3 Tests, vorher rot: OpenAPI-Schema enthält alle v1-Pfade, kompletter Roundtrip mit gepinnten Antwort-Keys + PDF/A + Compare + Pseudonymize + 404, v0 bleibt erhalten + v1 erzwingt Auth/CSRF). Gate grün. Doku: Anforderungen W7, Handbuch de/en §6, D-35, STAND

### Pseudonymisieren direkt aus der History (2026-11-30)

- History-Zeile (Tab Organigramm) hat jetzt eine Aktion **„Pseudonymisieren“**: klick öffnet den Tab mit der Datei vorausgewählt (`state.pseudoDoc`); dort Wahl zwischen Export (Quelldatei/SVG/PDF/A mit `?pseudo=1`) und „In die History laden“ (Button umbenannt). i18n de/en (`action_pseudo`, neuer `pseudo_hint` beschreibt den Ablauf). UI-DOM +2 Checks (History-Aktion vorhanden, Klick öffnet Tab mit Auswahl). Doku: Handbuch de/en §12, STAND

### Pseudo-Export mit eindeutigem Namen + Export-Gruppe zweizeilig (2026-11-30)

- `GET /api/documents/{uuid}/file?pseudo=1` liefert die pseudonymisierte Quelldatei im Format der Quelle (JSON/TTL) mit Dateinamen `<name>-pseudonymisiert.<ext>` (Content-Disposition), damit sie nicht mit dem Original kollidiert
- Organigramm-Seite: Export-Gruppe (gerahmt) ist zweizeilig — oben das DIN-Papierformat (volle Breite), darunter die Buttons SVG und PDF/A (`.export-row` in `styles.css`); UI-DOM-Check „Export zweizeilig“. Doku: Handbuch de/en, STAND

### W6 / UC 5: PDF/A-3b + deterministische Pseudonymisierung (2026-11-30)

- **PDF/A-3b nach D-6** (`app/pdfa.py` + pikepdf, Dependency laut D-6): XMP-Metadaten (`pdfaid:part=3`, `conformance=B`), sRGB-ICC-OutputIntent (Profil als Asset `app/assets/sRGB.icc`), eingebettete TTF-Fonts (gebundelte Vera statt Standard-14, `initialFontName="Vera"` am Canvas), PDF 1.7, keine Verschlüsselung; maschinenlesbare Quelldatei (JSON/TTL) als Attachment mit `AFRelationship=Source` eingebettet. `GET /api/documents/{uuid}/pdf` liefert jetzt PDF/A-3b
- **Pseudonymisierung** (`app/pseudonym.py`): deterministische Ersetzung von Personen („Person 1“, „Person 2“, … sortiert), Personen-URIs auf `example.org`-Pseudonyme; Mapping serverseitig im Daten-Volume (`{data_dir}/pseudonym/<uuid>.json`), nie im Repo. API: `?pseudo=1` an `/file`, `/svg`, `/pdf` sowie `POST /api/documents/{uuid}/pseudonymize` (pseudonymisierte Kopie in die History). UI: Tab „Pseudonymisieren“ aktiviert mit Doc-Select, History-Button und Export-Links
- Tests: `tests/test_pdfa.py` (2 Tests: Struktur via pikepdf — XMP/OutputIntent/Attachment/FontFile2 — und API-PDF ist PDF/A-3b mit Quelle), `tests/test_pseudonym.py` (3 Tests: deterministisches Mapping + Persistenz im Daten-Volume, Raw JSON/TTL, API-Exporte + POST + 404); UI-DOM +5 Checks (Tab aktiv, Section, ?pseudo=1-Links, POST, Status) — vorher rot. Doku: Anforderungen W6, Handbuch de/en §4/§6/§12, D-34, STAND

### W5 / UC 4: Kennzahlen pro Organigramm + CSV/Excel-Export (2026-11-29)

- `app/metrics.py`: Einheiten pro Ebene, Ø Referate pro Abteilung (Abteilungen = Typ „Abteilung“ ohne „Unter…“), Vakanzquote (N.N./unbesetzt an Posten), Tiefe/Breite des Baums, Einheiten-/Posten-Gesamt. API: `GET /api/documents/{uuid}/metrics` (JSON) und `GET /api/documents/{uuid}/metrics.csv` (UTF-8-BOM, Semikolon für de-Excel, `?sep=comma`; 404 bei unbekanntem Dokument); Kennzahlen stehen auch im Report unter `metrics`
- UI: Bericht-Tab zeigt Block „Kennzahlen“ als Tabelle + Button „CSV/Excel exportieren“ (`#metrics-box`, i18n de/en); Zahlenformat locale-abhängig (de: Komma)
- Tests: `tests/test_metrics.py` (4 Tests, vorher rot: bericht-/mini-Fixture-Metriken, CSV mit BOM/Semikolon/Komma, API inkl. 404 + Report-Integration); UI-DOM +2 Checks (Kennzahlen gerendert, CSV-Link). Doku: Anforderungen W5, Handbuch de/en §9, D-33, STAND

### Suche und Export/Druck als gerahmte Gruppen mit Label (2026-11-29)

- Suchfeld und Druck-/Export-Gruppe (SVG, PDF, DIN-Format-Auswahl) sitzen jetzt in sichtbaren Rahmen-Gruppen mit kleinem Label („Suche“ / „Export“) — Muster `.hdr-group` aus fox_netmap übernommen (`.tool-group` + `.tool-label` in `app/static/styles.css`); `applyI18n()` in `i18n.js` unterstuetzt jetzt auch `data-i18n-aria` (aria-label des Suchfelds, de+en)
- Tests: 3 neue UI-DOM-Checks (Suche gruppiert+Label, aria-label, Export-Gruppe mit SVG/PDF/DIN); Doku: Handbuch de/en §3, STAND

### W4 / UC 3: serverseitige Suche mit Trefferliste + Erreichbarkeitsfinder (2026-11-29)

- **Serverseitige Volltextsuche** `GET /api/documents/{uuid}/search?q=…` (`app/search.py`): matcht über Einheiten (Name, Kurzname, Typ, Zweck, URI), Posten (Rolle, Person, Status) sowie Kontakt- und Adressfelder; Ergebnis pro Treffer mit `unit_id`, Name, Typ, Vorfahren-Pfad und gematchten Feldern (`matches`). Case-insensitive, leere Suche = 0 Treffer
- **Erreichbarkeitsfinder** `GET /api/documents/{uuid}/reachability?unit=…`: liefert Kontakt/Adresse der Einheit und die Stellvertretungs-Kette nach oben (Eltern-Kette via `parent_map()`), bis zum ersten echten Amtsinhaber (Position weder `is_deputy` noch `is_vacant`); N.N./vakante Posten werden in der Kette ausgewiesen. 404 bei unbekannter Einheit/Dokument
- **UI:** Trefferliste unter dem Suchfeld (`#search-results`, aria-live-Anzahl „{n} Treffer“, Felder via i18n), Klick selektiert die Einheit in der Karte und scrollt sie zentriert ins Sichtfenster; Suche dimmt weiterhin den Rest. Detail-Panel ergänzt um „Erreichbarkeit (Stellvertretungs-Kette)“. i18n de+en erweitert
- Tests: `tests/test_search.py` (6 Tests: Name/Rolle/Zweck, Kontakt/Adresse/Person, Leer/Case, Pfad, Deputy-Kette, API inkl. 404 — vor dem Fix rot) + Fixture `tests/fixtures/suche.json`; UI-DOM: 4 neue Checks (Trefferliste, Klick→Selektion, Erreichbarkeits-Kette, Leeren räumt auf). Doku: Anforderungen W4, Handbuch de/en §3, D-32, STAND

### Karte folgt dem Hell/Dunkel-Schalter der App (2026-11-29, N-1)

- Die Organigramm-Karte übernimmt jetzt das Theme der App (`data-theme` am `<svg>`, auch beim Umschalten), statt nur der Systemeinstellung zu folgen; der Sichtfenster-Hintergrund zieht mit. Vorher blieb die Karte z. B. hell, obwohl die App auf dunkel stand. `applyMapTheme()` in `app/static/app.js`. Siehe D-31
- Ursache im SVG-CSS behoben: Die Overrides standen als Nachfahren-Selektor `.ot [data-theme=…]` und trafen das `<svg>`-Element nie; jetzt `.ot[data-theme=hell|dunkel]` (auch für die Farbschema-Paletten). Exportierte SVG-Dateien bleiben bei `data-theme="auto"` (Systemeinstellung des Betrachters)
- Tests: 4 UI-DOM-Checks (Theme beim Rendern, Umschalten hin/zurück, Hintergrund) und `test_svg_theme_override_greift_am_svg_element`, vor dem Fix rot

### Ebenen einheitlich: Farben, Zeilen im Baum, Stäbe seitlich (2026-11-29)

- Schema „Ebenen“ nach den klassischen Kategorien: Leitung (Minister/in, Direktor/in, Präsident/in) · Staatssekretär/in und Parlamentarische/r Staatssekretär/in · Abteilung · Unterabteilung/Referatsgruppe · Referat. Stäbe (Typ beginnt mit „Stab“) tragen die Farbe der Einheit, der sie zugeordnet sind; Einheiten ohne Ebenen-Typ eine Ebene unter ihrer übergeordneten Einheit (`rank_map()` in `app/colors.py`). Wirkt in SVG (UI + Export) und PDF. Siehe D-30
- Ein gewähltes Farbschema gewinnt jetzt vor der Dokumentfarbe (`bgColor`); „Aus (Dokumentfarben)“ zeigt sie wie bisher. Vorher färbte „Ebenen“ kaum etwas, weil in typischen Quelldaten fast alle Einheiten dieselbe Dokumentfarbe tragen (löst D-20 „bgColor gewinnt immer“ ab)
- Baum: Jede Ebene hat eine feste Zeile — eine Abteilung direkt unter der Leitung steht auf der Abteilungs-Zeile (nicht mehr auf der Zeile des Staatssekretärs), Referate nie mehr auf der Zeile einer Abteilung oder Unterabteilung. Knie laufen über eine gemeinsame Sammelschiene unter dem Elternteil
- Baum: Stäbe ohne eigene Untereinheiten stehen seitlich neben ihrer Einheit auf derselben Zeile (abwechselnd rechts/links) mit waagerechter Verbindung, statt darunter in der Blatt-Spalte. Hat die Einheit rechts einen Stab und eine Blatt-Spalte, startet deren Spine unter der Einheit (kreuzt den Stab nicht)
- Geometrie gehärtet: keine Überlappung und kein Verbinder durch ein Kasten-Inneres, auch bei mehreren Stäben (verkettet), Stäben an Blatt-Einheiten (rechts), breiten Elternteilen (Zubringer an der Unterkante; behebt einen schon vorher möglichen Schnitt der Spine durch den Elternkasten) und Blatt-Spalten mit gemischten Ebenen (nach Ebene sortiert)
- Tests: `tests/test_ebenen.py` (8 Tests, vor dem Fix rot; darunter Grenzfälle und 120 Zufallsdokumente) und ein geometrischer Test, dass kein Verbinder der SVG durch ein Kasten-Inneres läuft; bestehende Tests an die neue Regel angepasst (Stab-Farbe, Schema vor `bgColor`, Stäbe nicht mehr gestapelt)

### Rulesets für `main` und Tags (2026-11-29)

- neu: `.github/rulesets/protect-main.json` und `protect-tags.json` (Import über Settings → Rules → Rulesets → Import a ruleset). `main`: kein Löschen/Force-Push, lineare Historie, nur per PR (Squash/Rebase), Pflicht-Checks `test (3.12)`, `test (3.13)`, `docker`, `scan`, `CodeQL python`, `CodeQL javascript` (strikt), Code-Scanning-Gate CodeQL. Tags: kein Löschen/Verschieben, nur `vX.Y.Z[-suffix]`. Doku in `docs/05-betrieb.md`, Begründung der Korrekturen am Entwurf in D-29

### Karte füllt das Sichtfenster immer aus (2026-11-29)

- Beim Laden, bei Layout-/Farbschema-Wechsel, Zoom-Reset (Prozent-Button bzw. Taste `0`) und Fenster-Resize (solange nicht manuell gezoomt/gepannt) füllt das Organigramm das Sichtfenster jetzt aus, statt komplett eingepasst zu werden: hohe Karte = volle Breite (vertikal scrollen), flache Karte = volle Höhe (horizontal scrollen). Vorher wurde ein hoher Baum auf z. B. 74 % verkleinert und links/rechts blieb eine leere Fläche (offene Frage aus Review-Runde 1 zu PR #25). Siehe D-28
- Verkleinern mit „−“/Mausrad bleibt bis zur Gesamtansicht möglich: Die kleinere Karte steht mittig, das Sichtfenster übernimmt den Hintergrund der Karte (hell/dunkel), sodass keine graue bzw. dunkle Leerfläche entsteht; beim Hineinzoomen entsteht kein Leerrand vor der Karte. `fitToView()`, `zoomBy()`, `syncViewBackground()` in `app/static/app.js`
- Tests: UI-DOM-Checks für hohe und flache Karte (scale, kein Rand), Hintergrund-Übernahme, Zentrierung beim Verkleinern und kein Leerrand beim Hineinzoomen ersetzen die beiden Einpass-Checks aus PR #25 (vor dem Fix 7 Fehler); Doku: Handbuch de/en §3, D-28, STAND

### Karte wird automatisch ins Sichtfenster eingepasst und zentriert (2026-11-29)

- Beim Laden und bei Layout-/Farbschema-Wechsel wird das Organigramm jetzt so skaliert, dass es komplett im festen Sichtfenster sichtbar ist, und zentriert — vorher lief die Karte bei `width:100%` oben links, beim Verkleinern blieb rechts/unten eine freie Fläche. Zoom-Reset (Prozent-Button bzw. Taste `0`) und Fenster-Resize (solange nicht manuell gezoomt/gepannt) passen ebenfalls ein. `fitToView()` in `app/static/app.js`, aria-label des Reset-Buttons angepasst
- Tests: 4 neue UI-DOM-Checks (Fit scale<1, Zentrierung panX>0, Zoom-in relativ zum Fit, Reset=Fit); Doku: Handbuch de/en §3, STAND

### Branch-Regel in `UEBERGABE.md` §9.1 präzisiert (2026-11-29)

- aus `coding_vorlage` übernommen: Der Agent löscht keine Branches und überschreibt keinen bestehenden Branch (kein Force-Push); normale Pushes auf den eigenen Arbeits-Branch bleiben erlaubt. Behebt den Widerspruch zwischen „Push nur auf den Arbeits-Branch“ und „pusht nie Branches“

### Regel „Branch nach Merge löschen“ in den produktionsreife-Vorlagen (2026-11-29)

- `UEBERGABE.md` §9.1/§9.7 und `AGENT-UEBERGABE.md` §2 aus `coding_vorlage` übernommen: Der Agent löscht nie Branches (auch nicht den eigenen Arbeits-Branch); nach dem Merge löscht Kai den Arbeits-Branch im UI (oder „Branch nach Merge löschen“ ist im Repo aktiviert)

### `CLAUDE.md` für Coding-Agenten (2026-11-29)

- neu: `CLAUDE.md` im Repo-Root — wird von Claude Code automatisch geladen, bindet `KONTEXT.md` und `HANDOVER.md` ein und fasst die stehenden Regeln aus `docs/produktionsreife/` zusammen (Präzedenz, harte Grenzen, Gate, Doku-Pflicht). Keine Änderung an App, Tests oder Abhängigkeiten

### Vorlagen-Sync `docs/produktionsreife/` aus `coding_vorlage` (2026-11-29)

- `UEBERGABE.md` ersetzt durch die generalisierte Vorlage aus `coding_vorlage` (`9f2acec`, PR #1) — die bisherige Datei enthielt noch fox_netmap-spezifische Reste (`a63750f`, „Abschnitt 7/8“, „101 Punkte“, `ZK-13`, Titel „fox_netmap“ in der HTML-Vorlage); neu mit Header (Dokument-Rollen, Präzedenz), §9.1 Push nur auf Arbeits-Branch + Draft-PR (Kai merged im UI), §9.2 Wellen erst nach explizitem Go von Kai, §9.5 Artefakte/Scans, §9.6 Review über `review.md`, §11 Rahmenbedingungen (BSI/DSGVO, BITV 2.0/WCAG 2.1 AA, Doku-Pflicht pro Merge)
- neu: `KONTEXT.md` (Standard-Kontextfenster für alle KIs), `AGENT-UEBERGABE.md` (Session-Brief-Vorlage), `review.md` (Review-Runde Vibe → Claude → Vibe)
- `HANDOVER.md`, `STAND.md`, `ARCHIV.md` bleiben bestehen

### Schema „Ebenen“ färbt nach Typ-Rang; BITV-Kontrast als Test verankert (2026-11-28)

- Schema `ebenen` faerbt nicht mehr nach roher Tiefe, sondern nach **Typ-Rang**: Wurzel/Ministerium = Rang 0, Abteilung = 1, Unterabteilung/Referatsgruppe = 2, Referat = 3 — Abteilungen beginnen damit immer auf derselben Farbe, egal auf welcher Tiefe sie sitzen; unbekannte Typen ohne Typangabe fallen auf die echte Tiefe zurueck. Wirkt in SVG (UI + Export) und PDF gleich (`level_index` in `app/colors.py`). Schema „typen“ (Farbe pro exaktem Typ) bleibt davon unberuehrt
- **BITV 2.0 / WCAG 2.1 geprueft und als Regressionstest verankert**: alle 10 hellen Palette-Farben gegen Text #1b1f24 mit 13,4–15,4:1, alle 10 dunklen gegen #e6edf3 mit 6,0–9,7:1 (AA verlangt 4,5:1); Markierungs-Rahmen (non-text, WCAG 1.4.11) mind. 3:1 — „verschoben“ wurde von #d97706 (2,99:1) auf #a16207 (4,6:1) abgedunkelt
- Tests: 91 gesamt (+`test_colors.py`: Typ-Rang statt Tiefe, WCAG-Kontrast hell/dunkel + Strokes); Doku: Handbuch de/en §3, CHANGELOG, STAND, D-27

### W3 / UC 1b: Versionsvergleich als Bericht + farblich markierte Karte (2026-11-28)

- Tab **Versionsvergleich** ist aktiv (eigener Button in der Menüleiste): zwei Stände aus der History wählen (Default: die zwei neuesten), **Vergleichen** zeigt den Änderungsbericht — neue/entfernte Einheiten, Verschiebungen, Umbenennungen, Typ- und Postenwechsel (Rolle/Person/Status) mit Chips pro Kategorie; **In Karte markieren** zeigt den neuen Stand mit farbigen Rahmen (grün=neu, amber gestrichelt=verschoben, blau=geändert)
- API: `GET /api/compare?a=<uuid>&b=<uuid>` (Diff-JSON mit `marks`), `GET /api/documents/{uuid}/svg?compare=<alt-uuid>` (Markierung in allen 4 Layouts, 404 bei unbekanntem Vergleichsstand); Einheiten-Match über stabile `id`, sonst `uri`
- Tests: 89 gesamt (+Diff-Kinds inkl. uri-Fallback, identische Stände = 0 Änderungen, SVG-Mark-Klassen, API 200/404, UI-DOM: Tab aktiv, Vergleich-Flow, XSS-Check Namen); Doku: Anforderungen W3, Handbuch de/en §11, CHANGELOG, STAND, D-26

### Sunburst: Beschriftung im Kaestchen entlang der Laengsseite (2026-11-28)

- Jedes Sunburst-Segment traegt sein Label jetzt IM Kaestchen entlang der laengeren Seite: breite Segmente (Bogenlaenge >= Ringhoehe) gebogen per `textPath`, schmale Segmente gerade entlang des Radius gedreht (rechts nach aussen, links nach innen gelesen - nie kopfueber). Vorher standen die Labels des Aussenrings waagerecht ausserhalb und wurden zu „R4…“ gekuerzt, schmale Innen-Segmente zeigten nur „…“
- Schrift passt sich der Segmentdicke an (11 px bis 7 px, gemessen an der engsten belegten Stelle), Text per `fit_text` auf die Laenge gekuerzt; Ringhoehe adaptiv nach dem laengsten Code/Namen (46-96); der Platz fuer Aussen-Labels entfaellt, der Kreis wird dadurch groesser dargestellt. Beispieldokument: 80 von 84 Segmenten beschriftet (vorher 16 Labels nur „…“)
- Ein Baustein fuer SVG und PDF (`sunburst_label()` in `app/layout.py`); PDF zeichnet gebogene Labels zeichenweise entlang des Bogens; Breite mit echter Helvetica-Bold-Metrik abgesichert, Schrift nie aufgerundet, bei Platzmangel kuerzere Praefixe statt gar kein Label
- Bugfix PDF: Ringsegmente wurden zerrissen gefuellt (Aussenbogen begann per `arc()` einen zweiten Teilpfad -> Keile im Druck); jetzt ein geschlossener Teilpfad (`arcTo`). Sunburst/Radial stehen im PDF waagerecht mittig statt am linken Rand
- Tests: Labels entlang der Laengsseite im Segment (Modus, Drehung, Radius, Schrift <= Dicke, Text <= Laenge, >= 90 % beschriftet), PDF nutzt denselben Baustein, PDF-Segment = ein Teilpfad, PDF zentriert; Doku: Handbuch de/en, D-23, STAND

### Farbschema „typen": Abteilung/Unterabteilung/Referatsgruppe/Referat je eigene Farbe (2026-11-28)

- Neues Schema `?scheme=typen` (UI-Select „Typen“ + i18n de/en, SVG- und PDF-Export, API mit 400 bei unbekanntem Schema): bekannte Einheitentypen fest verdrahtet (Abteilung, Unterabteilung, Referatsgruppe, Referat, Stabsstelle, Gruppen, Beauftragte/Gremien, …), unbekannte Typen deterministisch per `zlib.crc32` (nicht `hash()` — pro Prozess randomisiert); Dokument-`bgColor` gewinnt weiterhin vor jedem Schema
- PDF nutzt dasselbe Mapping (`_unit_fill`); Tests: 84 gesamt (vier eigene Klassen für die vier Typen, deterministische unbekannte Typen, bgColor-Vorrang, API `?scheme=typen` 200, UI-DOM Select-Optionen); Doku: CHANGELOG, Handbuch de/en §3, STAND, D-24

### Neuer Use Case UC 8 (W9): Editor-Tab mit Syntax-Check & Formatieren (2026-11-28)

- Eigener **Editor**-Button in der Menüleiste: Dokument aus der History per „Bearbeiten“ laden, im Textarea bearbeiten; **Syntax prüfen** (`POST /api/check`: JSON mit Zeile/Spalte, TTL via rdflib + Modell-Check), **Formatieren** (`POST /api/format`: JSON indent 2, TTL kanonisch — TTL-Kommentare gehen dabei verloren), **Als Organigramm laden** (neuer Upload → neue Version in der History, Karte wechselt automatisch)
- Prüfen/Formatieren speichern nichts und haben das gleiche Größenlimit wie der Upload; Fehlermeldungen sind sanitizert (nur feste Texte + Zeile/Spalte, nie Dateiinhalt/Stacktrace) und werden im UI per `textContent` gerendert (kein HTML/XSS); CSRF-Middleware gilt für die POSTs; Editor barrierefrei (Label, aria-live-Status, Tastatur)
- Tests: 84 pytest gesamt (Check ok/kaputt/leer/nicht-UTF8, Format JSON/TTL, API 200/400/413, Check speichert nichts, bearbeiteter Upload landet als neue History-Version) + UI-DOM (6 Tabs, Editor-Workflow, XSS-Check Fehlerliste); Doku: Anforderungen W9/UC8, Handbuch de/en §10, README, STAND, D-25

### Druck fuellt die Seite voll; Sunburst: Aussenring waagerecht, Innenringe gebogen (2026-11-28)

- PDF fit-to-page ohne 1.0-Cap und ohne Mindestschrift-Clamp: das Layout skaliert auf A0/A1 HOCH und auf A4 herunter und nutzt die verfuegbare Seitenflaeche voll (Seitenrand ~10mm statt 24mm, Kopf-/Fusszeile unskaliert mit fester Hoehe). Vorher: A0 wurde nicht hochskaliert, A4 lief Gefahr zu beschneiden. Papier/orientierung landen geprueft in der MediaBox (`?paper=&orientation=`, CLI `--paper/--orientation`); UI: Papier-Wechsel aktualisiert den Export-Link sofort
- Sunburst-Beschriftungen immer lesbar: Aussenring waagerecht (nie um ~90 gedreht) - innen im Segment wenn es passt, sonst direkt daneben ausserhalb des Rings (abwechselnd zwei Radien gegen Ueberlappung, eigener Platz im viewBox); Innenringe gebogen entlang des Bogens per `textPath` (linke Seite laeuft der Pfad rueckwaerts -> nie kopfueber); weiterhin per `fit_text` auf die verfuegbare Breite gekuerzt. PDF: Labels waagerecht innen/aussen (reportlab kennt keinen Text-auf-Pfad)
- Tests: 69 gesamt (+`_fit_scale` hoch/runter, +MediaBox A0/A4 via render_pdf und API, +Sunburst textPath-Richtung/Fit/Aussenring-innen-vs-aussen, +Vollkreis-Guide-Pfad, +UI-DOM Papier-Wechsel -> Export-Href); Doku: CHANGELOG, Handbuch de/en, Betrieb (CLI), STAND, D-22

### Export immer mit dem gewaehlten Layout; Sunburst-Labels lesbar (2026-11-28)

- SVG- und PDF-Export verwenden immer das in der UI gewaehlte Layout (Baum / Indented Tree / Sunburst / Radial) statt PDF-hart Baum: API `GET /pdf?paper=&orientation=&scheme=&layout=` (400 bei unbekanntem Layout), CLI `--layout` gilt fuer SVG und PDF; UI-Export sind jetzt echte Links (`<a class="btn" download>`), deren `href` bei jedem Layout-/Schema-/Papier-Wechsel neu gesetzt wird und das gewaehlte Layout mitfuehrt; SVG-Export mit `Content-Disposition` (Dateiname aus Titel+Version)
- PDF rendert Sunburst (Ringsegmente als Vektor-Pfade) und Radial (Knoten + Kanten + Label) seitenweise skaliert auf das gewaehlte Papier; Farbschema (`aus`/`ebenen`/`zweige`) wirkt dort ebenfalls, Dokument-`bgColor` gewinnt immer; Posten-inline-im-Kasten gilt fuer die Kasten-Layouts
- Sunburst-Labels sitzen im Segment und sind immer lesbar: bevorzugt Kurzname/Code (`altName`), tangential entlang des Bogens wenn die Bogenlaenge reicht, sonst waagerecht zentriert; per `fit_text()` mit Ellipsis auf die Segmentlaenge gekuerzt (nie breiter als das Segment); linke Seite (90° < Winkel < 270°) wird um 180° gedreht — nie kopfueber
- Tests: 64 gesamt (Sunburst-Rotation mod 360 in [0,90] ∪ [270,360) und Label-Breite <= Segmentlaenge, PDF `?layout=` 200/%PDF fuer alle 4 Layouts + 400 bei `bogus`, render_pdf mit allen Layouts, UI-DOM: Export-Href enthaelt gewaehltes Layout + Papier + Schema)

### Fix: Titel im Sunburst abgeschnitten, Typ-Zeile im Baum zu breit (2026-11-28)

- Header-Titel/-Unterzeile werden per `fit_text()` mit Ellipsis auf die viewBox-Breite gekuerzt — im Sunburst (schmaler Kreis) wird der Titel nicht mehr abgeschnitten
- Baum: sichtbare Typ-Zeile wird wie das Layout-Model gekuerzt (Ellipsis statt mitten im Wort, z. B. lange CamelCase-Typen aus dem TTL) und in den Font-Shrink einbezogen; aria-label behaelt den vollen Text fuer Screenreader
- Tests: 61 gesamt (Sunburst-Titel passt in viewBox, Typ-Zeile gekuerzt+passt/aria vollstaendig)

### Feedback-Runde: Text-Fit, Orientation-Inferenz, Sunburst-Labels, Farbschemata (2026-11-28)

- Text im Kasten: Kastenbreite jetzt aus geschaetzter realer Textbreite (`est_text_width`, Grossbuchstaben/Ziffern breit) statt Zeichenzahl; bei Kasten-Cap (230px) wird die Schrift des Knotens per `font-size` automatisch verkleinert — Text ragt nicht mehr aus dem Kasten (z. B. langer Staatssekretärs-Name). Typ-Zeile wird mit Ellipsis statt mitten im Wort abgeschnitten
- Orientation-Inferenz (TTL hat keine Orientation): >=75 % Blatt-Kinder -> `vertical` (alle Kinder in eine Spalte wie im Ziel-PDF, z. B. Abteilung mit 7 Referaten + 1 Unterabteilung), sonst `horizontal`; JSON mit expliziter Orientation unveraendert
- Sunburst: Beschriftung IN den Segmenten — bevorzugt Kurzname/Code (`altName`, z. B. „DI 4“), tangential wenn die Bogenlaenge reicht, sonst radial; Grossteil der Segmente traegt damit ein Label
- Farbschemata auf Wunsch (`?scheme=aus|ebenen|zweige`, UI-Select + i18n de/en, SVG- und PDF-Export): „Ebenen“ faerbt pro Hierarchieebene, „Zweige“ pro Top-Level-Zweig; 10 kontrastgepruefte Pastelltoene als CSS-Variablen (hell/dunkel automatisch, BITV). Dokument-eigene `bgColor` gewinnt immer vor dem Schema
- Tests: Text-Fit + Font-Shrink, Orientation-Inferenz (75-%-Schwelle), Schema-Klassen + bgColor-Vorrang, Sunburst-Labels mit Codes, API scheme 200/400, UI-DOM; 59 Tests gesamt

### W1-Ergaenzung: neue Layouts Sunburst + Radial (2026-11-28)

- **Sunburst**: Einheit = Ringsegment, eine Ebene pro Ring, Winkelanteil nach Blattzahl des Teilbaums (`sunburst_layout`); Segmente pro Ring disjunkt, Labels tangential gedreht (linke Seite gespiegelt lesbar)
- **Radial** (Node-Link im Kreis wie das Referenzbild): Wurzel innen, eine Kreisbahn pro Ebene, Kanten als gerade Linien; Knotenradius/Ringradius adaptiv so gewaehlt, dass keine Knoten ueberlappen
- Beides serverseitig gerendert (D-13) mit denselben Interaktionsmustern: `ot-node`+`data-id`+`tabindex`+`aria-label`, ot-sel/ot-match, bg_color, Hell/Dunkel-CSS — Zoom/Pan/Klick/Suche funktionieren ohne Aenderung am Client
- UI: Layout-Select um „Sunburst“ und „Radial“ erweitert (i18n de/en); API `GET /svg?layout=sunburst|radial` (LAYOUTS erweitert, 400 bei unbekannt); CLI `--layout`
- Tests: Sunburst-Geometrie (Ringe disjunkt in [0,2pi]), Radial-Geometrie (keine Knoten-Ueberlappung, Kanten = parent_map), SVG-a11y/Escaping/Selektion fuer beide, API-Tests, UI-DOM (4 Optionen); 56 Tests gesamt

### Reihenfolge der Einheiten wie im Ziel-PDF: natuerliche Sortierung nach Code (2026-11-28)

- Parser sortiert Untereinheiten natuerlich nach Kurzname/Code (`altName`, z. B. `DS I 1` < `DS I 2` < `DS I 10`), sonst Name/URI; Posten nach Rolle/Person; Hauptorganisation (`isMainOrganisation` bzw. `org:Organization`) bleibt erste Wurzel. Gilt fuer JSON und TTL gleich — bisher sortierte der TTL-Pfad alphabetisch nach Langname (rdflib liefert Subjects in beliebiger Reihenfolge), dadurch landete z. B. `DS I 1` an 3. Stelle
- Bugfix: JSON markierte bisher ALLE Wurzeln als `is_main` (hartkodiert) — jetzt nur noch die mit `isMainOrganisation`; TTL setzt `is_main` jetzt an `org:Organization`
- Tests: natuerliche Sortierung (R 1 < R 2 < R 10), vollstaendig sortierte Beispieldateien (JSON+TTL), Hauptwurzel zuerst; 53 Tests gesamt

### Layout wie im Ziel-PDF: Mittellinie bei Spalten, Posten inline im PDF (2026-11-28)

- Vertikale Spalten (suborganizationOrientation=vertical bzw. nur Blatt-Kinder) werden jetzt **zentriert direkt unter dem Elternteil** gestapelt und mit einer **geraden Mittellinie durch die Luecken** verbunden (vorher: linker Saum + Spine mit Zubringern) — entspricht dem Ziel-PDF. Kein Saum mehr -> zusaetzlich schmaler (Beispiel: 2593px -> 2421px)
- Blatt-Spalten rechts bei gemischten Eltern und der Indented Tree behalten die Spine-Verbinder (dort wuerde eine Mittellinie durch Kaesten laufen)
- PDF-Export rendert **Posten inline im Kasten** (Person + Rolle, bis zu 2 Posten) wie das Ziel-PDF; Kastenhöhe wächst dynamisch (`box_lines`/`node_size(with_positions=True)`); SVG-Webansicht bleibt kompakt mit Klick-Details
- Tests: Spalten-Segmente liegen nur in Luecken auf der Eltern-Mittelachse (geometrischer Nachweis), Kantenbilanz Knie+Spine+Spalte, box_lines/node_size mit Positionen, 51 Tests gesamt

### Datenschutz-Guard verschaerft: nur noch pseudonymisierte Belege im Repo (2026-11-28)

- Alle Beispiele in Doku/Tests/Code-Kommentaren konsequent auf das pseudonymisierte Beispiel (example.org) umgestellt — keine Einheiten-Namen des Originals mehr in Dateien
- `tests/test_no_real_data.py`: FORBIDDEN-Marker erweitert (Dateiname, Datensatz-URI, typische Einheiten-Namen des Originals); neuer Test `test_no_real_data_markers_in_pr_commit_messages` prueft Commit-Messages des Branches (origin/main..HEAD) auf die Marker
- `ci.yml`: checkout mit `fetch-depth: 0`, damit der Commit-Message-Guard in der CI greift (gitleaks scannt weiterhin die volle History)

### Layout-Korrekturen 3: Blatt-Wurzeln stapeln sich (2026-11-28)

- Baum-Layout: Top-Level-Wurzeln **ohne eigene Untereinheiten** (im pseudonymisierten Beispiel z. B. Beauftragtenstelle B1, Beratungsgremium G1, Organisationseinheit O3/O4 — sie sind eigene `organisations`-Wurzeln im JSON/TTL) wurden bisher nebeneinander in eine breite Zeile gezogen; sie stapeln sich jetzt in einer Spalte rechts neben den Hauptwurzeln. Beispieldokument 3204px -> 2593px
- PDF-Paginierung: Dokumente bis 160 Einheiten landen auf EINER Seite (vorher je Wurzel eine Seite — Blatt-Wurzeln bekamen halb leere Seiten); groessere Baeume je Haupt-Wurzel eine Seite, Blatt-Wurzeln auf Seite 1
- Tests: Blatt-Wurzel-Spalte (Mittelachsen, eigene Zeile, rechts der Hauptwurzel, keine Ueberlappung), Beispiel-Dokument, PDF-Seitenzahl (1 Seite klein / 2 Seiten gross)

### Layout-Korrekturen 2: Blatt-Kaestchen stapeln sich, Text passt immer ins Kasten (2026-11-28)

- Baum-Layout: Einheiten **ohne eigene Untereinheiten** (Blatt-Kaestchen, z. B. Beauftragtenstelle B1 / Beratungsgremium G1 im Beispiel) werden nicht mehr nebeneinander in die Breite gezogen, sondern in einer Spalte rechts daneben **untereinander** gestapelt (per rechter Spine-Linie verbunden); Nicht-Blatt-Kinder bleiben nebeneinander mit Knie-Verbindern. Beispieldokument: 3902px -> 3204px Breite (vom urspruenglichen 10963px)
- Text-Fit: `wrap_text` bricht Worte hart, die laenger als 24 Zeichen sind (z. B. UUIDs als Fallback-Name) — keine Zeile ueberschreitet mehr das Kastenmass; `CHAR_W` 7.2 -> 7.6 als Puffer fuer 13px-Text; abgeschnittener Text endet mit Ellipsis
- Tests: Blatt-Spalte (gleiche Spalte, eigene Zeile, rechts der Zeile, schmaler als Nebeneinander), Spine-Geometrie links+rechts inkl. Zubringer, Textfit (Zeilen <= 24 Zeichen, Textbreite + Padding <= Kastenbreite)

### Layout-Korrekturen: Baum schmaler, Verbinder ohne Ueberlappung (2026-11-28)

- `suborganizationOrientation: "vertical"` wird im Baum-Layout beruecksichtigt: Kinder werden in einer Spalte gestapelt statt nebeneinander (Beispieldokument: 10963px -> 3902px Breite, dafuer tiefer statt flach)
- Verbinder als **Spine-Linien** (`ot-spine`): im Indented Tree fuer alle Kanten, im Baum bei vertikaler Ausrichtung — Knie-Linien liefen bisher durch dazwischenliegende Kaesten (ueberlappende Linien). `spine_x` liegt links von allen Kaesten des Teilbaums
- PDF-Export zeichnet dieselben Spine-Verbinder
- Tests: vertikale Stapelung (gleiche Spalte, eigene Zeile pro Kind), Breitenvergleich horizontal vs. vertikal, SVG-Spines, geometrischer Nachweis, dass Spine-Linien kein Kaesten-Inneres schneiden

### UI-Korrekturen vor W3 (2026-11-28)

- Historie steht jetzt UNTER der Organigramm-Karte; Spalte „Löschung am“ (Auto-Löschung nach `ORGT_RETENTION_DAYS`, Default 90d); Cap `ORGT_MAX_DOCUMENTS` (Default 20) — älteste Uploads inkl. Datei werden beim Upload/Start automatisch entfernt; UI zeigt die letzten 5 Einträge, Rest per Scroll (sticky Header)
- PDF-Export skalierbar auf DIN A4–A0 (Select mit DIN-Labels, vorbelegt mit dem Dokument-Format)
- Baum-Layout kompakter (Kästchen max. 230px, engerer Abstand) — weniger horizontales Scrollen, mehr Tiefe sichtbar; Indented Tree mit mehr Zeilenabstand (NODE_H+18)
- Tests: Cap/Retention (API), kompakte Boxen + Indented-Abstand (Layout), 5 neue UI-DOM-Checks (49 gesamt)

### Welle 2 – UC2 Konsistenz-Reports (2026-11-28)

- `app/report.py`: Befunde referat_ohne_leitung / doppelte_leitung / nn_markierung / fehlende_eltern / einheit_ohne_posten mit Schwere (Warnung/Hinweis)
- Parser: `Unit.orphan_parent` merkt TTL-Eltern-URIs, die im Dokument fehlen (fehlende Elterndaten)
- API: `GET /api/documents/{uuid}/report`; UI: Tab „Bericht“ mit Doku-Auswahl, Chips, Befund-Tabelle, „Im Organigramm anzeigen“ (springt zur Einheit in der Karte)
- Tests: `tests/test_report.py` (Fixtures bericht.json + mini.ttl), API-Test, UI-DOM-Checks (44 Checks grün)

### UI-Fixes & Layout (2026-11-28)

- Upload-Bug behoben ("Auswahl -> nichts passiert"): boot() ist jetzt idempotent und stirbt nicht mehr an blockiertem localStorage/fehlendem matchMedia (try/catch-Guards); Klick direkt auf das Datei-Input bubbelt nicht mehr zur Dropzone (kein Doppel-Picker); Boot-Fehler werden im Status sichtbar; Regressionstests im UI-DOM-Check (Upload-POST, Picker-Anzahl, Storage blockiert)
- UI nutzt die volle Bildschirmbreite (kein 1400px-Cap mehr), Karte 78vh
- H/D-Schalter mit dem Theme-Symbol aus fox_netmap (🌗), aria-label bleibt "Hell/Dunkel umschalten"

### Beschlossene Vorgaben (2026-11-28)

- PDF/A-**3b** als Archivformat (W6): Quelle (JSON/TTL/CSV) wird eingebettet, XMP + sRGB-ICC + TTF-Schriften
- SVG-Rendering **serverseitig** fuer alle Layouts (auch Sunburst/Treemap); Client-JS nur Zoom/Pan/Selektion

### CI-Feedback W0/W1 (CodeQL + Trivy)

- ruff format: `docs/produktionsreife/UEBERGABE.md` per `extend-exclude` ausgenommen (ruff >= 0.14 formatiert Python-Bloecke in Markdown; Vorgabe-Doku bleibt unangetastet)
- Dockerfile: `libzstd1` mit Fix-Version installiert (CVE-2026-124851 HIGH, Trivy-Image-Gate)
- CodeQL-Alerts im PR behoben: `py/stack-trace-exposure` (ParseError mit sanitizierter `public`-Meldung, keine Exception-Texte in API-Antworten), `js/xss-through-dom` (DOMParser statt `innerHTML`), `py/incomplete-url-substring-sanitization` (verankerte URI-Pruefung im Guard-Test), `js/client-side-request-forgery` (`encodeURIComponent` auf allen dynamischen URL-Segmenten), `py/log-injection` (keine User-Werte in Logs)

### Welle 0 – Fundament

- Repo-Scaffolding nach fox_netmap-Konventionen: uv/pyproject + `uv.lock`, FastAPI + uvicorn, ruff, mypy, pytest+cov, jsdom-UI-DOM-Check, eslint, prettier, pip-audit; `scripts/gate.sh` als gemeinsames Gate lokal + CI
- Gehärtetes Docker-Image (zweistufig, Basis-Images per Digest gepinnt, non-root UID 10002, read-only Root-FS, keine Capabilities, `no-new-privileges`, Healthcheck), `docker-compose.yml`, `docker/entrypoint.sh`
- CI: `ci.yml` (Gate auf Python 3.12/3.13 + docker-Job mit Trivy-Gate, SBOM-Artefakten, Härtungs- und Smoke-Tests auf 127.0.0.1), gitleaks (volle History), CodeQL (python+javascript), `main-scan.yml` (Image :main + SBOM), `image-scan.yml` (wöchentlicher Nachscan), `release.yml` (Tag vX.Y.Z = app.**version**, Multi-Arch-Push, GitHub-Release mit SBOM + Trivy-Bericht)
- Parser für beide Quellformate: JSON-Export und TTL/RDF (W3C ORG + bundorgs) nach `app/models.py::OrgDocument`; Beispiele in `examples/` (pseudonymisiert, example.org)
- Guard gegen Realdaten: `tests/test_no_real_data.py` verbietet Original-Marker im Repo
- Doku: README (de/en), CONTRIBUTING, SECURITY, Handbuch (de/en), Sicherheit, Datenschutz, Betrieb, Architektur, Anforderungen, Entscheidungen, produktionsreife/STAND.md

### Welle 1 – Use Case 1a (Visualisierung)

- Upload einzelner/mehrerer JSON/TTL-Dateien (Drag & Drop), History in SQLite + Daten-Volume
- Interaktive barrierefreie SVG-Karte: Zoom/Pan, Klick + Tastatur (Enter) für Details pro Einheit (Rollen, Stellvertretung/N.N., Zweck, Kontakt/Adresse), Layouts Baum + Indented Tree, clientseitige Suche mit Highlight
- Export: SVG-Datei, PDF (A0–A4, Papier aus Dokument/Request), Originaldatei-Download
- REST-API v0: `POST/GET/DELETE /api/documents`, `GET /api/documents/{uuid}[/svg|/pdf|/file]`, `/api/health`, `/api/meta`
- Web-UI mit H/D-Umschalter (Hell/Dunkel, persistiert, prefers-color-scheme-Default), WCAG 2.1 AA (Skip-Link, Fokus, aria, Kontraste, reduced motion), i18n de/en
- Optionale HTTP-Basic-Auth (`ORGT_AUTH_ENABLED`), Security-Header (CSP frame-ancestors 'none' etc.), CSRF-Origin-Check, Login-Drosselung
