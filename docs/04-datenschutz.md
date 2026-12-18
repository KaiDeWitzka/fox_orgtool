# Datenschutz

## Grundsatz: Originaldaten verlassen nie den Server / das Repo

- Hochgeladene Organigramme (JSON/TTL) liegen ausschließlich im Daten-Volume
  (`ORGT_DATA_DIR`, Default `./data` bzw. `/data` im Container) — nicht im Image, nicht
  im Git-Repo, nicht in Logs
- **Hartes Repo-Verbot für Originaldaten:** `tests/test_no_real_data.py` scannt alle
  Repo-Dateien auf Marker der Originaldaten (Dateiname, produktive Datensatz-URI) und
  schlägt fehl, wenn sie auftauchen; gitleaks scannt zusätzlich die gesamte Git-History
  auf Secrets. Nur pseudonymisierte Beispieldaten (Basis-URI `example.org`) dürfen
  committet werden — siehe `examples/`
- Commits/Doku/Issues dürfen keine Personendaten aus Organigrammen enthalten
  (Namen, E-Mails, Telefonnummern). In Tests nur Fixtures mit `example.org`

## Verarbeitung in der App

- Personenbezogene Daten (Namen in `person`, `contact`, `address`) werden nur angezeigt
  und exportiert, nie geloggt; Fehlermeldungen der Parser enthalten nur Dateinamen und
  technische Fehlertexte
- Pseudonymisierung (Welle 6, gehärtet in W9 nach Review R5): deterministische Ersetzung von
  Personen/Kontakten — längste Namen zuerst, inklusive Namens-Slugs (E-Mail-Adressen) und
  graph-basierter TTL-Verarbeitung (Personen-URIs); pseudonymisierte Exporte enthalten nirgends
  Klarnamen, ein pseudonymisiertes PDF bettet nur die pseudonymisierte Quelldatei ein. Das
  Mapping liegt serverseitig im Daten-Volume (nie im Repo). **Prozess (D-45):** `editor` darf
  pseudonymisieren (kein Vier-Augen-Schritt — seit W9 enthalten pseudonymisierte Exporte keine
  Klarnamen mehr); das Mapping gilt **pro Dokument** und wird mit dem Dokument gelöscht (manuell
  und bei Auto-Löschung); Verzeichnis `pseudonym/` ist `chmod 700`, die Mapping-Datei `chmod 600`
- Pseudonymisierung einstellbar (W29, D-74): Ausgabeform des Pseudonyms (`Person {n}` als
  Standard) und auf Wunsch Klartext für **Leitungsposten und ihre Vertretung** bis zu einer
  gewählten Ebene. Default ist „niemand im Klartext“. Die Freigabe von Klarnamen ist eine
  Entscheidung des Hauses (Rechtsgrundlage, Transparenz der Leitungsebene); nur `admin` stellt
  sie ein. Persönliche Referent:innen, Sekretariate, Stäbe und Beauftragte bleiben immer
  pseudonymisiert. Ein Name, der auf einem freigegebenen Posten im Klartext steht, steht im
  ganzen Dokument im Klartext
- Zugriffsschutz: Default loopback-only (`ORGT_HOST=127.0.0.1`); im Container-Betrieb
  hinter dem eigenen Reverse-Proxy optional `ORGT_AUTH_ENABLED=true` (Basic-Auth +
  Drosselung). Feinere Rollen + Freigabeprozess in Welle 8
- Speicherbegrenzung (Art. 5 Abs. 1 lit. e DSGVO): Aufbewahrungsfrist und Obergrenze löschen
  automatisch, inklusive Originaldatei und Pseudonym-Mapping. Ausgenommen ist je Organigramm nur
  der **neueste freigegebene** Stand (D-48); er wird abgelöst, sobald ein neuerer freigegeben ist.
  Aufbewahrt wird damit nur, was als gültiger Stand gebraucht wird.
- Nutzungsprotokoll (W54, D-100): Anmeldungen mit Kennung und IP-Adresse sowie schreibende
  Anfragen mit Kennung, Methode, Pfad (mit Dokumentkennung) und Status, ohne Inhalte. Zweck:
  Nachvollziehbarkeit und Erkennen von Missbrauch (Art. 32 DSGVO). Fehlgeschlagene Anmeldungen mit
  unbekanntem Namen stehen als „(unbekannt)“ darin, weil im Namensfeld oft versehentlich ein
  Passwort steht. Einsehen darf es nur der Administrator des eigenen Mandanten; aufbewahrt wird es
  so lange wie die Stände (`ORGT_RETENTION_DAYS`), dann werden ganze Monatsdateien gelöscht. Im
  Modus mit mehreren Behörden hat jede Behörde ihr eigenes Protokoll; der Betreiber führt ein
  getrenntes Betreiberprotokoll ohne personenbezogene Inhalte
- Anmeldedienst (W56, D-102): Bei der Anmeldung über den Anmeldedienst der Behörde verarbeitet
  das Tool den Benutzernamen und die Gruppen aus dem ID-Token bzw. vom Benutzerinfo-Endpunkt, nur
  um die Rolle zu bestimmen. Gespeichert werden sie nicht, außer Benutzername und Rolle im
  Nutzungsprotokoll; die Sitzung hält Name und Rolle im Arbeitsspeicher. Der Anmeldedienst gehört
  der Behörde; Anfragen gehen nur dorthin und nur, wenn er eingerichtet ist
- SAML und AD/LDAP (W57, D-103): wie beim Anmeldedienst nur Benutzername und Gruppen, um die Rolle
  zu bestimmen; gespeichert nur Benutzername und Rolle im Nutzungsprotokoll. Bei AD/LDAP läuft das
  Passwort durch den Server des Tools zum Verzeichnis der Behörde; es wird weder gespeichert noch
  protokolliert
- Zwei-Faktor-Anmeldung (W58, D-104): Je Konto werden der Schlüssel der Authenticator-App und der
  zuletzt benutzte Zeitschritt in `users.json` (`0600`) gespeichert, nichts über das Gerät. Beim
  Löschen des Kontos oder Zurücksetzen werden beide entfernt
- Datenlöschung: `DELETE /api/documents/{uuid}` entfernt DB-Eintrag und Originaldatei;
  Backups des Daten-Volumes liegen in der Verantwortung des Betreibers (siehe
  [Technikhandbuch](05-technikhandbuch.md), Abschnitt 6)

## Rechtsgrundlagen (interner Betrieb)

- Internes Werkzeug für Organisationsdaten: Art. 6 Abs. 1 lit. e DSGVO (öffentliches
  Interesse / behördlicher Auftrag) bzw. dienstliche Notwendigkeit; Beschäftigtendaten
  nur, soweit für den Organisationsplan erforderlich
- Auftragsverarbeitung, Verzeichnis von Verarbeitungstätigkeiten, Löschfristen und
  AVV liegen beim Betreiber; dieses Repo dokumentiert technische Maßnahmen
- Betroffenenrechte (Auskunft/Löschung) werden über den Lösch-Endpunkt bzw. das
  Daten-Volume umgesetzt

## Meldung von Datenschutzvorfällen

Siehe [SECURITY.md](../SECURITY.md) — vertraulich an den Maintainer, keine öffentlichen
Issues.
