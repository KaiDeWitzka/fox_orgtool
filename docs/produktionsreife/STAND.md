# Kampagnenstand fox_orgtool

Stand: 2026-12-30, `main` `f253fe1`. Letztes Release **v1.5.0** (#167, W76/D-123 und D-124), danach
Doku-Sync #168. Tag und Release mit SBOM CycloneDX/SPDX und Trivy-Bericht; Versionierung nach SemVer
(D-92). Image-Digest und Runtipi-Store `foxhole` trägt der Maintainer nach. Ältere Wellen und Notizen:
[ARCHIV.md](ARCHIV.md); Entscheidungen: `docs/entscheidungen.md` (bis D-124, dazu D-125 der laufenden Welle).

## Laufende Welle

- **W77 Dependabot für GitHub Actions (D-125)**, Draft-PR in Vorbereitung: monatlich ein
  gemeinsamer PR für Action-Updates; bestehende SHA-Pins und Workflows bleiben unverändert.
  Regressionstest `tests/test_docs.py::test_dependabot_actions_monatlich_gruppiert`, CI-Beobachtung nach Push.

## Offen

- **Checkliste:** `docs/produktionsreife/checkliste.html` ist nicht vorhanden; bei diesem
  mechanischen CI-Rollout werden STAND und ARCHIV gepflegt.
- **Pillow-Update:** Sobald Pillow CVE-2026-137940 behebt, Lockfile aktualisieren und die Ausnahme
  `--ignore-vuln` in `scripts/gate.sh` entfernen (D-109).
- **Pseudonymisierung mit Fantasie-Daten (D-46):** Fantasie-Fassung des öffentlichen
  BMDS-Organigramms (`examples/…-fantasie.*`) zum Testen; Original bleibt außerhalb des Repos.
- **API v1 für externe Systeme (D-40):** lesend vollständig, schreibend Upload und
  Pseudonymisieren. Weitere schreibende Funktionen nur bei konkretem Bedarf, einzeln.

## Fortsetzungsschritte

1. Release nur durch den Maintainer: Version, Tag `vX.Y.Z`, Assets prüfen, `foxhole` nachziehen.
   Den Tag nur als Tag anlegen, nicht über „Release erstellen“ im GitHub-UI: `release.yml` legt
   das Release selbst an und bricht ab, wenn es schon existiert (so bei v1.1.4; behoben durch
   Löschen des UI-Releases und erneutes Ausführen des Jobs). Workflow bleibt so (Kai, 2026-12-14).
2. Vor jedem Merge: CHANGELOG `[Unreleased]`, Handbücher de/en, README de/en, Entscheidungen,
   diese Datei und ARCHIV.
3. CIs aller Rollout-PRs beobachten und Fehler nachbessern; die nächste Welle startet erst nach Kai-Go.

## Wellen-Log (ab W28; W0–W27 im Archiv)

| Welle | Thema                                                           | Status                                              | Nachweis                                                           |
| ----- | --------------------------------------------------------------- | --------------------------------------------------- | ------------------------------------------------------------------ |
| W28   | Reihenfolge und Farbe je Kästchen, Querbeziehungen (D-73)       | erledigt, #95, v1.0.8                               | `tests/test_darstellung.py`, UI-DOM                                |
| W29   | Pseudonym-Vorlage, Klartext für Leitungsposten (D-74)           | erledigt, #96, v1.0.8                               | `tests/test_pseudonym*.py`, UI-DOM                                 |
| W30   | Matrix-Organisation als Raster (D-75)                           | erledigt, #100/#101, v1.1.0                         | `tests/test_matrix*.py`, UI-DOM                                    |
| W31   | Online-Hilfe `/help` (D-76)                                     | erledigt, #103, v1.1.1                              | `tests/test_help.py`                                               |
| W32   | Matrix-Dokument öffnet in der Matrix-Ansicht (D-77)             | erledigt, #104, v1.1.1                              | UI-DOM                                                             |
| W33   | Assistent: Matrix-Organisation wählbar (D-78)                   | erledigt, #106/#110, v1.1.2                         | `tests/test_wizard.py`, UI-DOM                                     |
| W34   | Zwei Handbücher: Benutzer und Technik, de + en (D-79)           | erledigt, #107/#112, v1.1.2                         | `tests/test_docs.py`, `tests/test_help.py`                         |
| W35   | Kopfzeile einzeilig, Compose mit allen Einstellungen (D-80)     | erledigt, #109, v1.1.3                              | `tests/test_kopfzeile.py`, `tests/test_docs.py`                    |
| W36   | Assistent: Matrix-Raster zum Anhaken (D-81)                     | erledigt, #111, v1.1.3                              | UI-DOM                                                             |
| W37   | Deutsche Oberfläche siezt durchgehend (D-82)                    | erledigt, #113, v1.1.3                              | `tests/test_anrede.py`                                             |
| W38   | Aufgaben in Matrix-Zellen (D-83)                                | erledigt, #116, v1.1.4                              | `tests/test_matrix_aufgaben.py`, UI-DOM                            |
| W39   | Geschäftsverteilungsplan im Datenmodell (D-84)                  | erledigt, #120, v1.2.0                              | `tests/test_gvpl.py`, UI-DOM                                       |
| W40   | Export für KIRAS (D-85)                                         | erledigt, #121, v1.2.0                              | `tests/test_kiras_export.py`, UI-DOM                               |
| W41   | Import aus KIRAS, Zeitstempel im Export (D-86)                  | erledigt, #122, v1.2.0                              | `tests/test_kiras_import.py`, UI-DOM                               |
| W42   | Geschäftsverteilungsplan lesend über die API (D-87)             | erledigt, #123, v1.2.0                              | `tests/test_gvpl_api.py`, v1-Vertrag                               |
| W43   | Fix Download-Namen, Hänger bei doppelten IDs (D-88)             | erledigt, #124, v1.2.0                              | `tests/test_download_namen.py`, `…doppelte_ids`                    |
| W44   | Fix TTL-Export bei doppelten IDs (D-89)                         | erledigt, #125, v1.2.0                              | `tests/test_ttl_doppelte_ids.py`                                   |
| W45   | GVPL bearbeiten, Server (D-90)                                  | erledigt, #126, v1.2.0                              | `tests/test_gvpl_bearbeiten.py`                                    |
| W46   | GVPL bearbeiten, Oberfläche (D-91)                              | erledigt, #127, v1.2.0                              | UI-DOM                                                             |
| W47   | Doku-Stand: STAND und HANDOVER nachgeführt (D-93)               | erledigt, #129                                      | `tests/test_docs.py`                                               |
| W48   | Fix KIRAS-Export mit allen Einheiten (D-94)                     | erledigt, #130 (Commit-Titel versehentlich wie W47) | `tests/test_kiras_export.py`, Rundlauf                             |
| W49   | Doku Dateiformate JSON, TTL, KIRAS (D-95)                       | erledigt, #131                                      | `tests/test_dateiformate_doku.py`                                  |
| W50   | Fix externe Organisationen an Beziehungen im Export (D-96)      | erledigt, #132, v1.2.4                              | `tests/test_externe_beziehungen.py`                                |
| W51   | Text-Export Wiki-Text und Markdown (D-97)                       | erledigt, #134                                      | `tests/test_textexport.py`, UI-DOM                                 |
| W52   | Mandantenfähigkeit, Konzept (D-98)                              | erledigt, #135                                      | `docs/10-mandantenfaehigkeit.md`                                   |
| W53   | Mandantenfähigkeit, Kern (D-99)                                 | erledigt, #137                                      | `tests/test_mandanten.py`                                          |
| W54   | Mandantenfähigkeit, Konten und Protokolle (D-100)               | erledigt, #138                                      | `tests/test_mandanten_konten.py`, UI-DOM                           |
| W55   | Mandantenfähigkeit, Limits und Sicherung (D-101)                | erledigt, #139                                      | `tests/test_mandanten_limits.py`, UI-DOM                           |
| W56   | Anmeldedienste OpenID Connect und OAuth 2.0 (D-102)             | erledigt, #140                                      | `tests/test_anmeldedienst.py`, UI-DOM                              |
| W57   | Anmeldung über SAML 2.0 und AD/LDAP (D-103)                     | erledigt, #141                                      | `tests/test_saml.py`, `tests/test_verzeichnis.py`, UI-DOM          |
| W58   | Zwei-Faktor, Betrieb und Prüfung (D-104)                        | erledigt, #142                                      | `tests/test_zwei_faktor.py`, UI-DOM                                |
| W59   | Kubernetes (D-105)                                              | erledigt, #143                                      | `tests/test_kubernetes.py`                                         |
| W60   | PDF-Import: alle unsicheren auf einmal bestätigen (D-107)       | erledigt, #144                                      | UI-DOM (Sammel-Knopf)                                              |
| W61   | Nacharbeit Betrieb, Gateway API (D-124)                         | erledigt, #146                                      | `tests/test_betrieb_rechte.py`, `tests/test_kubernetes.py`, UI-DOM |
| W62   | Nacharbeit aus Test 1 bis 3 (D-109)                             | erledigt, #147                                      | `tests/test_docs.py`, UI-DOM                                       |
| W63   | Abmelden auch beim Anmeldedienst (D-110)                        | erledigt, #148                                      | `tests/test_anmeldedienst.py`, UI-DOM                              |
| W64   | Runtipi im Technikhandbuch (D-111)                              | erledigt, #149                                      | `tests/test_docs.py`                                               |
| W65   | Seiten ohne Browser-Cache (D-112)                               | erledigt, #150                                      | `tests/test_login.py`, UI-DOM                                      |
| W66   | Mandant unter „Abmelden“ (D-113)                                | erledigt, #151                                      | `tests/test_mandanten.py`, UI-DOM                                  |
| W67   | Umstellung auf Mandanten aus dem Quellcode (D-114)              | erledigt, #152                                      | `tests/test_docs.py`                                               |
| W68   | Feste ID und Anzeigename je Mandant (D-115)                     | erledigt, #153                                      | `tests/test_mandanten_name.py`, UI-DOM                             |
| W69   | Organisationsart je Mandant (D-116)                             | erledigt, #155                                      | `tests/test_orgart.py`, UI-DOM                                     |
| W70   | Organisationsart in Texten, Assistent und Beispielen (D-117)    | erledigt, #156                                      | `tests/test_orgart_texte.py`, UI-DOM                               |
| W71   | Eigene Organisation mit eigenen Ebenen (D-118)                  | erledigt, #157                                      | `tests/test_eigene_ebenen.py`, UI-DOM                              |
| W72   | Organisationsart im Assistenten, Einleitung, Passwörter (D-119) | erledigt, #158                                      | `tests/test_orgart_dokument.py`, UI-DOM                            |
| W73   | Anmeldesperre nur nach falschen Zugangsdaten (D-120)            | erledigt, #160, Release v1.3.1 (#161)               | `tests/test_login.py`                                              |
| W74   | Wasserzeichen im PDF (D-121)                                    | erledigt, #162, Release v1.4.0 (#164)               | `tests/test_wasserzeichen.py`, UI-DOM                              |
| W75   | Zurück in den Einzelbetrieb, Sicherung ausführlicher (D-122)    | erledigt, #163, Release v1.4.0 (#164)               | `tests/test_mandant_zurueckholen.py`                               |
| W76   | Vorschau im Editor (D-123)                                      | erledigt, #167, v1.5.0                              | `tests/test_editor_vorschau.py`, UI-DOM                            |
| W77   | Dependabot für GitHub Actions (D-125)                           | Draft-PR in Vorbereitung                            | `tests/test_docs.py`, Gate, CI                                     |
| W74   | Wasserzeichen im PDF (D-121)                                    | erledigt, #162                                      | `tests/test_wasserzeichen.py`, UI-DOM                              |
| W75   | Zurück in den Einzelbetrieb, Sicherung ausführlicher (D-122)    | Draft-PR #163                                       | `tests/test_mandant_zurueckholen.py`                               |
| Doku  | Barrierefreiheits-Dokument 12-barrierefreiheit de/en (D-124)    | erledigt                                            | tests/test_docs.py                                                 |
