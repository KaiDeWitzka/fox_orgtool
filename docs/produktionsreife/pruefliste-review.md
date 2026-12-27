# Prüfliste für Review, Release und Veröffentlichung

Nur laden, wenn ein Review, ein Release, eine Image-Änderung oder eine Veröffentlichung ansteht. Wann
geprüft wird, regelt `UEBERGABE.md` (9.5, 9.6, 11); hier steht, **worauf**. Was das Projekt nicht hat,
entfällt mit einem Wort Begründung. Control-IDs: GS++ = Grundschutz++, LK = Lieferkettensicherheit,
WS = Webserver (Katalogstand 2026-12-18; Zitierweise siehe `UEBERGABE.md` 11).

## 1. Sicherheit im Diff (Gliederung: OWASP Top 10:2025)

- **Zugriff (A01):** Jede neue Route prüft Anmeldung und Berechtigung serverseitig, auch am einzelnen
  Objekt. Nutzergesteuerte Ziel-URLs sind begrenzt (SSRF), auch nach Redirects. Schreibende Anfragen
  mit Cookie-Anmeldung haben CSRF-Schutz.
- **Konfiguration (A02):** Kein Debug-Modus, keine Standard-Zugangsdaten, CORS nur für benannte
  Ursprünge, Sicherheits-Header samt CSP gesetzt (WS.4.2).
- **Lieferkette (A03, A08):** Lockfile im Commit, neue Abhängigkeit begründet, GitHub Actions auf
  Commit-SHA und Images auf Digest gepinnt, geladene Artefakte auf Integrität geprüft (LK DEV.4.4).
- **Kryptografie und Geheimnisse (A04):** Keine Geheimnisse in Code, Logs, Image-Layern oder
  Kommandozeilen (GS++ DEV.2.5). Passwörter nur mit Passwort-Hash (z. B. Argon2id), Token aus
  sicherem Zufall.
- **Eingaben (A05):** SQL parametrisiert, Shell-Aufrufe als Argumentliste, Ausgabe escaped, Dateipfade
  nach dem Auflösen gegen das Basisverzeichnis geprüft (GS++ DEV.2.6.1).
- **Entwurf und Anmeldung (A06, A07):** Teure Aktionen und Login begrenzt, Sitzungen laufen ab und
  lassen sich widerrufen, Cookies mit `HttpOnly`, `Secure` und `SameSite`.
- **Protokoll und Fehler (A09, A10):** Sicherheitsereignisse werden protokolliert, ohne Geheimnisse und
  ohne unnötige personenbezogene Daten. Bei Fehlern wird abgelehnt, nicht durchgelassen; Clients sehen
  keine Stacktraces (GS++ DEV.3.2, DEV.3.3).
- **Verschluckte Fehler:** kein leeres `except`/`catch`, kein Ersatzwert, der einen Ausfall verdeckt,
  Zeitlimit an jedem Netzaufruf.
- **Barrierefreiheit bei UI-Änderungen:** per Tastatur bedienbar, Fokus sichtbar und nach Dialogen
  zurückgesetzt, Formularfehler als Text am Feld, reduzierte Bewegung beachtet.

## 2. Maßstab für Befunde

- Schwere wie in der Checkliste: `kritisch`, `hoch`, `mittel`, `niedrig`.
- `kritisch` und `hoch` brauchen drei Angaben: **Auslöser** (Eingabe oder Zustand), **Folge** und
  **warum vorhandener Schutz nicht greift**. Fehlt eine, wird der Punkt herabgestuft oder als offene
  Frage gestellt, nicht weggelassen.
- Vorher mindestens einen Aufrufer lesen. Geschmacksfragen ohne Projektregel sind kein Befund.
- **Keine Befunde ist ein gültiges Ergebnis.** Dann nennt der Reviewer, was er geprüft hat.
- Gefundene Geheimnisse nur mit Fundstelle und Art melden, nie mit Wert.

## 3. Gehärtetes Image

- Läuft als Nicht-Root und mit den geringsten nötigen Rechten (GS++ DEV.2.3).
- Compose: `read_only: true` mit `tmpfs` für Schreibpfade, `cap_drop: [ALL]`,
  `no-new-privileges:true`, Grenzen für Speicher, CPU und Prozesse, `HEALTHCHECK` vorhanden.
- Jede Ausnahme (z. B. eine einzelne Capability) steht mit Begründung in der Projekt-Doku.

## 4. Rückweg vor jedem Release

- Digest der Vorversion ist notiert und noch abrufbar (GS++ TEST.4.3).
- Die Vorversion läuft mit dem neuen Datenstand. Sonst: Sicherung vor der Migration, und der Rückweg
  über das Einspielen ist beschrieben.
- Rückweg und Wiederherstellung einmal mit Testdaten durchgespielt (GS++ NOT.4.15.1).

## 5. Bevor ein Repo öffentlich wird

Der Agent prüft und berichtet, Kai schaltet um. Geprüft wird die **ganze Historie**, nicht nur der
aktuelle Stand:

- gitleaks über alle Commits, dazu Suche nach privaten IP-Adressen, internen Hostnamen,
  Home-Verzeichnissen und E-Mail-Adressen, auch in Autor und Committer.
- Keine echten Daten in Screenshots, Fixtures und Beispielkonfigurationen.
- Issues, PR-Texte sowie Actions-Logs und -Artefakte werden mit sichtbar.
- Lizenz und Meldeweg für Schwachstellen (`SECURITY.md`) vorhanden.
- Fund in der Historie: Geheimnis zuerst sperren und erneuern, dann entscheidet Kai über das Weitere.
  Der Agent schreibt keine Historie um.
