# Kampagnenstand fox_orgtool

Stand: 2026-12-13, `main` `278e566` = **v1.1.3** (Tag, Release mit SBOM CycloneDX/SPDX und
Trivy-Bericht). Runtipi-Store `foxhole`: fox_orgtool 1.1.3, `tipi_version` 23. Keine offenen PRs
oder Issues. Ältere Wellen und Notizen: [ARCHIV.md](ARCHIV.md); Entscheidungen:
`docs/entscheidungen.md` (bis D-82).

## Laufende Welle

- **W38 — Aufgaben in Matrix-Zellen** (Go von Kai 2026-12-13): je Zelle Text und verantwortliche
  Person, pflegbar in der Datei (JSON/TTL), im Assistenten und direkt in der Karte.
  Entscheidungsnummer folgt mit dem PR der Welle.

## Offen

- **Pseudonymisierung mit Fantasie-Daten (D-46):** Fantasie-Fassung des öffentlichen
  BMDS-Organigramms (`examples/…-fantasie.*`) zum Testen; Original bleibt außerhalb des Repos.
- **API v1 für externe Systeme (D-40):** lesend vollständig, schreibend Upload und
  Pseudonymisieren. Weitere schreibende Funktionen nur bei konkretem Bedarf, einzeln.

## Fortsetzungsschritte

1. Release nur durch den Maintainer: Version, Tag `vX.Y.Z`, Assets prüfen, `foxhole` nachziehen.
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
| W38   | Aufgaben in Matrix-Zellen                                   | in Arbeit                   | —                                               |
