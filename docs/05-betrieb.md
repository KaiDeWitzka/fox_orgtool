# Betrieb

## Start

```bash
docker compose up -d --build     # http://localhost:8477
# lokal ohne Docker:
uv sync && uv run python -m app web   # http://127.0.0.1:8477
```

Healthcheck: `GET /api/health` bzw. `python -m app health` (nur 127.0.0.1).

## Umgebungsvariablen (alle `ORGT_*`, siehe `.env.example`)

| Variable                      | Default      | Bedeutung                                                                     |
| ----------------------------- | ------------ | ----------------------------------------------------------------------------- |
| `ORGT_DATA_DIR`               | `./data`     | Daten-Volume (SQLite + uploads/); im Container `/data`                        |
| `ORGT_HOST`                   | `127.0.0.1`  | Bind-Adresse; Compose setzt `0.0.0.0`                                         |
| `ORGT_PORT`                   | `8477`       | Port                                                                          |
| `ORGT_AUTH_ENABLED`           | `false`      | HTTP-Basic-Auth an/aus                                                        |
| `ORGT_AUTH_USER`              | `admin`      | Benutzername                                                                  |
| `ORGT_AUTH_PASS`              | leer         | Passwort (Secret! nie committen)                                              |
| `ORGT_LANG`                   | `de`         | UI-Sprache (de/en)                                                            |
| `ORGT_THEME`                  | `auto`       | `auto`/`hell`/`dunkel` (Default; H/D-Schalter lokal)                          |
| `ORGT_MAX_UPLOAD_MB`          | `25`         | Größenlimit pro Datei, max. 64 (W10/R9: mem_limit 512m; auch änderbar, s. u.) |
| `ORGT_MAX_FILES_PER_REQUEST`  | `20`         | Anzahl Dateien pro Upload, max. 20 (auch änderbar, s. u.)                     |
| `ORGT_RETENTION_DAYS`         | `90`         | Auto-Löschung der Historie nach dieser Frist (auch änderbar; D-48)            |
| `ORGT_MAX_DOCUMENTS`          | `20`         | Historie-Cap, älteste zuerst, mindestens 1 (auch änderbar; D-48)              |
| `ORGT_BRAND_MAP`              | `true`       | Branding-Profil färbt die Karte am Bildschirm (auch änderbar; D-69)           |
| `ORGT_BRAND_EXPORT`           | `false`      | Branding-Profil färbt auch SVG-/PDF-Export (auch änderbar; D-69)              |
| `ORGT_PSEUDONYM_VORLAGE`      | `Person {n}` | Ausgabeform der Pseudonyme, `{n}` = laufende Nummer (auch änderbar; D-74)     |
| `ORGT_PSEUDONYM_KLARTEXT_BIS` | `keine`      | Leitungsposten bis zu dieser Ebene im Klartext (auch änderbar; D-74)          |
| `ORGT_FORWARDED_ALLOW_IPS`    | leer         | Proxy-IPs für `X-Forwarded-*` (nur hinter eigenem Proxy setzen)               |

**Nur Umgebung (Container-Betrieb), nicht im Tab änderbar:** `ORGT_DATA_DIR`, `ORGT_HOST`,
`ORGT_PORT`, `ORGT_AUTH_ENABLED`, `ORGT_AUTH_USER`, `ORGT_AUTH_PASS`, `ORGT_FORWARDED_ALLOW_IPS`.

**Zur Laufzeit im Tab „Einstellungen" änderbar** (admin only, `PATCH /api/settings`, persistiert
in der `settings`-Tabelle im Daten-Volume; gespeicherter Wert gewinnt beim Start gegenüber der
Umgebung): `ORGT_LANG`, `ORGT_THEME`, `ORGT_MAX_UPLOAD_MB`, `ORGT_MAX_FILES_PER_REQUEST`,
`ORGT_RETENTION_DAYS`, `ORGT_MAX_DOCUMENTS`, `ORGT_BRAND_MAP`, `ORGT_BRAND_EXPORT`, `ORGT_PSEUDONYM_VORLAGE`,
`ORGT_PSEUDONYM_KLARTEXT_BIS` (ausgenommen ist je Organigramm der neueste
freigegebene Stand, D-48). `GET /api/settings` liefert ausschließlich diese
Felder — nie Secrets oder Container-Variablen (D-38).

## Daten & Backup

- `./data/branding/` (Branding-Profil `profile.json` und Logo, nur wenn in den Einstellungen gesetzt; D-69)
- `./data/orgtool.db` (Metadaten/History) + `./data/uploads/` (Originaldateien), Rechte
  `umask 077` im Container (nur App-UID 10002)
- Backup: `./data` sichern (SQLite im WAL-Modus → konsistent kopieren bei laufendem
  Betrieb via `sqlite3 .backup` oder Container stoppen); Restore = Volume zurückspielen
- Löschen: `DELETE /api/documents/{uuid}` oder Datei + DB-Eintrag entfernen
- Beispiele: Das Image enthält unter `/app/examples/` die beiden pseudonymen Beispiele
  (`organigramm-beispiel.json`, `kommune-beispiel.json`, nur `example.org`) für „Beispiel ansehen“
  bei leerem Verlauf (D-56). Ein geladenes Beispiel landet wie ein Upload als Entwurf in `./data`.

## Updates

- Image pullen (`docker compose pull && docker compose up -d`); Basis-Image-Digests und
  Python-Pakete werden über Dependabot/Trivy aktuell gehalten
- Version wird nur vom Maintainer gebumpt (Tag `vX.Y.Z` = `app.__version__`); `release.yml`
  baut Multi-Arch-Images, hängt SBOM + Trivy-Bericht an das Release
- Nachscan der Images wöchentlich (`image-scan.yml`)

## Repository-Schutz (Rulesets)

Die Rulesets liegen als Quelle unter `.github/rulesets/` und werden in GitHub unter
Settings → Rules → Rulesets → New ruleset → **Import a ruleset** eingespielt (die
Agenten-Sandbox darf Repo-Einstellungen nicht schreiben). Änderungen immer zuerst in der
Datei, per PR, dann neu importieren. Siehe D-29.

- `protect-main.json` (Standard-Branch): kein Löschen, kein Force-Push, lineare Historie,
  Änderungen nur per Pull Request (Merge per Squash oder Rebase), Pflicht-Checks
  `test (3.14)`, `docker`, `scan`, `CodeQL python`, `CodeQL javascript`
  (GitHub Actions, Branch muss aktuell sein) und Code-Scanning-Gate (CodeQL: keine neuen
  Sicherheitsfunde ab „high“, keine Fehler). Keine Bypass-Akteure; im Notfall kann ein
  Admin das Ruleset vorübergehend deaktivieren. `test (3.15)` läuft mit, ist aber kein
  Pflicht-Check: Die CI prüft die gelieferte Python-Version (3.14, Basis-Image) und als
  Vorwarnung die nächste (D-72).
- `protect-tags.json` (alle Tags): kein Löschen, kein Verschieben, neue Tags nur im Format
  `vMAJOR.MINOR.PATCH` mit optionalem Suffix (`v1.2.3-rc.1`), passend zu `release.yml`.
- Secret-Scanning-Push-Protection ist eine Repo-Einstellung (Settings → Code security) und
  kein Ruleset-Regeltyp; sie ist aktiv.

## CLI

```bash
uv run python -m app web                          # Server
uv run python -m app health                       # Healthcheck (127.0.0.1)
uv run python -m app parse DATEI [--svg out.svg] [--pdf out.pdf] [--layout tree|indented|sunburst|radial] [--paper A0|A1|A2|A3|A4] [--orientation portrait|landscape]
```

## Runtipi

Runtipi-Apps werden im Store-Repo `foxhole` gepflegt (Weg: fox_orgtool → `foxhole`, siehe
Projektkonvention). Compose-Datei ist runtipi-kompatibel (ein Dienst,
Port über `ORGTOOL_PORT`, Volume `./data`).
