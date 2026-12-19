# Sicherheit

Bezug IT-Grundschutz: APP.3.1 (Webanwendungen), APP.3.2 (Webserver), ORP.4
(Identitäts- und Berechtigungsmanagement), OPS.1.1 (patch management via CI).

## HTTP-Sicherheit

- Security-Header auf jeder Antwort (`app/security.py`): CSP
  `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'`,
  Schriften (Inter) liegen lokal im Image, es werden keine Schriften von Dritten geladen (W20),
  `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`,
  `X-Frame-Options: DENY`, `Permissions-Policy` (Kamera/Mikro/Geolocation aus),
  `Cross-Origin-Opener-Policy: same-origin`
  - `style-src 'unsafe-inline'` ist nötig für Inline-Styles der SVG-Boxen und
    Zoom-Transforms; Skripte sind strikt auf `self` beschränkt (kein Inline-JS, kein eval)
- CSRF: unsichere Methoden (POST/PUT/PATCH/DELETE) mit Credentials (Basic-Auth-Header
  oder Cookie) verlangen passenden `Origin`/`Referer` (same-origin), sonst 403
- Optionale HTTP-Basic-Auth (`ORGT_AUTH_ENABLED=true`, `ORGT_AUTH_USER`/`ORGT_AUTH_PASS`):
  konstante Zeitvergleich (`hmac.compare_digest`), Login-Drosselung pro IP und
  IP+Benutzer (5/20 Fehlversuche in 15 Min → 15 Min Sperre), `/api/health` und
  `/static/` bleiben öffentlich. Rollen/Freigabeprozess: Welle 8
- **Eine Kennung = eine aktive Sitzung (W27, D-71):** Jeder erfolgreiche Login beendet alle
  bisherigen Sessions derselben Kennung (neuere Anmeldung gewinnt); Sessions anderer Kennungen
  bleiben unberührt. Sessions liegen im RAM (Neustart = alle Sessions ungültig), 12 h TTL,
  global max. 200 Sessions (älteste werden verdrängt). Basic Auth für API-Clients ist davon
  unberührt und immer parallel möglich.
- Branding (W25, D-69): `/branding.css` und `/branding/logo` sind ohne Login abrufbar, damit die
  Anmeldeseite gefärbt ist; beide enthalten keine Organigramm-Daten. Ändern darf nur admin. Das
  CSS entsteht nur aus geprüften Hex-Werten (`#rrggbb`) und festen Schriftnamen, nie aus Texten
  des Profils. Ein hochgeladenes SVG-Logo (max. 512 KB, nach Inhalt als PNG oder SVG erkannt)
  wird mit `Content-Security-Policy: … sandbox` und `nosniff` ausgeliefert; in der App steht es
  nur in `<img>`. Profile, Logos und Hausschriften liegen nur im Daten-Volume (Rechte 0600), die
  App lädt keine Schriften von Dritten
- PDF-Import, Bundesschema (W18, D-60): Personen werden nur aus festen Stellen im Kasten
  übernommen (fette Zeile mit Amtsbezeichnung, Leitungskasten, freie Zusatzblöcke zu Beauftragten
  und Personalrat) und stehen im Prüfschritt sichtbar zur Kontrolle; gespeichert wird erst nach
  Bestätigung (DSGVO: nur, was das PDF selbst veröffentlicht). Unsichtbarer Text wird nicht
  gelesen. Posten-Felder sind auf 300 Zeichen begrenzt, der Status nur besetzt, unbesetzt oder
  vertreten
- PDF-Import (W13): höchstens 20 Seiten und 2000 Einheiten je PDF; Fehler von pdfminer.six werden
  abgefangen und nur als bereinigte Meldung gezeigt; die eingebettete Quelldatei wird beim Speichern
  serverseitig neu gelesen (nie vom Client übernommen); unsichere Erkennungen müssen bestätigt sein
  (serverseitig erzwungen)
- Assistent (W15): Body-Größe wird vor dem Parsen geprüft (Limit wie beim Upload), höchstens 2000
  Einheiten, 50 Posten je Einheit und 300 Zeichen je Feld; Schlüssel nur `[A-Za-z0-9_-]`,
  kontrollierte Werte (Träger, Behördenstufe, Status), Webadressen nur `http(s)://`, E-Mail linear
  ohne Regex geprüft (kein ReDoS), Zyklen und
  fehlende Eltern werden abgelehnt. Ab Rolle editor. Eingaben bleiben bis zum Speichern im
  Arbeitsspeicher des Browsers (kein localStorage, DSGVO), Personen nur, wenn der Nutzer sie
  einträgt. Die Vorschau ist ein serverseitig erzeugtes SVG, inert per DOMParser eingefügt
- Uploads: Größenlimit (`ORGT_MAX_UPLOAD_MB`), Dateianzahl-Limit, Ablage unter
  `uploads/<uuid><endung>` (Originalname nur in der Datenbank, Endung aus fester Liste,
  seit D-58); Pfad-Zugriff nur innerhalb von
  `uploads/` (kein Directory Listing, kein Traversal)
- Fehlerantworten leaken keine Stacktraces; Logs enthalten keine Personen- oder
  Geheimnisdaten (nur Titel/Version/Counts/Fehlertexte der Parser)

## Container-Härtung

- Basis-Images per Digest gepinnt (`python:3.14-slim`, `ghcr.io/astral-sh/uv`); pip ist aus dem
  Runtime-Image entfernt (D-72, CI prüft es im fertigen Image), keine
  `apt-get`-Pakete nötig (reine Python-App)
- Prozess läuft als UID/GID 10002 ohne Capabilities (`setpriv --bounding-set=-all
--no-new-privileges`), `read_only: true` + `tmpfs /tmp`, `mem_limit: 512m`,
  `init: true`; Bestandsdaten im Volume werden einmalig übernommen (Upgrade-Pfad)
- CI-Job `docker` prüft das im laufenden Container: UID 10002, CapEff=0, NoNewPrivs=1,
  read-only Root-FS, Health, End-to-End-Smoke (Upload → History → SVG → PDF) nur gegen
  127.0.0.1

## Scans & Lieferkette

- `gitleaks` (gepinnte Version + Checksumme) scannt die komplette Git-History bei jedem
  Push/PR
- CodeQL (python + javascript) bei Push/PR + wöchentlich
- Trivy (Image per Digest gepinnt, siehe `scripts/trivy.sh`): vuln-Scan des Images als
  Gate (CRITICAL/HIGH mit Fix, Ausnahmen begründet in `.trivyignore`), fs-Scan
  (vuln+misconfig+secret) des Repos; SBOM (CycloneDX + SPDX) als CI-Artefakt und
  Release-Anhang; wöchentlicher Nachscan der veröffentlichten Images (`image-scan.yml`)
- `pip-audit` gegen `uv.lock` im Gate; Abhängigkeiten per `uv.lock` mit Hashes gepinnt
  (`uv sync --frozen` im Dockerfile)
- Keine ausgehenden Requests aus dem App-Code (keine externen APIs, Webhooks o. ä.);
  Healthcheck nutzt nur 127.0.0.1

## Bekannte Einschränkungen

- Basic-Auth ohne TLS ist nur hinter einem TLS-terminierenden Reverse-Proxy sicher —
  lokal/loopback ist der Default ohne Auth vorgesehen
- Anmeldedienst (W56): Der Server fragt den Anmeldedienst der Behörde an. Gegen Missbrauch für
  Anfragen ins interne Netz (SSRF) gibt im Modus `mehrere` der Betreiber die Hosts je Mandant
  frei; nur `https`, keine Weiterleitungen. Im Modus `einzeln` entscheidet der Administrator, der
  dort zugleich Betreiber ist. Abmelden beim Anmeldedienst selbst (Single Logout) ist nicht
  umgesetzt: Die Sitzung im Tool endet, die beim Dienst nicht
- Kubernetes (W59): Beispiel mit Pod Security Standard `restricted` (nicht root, nur lesbares
  Dateisystem, keine Capabilities, Seccomp `RuntimeDefault`, kein Service-Account-Token) und
  NetworkPolicy in beide Richtungen; Protokolle sperren jetzt auch zwischen Prozessen
- Zwei-Faktor-Anmeldung (W58): TOTP für lokale Konten, jeder Code einmal, falsche Codes zählen
  als Fehlversuch; Basic Auth für solche Konten gesperrt. Der Schlüssel liegt unverschlüsselt in
  `users.json` (`0600`) wie die Passwort-Hashes; wer das Daten-Volume lesen kann, kann Codes
  erzeugen. Es gibt keine Pflicht zur Zwei-Faktor-Anmeldung, sie wird je Konto eingerichtet
- SAML (W57): Signaturprüfung mit `signxml`, gelesen wird nur der signierte Teil, genau eine
  Assertion (gegen Signature Wrapping), XML ohne DTD/Entitäten, `InResponseTo` einmalig. Die
  Antwort kommt per POST von außen; der CSRF-Schutz nimmt nur diesen einen Pfad aus, die Bindung
  an den Browser übernimmt das state-Cookie mit `SameSite=None; Secure`. Verschlüsselte Assertions
  und signierte Anfragen sind nicht umgesetzt
- AD/LDAP (W57): nur LDAPS oder StartTLS mit Zertifikatsprüfung, Filter-Eingaben maskiert, leere
  Passwörter abgelehnt (keine anonyme Bindung), Dienstkonto nur mit Leserechten empfohlen
- Betreiber- und Nutzungsprotokoll (W54) sind mit einer Hash-Kette gegen das Ändern einzelner
  Zeilen geschützt, nicht gegen das Neuschreiben der ganzen Datei durch jemanden mit Zugriff auf
  das Daten-Volume. Revisionssicher erst nach Abzug in ein anderes System (Technikhandbuch,
  Abschnitt 3)
- Login-Drosselung ist pro Prozess im Speicher (Neustart setzt zurück) — für interne
  Einzelinstanz akzeptabel; verteilte Instanzen hinter Proxy: Limit am Proxy setzen
