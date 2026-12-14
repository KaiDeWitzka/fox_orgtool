# Kampagnenstand fox_orgtool

Stand: 2026-12-14, `main` `5b506d5` = **v1.1.4** (Tag, Release mit SBOM CycloneDX/SPDX und
Trivy-Bericht: 0 CRITICAL, 47 HIGH nur im Debian-Basis-Image ohne verfügbare Korrektur, Python-Pakete
ohne Funde). Image `ghcr.io/kaidewitzka/fox_orgtool:1.1.4@sha256:2825f0df…49`. Runtipi-Store
`foxhole`: fox_orgtool 1.1.4, `tipi_version` 24 (foxhole#113). Keine offenen PRs oder Issues.
Ältere Wellen und Notizen: [ARCHIV.md](ARCHIV.md); Entscheidungen: `docs/entscheidungen.md`
(bis D-83).

## Laufende Welle

- **W42 Geschäftsverteilungsplan lesend über die API (D-87)**, Draft-PR offen. Letzte Welle der
  Kampagne GVPL nach KIRAS-Vorbild (W39–W42). Danach: Fix `metrics.csv` (Kai: „wird ein fix“).

## Offen

- **Altfehler Suche (Advisor W42):** `app/search.py` `_path_names` läuft bei doppelten
  Einheiten-IDs (Kind mit der ID der Wurzel) in eine Endlosschleife, `GET …/search` hängt. Gleiches
  Muster wie in W42 behoben (Baumdurchlauf statt `parent_map`). Eigener Fix, wartet auf Go von Kai.
- **Altfehler `metrics.csv` (Advisor W41):** `GET /api/documents/{uuid}/metrics.csv` endet mit
  Serverfehler (`UnicodeEncodeError`), wenn der Dateiname Zeichen außerhalb von Latin-1 enthält (etwa
  „–“), weil der Content-Disposition-Kopf aus dem rohen Namen entsteht. Betrifft alle Uploads, seit
  W41 auch KIRAS-Importe mit solchen Namen. Kai: wird ein Fix (eigener PR nach W42).
- **Pseudonymisierung mit Fantasie-Daten (D-46):** Fantasie-Fassung des öffentlichen
  BMDS-Organigramms (`examples/…-fantasie.*`) zum Testen; Original bleibt außerhalb des Repos.
- **API v1 für externe Systeme (D-40):** lesend vollständig, schreibend Upload und
  Pseudonymisieren. Weitere schreibende Funktionen nur bei konkretem Bedarf, einzeln.

## Fortsetzungsschritte

1. Release nur durch den Maintainer: Version, Tag `vX.Y.Z`, Assets prüfen, `foxhole` nachziehen.
   Den Tag nur als Tag anlegen, nicht über „Release erstellen“ im GitHub-UI: `release.yml` legt
   das Release selbst an und bricht ab, wenn es schon existiert (so bei v1.1.4; behoben durch
   Löschen des UI-Releases und erneutes Ausführen des Jobs). Workflow bleibt so (Kai, 2026-12-14).
2. Vor jedem Merge: CHANGELOG `[Unreleased]`, Handbücher de/en, Entscheidungen, diese Datei.

## Wellen-Log (ab W28; W0–W27 im Archiv)

| Welle | Thema                                                       | Status                      | Nachweis                                        |
| ----- | ----------------------------------------------------------- | --------------------------- | ----------------------------------------------- |
| W28   | Reihenfolge und Farbe je Kästchen, Querbeziehungen (D-73)   | erledigt, #95, v1.0.8       | `tests/test_darstellung.py`, UI-DOM             |
| W29   | Pseudonym-Vorlage, Klartext für Leitungsposten (D-74)       | erledigt, #96, v1.0.8       | `tests/test_pseudonym*.py`, UI-DOM              |
| W30   | Matrix-Organisation als Raster (D-75)                       | erledigt, #100/#101, v1.1.0 | `tests/test_matrix*.py`, UI-DOM                 |
| W31   | Online-Hilfe `/help` (D-76)                                 | erledigt, #103, v1.1.1      | `tests/test_help.py`                            |
| W32   | Matrix-Dokument öffnet in der Matrix-Ansicht (D-77)         | erledigt, #104, v1.1.1      | UI-DOM                                          |
| W33   | Assistent: Matrix-Organisation wählbar (D-78)               | erledigt, #106/#110, v1.1.2 | `tests/test_wizard.py`, UI-DOM                  |
| W34   | Zwei Handbücher: Benutzer und Technik, de + en (D-79)       | erledigt, #107/#112, v1.1.2 | `tests/test_docs.py`, `tests/test_help.py`      |
| W35   | Kopfzeile einzeilig, Compose mit allen Einstellungen (D-80) | erledigt, #109, v1.1.3      | `tests/test_kopfzeile.py`, `tests/test_docs.py` |
| W36   | Assistent: Matrix-Raster zum Anhaken (D-81)                 | erledigt, #111, v1.1.3      | UI-DOM                                          |
| W37   | Deutsche Oberfläche siezt durchgehend (D-82)                | erledigt, #113, v1.1.3      | `tests/test_anrede.py`                          |
| W38   | Aufgaben in Matrix-Zellen (D-83)                            | erledigt, #116, v1.1.4      | `tests/test_matrix_aufgaben.py`, UI-DOM         |
| W39   | Geschäftsverteilungsplan im Datenmodell (D-84)              | erledigt, #120              | `tests/test_gvpl.py`, UI-DOM                    |
| W40   | Export für KIRAS (D-85)                                     | erledigt, #121              | `tests/test_kiras_export.py`, UI-DOM            |
| W41   | Import aus KIRAS, Zeitstempel im Export (D-86)              | erledigt, #122              | `tests/test_kiras_import.py`, UI-DOM            |
| W42   | Geschäftsverteilungsplan lesend über die API (D-87)         | Draft-PR                    | `tests/test_gvpl_api.py`, v1-Vertrag            |
