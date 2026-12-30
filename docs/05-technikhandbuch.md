# Technikhandbuch

Dieses Handbuch richtet sich an die Technik, die fox_orgtool installiert, betreibt und betreut.
Die Bedienung steht im [Benutzerhandbuch](02-benutzerhandbuch.md). Ergänzende Nachweise:
[Sicherheit](03-sicherheit.md), [Datenschutz](04-datenschutz.md),
[Architektur](06-architektur.md), [Organisationsmodell und Datenformat](08-organisationsmodell.md),
[Entscheidungen](entscheidungen.md). Mehrere Behörden in einem Container: [Mandantenfähigkeit](10-mandantenfaehigkeit.md)
(Konzept und Stand) und [Prüfung der Mandantentrennung](11-pruefung-mandantentrennung.md)
(Proxy-Prüfliste, Penetrationstest, Restrisiken).

## 1. Überblick

fox_orgtool ist eine Webanwendung in einem einzigen Container.

- **Server:** Python 3.14 mit FastAPI und Uvicorn, ein Prozess, Port 8477.
- **Oberfläche:** statisches HTML, CSS und JavaScript ohne Build-Schritt, Schriften lokal im
  Image. Die Karte wird serverseitig als SVG erzeugt, PDFs mit reportlab.
- **Ablage:** SQLite-Datenbank und Dateien in einem Datenverzeichnis (Volume `/data`).
- **Keine Verbindungen nach außen:** Die App ruft keine fremden Dienste auf und lädt keine
  Schriften oder Skripte von Dritten.
- **Anmeldung:** Login-Seite mit Sitzungs-Cookie, für Skripte HTTP Basic Auth.

Ablauf einer Anfrage: Upload → Prüfung und Einlesen (JSON, TTL, PDF) → Ablage in `uploads/` und
der Datenbank → Ausgabe als Karte, Bericht, PDF/A, SVG, JSON oder TTL. Mehr in
[Architektur](06-architektur.md).

## 2. Installation

### Docker Compose (empfohlen)

```bash
git clone https://github.com/KaiDeWitzka/fox_orgtool.git
cd fox_orgtool
cp .env.example .env          # Werte anpassen, mindestens ORGT_AUTH_PASS
docker compose up -d --build  # http://<host>:8477
```

`docker-compose.yml` startet den Container gehärtet: schreibgeschütztes Dateisystem, `/tmp` als
tmpfs, `no-new-privileges`, Speicherdeckel 512 MB, Prozess als UID 10002 ohne Capabilities,
Healthcheck alle 30 Sekunden. Der Host-Port lässt sich über `ORGTOOL_PORT` ändern. Das
Datenverzeichnis `./data` muss für UID 10002 beschreibbar sein.

Fertige Images liegen unter `ghcr.io/kaidewitzka/fox_orgtool` (Tags je Release, Multi-Arch).
Zu jedem Release gehören eine SBOM (CycloneDX und SPDX) und ein Trivy-Bericht.

### Runtipi

Die App steht im Runtipi-App-Store `foxhole` (Repo `KaiDeWitzka/foxhole`). Dort ist das Image per
Digest gepinnt. Nach einem Release wird der Store nachgezogen; in Runtipi genügt dann
**Update App Stores** und das Update der App. Das Formular in Runtipi fragt die wichtigsten
Einstellungen ab.

**Ein Mandant (Standard):** Ein DNS-Name (A-Eintrag auf den Runtipi-Rechner), in Runtipi beim
Freigeben der App als „Domain name“ eingetragen; Traefik holt das Zertifikat. Mehr ist nicht
nötig.

**Eigene Einstellungen** außerhalb des Formulars gehören in
`runtipi/user-config/foxhole/fox_orgtool/docker-compose.yml`. Runtipi führt die Datei mit der
Compose-Datei aus dem Store zusammen, sie bleibt bei Updates erhalten
([Runtipi: Customize app config](https://runtipi.io/docs/guides/customize-app-config)). Der
Ordnername `foxhole` ist der Name des Stores, wie er unter `runtipi/apps/` steht. Danach die App
in Runtipi neu starten.

```yaml
# runtipi/user-config/foxhole/fox_orgtool/docker-compose.yml
services:
  orgtool:
    environment:
      ORGT_FORWARDED_ALLOW_IPS: <netz von traefik, etwa 172.18.0.0/16>
      SSL_CERT_FILE: /etc/orgtool/ca-bundle.crt # nur bei eigener CA, siehe Abschnitt 4
    volumes:
      - /opt/orgtool/ca-bundle.crt:/etc/orgtool/ca-bundle.crt:ro
```

- `ORGT_FORWARDED_ALLOW_IPS` **gehört bei öffentlich erreichbaren Instanzen dazu.** Ohne den Wert
  sieht das orgtool als Adresse jedes Besuchers die von Traefik; Protokoll und Sperre nach
  Fehlversuchen werfen dann alle zusammen: Probiert ein Bot 20-mal ein falsches Passwort, ist die
  Anmeldung für alle Besucher 15 Minuten gesperrt. Runtipi bietet den Wert nicht im Formular an,
  er kommt in die Datei unter `user-config`. Das Netz zeigt
  `docker inspect fox-orgtool --format '{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{end}}'`
  (Name) und `docker network inspect <name> --format '{{(index .IPAM.Config 0).Subnet}}'`.
- Befehle für den Betreiber laufen mit `docker exec -u 10002:10002 fox-orgtool python -m app …`.

**Mehrere Mandanten:** Das orgtool erkennt den Mandanten nur am `Host`-Header. Jede Behörde
braucht einen eigenen Namen, und alle müssen beim Container ankommen:

1. **DNS:** je Mandant ein A- oder CNAME-Eintrag auf den Runtipi-Rechner, oder ein
   Wildcard-Eintrag wie `*.orgtool.example.de`.
2. **Traefik:** Runtipi leitet nur den einen „Domain name“ an die App. Für die weiteren Namen
   einen zusätzlichen Router in die Datei oben schreiben. Einstiegspunkt, Zertifikats-Resolver und
   Service aus den Labels übernehmen, die Runtipi selbst setzt
   (`docker inspect fox-orgtool --format '{{json .Config.Labels}}'`):

   ```yaml
   services:
     orgtool:
       environment:
         ORGT_MANDANTEN_MODUS: mehrere
       labels:
         traefik.http.routers.orgtool-mandanten.rule: Host(`amt-a.orgtool.example.de`) || Host(`amt-b.orgtool.example.de`)
         traefik.http.routers.orgtool-mandanten.entrypoints: <wie bei Runtipi>
         traefik.http.routers.orgtool-mandanten.tls.certresolver: <wie bei Runtipi>
         traefik.http.routers.orgtool-mandanten.service: <wie bei Runtipi>
   ```

3. **Zertifikate:** Mit Let's Encrypt über HTTP bekommt jeder Name ein eigenes Zertifikat. Ein
   Wildcard-Zertifikat braucht die DNS-Challenge in Traefik (eigene Anleitung bei Runtipi).
4. **Mandanten** mit genau diesen Namen anlegen:
   `docker exec -u 10002:10002 fox-orgtool python -m app mandant anlegen amt-a --host amt-a.orgtool.example.de`.
   Ein Name ohne Mandant bekommt 404, auch die lokale Runtipi-Adresse.
5. **Anmeldedienste:** Rückruf-Adresse und Adresse nach dem Abmelden enthalten den aufgerufenen
   Namen (`https://amt-a.orgtool.example.de/api/anmeldung/rueckruf`). Über die lokale
   Runtipi-Adresse oder IP und Port klappt die Anmeldung über einen Anmeldedienst daher nicht.

Ein bestehender Einzelbetrieb wechselt so: App in Runtipi stoppen, Sicherung des Datenordners
(Pfad unter `Mounts` in `docker inspect fox-orgtool`), dann
`mandant uebernehmen` wie in Abschnitt 11 mit demselben Image und demselben Datenordner
(`docker run --rm -u 10002:10002 -v <datenordner>:/data -e ORGT_DATA_DIR=/data <image> mandant uebernehmen …`; ohne `python -m app`, das setzt der Entrypoint davor),
danach die Datei oben anlegen und die App starten.

### Kubernetes (mehrere Behörden)

Beispiel-Manifeste für den Modus `mehrere` liegen in
[`deploy/kubernetes/`](../deploy/kubernetes/) (Kustomize): Namespace mit Pod Security Standard
`restricted`, StatefulSet, Service, Gateway API (Gateway und HTTPRoute), NetworkPolicy und eine
nächtliche Sicherung als
CronJob. Vor dem Einsatz anpassen: Image-Version mit Digest (`kustomization.yaml`), Adressen und
TLS-Secret und Gateway-Klasse (`gateway.yaml`), `ORGT_FORWARDED_ALLOW_IPS` auf das Pod-Netz des
Gateway-Controllers,
die Adressen der Anmeldedienste in der NetworkPolicy und die Größen der Volumes.

- **Eine Instanz = ein Pod.** Sitzungen, Anmeldezustände und Anfragelimits liegen im Speicher des
  Prozesses, die Daten in SQLite. Deshalb `replicas: 1`, ein eigenes Volume `ReadWriteOnce` auf
  Blockspeicher, kein NFS und kein `ReadWriteMany`. Fällt der Pod aus, startet Kubernetes ihn
  neu; während des Neustarts ist die Instanz kurz nicht erreichbar.
- **Mehr Mandanten: weitere Instanzen.** Den Ordner je Instanz kopieren (oder als Overlay
  einbinden) und Namespace, Adressen und Volumes anpassen. Jede Instanz hat ihr eigenes Register;
  welche Behörde auf welcher Instanz liegt, steht in den HTTPRoutes. Wie viele Mandanten eine
  Instanz trägt, per Lasttest bestimmen.
- **Kommandozeile:** `kubectl -n <namespace> exec fox-orgtool-0 -- python -m app mandant …`. Neue
  Adressen erst im Register (`anlegen`, `adressen`), dann in beiden HTTPRoutes eintragen. Die Pods
  laufen als 10002, `kubectl exec` braucht deshalb kein `-u`.
- **Gateway API statt Ingress:** ingress-nginx wird seit März 2026 nicht mehr gepflegt. Das
  Beispiel nutzt deshalb `gateway.networking.k8s.io/v1`; die Klasse (`gatewayClassName`) und die
  Ports der Listener hängen vom Controller ab (Traefik in k3s: Klasse `traefik`, Ports 8000/8443).
  Die HTTPS-Route reicht nur die eingetragenen Adressen weiter und entfernt `X-Forwarded-Host`,
  die HTTP-Route leitet nur auf HTTPS um. Unbekannte Adressen beantwortet der Controller selbst.
  TLS-Versionen und -Verfahren nach BSI TR-02102-2 sowie die Größengrenze für Uploads (P7) stellt
  man am Controller ein; Gateway API hat dafür keine einheitlichen Felder. Die [Prüfliste](11-pruefung-mandantentrennung.md#1-prüfliste-für-den-reverse-proxy)
  gilt sinngemäß (P1–P10, dazu P11 und P12).
- **Sicherung:** Der CronJob ruft `mandant sicherung` für jeden Mandanten auf, legt die Archive auf
  ein eigenes Volume und löscht sie nach 14 Tagen. Er läuft auf demselben Knoten wie der Pod (das
  Datenvolume ist `ReadWriteOnce`). Von dort in das Sicherungssystem des Betreibers abziehen.
- **Umzug eines Mandanten** auf eine andere Instanz (Kennung bleibt gleich):
  1. Ziel: `mandant anlegen <kennung> --host <adresse>`, dann `mandant sperren <kennung>`. Den
     Einmal-Link nicht weitergeben; das Zurückspielen ersetzt ihn.
  2. Quelle: `mandant sperren <kennung>`, `mandant sicherung <kennung> --ziel /tmp/<kennung>.tar.gz`,
     Archiv mit `kubectl cp` zur Ziel-Instanz kopieren.
  3. Ziel: `mandant wiederherstellen <kennung> --quelle … --bestaetigen <kennung>`. Limits und
     freigegebene Anmeldedienst-Adressen stehen im Register und nicht in der Sicherung: mit
     `limits` und `anmeldedienst-hosts` neu setzen. Dann `entsperren`.
  4. Die Adresse aus den HTTPRoutes der Quelle in die der Ziel-Instanz verschieben, Archive in
     `/tmp` löschen.
  5. Nach Prüfung in der Quelle `mandant loeschen <kennung> --bestaetigen <kennung>`.

### Ohne Docker (Entwicklung)

```bash
uv sync && npm ci
uv run python -m app web      # http://127.0.0.1:8477, nur Loopback
```

### Erste Anmeldung

Beim ersten Start legt die App die Kennung `admin` an (Name über `ORGT_AUTH_USER`).

- Ist `ORGT_AUTH_PASS` gesetzt, gilt dieses Passwort. Es wird bei jedem Start erneut gesetzt, das
  ist auch der Weg, ein vergessenes Admin-Passwort zurückzusetzen.
- Sonst erzeugt die App ein Zufallspasswort und legt es in `<data>/initial-admin-password.txt` ab
  (Rechte 0600). Nach der ersten Anmeldung die Datei löschen und weitere Kennungen unter
  **Einstellungen › Benutzer & Rollen** anlegen.

## 3. Konfiguration

Alle Einstellungen sind Umgebungsvariablen mit dem Präfix `ORGT_`. Vorlage: `.env.example`.

| Variable                      | Standard     | Bedeutung                                                                          | Im Tab änderbar |
| ----------------------------- | ------------ | ---------------------------------------------------------------------------------- | --------------- |
| `ORGT_DATA_DIR`               | `./data`     | Datenverzeichnis; im Container `/data`                                             | nein            |
| `ORGT_HOST`                   | `127.0.0.1`  | Bind-Adresse; Compose setzt `0.0.0.0`                                              | nein            |
| `ORGT_PORT`                   | `8477`       | Port im Container                                                                  | nein            |
| `ORGT_AUTH_ENABLED`           | `true`       | Anmeldung erforderlich; `false` nur für lokale Entwicklung                         | nein            |
| `ORGT_AUTH_USER`              | `admin`      | Name der ersten Admin-Kennung                                                      | nein            |
| `ORGT_AUTH_PASS`              | leer         | Passwort dieser Kennung (Geheimnis, nie einchecken)                                | nein            |
| `ORGT_FORWARDED_ALLOW_IPS`    | leer         | IPs eines vorgeschalteten Proxys, dem `X-Forwarded-*` vertraut wird                | nein            |
| `ORGT_MANDANTEN_MODUS`        | `einzeln`    | `einzeln` (eine Behörde) oder `mehrere` (Mandanten nach Adresse, siehe unten)      | nein            |
| `ORGT_LANG`                   | `de`         | Sprache der Oberfläche (`de`, `en`)                                                | ja              |
| `ORGT_THEME`                  | `auto`       | Farbthema (`auto`, `hell`, `dunkel`)                                               | ja              |
| `ORGT_MAX_UPLOAD_MB`          | `25`         | Größe je Datei in MB, höchstens 64                                                 | ja              |
| `ORGT_MAX_FILES_PER_REQUEST`  | `20`         | Dateien je Upload, höchstens 20                                                    | ja              |
| `ORGT_RETENTION_DAYS`         | `90`         | Aufbewahrungsfrist der Stände in Tagen                                             | ja              |
| `ORGT_MAX_DOCUMENTS`          | `20`         | Höchstzahl der Stände, mindestens 1                                                | ja              |
| `ORGT_BRAND_MAP`              | `true`       | Branding-Profil färbt die Karte                                                    | ja              |
| `ORGT_BRAND_EXPORT`           | `false`      | Branding-Profil färbt auch SVG und PDF                                             | ja              |
| `ORGT_PSEUDONYM_VORLAGE`      | `Person {n}` | Ausgabeform der Pseudonyme, `{n}` = laufende Nummer                                | ja              |
| `ORGT_PSEUDONYM_KLARTEXT_BIS` | `keine`      | Leitungsposten im Klartext bis `leitung`, `sts`, `abteilung` oder `unterabteilung` | ja              |
| `ORGT_ORG_ART`                | `verwaltung` | Organisationsart: `verwaltung`, `unternehmen`, `bildung` oder `eigene`             | ja              |

**Vorrang:** Was die Verwaltung im Tab **Einstellungen** speichert, steht in der Tabelle
`settings` der Datenbank und gewinnt beim nächsten Start gegen die Umgebung. Die Umgebung ist
also nur der Startwert. Ungültige gespeicherte Werte werden mit einer Warnung im Log ignoriert.
`GET /api/settings` liefert nur die änderbaren Werte, nie Geheimnisse.

`docker-compose.yml` reicht alle Variablen mit ihrem Standard durch (Block `x-orgt-env`); eigene
Werte gehören in `.env`. Ein Test hält die Compose-Datei mit `app/config.py` gleich.

**Hinter einem Reverse Proxy:** TLS am Proxy beenden, die App nur intern erreichbar machen und
`ORGT_FORWARDED_ALLOW_IPS` auf die IP des Proxys setzen. Der Proxy muss den `Host`-Header
unverändert weitergeben, weil schreibende Anfragen einen passenden `Origin` verlangen
(CSRF-Schutz).

### Mehrere Behörden (Mandanten)

Mit `ORGT_MANDANTEN_MODUS=mehrere` bedient ein Container mehrere Behörden, strikt getrennt
(Konzept: [Mandantenfähigkeit](10-mandantenfaehigkeit.md)). Alle Schritte des Konzepts sind
umgesetzt. Vor der Inbetriebnahme die
[Prüfliste für den Reverse-Proxy](11-pruefung-mandantentrennung.md#1-prüfliste-für-den-reverse-proxy)
abarbeiten.

- **Adresse bestimmt den Mandanten:** Jede Behörde bekommt eine eigene Adresse, etwa
  `amt-a.orgtool.example.org`. Der Mandant ergibt sich nur aus dem `Host`-Header;
  `X-Forwarded-Host` zählt nicht. Der Reverse-Proxy muss den `Host` deshalb unverändert
  weitergeben. Unbekannte oder gesperrte Adressen bekommen 404.
- **Daten je Mandant:** `ORGT_DATA_DIR/mandanten/<kennung>/` mit eigener Datenbank, Uploads,
  Pseudonym-Zuordnungen, Branding und Benutzern (Rechte `0700`). Das Register
  `ORGT_DATA_DIR/mandanten.json` (`0600`) enthält nur Kennung, Anzeigename, Adressen und Status.
- **ID und Anzeigename:** Die Kennung ist die feste ID des Mandanten (Ordner, Sicherung,
  Protokoll, alle Befehle). Ohne vorgegebene Kennung vergibt `anlegen` eine UUID. Nach außen, etwa
  unter „Abmelden“, steht der Anzeigename mit Großbuchstaben, Leerzeichen und Umlauten (bis 120
  Zeichen, je Mandant eindeutig). Nach einer Wahl ändert `umbenennen` den Namen und `adressen` die
  Adresse; Daten werden dabei nicht verschoben.
- **Anmeldung:** Jeder Mandant hat eigene Benutzer und Sitzungen. Eine Sitzung oder ein
  Basic-Auth-Zugang gilt nur für die eigene Adresse. `ORGT_AUTH_USER`/`ORGT_AUTH_PASS` gelten im
  Modus `mehrere` in keinem Mandanten. Ohne `ORGT_AUTH_ENABLED=true` startet der Modus nicht.
- **Einstellungen** im Tab gelten je Mandant; die Umgebung liefert nur die Startwerte.
- **Verwaltung** über die Kommandozeile (Abschnitt 11). Änderungen am Register wirken ohne
  Neustart.
- **Erster Administrator:** `anlegen` gibt einen Einmal-Link `https://<adresse>/einrichten#…` aus
  (72 Stunden, einmal nutzbar). Gespeichert ist nur sein Hash. Den Link nur an die Behörde geben;
  ein neuer Link (`einladen`) macht den alten ungültig. Das Passwort muss mindestens 12 Zeichen
  haben.
- **Healthcheck:** `/api/health` antwortet auf jeder Adresse.
- **Sitzungscookie:** bei HTTPS mit dem Präfix `__Host-` (nur `Secure`, `Path=/`, ohne `Domain`);
  keine andere Adresse kann es setzen. Hinter einem Proxy deshalb `X-Forwarded-Proto: https`
  weitergeben.

### Organisationsart

Jeder Mandant wählt im Tab **Einstellungen** eine Organisationsart (`org_art`, Standard
`verwaltung`, Umgebungsvariable `ORGT_ORG_ART` als Vorgabe): `verwaltung`, `unternehmen`,
`bildung` oder `eigene`. Sie legt fest, welche Einheitentypen auf welcher Ebene stehen
(`app/orgart.py`, Tabellen in `app/colors.py`). Das gilt für Farbschema „Ebenen“, Zeilen im Baum,
Kennzahlen je Ebene, SVG, PDF und API v1. Die Middleware setzt die Art je Anfrage aus den
Einstellungen des Mandanten; Kommandozeile und Aufrufe ohne Anfrage gliedern wie die Verwaltung.

- **Verwaltung:** wie bisher nach Träger, Bund und Land nach GGO, Kommune nach Organisationsmodell
  (`docs/08-organisationsmodell.md`).
- **Unternehmen:** Unternehmensleitung (Unternehmen, GmbH, Vorstand, Geschäftsführung …) →
  Bereich/Ressort → Abteilung → Team/Gruppe.
- **Bildung:** Leitung (Volkshochschule, Schule, Hochschule, Direktion …) → Fachbereich/Fakultät →
  Programmbereich/Institut → Team/Lehrstuhl.
- **Eigene Organisation:** die Ebenen, die der Assistent in die Datei schreibt (`document.levels`
  bzw. `orgt:ebenen`, `docs/09-dateiformate.md`); ohne sie nur der Aufbau. Ebenen in einer Datei
  gelten in jeder Art und jeder Instanz (Profil `dokument` in `orgart.profil_von`).

Unbekannte Typen stehen eine Ebene unter der übergeordneten Einheit, Stäbe auf der Ebene ihrer
Einheit. Abteilungs- und Referatszahlen nach GGO liefert der Bericht nur für Bund und Land. Das
Dateiformat ändert sich nicht.

**Art je Organigramm (D-119):** Im Assistenten wird die Art in Schritt 1 gewählt (vorbelegt mit
`org_art`) und als `document.orgArt` bzw. `orgt:organisationsart` gespeichert. Eine Art in der Datei
gilt vor der Voreinstellung des Mandanten (`orgart.art_von`), auch für Bericht und Klartext-Stufen;
eigene Ebenen (`levels`) gehen beiden vor. Die Einstellung `org_art` ist damit die Voreinstellung für
Texte, hochgeladene Dateien ohne Angabe und den Assistenten.

Außerhalb der Verwaltung gilt außerdem:

- **Texte:** Überschreibungen je Art in `app/static/i18n.js` (`I18N_ART`, de/en), etwa „Ihr
  Unternehmen“ statt „Ihre Behörde“ und „Aufgabenverteilung“ statt „Geschäftsverteilungsplan“.
  `/api/meta` liefert `org_art`. Die Anmeldeseite ist für alle Arten neutral formuliert
  („Anmeldedienst Ihrer Organisation“).
- **Assistent:** Vorlagen `unternehmen`, `bildung` und `eigene` (`app/wizard.py`, `ART_VORLAGEN`);
  bei `eigene` kommen die Ebenen als `levels` im Payload (bis zu vier, streng geprüft). Die
  Oberfläche schickt `org.vorlage` statt `org.carrier`; Träger, Behördenstufe, Bundesland und
  Gemeindeschlüssel lehnt der Server dann ab.
- **Bericht:** kein Hinweis `traeger_unklar`, Typen der Art gelten nicht als `typ_unbekannt`, in der
  eigenen Organisation keine Bezeichnung.
- **Beispiele:** `examples/unternehmen-beispiel.json` und `examples/vhs-beispiel.json` (im Image,
  `example.org`); „Beispiel ansehen“ zeigt die Beispiele der Art, bei `eigene` alle.

### Einzelbetrieb auf Mandanten umstellen

Der bisherige Bestand wird der erste Mandant, weitere kommen mit `mandant anlegen` dazu.
`uebernehmen` verschiebt Datenbank, Uploads, Pseudonym-Zuordnungen, Branding und Benutzer; der
Container muss dabei gestoppt sein. Vorher den Datenordner sichern.

**Docker Compose aus dem Quellcode** (Installation wie in Abschnitt 2), alle Befehle im
Repo-Ordner:

```bash
docker compose stop orgtool
sudo tar -czpf ~/orgtool-vor-mandanten.tar.gz data   # Sicherung, Rechte bleiben erhalten
git pull && docker compose build orgtool
docker compose run --rm --no-deps -u 10002:10002 orgtool \
  mandant uebernehmen amt-a --name "Amt A" --host amt-a.example.org   # ohne amt-a: UUID als ID
echo "ORGT_MANDANTEN_MODUS=mehrere" >> .env           # steht der Wert schon in .env: dort ändern
docker compose up -d orgtool
docker compose exec -u 10002:10002 orgtool python -m app mandant liste
```

Git ignoriert `.env` und `data/`; spätere Updates laufen wie bisher mit
`git pull && docker compose up -d --build orgtool`.

**Runtipi:** wie im Abschnitt Runtipi (Abschnitt 2), mit `docker run` auf den Datenordner der App
und der Datei in `user-config`.

**Befehlsform:** Bei `docker run` und `docker compose run` setzt der Entrypoint des Images
`python -m app` selbst davor; der Befehl beginnt mit dem Unterbefehl (`mandant …`). Bei
`docker exec` und `docker compose exec` läuft kein Entrypoint, dort gehört `python -m app` dazu.

Jeder Mandant braucht einen Namen im DNS, der auf den Rechner zeigt; aufgerufen über einen Namen
ohne Mandanten oder über die IP-Adresse antwortet das orgtool mit 404.

### Zurück in den Einzelbetrieb

`mandant uebernehmen` verschiebt die Daten nach `mandanten/<kennung>/`. Stellt man nur
`ORGT_MANDANTEN_MODUS` zurück, startet das orgtool deshalb **leer**: Der Einzelbetrieb liest nur
das Datenverzeichnis selbst, die Mandanten liegen unangetastet, aber unsichtbar daneben. Den
gewünschten Mandanten holt `mandant zurueckholen` zurück; alle Stände, auch die aus dem
Mandantenbetrieb, Benutzer und Einstellungen bleiben erhalten.

```bash
docker compose stop orgtool
sudo tar -czpf ~/orgtool-vor-einzelbetrieb.tar.gz data   # Sicherung, Rechte bleiben erhalten
docker compose run --rm --no-deps -u 10002:10002 orgtool \
  mandant zurueckholen amt-a --bestaetigen amt-a
# ORGT_MANDANTEN_MODUS in .env auf einzeln setzen oder die Zeile entfernen
docker compose up -d orgtool
```

**Runtipi:** App in Runtipi stoppen, dann `docker run` wie beim Umstellen mit
`mandant zurueckholen <kennung> --bestaetigen <kennung>`. In der Datei unter `user-config`
`ORGT_MANDANTEN_MODUS` und die Router-Labels der Mandanten entfernen, App starten.

- Liegen im Datenverzeichnis schon Daten aus einem neuen Einzelbetrieb (`orgtool.db`,
  `users.json`, …), bricht der Befehl ab und ändert nichts. Diese Daten erst sichern und
  wegräumen.
- Ein Nutzungsprotokoll von vor der Umstellung bleibt als `protokoll-bis-<zeitpunkt>/` erhalten;
  das Protokoll des Mandanten wird zu `protokoll/`. Die Hash-Ketten bleiben getrennt und prüfbar.
- Weitere Mandanten bleiben unter `mandanten/` und im Register, sind im Einzelbetrieb aber nicht
  erreichbar; der Befehl nennt sie. Vorher sichern (`mandant sicherung`) oder später wieder in den
  Mandantenbetrieb wechseln.
- Der Befehl läuft in beiden Modi und landet im Betreiberprotokoll.

### Protokolle

- **Betreiberprotokoll** `ORGT_DATA_DIR/betreiber-protokoll.jsonl`: jede Aktion der Kommandozeile
  (`anlegen`, `einladen`, `adressen`, `sperren`, `entsperren`, `uebernehmen`, `loeschen`) mit
  Zeit, Mandant und Adressen, nie Einmal-Links. `python -m app mandant protokoll [--pruefen]`.
- **Nutzungsprotokoll** je Mandant `protokoll/nutzung-JJJJ-MM.jsonl` im Mandantenverzeichnis (im
  Modus `einzeln` im Datenverzeichnis): Anmeldungen (mit Kennung und IP; unbekannte Namen als
  „(unbekannt)“), Abmeldungen, Einrichtung über den Einmal-Link und jede erfolgreiche schreibende
  Anfrage mit Methode, Pfad, Status und Kennung, ohne Inhalte. Prüfen und Vorschauen schreiben
  nichts. Der Behördenadministrator sieht es im Tab **Einstellungen** und über
  `GET /api/protokoll[?format=jsonl]`. Aufbewahrung wie die Stände (`ORGT_RETENTION_DAYS`, je
  Monatsdatei).
- **Hash-Kette:** Jede Zeile trägt den Hash der Vorzeile; Ändern, Löschen oder Einfügen einer Zeile
  fällt beim Prüfen auf. Wer die ganze Datei neu schreibt, fällt nicht auf. Für Revisionssicherheit
  die Dateien regelmäßig in ein anderes System (etwa ein SIEM) abziehen.

## 4. Benutzer, Rollen und Anmeldung

- **Rollen:** `view` (lesen und exportieren), `editor` (zusätzlich hochladen, bearbeiten,
  pseudonymisieren, einreichen), `admin` (zusätzlich freigeben, löschen, Einstellungen, Benutzer).
- **Kennungen** verwaltet die Verwaltung in der Oberfläche oder per `POST /api/users`
  (anlegen oder Passwort und Rolle ändern) und `DELETE /api/users/{name}`. Name 2–32 Zeichen
  (`A-Z a-z 0-9 _ . -`), Passwort mindestens 12 Zeichen (wie beim Einmal-Link). Mindestens eine Admin-Kennung bleibt
  immer bestehen.
- **Ablage:** `<data>/users.json` mit PBKDF2-Hashes, nie Klartext.
- **Sitzungen:** Cookie `orgtool_session` (HttpOnly, SameSite=Lax), 12 Stunden gültig, nur im
  Arbeitsspeicher: Ein Neustart meldet alle ab. Pro Kennung gilt eine Sitzung; eine neue
  Anmeldung beendet die alte. Höchstens 200 Sitzungen insgesamt.
- **Basic Auth:** Für Skripte und API-Clients gilt parallel `Authorization: Basic …`, unabhängig
  von Sitzungen.
- **Schutz gegen Raten:** nach 5 Fehlversuchen je Kennung oder 20 je IP in 15 Minuten ist die
  Anmeldung 15 Minuten gesperrt. Als Fehlversuch zählen nur mitgeschickte, falsche Zugangsdaten
  (Passwort, Code der Zwei-Faktor-Anmeldung, Basic Auth, Einmal-Link), keine Aufrufe ohne
  Anmeldung wie die von Scannern auf `/.env` (D-120). Die Sperre liegt im Speicher, ein Neustart
  hebt sie auf. Hinter einem Proxy braucht sie die echte Adresse der Besucher
  (`ORGT_FORWARDED_ALLOW_IPS`, Abschnitt 2).
- **Ohne Anmeldung erreichbar:** `/api/health`, `/api/v1/health`, die Login-Seite, statische
  Dateien sowie `/branding.css` und `/branding/logo` (für die gefärbte Login-Seite, ohne
  Organigramm-Daten), `/einrichten` und `/api/einrichten` (Einmal-Link), `/api/anmeldung/start`
  und `/api/anmeldung/rueckruf` (Anmeldedienst), `/api/anmeldung/saml` und
  `/api/anmeldung/saml/metadata` (SAML) und `/api/anmeldedienst/oeffentlich` (nur eingeschaltet
  ja/nein und Anzeigename).

### Passwort ändern und Notfallzugang

Passwörter haben mindestens 12 Zeichen, im Formular, über die API und beim Einmal-Link
(`app/users.py`, `MIN_PASSWORT`). Für die Kennung `admin`, den Notfallzugang neben einem
Anmeldedienst, gibt es drei Wege:

| Lage                                  | Weg                                                                                                                           |
| ------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| Ein Administrator kommt hinein        | **Einstellungen → Benutzer & Rollen**: Name, neues Passwort, Rolle, speichern (`POST /api/users`); Zwei-Faktor bleibt         |
| Mehrere Mandanten, niemand kommt rein | `python -m app mandant einladen <id> --benutzer admin`: Einmal-Link, 72 Stunden; setzt Passwort und Zwei-Faktor neu           |
| Einzelbetrieb, niemand kommt rein     | `ORGT_AUTH_PASS` in der `.env` setzen und den Container neu starten: Der Start überschreibt das Passwort von `ORGT_AUTH_USER` |

Mit Docker Compose aus dem Quellcode:

```bash
docker compose exec -u 10002:10002 orgtool python -m app mandant einladen amt-a --benutzer admin
# Einzelbetrieb: Passwort in .env eintragen, dann
docker compose up -d orgtool
```

`ORGT_AUTH_PASS` gilt bei jedem Start; bleibt der Wert stehen, setzt ein späterer Neustart ein in
der Oberfläche geändertes Passwort wieder zurück. Nach dem Zurücksetzen den Wert daher aus der
`.env` nehmen oder dort mitpflegen. Zwei-Faktor einer Kennung setzt ein Administrator unter
**Benutzer & Rollen → Zwei-Faktor zurücksetzen** zurück (`DELETE /api/users/{name}/zwei-faktor`).

### Zwei-Faktor-Anmeldung (lokale Konten)

Jedes lokale Konto aus der Benutzerverwaltung kann im Tab **Einstellungen** eine
Zwei-Faktor-Anmeldung mit einer Authenticator-App einrichten (TOTP nach RFC 6238: HMAC-SHA1, 6
Stellen, 30 Sekunden, ein Zeitschritt Spielraum). Für Administratoren dringend empfohlen.

- Einrichten: Schlüssel bzw. `otpauth://`-Link in der App eintragen, mit einem Code bestätigen
  (`POST /api/zwei-faktor/start`, `/bestaetigen`). Abschalten nur mit einem gültigen Code
  (`/aus`).
- Anmeldung: Nach dem Passwort fragt die Anmeldeseite den Code ab. Jeder Code gilt nur einmal;
  falsche Codes zählen als Fehlversuch (Drosselung).
- Basic Auth ist für Konten mit Zwei-Faktor gesperrt, weil sie keinen Code mitschicken kann. Für
  Skripte ein eigenes Konto ohne Verwaltungsrechte anlegen.
- Gerät verloren: Ein anderer Administrator setzt die Zwei-Faktor-Anmeldung in der
  Benutzerliste zurück (`DELETE /api/users/{name}/zwei-faktor`), oder der Betreiber stellt mit
  `mandant einladen` einen Einmal-Link aus; das Einlösen setzt Passwort und Zwei-Faktor neu.
- Der Schlüssel liegt in `users.json` (`0600`); Konten aus Anmeldedienst oder Verzeichnis nutzen
  die Zwei-Faktor-Anmeldung ihres Dienstes.

### Anmeldedienst (OpenID Connect, OAuth 2.0)

Der Behördenadministrator richtet den Anmeldedienst im Tab **Einstellungen** ein
(`GET/PUT/DELETE /api/anmeldedienst`, nur `admin`). Die Konfiguration liegt in
`anmeldedienst.json` (`0600`) im Daten- bzw. Mandantenverzeichnis; das Client-Secret wird nie
ausgeliefert.

- **Ablauf:** Authorization Code Flow mit PKCE (`S256`). `state` wird serverseitig mit dem
  Mandanten abgelegt (10 Minuten, einmal nutzbar) und zusätzlich als Cookie `orgtool_anmeldung`
  (Pfad `/api/anmeldung`) an den Browser gebunden. Rückruf-Adresse:
  `https://<adresse>/api/anmeldung/rueckruf`; sie steht in den Einstellungen und wird beim
  Anmeldedienst eingetragen.
- **OpenID Connect:** Discovery über `<issuer>/.well-known/openid-configuration`, ID-Token mit dem
  Schlüssel aus `jwks_uri` geprüft (nur asymmetrische Verfahren RS/PS/ES, `iss`, `aud`, `exp`,
  `iat`, `sub`, `nonce`). Fehlt das Gruppenfeld im ID-Token, wird der Benutzerinfo-Endpunkt
  gefragt. Discovery und Schlüssel werden eine Stunde zwischengespeichert.
- **Abmelden (OpenID Connect):** Nennt die Discovery einen `end_session_endpoint` auf einer
  freigegebenen Adresse, leitet das Abmelden im Tool dorthin weiter (RP-Initiated Logout mit
  `client_id`, `id_token_hint` und `post_logout_redirect_uri`). Damit endet auch die Sitzung beim
  Anmeldedienst. Beim Dienst `https://<adresse>/login` als erlaubte Adresse nach dem Abmelden
  eintragen (Keycloak: „Valid post logout redirect URIs“); sie steht in den Einstellungen. Das
  ID-Token liegt dafür nur im Speicher des Servers und fällt mit der Sitzung weg. OAuth 2.0 kennt
  kein Abmelden beim Dienst, SAML Single Logout ist nicht umgesetzt (Restrisiko R6).
- **OAuth 2.0:** Autorisierungs-, Token- und Benutzerinfo-URL werden eingetragen; Benutzername
  und Gruppen kommen vom Benutzerinfo-Endpunkt. Verschachtelte Felder mit Punkt, etwa
  `realm_access.roles`.
- **Rollen:** Gruppen je Rolle; die höchste passende Rolle gilt, ohne passende Gruppe kein
  Zugang. Die Rolle steht in der Sitzung. Wird der Dienst ausgeschaltet oder entfernt, enden diese
  Sitzungen sofort.
- **Lokale Konten:** bleiben als Notfallzugang. Mit „Lokale Anmeldung nur noch für
  Administratoren“ lehnt die Anmeldeseite andere lokale Konten ab (Basic Auth für Skripte bleibt).
- **Freigabe der Adressen (Modus `mehrere`):** Der Server stellt Anfragen an den Anmeldedienst.
  Damit ein Behördenadministrator ihn nicht auf beliebige, auch interne Adressen richten kann,
  gibt der Betreiber die Hosts je Mandant frei:
  `python -m app mandant anmeldedienst-hosts amt-a --host anmeldung.example.org`. Ohne Freigabe
  lässt sich kein Dienst einrichten; auch die Adressen aus der Discovery müssen freigegeben sein.
  Der Befehl ersetzt die Liste: Alle Hosts eines Mandanten in einem Aufruf angeben (`--host` je
  Host, auch der des Verzeichnisdienstes), sonst fällt eine bestehende Anmeldung weg.
  Nur `https`, keine Weiterleitungen, 10 Sekunden Zeitlimit, Antworten bis 1 MB.
- **SAML 2.0:** Anfrage per HTTP-Redirect, Antwort per HTTP-POST an `/api/anmeldung/saml`
  (Assertion Consumer Service); Metadaten des Tools unter `/api/anmeldung/saml/metadata`.
  Eingetragen werden SSO-Adresse, Entity-ID und Signaturzertifikat (PEM) des Anmeldedienstes;
  die Entity-ID des Tools ist ohne Eintrag die Adresse der Metadaten. Die Signatur (Response oder
  Assertion) prüft `signxml`; gelesen wird nur der signierte Teil (gegen Signature Wrapping), genau
  eine Assertion. Geprüft werden Status, Aussteller, `NotBefore`/`NotOnOrAfter`, `Audience`,
  `Recipient` und `InResponseTo` (eigene, einmalige Anfrage). XML ohne DTD und Entitäten.
  Benutzername aus einem Attribut oder `NameID`, Gruppen aus einem Attribut. Verschlüsselte
  Assertions werden nicht unterstützt. **SAML braucht HTTPS:** Das Cookie, das die Anmeldung an den
  Browser bindet, muss beim POST des Anmeldedienstes mitkommen (`SameSite=None; Secure`).
- **Nicht vorgesehen:** Bürgerkonten wie BundID.

### Verzeichnisdienst (AD/LDAP)

Im Tab **Einstellungen** (`GET/PUT/DELETE /api/verzeichnis`, nur `admin`; Ablage
`verzeichnis.json`, `0600`). Anmeldung im normalen Anmeldeformular, wenn kein lokales Konto passt
(Basic Auth bleibt lokal).

- Nur verschlüsselt: `ldaps://` oder `ldap://` mit StartTLS; das Zertifikat wird immer geprüft
  (Systemzertifikate des Images, eigene CA siehe unten).
- Ablauf: mit dem Dienstkonto (nur Leserechte) binden, den Benutzer mit dem Filter suchen
  (Standard `(sAMAccountName={name})`, der Name wird für LDAP maskiert), genau ein Treffer, dann
  als Benutzer binden. Leere Passwörter werden vorher abgelehnt (keine anonyme Bindung).
- Gruppen aus `memberOf`; eingetragen als DN oder CN, Groß- und Kleinschreibung egal. Höchste
  Rolle gewinnt, ohne Gruppe kein Zugang. Die Rolle steht in der Sitzung; Ausschalten oder
  Entfernen beendet diese Sitzungen.
- Das Passwort läuft hier durch den Server des Tools (anders als bei OpenID Connect und SAML); es
  wird weder gespeichert noch protokolliert.
- Im Modus `mehrere` gilt dieselbe Freigabe der Hosts wie beim Anmeldedienst
  (`mandant anmeldedienst-hosts`).

### Eigene Zertifizierungsstelle (CA) der Behörde

Anmeldedienst und Verzeichnisdienst werden nur mit gültigem Zertifikat angesprochen. Stammt das
Zertifikat von einer behördeninternen CA, muss der Container ihr vertrauen. Dafür ein
CA-Bündel aus den Systemzertifikaten und der eigenen CA bauen und mit `SSL_CERT_FILE` angeben.
Die Variable ersetzt die Systemzertifikate, darum gehören beide in das Bündel; sonst scheitern
Anmeldedienste mit öffentlichem Zertifikat.

```bash
cat /etc/ssl/certs/ca-certificates.crt behoerden-ca.crt > /opt/orgtool/ca-bundle.crt
```

```yaml
# docker-compose.override.yml
services:
  orgtool:
    environment:
      SSL_CERT_FILE: /etc/orgtool/ca-bundle.crt
    volumes:
      - /opt/orgtool/ca-bundle.crt:/etc/orgtool/ca-bundle.crt:ro
```

Gilt für OpenID Connect, OAuth 2.0 und LDAPS/StartTLS gleichermaßen (im Testbetrieb auf
Keycloak und Windows Server 2022 geprüft). In Kubernetes das Bündel als ConfigMap einhängen und
`SSL_CERT_FILE` im StatefulSet setzen. Nach einem Wechsel der CA das Bündel neu bauen und den
Container neu starten.

## 5. Daten und Aufbewahrung

Inhalt des Datenverzeichnisses (`/data` im Container, Rechte nur für UID 10002):

| Pfad                         | Inhalt                                                             |
| ---------------------------- | ------------------------------------------------------------------ |
| `orgtool.db`                 | SQLite (WAL): Stände, Status, Einstellungen                        |
| `uploads/<uuid><endung>`     | hochgeladene Originaldateien; der Originalname steht nur in der DB |
| `pseudonym/<uuid>.json`      | Zuordnung Name → Pseudonym je Organigramm (Verzeichnis 0700)       |
| `branding/`                  | Branding-Profil und Logo (0600), nur wenn gesetzt                  |
| `users.json`                 | Kennungen mit Passwort-Hashes                                      |
| `initial-admin-password.txt` | nur ohne `ORGT_AUTH_PASS`, nach der ersten Anmeldung löschen       |

**Aufbewahrung:** Stände älter als `ORGT_RETENTION_DAYS` und alles über `ORGT_MAX_DOCUMENTS`
(älteste zuerst) wird beim Upload und beim Start gelöscht, samt Datei und Pseudonym-Zuordnung.
Ausgenommen ist je Organigramm (gleicher Titel) der neueste freigegebene Stand. Senkt die
Verwaltung Frist oder Höchstzahl, zeigt die Oberfläche vorher, wie viele Stände wegfallen.

**Beispiele:** Das Image enthält unter `/app/examples/` die fiktiven Beispiele für **Beispiel
ansehen** (nur `example.org`).

**Originaldaten** gehören nie ins Repository, auch nicht in Tickets oder Commit-Nachrichten. Ein
Test (`tests/test_no_real_data.py`) und gitleaks prüfen das in der CI.

## 6. Sicherung und Wiederherstellung

- **Sichern:** das ganze Datenverzeichnis. Die Datenbank läuft im WAL-Modus; im laufenden Betrieb
  konsistent mit `sudo sqlite3 data/orgtool.db ".backup /sicherung/orgtool.db"` sichern und
  `uploads/`, `pseudonym/`, `branding/` und `users.json` mitkopieren. Alternativ den Container
  kurz stoppen und das Verzeichnis kopieren.
- **Wiederherstellen:** Container stoppen, Verzeichnis zurückspielen, Rechte für UID 10002
  setzen, Container starten.
- `sqlite3` ist nicht im Image; der `.backup`-Befehl läuft auf dem Rechner (Paket `sqlite3`) und
  braucht dort root, weil die Dateien nur UID 10002 gehören (Verzeichnisse `0700`, Dateien
  `0600`). Am einfachsten und immer konsistent ist die Sicherung bei gestoppter App:

  ```bash
  # Compose (im Ordner mit docker-compose.yml)
  docker compose stop orgtool
  sudo tar -czpf ~/orgtool-$(date +%F).tar.gz data
  docker compose start orgtool
  # Zurückspielen
  docker compose stop orgtool
  sudo rm -rf data && sudo tar -xzpf ~/orgtool-<datum>.tar.gz
  docker compose start orgtool
  ```

  **Runtipi:** App in Runtipi stoppen, dann mit dem Datenordner der App
  (`runtipi/app-data/<store>/fox_orgtool/data`) genauso `sudo tar -C <ordner>/.. -czpf … data`,
  App starten. Wer die Sicherung von Runtipi nutzt, öffnet das Archiv einmal und prüft, ob
  `orgtool.db` darin ist: Die Dateien sind nur für UID 10002 lesbar.

- `-p` erhält Eigentümer und Rechte. Ohne `-p` (oder nach dem Kopieren mit anderen Werkzeugen)
  vor dem Start `sudo chown -R 10002:10002 data` und `sudo chmod -R u=rwX,go= data`.
- Die Sicherung enthält Personendaten und Passwort-Hashes; sie gehört an einen entsprechend
  geschützten Ort, verschlüsselt, wenn sie den Rechner verlässt (etwa `gpg --symmetric` oder ein
  verschlüsseltes Sicherungsziel; BSI-Grundschutz CON.3, DSGVO Art. 32).
- **Wiederherstellung üben:** Eine Sicherung gilt erst als brauchbar, wenn sie sich zurückspielen
  lässt. Mindestens nach jeder Umstellung und sonst regelmäßig (etwa vierteljährlich) auf einer
  Testinstanz zurückspielen und anmelden.
- **Mehrere Behörden:** je Mandant `python -m app mandant sicherung <kennung> --ziel <datei.tar.gz>`
  im laufenden Betrieb. Das Archiv (`0600`) enthält `manifest.json` mit Kennung, Zeitpunkt und
  SHA-256 je Datei. Zurückspielen nur in denselben, gesperrten Mandanten:
  `sperren`, `wiederherstellen <kennung> --quelle <datei> --bestaetigen <kennung>`, `entsperren`.
  Geprüft werden Kennung, jeder Pfad (keine absoluten Pfade, kein `..`, keine Links) und jede
  Prüfsumme, erst dann wird das Verzeichnis ausgetauscht. Das Archiv taugt auch als Export, wenn
  eine Behörde den Betreiber wechselt.

## 7. Aktualisieren

- **Compose:** `docker compose pull && docker compose up -d` (oder neu bauen). Die Datenbank wird
  beim Start bei Bedarf selbst angepasst.
- **Runtipi:** nach dem Nachziehen von `foxhole` **Update App Stores**, dann die App
  aktualisieren. Runtipi erkennt Updates an `tipi_version`.
- **Versionen:** Die Version steht in `app/__init__.py`; ein Tag `vX.Y.Z` löst `release.yml` aus
  (Multi-Arch-Image, SBOM, Trivy-Bericht am Release). Änderungen stehen in `CHANGELOG.md`.
- **Browser-Cache:** Seiten und Skripte gehen mit `Cache-Control: no-cache` hinaus, der Browser
  fragt nach einem Update also nach. Versionen bis 1.2.4 schickten die Seiten ohne diesen Kopf.
  Nach dem ersten Update von dort kann ein Browser noch die alte Seite zeigen; die Oberfläche
  meldet das und bittet um Neuladen mit Strg+F5 (Mac: Cmd+Umschalt+R). Den Beschäftigten das beim
  Update ankündigen.
- **Sicherheitsupdates:** Basis-Images sind per Digest gepinnt. Dependabot schlägt neue Versionen
  der GitHub Actions monatlich in einem gemeinsamen PR vor; Kai prüft und merged. Ein wöchentlicher
  Trivy-Nachscan (`image-scan.yml`) meldet neue Lücken.

## 8. Überwachung und Fehlersuche

- **Healthcheck:** `GET /api/health` (ohne Anmeldung) bzw. `python -m app health` im Container;
  Compose und Dockerfile prüfen alle 30 Sekunden.
- **Logs:** strukturierte Zeilen auf stdout (`docker compose logs -f`). Sie enthalten Titel,
  Versionen, Zahlen und Fehlermeldungen der Parser, aber keine Personendaten und keine
  Geheimnisse.
- **Typische Antworten der API:**

| Code | Bedeutung                                                                                     |
| ---- | --------------------------------------------------------------------------------------------- |
| 400  | ungültige Eingabe, z. B. Layout `matrix` ohne Matrix-Angabe oder falsche Darstellungsänderung |
| 401  | nicht angemeldet; die Oberfläche leitet auf `/login`                                          |
| 403  | Rolle reicht nicht, oder `Origin` passt nicht (CSRF; oft ein falsch konfigurierter Proxy)     |
| 404  | Stand nicht gefunden, etwa nach Ablauf der Aufbewahrung                                       |
| 409  | Status-Übergang nicht erlaubt, PDF nicht pseudonymisierbar, letzte Admin-Kennung              |
| 413  | Datei zu groß (`ORGT_MAX_UPLOAD_MB`)                                                          |
| 422  | ungültiger Wert in den Einstellungen                                                          |
| 429  | Anmeldung wegen zu vieler Fehlversuche gesperrt                                               |

- **Häufige Fälle:**
  - Alle Nutzer abgemeldet: Der Container wurde neu gestartet (Sitzungen im Arbeitsspeicher).
  - Ein Nutzer wird ständig abgemeldet: Dieselbe Kennung wird an zwei Stellen benutzt.
  - Container startet nicht, Datenbank gesperrt: Rechte von `./data` prüfen (UID 10002).
  - Sehr große Organigramme brechen beim PDF ab: Speicherdeckel (512 MB) erhöhen oder kleineres
    Papierformat wählen.

## 9. Schnittstellen (REST-API)

Es gibt zwei Verträge. Beide verlangen Anmeldung (Sitzung oder Basic Auth); schreibende Aufrufe
mit Cookie oder Basic Auth brauchen einen passenden `Origin`-Header.

- **`/api` (v0):** der volle Vertrag der eigenen Oberfläche, kann sich mit der App ändern.
  OpenAPI: `/api/openapi.json`.
- **`/api/v1`:** der stabile Vertrag für andere Systeme. Lesend alle Abrufe (Liste, Modell, SVG,
  PDF, Datei, Export, Bericht, Kennzahlen, Suche, Erreichbarkeit, Geschäftsverteilungsplan,
  Vergleich), schreibend nur
  Upload (`POST /api/v1/documents`) und Pseudonymisieren
  (`POST /api/v1/documents/{uuid}/pseudonymize`), beide ab `editor`. OpenAPI:
  `/api/v1/openapi.json`.

Downloads (Datei, Export, SVG, PDF, Kennzahlen als CSV) nennen den Dateinamen zweifach: als
ASCII-Ersatz in `filename` und vollständig in `filename*` (UTF-8 nach RFC 6266). Umlaute und
Zeichen wie „–“ im Namen sind damit kein Problem.

Wichtige Abrufe (v0):

| Methode   | Pfad                                                             | Zweck                                                                            |
| --------- | ---------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| GET       | `/api/health`, `/api/meta`                                       | Healthcheck, Name und Version                                                    |
| GET       | `/api/documents`                                                 | Verlauf                                                                          |
| POST      | `/api/documents`                                                 | Upload (multipart, Feld `files`)                                                 |
| GET       | `/api/documents/{uuid}`                                          | eingelesenes Modell als JSON                                                     |
| GET       | `/api/documents/{uuid}/svg`                                      | Karte; `layout`, `scheme`, `rels=0`, `pseudo=1`, `brand=1`                       |
| GET       | `/api/documents/{uuid}/pdf`                                      | PDF/A-3b; zusätzlich `paper=A0…A4`, `orientation`, `wasserzeichen` (s. u.)       |
| GET       | `/api/documents/{uuid}/file`                                     | Originaldatei (`pseudo=1` möglich)                                               |
| GET       | `/api/documents/{uuid}/export?format=json\|ttl\|kiras\|wiki\|md` | geprüftes Modell als Datei                                                       |
| GET       | `/api/documents/{uuid}/report`                                   | Bericht mit Befunden und Kennzahlen                                              |
| GET       | `/api/documents/{uuid}/report/export?format=wiki\|md`            | Bericht als Wiki-Text (MediaWiki/BlueSpice) oder Markdown, `pseudo=1` möglich    |
| GET       | `/api/documents/{uuid}/metrics[.csv]`                            | Kennzahlen als JSON oder CSV                                                     |
| GET       | `/api/documents/{uuid}/search?q=`                                | Volltextsuche                                                                    |
| GET       | `/api/documents/{uuid}/reachability?unit=`                       | Vertretungskette einer Einheit                                                   |
| GET       | `/api/documents/{uuid}/gvpl`                                     | Geschäftsverteilungsplan mit Name und Pfad der Einheit; `unit=`, `pseudo=1`      |
| GET       | `/api/compare?a=&b=`                                             | Versionsvergleich                                                                |
| POST      | `/api/documents/{uuid}/status`                                   | Freigabe-Status setzen                                                           |
| POST      | `/api/documents/{uuid}/pseudonymize`                             | pseudonymisierte Kopie im Verlauf                                                |
| POST      | `/api/documents/{uuid}/darstellung[/vorschau]`                   | Reihenfolge, Farben, Aufgaben in Matrix-Zellen ändern (speichern bzw. Vorschau)  |
| POST      | `/api/documents/{uuid}/gvpl[/vorschau]`                          | Geschäftsverteilungsplan bearbeiten (neuer Entwurf bzw. Vorschau), ab Bearbeiter |
| POST      | `/api/check`, `/api/format`                                      | Datei prüfen bzw. formatieren, speichert nichts                                  |
| POST      | `/api/preview`                                                   | Vorschau im Editor (SVG, Befunde, Änderungen), speichert nichts (s. u.)          |
| POST      | `/api/import/pdf/{uuid}/analyse`, `…/save`                       | PDF auslesen und bestätigte Fassung speichern                                    |
| GET/POST  | `/api/create/vorlagen`, `/check`, `/save`                        | Assistent                                                                        |
| GET/PATCH | `/api/settings`                                                  | Einstellungen (`PATCH` nur admin, `?dry_run=1` zählt Löschungen)                 |
| *         | `/api/branding…`, `/api/users…`                                  | Branding-Profil und Kennungen (admin)                                            |
| DELETE    | `/api/documents/{uuid}`                                          | Stand löschen (admin)                                                            |

Layouts: `tree`, `indented`, `sunburst`, `radial`, `treemap`, `force`, `matrix`. Farbschemata:
`aus`, `ebenen`, `zweige`, `typen`.

Beispiele:

```bash
B=https://orgtool.example.org; A="-u admin:<passwort> -H Origin:$B"
curl -sS $A -F "files=@organigramm.json" $B/api/documents
curl -sS $A "$B/api/documents/<uuid>/pdf?paper=A3&layout=tree" -o organigramm.pdf
curl -sS $A "$B/api/v1/documents/<uuid>/report"
```

**Vorschau im Editor:** `POST /api/preview` nimmt denselben Body wie `/api/check`
(`{filename, content}`, Größengrenze `ORGT_MAX_UPLOAD_MB`) und optional `layout`, `scheme` und
`compare` (UUID eines gespeicherten Stands). Antwort `{ok, svg, layout, unit_count,
finding_count, by_severity, changes}`; `changes` enthält `by_kind` und die Namen der entfernten
Einheiten, wenn `compare` gesetzt ist. Syntaxfehler kommen als `{ok: false, errors}` wie bei
`/api/check`. Rolle Bearbeiten; speichert nichts. `matrix` ohne Matrix-Angabe fällt auf `tree`
zurück.

**Wasserzeichen im PDF:** Ohne `wasserzeichen` bekommen Entwürfe und Stände in Prüfung
„ENTWURF“, freigegebene Stände keins. `wasserzeichen=` (leer) schaltet es ab, ein Text setzt einen
eigenen (eine Zeile, höchstens 60 Zeichen, sonst `400`). Das gilt auch für `pseudo=1`.

## 10. Dateiformate

Eingelesen werden JSON-Exporte und RDF in Turtle (W3C ORG-Ontologie), außerdem PDF. Das
vollständige Datenmodell mit allen optionalen Feldern steht in
[Organisationsmodell und Datenformat](08-organisationsmodell.md), den schematischen Aufbau von
JSON, TTL und KIRAS mit Beispiel und Zuordnungstabelle zeigt [Dateiformate](09-dateiformate.md).
Für den Betrieb wichtig:

- **IDs:** Jede Einheit sollte eine eigene, eindeutige `id` haben (TTL: eindeutige URI).
  Ersatz-IDs für Einheiten ohne `id` können sich wiederholen; Darstellung anpassen, Matrix und
  Versionsvergleich brauchen eindeutige IDs.
- **Darstellung:** `layout.order` (Reihenfolge) und `layout.bgColor` (`#rrggbb`) je Einheit; in
  TTL `orgt:reihenfolge` und `orgt:hintergrundfarbe`.
- **Beziehungen:** Liste `relations` mit `type` (`betreut`, `dienstaufsicht`, `fachaufsicht`,
  `rechtsaufsicht`, `angebunden`), `from` und `to`; für eine Organisation außerhalb des Dokuments
  `fromLabel` bzw. `toLabel` mit ihrem Namen (in TTL eine Ressource `extern/<kurzname>` mit
  `rdfs:label`, D-96).
- **Matrix:** Block `matrix` mit `rows`, `columns` (Einheiten-IDs), optional `owner`, `title`
  und `cells`; in TTL `orgt:Matrix` mit `orgt:zeilen` und `orgt:spalten` als RDF-Listen.
  Fehlerhafte Angaben meldet der Bericht.
- **Aufgaben in Matrix-Zellen:** `cells` mit `row`, `column`, `label` (Aufgabe) und
  `responsible` (verantwortliche Person); in TTL `orgt:zelle [ orgt:zeile …; orgt:spalte …;
rdfs:label …; orgt:zustaendig … ]`. Die Personen werden beim Pseudonymisieren ersetzt.
- **Geschäftsverteilungsplan:** Block `gvpl` mit `title`, `asOf` (Stand) und `tasks`; jede
  Aufgabe hat `id`, `unit` (Einheiten-ID), `description` und `subtasks` (`id`, `description`).
  In TTL `orgt:Geschaeftsverteilungsplan` mit `orgt:aufgabe` und `orgt:teilaufgabe`. Grenzen:
  5000 Aufgaben, 200 Teilaufgaben je Aufgabe, 2000 Zeichen je Text; Korrekturen meldet der Bericht.
- **Geschäftsverteilungsplan über die API:** `GET …/gvpl` (auch unter `/api/v1`) liefert `present`,
  `title`, `as_of`, `document_version`, `task_count`, `orphan_count`, `issues` und `tasks`; jede
  Aufgabe mit `id`, `unit`, `unit_name`, `unit_path` (Namen von der Wurzel bis zur Einheit),
  `orphan`, `description` und `subtasks`. Namen werden bei jeder Abfrage aus dem Organigramm
  gelesen. `unit=<id>` liefert nur die eigenen Aufgaben dieser Einheit (unbekannte ID: 404),
  `pseudo=1` wie bei den Exporten.
- **Geschäftsverteilungsplan bearbeiten:** `POST …/gvpl` mit `{"gvpl": {"title", "asOf", "tasks"}}`
  (Aufgaben wie im JSON-Block, IDs dürfen fehlen) legt einen neuen Entwurf an, das Original bleibt;
  `POST …/gvpl/vorschau` liefert dieselbe Antwort wie `GET …/gvpl` plus `notes`, ohne zu speichern.
  In JSON wird nur der Block `gvpl` ersetzt, in TTL nur die GVPL-Angaben. Abgelehnt (400) werden
  falsche Typen, leere Texte, überschrittene Grenzen, doppelte IDs und Einheiten, die es nicht
  gibt; eine schon verwaiste Aufgabe darf mit ihrer ID bleiben. Grenzen zusätzlich: IDs höchstens
  200 Zeichen ohne Steuerzeichen, zusammen höchstens 20 000 Aufgaben und Teilaufgaben, die fertige
  Datei höchstens so groß wie ein Upload (413). Im TTL fallen alle bisherigen GVPL-Angaben weg,
  auch Aufgaben ohne Typ, Blank Nodes und Verweise anderer Ressourcen auf Aufgaben; der Plan behält
  seinen Ort. Einheiten, Organisationen, Posten und das Organogramm bleiben unberührt, auch wenn ein GVPL-Verweis auf sie zeigt. Einheiten als Blank
  Node haben keine feste ID; Aufgaben an ihnen lassen sich nicht bearbeiten (400). Ab Bearbeiter, nur JSON und TTL (sonst 409), nicht unter `/api/v1`.
- **KIRAS:** `GET …/export?format=kiras` liefert den Geschäftsverteilungsplan im Format von KIRAS
  (`name`, `abbreviation`, `last_exported`, `units` mit `directorate_general_*`, `directorate_*`
  und `tasks`). Abteilung und Unterabteilung berechnet der Export aus den Ebenen des Organigramms.
  `last_exported` ist ein Zeitstempel in UTC ohne Doppelpunkte (`2026-12-14T210533Z`), weil KIRAS
  den Wert in einen Dateinamen schreibt. Eine hochgeladene KIRAS-Datei (erkannt an `units` mit
  `abbreviation` oder `last_exported`, ohne `organisations`) wird als neues Organigramm im
  JSON-Format gespeichert; die Antwort von `POST /api/documents` enthält dann
  `kiras.notes`. Grenze: 5000 Einheiten. Als Speicherformat dient KIRAS nicht, es verliert Posten,
  Beziehungen und Darstellung.
- **Wiki-Text und Markdown (nur Export):** `GET …/export?format=wiki|md` liefert das Organigramm,
  `GET …/report/export?format=wiki|md` den Bericht als Text (`text/plain` bzw. `text/markdown`,
  UTF-8, Endung `.wiki` bzw. `.md`); `details=1` fügt beim Organigramm Zweck, Kontakt, Anschrift
  und Bemerkungen hinzu, `pseudo=1` pseudonymisiert. Wiki-Text ist MediaWiki-Syntax für BlueSpice
  (Wiki des Bundes): Überschriften `= … =`, verschachtelte Listen `*`, Tabellen
  `{| class="wikitable"`. Alle Texte aus dem Dokument werden maskiert (Zeichenreferenzen wie
  `&#91;` im Wiki, `\` im Markdown), damit Namen keine Links, Vorlagen, Signaturen, Zauberwörter
  oder HTML erzeugen. Beides gibt es auch unter `/api/v1`. Einlesen lässt sich keines der beiden.
- **PDF:** wird beim Upload barrierefrei aufbereitet (Titel, Sprache, Struktur). Exporte sind
  PDF/A-3b mit der Quelldatei als Anhang, pseudonymisiert nur mit der pseudonymisierten Quelle.
- **Beispiele:** `examples/organigramm-beispiel.json` und `.ttl`, `examples/kommune-beispiel.json`,
  `examples/matrix-beispiel.json`, `examples/gvpl-beispiel.json`, `examples/branding-beispiel.json`.

## 11. Kommandozeile

```bash
python -m app web                     # Server starten
python -m app health                  # Healthcheck gegen 127.0.0.1
python -m app parse DATEI [--svg out.svg] [--pdf out.pdf] \
  [--layout tree|indented|sunburst|radial|treemap|force|matrix] \
  [--paper A0|A1|A2|A3|A4] [--orientation portrait|landscape]
```

`parse` arbeitet ohne Server und ohne Datenbank, etwa für Stapelverarbeitung. Im Container
immer als App-Benutzer: `docker compose exec -u 10002:10002 orgtool python -m app …` (bei
`docker compose run` ohne `python -m app`, siehe „Einzelbetrieb auf Mandanten umstellen“). Ohne `-u`
läuft der Befehl als root; die Befehle für Mandanten lehnen das ab, weil ihre Dateien sonst
root gehören und für die Anwendung unlesbar sind.

Mandanten (nur Betreiber, Modus `mehrere`):

```bash
python -m app mandant liste                                   # ID, Name, Status, Adressen (Kopfzeile nur an der Konsole)
python -m app mandant anlegen --name "Amt A" --host amt-a.example.org  # ID als UUID, Einmal-Link
python -m app mandant anlegen amt-a --host amt-a.example.org  # mit eigener Kennung
python -m app mandant umbenennen amt-a --name "Amt A (neu)"   # nur der Anzeigename
python -m app mandant einladen amt-a [--benutzer admin]       # neuer Einmal-Link (alter verfällt)
python -m app mandant adressen amt-a --host neu.example.org   # Adressen ersetzen
python -m app mandant sperren amt-a                           # Adresse antwortet mit 404
python -m app mandant entsperren amt-a
python -m app mandant loeschen amt-a --bestaetigen amt-a      # nur gesperrt; alle Daten weg
python -m app mandant uebernehmen amt-a --host amt-a.example.org  # Daten aus dem Modus einzeln
python -m app mandant zurueckholen amt-a --bestaetigen amt-a  # zurück in den Modus einzeln
python -m app mandant protokoll [--pruefen]                   # Betreiberprotokoll
python -m app mandant limits amt-a --speicher-mb 500 --anfragen-pro-minute 600  # Obergrenzen
python -m app mandant limits --standard --max-dokumente 50    # Standard für alle Mandanten
python -m app mandant anmeldedienst-hosts amt-a --host anmeldung.example.org  # Freigabe
python -m app mandant sicherung amt-a --ziel /sicherung/amt-a.tar.gz
python -m app mandant wiederherstellen amt-a --quelle /sicherung/amt-a.tar.gz --bestaetigen amt-a
```

**Limits** (`limits`, `0` entfernt eines): `--max-dokumente` und `--max-upload-mb` begrenzen, was
die Behörde im Tab Einstellungen höchstens wählen kann (ein höherer gespeicherter Wert wird
gekappt und gilt wieder, wenn die Grenze steigt; liegt der Verlauf über einer gesenkten
Höchstzahl, löscht der nächste Upload die ältesten Stände). `--speicher-mb` begrenzt alle Dateien
des Mandanten (Speichern scheitert dann mit „Speicher voll“, HTTP 507). `--anfragen-pro-minute`
begrenzt die API-Anfragen aller Benutzer des Mandanten zusammen (HTTP 429 mit `Retry-After`; je
Prozess). Limits eines Mandanten gehen den Standard-Limits vor; Änderungen wirken ohne Neustart.

`anlegen` legt den Administrator `ORGT_AUTH_USER` ohne Passwort an und gibt den Einmal-Link aus
(Abschnitt 3). `loeschen` entfernt Registereintrag und Verzeichnis und schreibt die Zahl der
gelöschten Dateien ins Betreiberprotokoll; Sicherungen des Mandanten löscht der Betreiber nach
der vereinbarten Frist selbst. `uebernehmen`
verschiebt Datenbank, Uploads, Pseudonym-Zuordnungen, Branding und Benutzer aus dem
Datenverzeichnis in den neuen Mandanten; den Container vorher stoppen und danach mit
`ORGT_MANDANTEN_MODUS=mehrere` starten. Eine Adresse wird ohne Port eingetragen.

## 12. Sicherheit und Datenschutz im Betrieb

Die Einzelheiten stehen in [Sicherheit](03-sicherheit.md) und [Datenschutz](04-datenschutz.md).
Für den Betrieb zusammengefasst:

- **Netz:** Die App gehört ins interne Netz oder hinter einen Proxy mit TLS. Sie selbst spricht
  nur HTTP.
- **Header:** strikte Content-Security-Policy ohne Inline-Skripte, `nosniff`, kein Framing,
  keine Referrer.
- **Container:** gepinnte Basis-Images, ohne pip, nicht als root, schreibgeschützt, ohne
  Capabilities.
- **Lieferkette:** CodeQL, Trivy, gitleaks und pip-audit in der CI, SBOM je Release.
- **Personendaten:** bleiben im Datenverzeichnis, erscheinen nicht in Logs und werden mit der
  Aufbewahrung gelöscht. Pseudonymisierte Exporte enthalten keine Klarnamen; welche
  Leitungsebene im Klartext bleiben darf, entscheidet das Haus (Einstellung
  `ORGT_PSEUDONYM_KLARTEXT_BIS`, Standard: niemand).
- **Barrierefreiheit:** WCAG 2.1 AA und BITV 2.0, durch Tests abgesichert (Kontraste,
  Tastatur, ARIA).

## 13. Wartung des Repositorys

- **Gate:** `bash scripts/gate.sh` prüft ruff, mypy, pytest mit Mindest-Abdeckung, den
  UI-DOM-Test, eslint, prettier für die Markdown-Dateien und pip-audit. Es muss vor jedem Push
  grün sein.
- **CI:** Tests mit Python 3.14 (Pflicht) und 3.15 (Vorwarnung), Docker-Build mit Trivy, CodeQL,
  gitleaks.
- **Schutzregeln:** `.github/rulesets/protect-main.json` und `protect-tags.json` werden in
  GitHub unter Settings › Rules importiert: Änderungen an `main` nur per Pull Request mit
  grünen Pflicht-Checks, Tags nur im Format `vX.Y.Z` und unveränderlich.
- **Doku:** Dieses Handbuch und das Benutzerhandbuch gibt es auf Deutsch und Englisch mit gleicher
  Gliederung (Test `tests/test_docs.py`). Das Benutzerhandbuch und seine Bilder liegen als Kopie
  unter `app/assets/help/` für die Online-Hilfe; ein Test prüft, dass die Kopie aktuell ist.
  Bilder für die Handbücher entstehen mit den fiktiven Beispielen, nie mit echten Daten.
- **Entscheidungen** stehen in `docs/entscheidungen.md`, der Stand der Arbeiten in
  `docs/produktionsreife/STAND.md`.
