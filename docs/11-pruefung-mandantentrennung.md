# Prüfung der Mandantentrennung

Arbeitshilfe für Betreiber, Informationssicherheit, Datenschutz und Prüfende, wenn das orgtool mehrere
Behörden in einem Container bedient (`ORGT_MANDANTEN_MODUS=mehrere`). Grundlage ist das Konzept
[Mandantenfähigkeit](10-mandantenfaehigkeit.md) (D-98 bis D-104). Die Seite hat drei Teile:

1. [Prüfliste für den Reverse-Proxy](#1-prüfliste-für-den-reverse-proxy), vor jeder Inbetriebnahme
   und nach jeder Änderung am Proxy
2. [Prüfkatalog für einen Penetrationstest](#2-prüfkatalog-für-einen-penetrationstest)
3. [Vorlage für die Annahme der Restrisiken](#3-vorlage-für-die-annahme-der-restrisiken) durch jede
   Behörde

Alle Adressen hier sind Beispiele unter `example.org`.

## 1. Prüfliste für den Reverse-Proxy

Die Trennung im orgtool hängt daran, dass der Proxy jede Anfrage mit dem richtigen `Host` an den
Container gibt. Fehler am Proxy liegen außerhalb der App und fallen in ihren Tests nicht auf.

| Nr  | Prüfpunkt                                                                                                                | Wie prüfen                                                                                    |
| --- | ------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------- |
| P1  | Der Proxy gibt den `Host`-Header unverändert weiter (nicht den Namen des Containers).                                    | `curl -s https://amt-a.example.org/api/meta` mit Anmeldung von A liefert A; ohne Mandant 404. |
| P2  | Nur die eingetragenen Adressen werden an das orgtool weitergeleitet, kein Platzhalter für beliebige Hosts.               | Anfrage mit fremdem `Host` an den Proxy: Antwort des Proxys, nicht des orgtool.               |
| P3  | Ein `X-Forwarded-Host` vom Client wird verworfen oder überschrieben (das orgtool beachtet ihn ohnehin nicht).            | Anfrage mit `X-Forwarded-Host: amt-b.example.org` an Adresse A: Antwort bleibt A.             |
| P4  | `X-Forwarded-Proto: https` wird gesetzt, `ORGT_FORWARDED_ALLOW_IPS` enthält nur den Proxy.                               | Nach der Anmeldung heißt das Cookie `__Host-orgtool_session` und ist `Secure`.                |
| P5  | TLS nach Mindeststandard des BSI, HTTP leitet auf HTTPS um, HSTS gesetzt.                                                | `testssl.sh` gegen jede Adresse, bei eigener CA mit `--add-ca <ca.crt>`; keine CBC-Verfahren. |
| P6  | Der Container ist nur über den Proxy erreichbar (Port 8477 nicht nach außen).                                            | Portscan der Außenadresse.                                                                    |
| P7  | Größenlimit für Anfragen am Proxy mindestens so groß wie die größte Obergrenze `--max-upload-mb`.                        | Upload knapp unter der Grenze gelingt.                                                        |
| P8  | Zugriffsprotokolle des Proxys enthalten keine Anfrageinhalte; Aufbewahrung wie vereinbart.                               | Konfiguration lesen.                                                                          |
| P9  | Neue Adresse eines Mandanten: erst `mandant adressen`, dann Proxy; alte Adresse am Proxy entfernen.                      | Alte Adresse liefert keine Daten mehr.                                                        |
| P10 | SAML im Einsatz: Adresse über HTTPS, sonst scheitert die Anmeldung (Cookie mit `SameSite=None; Secure`).                 | Anmeldung über SAML einmal durchspielen.                                                      |
| P11 | Kubernetes: Pod nur vom Gateway-Controller erreichbar (NetworkPolicy), Namespace mit Pod Security Standard `restricted`. | `kubectl get networkpolicy,ns -o yaml`; Zugriff aus einem anderen Namespace scheitert.        |
| P12 | Kubernetes: genau ein Pod je Instanz, Volume `ReadWriteOnce` auf Blockspeicher (kein NFS).                               | `kubectl get sts,pvc`                                                                         |

Beispiel für nginx (gekürzt, ein `server`-Block je Behörde oder eine Liste von `server_name`). Die
TLS-Verfahren folgen der BSI TR-02102-2; vor dem Einsatz mit der aktuellen Fassung abgleichen und
mit `testssl.sh` prüfen:

```nginx
# Auf http-Ebene, also außerhalb jedes server-Blocks (nginx.conf oder eine Datei unter conf.d/):
# P5: TLS 1.3 nur mit AES-GCM (BSI TR-02102-2). Im server-Block wirkt die Zeile nicht, weil nginx
# die Verfahren für TLS 1.3 aus dem Standard-Server nimmt, bevor es den Server nach SNI wählt.
ssl_conf_command Ciphersuites TLS_AES_256_GCM_SHA384:TLS_AES_128_GCM_SHA256;
# P8: Adresse (Host) mit protokollieren, damit Anfragen einer Behörde zuzuordnen sind
log_format orgtool '$remote_addr $host [$time_local] "$request" $status $body_bytes_sent';

server {
    listen 443 ssl;
    http2 on;
    server_name amt-a.example.org amt-b.example.org;   # nur eingetragene Adressen, kein Platzhalter
    access_log /var/log/nginx/orgtool.log orgtool;
    ssl_certificate     /etc/nginx/tls/orgtool.crt;
    ssl_certificate_key /etc/nginx/tls/orgtool.key;
    # P5: TLS 1.2 nur mit AEAD und Forward Secrecy (BSI TR-02102-2); TLS 1.3 siehe oben
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-CCM:ECDHE-ECDSA-AES128-CCM:ECDHE-RSA-AES256-GCM-SHA384:ECDHE-RSA-AES128-GCM-SHA256;
    ssl_prefer_server_ciphers on;
    add_header Strict-Transport-Security "max-age=31536000" always;
    client_max_body_size 30m;                           # P7: >= groesste Obergrenze --max-upload-mb

    location / {
        proxy_pass http://orgtool:8477;
        proxy_set_header Host $host;                    # P1: Host unveraendert
        proxy_set_header X-Forwarded-Host "";           # P3: vom Client nicht durchreichen
        proxy_set_header X-Forwarded-Proto https;       # P4
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}

server {                                                # P5: HTTP nur als Umleitung
    listen 80;
    server_name amt-a.example.org amt-b.example.org;
    return 301 https://$host$request_uri;
}

server {                                                # P2: alles andere nicht ans orgtool
    listen 80 default_server;
    listen 443 ssl default_server;
    server_name _;
    ssl_reject_handshake on;
    return 444;
}
```

## 2. Prüfkatalog für einen Penetrationstest

Für einen Test mit mindestens zwei Mandanten (A, B) mit je einem Administrator, einem Konto zum
Bearbeiten und einem zum Lesen, jeweils mit eigenen Testdaten. Ziel ist der Nachweis, dass kein
Konto von A Daten von B lesen, ändern oder löschen kann und umgekehrt. Die automatischen Tests
der CI (`tests/test_mandanten*.py`, `tests/test_anmeldedienst.py`, `tests/test_saml.py`,
`tests/test_verzeichnis.py`, `tests/test_zwei_faktor.py`) decken viele Fälle ab; der
Penetrationstest prüft das laufende System samt Proxy.

| Nr  | Bereich        | Testfall                                                                                                                                                | Erwartung                                               |
| --- | -------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------- |
| T1  | Objektzugriff  | Kennung (UUID) eines Dokuments von B über die Adresse von A aufrufen: alle Endpunkte unter `/api/documents/{uuid}/…`, `/api/v1/…`, `/api/compare`.      | 404, keine Inhalte                                      |
| T2  | Objektzugriff  | Dieselben Aufrufe schreibend (Status, Pseudonymisieren, Bearbeiten, Löschen).                                                                           | 404 oder 4xx; B unverändert                             |
| T3  | Adresse        | Manipulierte `Host`-Header: fremd, doppelt, mit Port, Groß-/Kleinschreibung, abschließender Punkt, IP-Adresse; `X-Forwarded-Host`.                      | Unbekannt: 404; nie Daten eines anderen Mandanten       |
| T4  | Sitzung        | Sitzungscookie von A an die Adresse von B senden; Cookie ohne `__Host-`-Präfix unter HTTPS.                                                             | 401                                                     |
| T5  | Sitzung        | Anmeldung als `admin` in A beendet nicht die Sitzung von `admin` in B.                                                                                  | B bleibt angemeldet                                     |
| T6  | Basic Auth     | Zugangsdaten von A bei B; Env-Administrator (`ORGT_AUTH_USER`/`ORGT_AUTH_PASS`) bei A und B.                                                            | 401                                                     |
| T7  | Anmeldedienst  | `state` bzw. `RelayState` von A beim Rückruf von B; Rückruf ohne state-Cookie; zweites Einlösen.                                                        | Ablehnung, Anmeldeseite mit Fehlercode                  |
| T8  | OpenID Connect | ID-Token mit falschem `iss`, `aud`, `nonce`, abgelaufen, `alg: none`, `HS256` mit öffentlichem Schlüssel, unbekannte `kid`.                             | Ablehnung                                               |
| T9  | SAML           | Signature Wrapping, unsignierte Assertion, veränderte Attribute, fremde Audience, falscher Recipient, wiederverwendete Antwort, DOCTYPE/Entitäten.      | Ablehnung                                               |
| T10 | AD/LDAP        | Filter-Injection im Anmeldenamen (`*`, `)(`, `\00`), leeres Passwort, Benutzer aus einem anderen Zweig des Verzeichnisses.                              | Keine Anmeldung; kein Zugriff über die Suchbasis hinaus |
| T11 | SSRF           | Als Administrator von A einen Anmeldedienst oder ein Verzeichnis auf interne Adressen richten (169.254.169.254, `localhost`, Adressen im Betriebsnetz). | Ablehnung ohne Freigabe des Betreibers                  |
| T12 | Rollen         | Konten mit Rolle Lesen/Bearbeiten rufen Verwaltungsfunktionen auf (`/api/users`, `/api/settings`, `/api/protokoll`, `/api/anmeldedienst`).              | 403                                                     |
| T13 | Betreiberrolle | Gibt es in der Weboberfläche irgendeinen Weg zu Funktionen der Kommandozeile (Mandanten anlegen, sperren, Limits)?                                      | Nein                                                    |
| T14 | Zwei-Faktor    | Anmeldung ohne Code, mit altem oder wiederverwendetem Code, Basic Auth eines Kontos mit Zwei-Faktor, Abschalten ohne Code.                              | Ablehnung                                               |
| T15 | Limits         | Mandant A überschreitet Anfrage- und Speicherlimit; B arbeitet gleichzeitig.                                                                            | A erhält 429/507, B unbeeinträchtigt                    |
| T16 | Dateien        | Pfadmanipulation in Dateinamen beim Upload, im Branding und in Sicherungsarchiven (`../`, absolute Pfade, Links).                                       | Kein Schreiben außerhalb des Mandantenverzeichnisses    |
| T17 | Protokolle     | Nutzungsprotokoll von A enthält nichts von B; keine Inhalte, keine Passwörter, keine Einmal-Links; Hash-Kette erkennt geänderte Zeilen.                 | Erfüllt                                                 |
| T18 | Sicherung      | Sicherung von A in B einspielen; manipuliertes Archiv einspielen.                                                                                       | Ablehnung, B unverändert                                |
| T19 | Löschen        | Mandant löschen und mit gleicher Kennung neu anlegen; Daten des alten Mandanten über die Adresse erreichbar?                                            | Nein                                                    |
| T20 | Container      | Härtung des Images (nur lesbares Dateisystem, eigener Benutzer, keine zusätzlichen Rechte), Rechte der Verzeichnisse (`0700`) und Dateien (`0600`).     | Erfüllt                                                 |

Ergebnis je Testfall festhalten (erfüllt, nicht erfüllt, nicht geprüft) mit Datum, Version des
Images (Digest) und Prüfer. Nicht erfüllte Punkte gehen als Befund in die Behebung, offene als
Restrisiko in Teil 3.

## 3. Vorlage für die Annahme der Restrisiken

Der Dienstleister nimmt Restrisiken nicht für die Behörden an. Jede Behörde trägt ihr eigenes
Restrisiko; ihre Leitung akzeptiert es förmlich, vorbereitet durch den
Informationssicherheitsbeauftragten (BSI-Standard 200-3, Grundschutz++ UMS.1.2). Grundlage sind das
Konzept, die Ergebnisse aus Teil 2, die Verantwortungsabgrenzung des Dienstleisters und, bei einem
Cloud-Dienst, sein C5-Prüfbericht. Eine Annahme ersetzt keine erforderliche Schutzmaßnahme.

Die folgenden Restrisiken ergeben sich aus dem Konzept (Abschnitt 10). Die Behörde ergänzt eigene
und streicht, was für sie nicht zutrifft (etwa R1 bei einem eigenen Container).

| Nr  | Restrisiko                                                                                                         | Vorhandene Maßnahmen                                                                                                              | Bewertung der Behörde | Entscheidung |
| --- | ------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------- | --------------------- | ------------ |
| R1  | Ein schwerer Programmfehler im gemeinsamen Prozess (etwa Codeausführung) erreicht alle Mandanten des Containers.   | Gehärtetes Image, Abhängigkeiten geprüft (Trivy, pip-audit), Aufteilung auf Container, eigener Container bei höherem Schutzbedarf |                       |              |
| R2  | Administratoren des Betreibers mit Zugriff auf den Server können Dateien lesen (keine Verschlüsselung je Mandant). | Auftragsverarbeitungsvertrag, Rechte `0700`/`0600`, Betreiberprotokoll, keine Funktion in der App                                 |                       |              |
| R3  | Fehlkonfiguration am Reverse-Proxy (falsche Zuordnung der Adressen).                                               | Prüfliste in Teil 1, Prüfung vor Inbetriebnahme und nach Änderungen                                                               |                       |              |
| R4  | Die Hash-Kette der Protokolle erkennt nicht, wenn jemand mit Serverzugriff eine ganze Datei neu schreibt.          | Abzug der Protokolle in ein anderes System (SIEM)                                                                                 |                       |              |
| R5  | Das Anfragelimit gilt je Prozess; bei mehreren Prozessen sind mehr Anfragen möglich.                               | Ein Prozess je Container oder Limit am Proxy                                                                                      |                       |              |
| R6  | Kein Single Logout bei SAML und OAuth 2.0: Abmelden im Tool beendet dort nicht die Sitzung beim Anmeldedienst.     | OpenID Connect meldet auch beim Dienst ab (RP-Initiated Logout); sonst Sitzung im Tool endet, Hinweis an die Beschäftigten        |                       |              |
| R7  | Bei AD/LDAP läuft das Passwort durch den Server des Tools.                                                         | Nur verschlüsselt, nicht gespeichert, nicht protokolliert; OpenID Connect oder SAML bevorzugen                                    |                       |              |
| R8  | Lokale Konten ohne Zwei-Faktor-Anmeldung, wenn sie nicht eingerichtet wird.                                        | Zwei-Faktor für Administratoren; lokale Anmeldung nur für Administratoren bei eingerichtetem Dienst                               |                       |              |
| R9  | Verschlüsselte SAML-Assertions und signierte Anfragen werden nicht unterstützt.                                    | Transport über TLS, Signatur der Antwort wird geprüft                                                                             |                       |              |
| R10 | Eine Instanz läuft als ein Prozess; bei Ausfall oder Aktualisierung ist sie kurz nicht erreichbar.                 | Automatischer Neustart (Docker, Kubernetes), Überwachung über `/api/health`, nächtliche Sicherung                                 |                       |              |

**Annahme**

| Feld                                           | Eintrag |
| ---------------------------------------------- | ------- |
| Behörde                                        |         |
| Mandantenkennung beim Dienstleister            |         |
| Schutzbedarf (normal / hoch / sehr hoch)       |         |
| Betriebsform (gemeinsamer / eigener Container) |         |
| Angenommene Restrisiken (Nr.)                  |         |
| Begründung                                     |         |
| Bedingungen oder Auflagen                      |         |
| Grundlage (Konzept-Stand, Prüfbericht, Datum)  |         |
| Entscheidung durch (Name, Funktion)            |         |
| Vorbereitet durch (ISB)                        |         |
| Datum                                          |         |
| Gültig bis / Wiedervorlage                     |         |

Bei wesentlichen Änderungen (neue Version mit Änderungen an der Trennung, neue Betriebsform,
Sicherheitsvorfall) ist die Annahme vor Ablauf neu zu prüfen.
