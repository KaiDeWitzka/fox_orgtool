<img src="app/static/logo.svg" alt="fox_orgtool Logo: Fuchskopf mit Organigramm" width="120" />

# fox_orgtool v1.5.0

Internes Werkzeug: **Organigramme aus JSON- oder TTL(RDF)-Dateien publizieren** — als
interaktive, barrierefreie SVG-Karte in der Web-UI, als SVG-Datei und als PDF
(Druck/Poster, z. B. A0), inkl. Upload-History und REST-API für andere Systeme.

- **Quellformate:** JSON-Export und TTL/RDF (W3C ORG + bundorgs-Vokabular) des
  Open-Source-Organigramm-Tools — beide werden in ein gemeinsames Modell normalisiert.
- **Beispieldaten:** `examples/` enthält ausschließlich pseudonymisierte Beispieldaten (Bundesministerium und, seit D-54, eine Beispielstadt; seit D-117 ein Unternehmen und eine Volkshochschule)
  (Basis-URI `example.org`). **Originaldaten gehören nie ins Repo** — ein Guard-Test
  (`tests/test_no_real_data.py`) und gitleaks in der CI verhindern das.
- **Organisationsart:** Verwaltung (Bund, Land, Kommune), Unternehmen, Bildung oder eigene
  Organisation, je Mandant einstellbar; bestimmt Ebenen, Farben und Kennzahlen.
- **Barrierefreiheit:** WCAG 2.1 AA / BITV 2.0 — Tastaturbedienung, Fokus-Sichtbarkeit,
  aria-Labels, Kontraste, `prefers-reduced-motion`, Hell/Dunkel-Modus (Schalter in der Seitenleiste).
- **Datenschutz/Grundschutz:** Daten bleiben lokal im Daten-Volume, gehärtetes
  Docker-Image (non-root UID 10002, read-only Root-FS, keine Capabilities), optionale
  HTTP-Basic-Auth, Security-Header, Trivy/Gitleaks/CodeQL in der CI, SBOM je Release.
- **Lieferkette:** GitHub Actions sind per Commit-SHA gepinnt; Dependabot schlägt Updates monatlich in einem gemeinsamen PR vor.

## Schnellstart

```bash
git clone https://github.com/KaiDeWitzka/fox_orgtool.git && cd fox_orgtool
uv sync
npm ci
bash scripts/gate.sh        # ruff + format + mypy + pytest+cov + UI-DOM + eslint + prettier + pip-audit
uv run python -m app web    # http://127.0.0.1:8477 (loopback only)
```

CLI ohne Server: `uv run python -m app parse examples/organigramm-beispiel.json --svg out.svg --pdf out.pdf`

## Docker

```bash
docker compose up -d --build   # http://localhost:8477, Daten in ./data
```

Image: `ghcr.io/kaidewitzka/fox_orgtool` (Tags siehe Releases; SBOM + Trivy-Bericht hängen
an jedem GitHub-Release). Alle Einstellungen als `ORGT_*`-Umgebungsvariablen, siehe
`.env.example` und das [Technikhandbuch](docs/05-technikhandbuch.md).

## Funktionsumfang (Welle 1)

- Upload einzelner oder mehrerer JSON/TTL-Dateien (Drag & Drop), History aller Uploads
- Interaktive SVG-Karte: Zoom (Mausrad/Tasten/Buttons), Pan, Klick/Tastatur-Details pro
  Einheit (Rollen, Stellvertretung, Zweck, Kontakt), Layouts „Baum“, „Indented Tree“, „Sunburst“, „Radial“, „Treemap“ (W23) und „Physik“ mit Drag & Drop (W24/W26); Reihenfolge und Farbe je Kästchen, Querbeziehungen gestrichelt (W28); Matrix-Organisation als Raster (W30); Geschäftsverteilungsplan mit Aufgaben je Einheit (W39) und Export für KIRAS (W40), Import aus KIRAS (W41), Geschäftsverteilungsplan lesend über `/api/v1` (W42) und in der Oberfläche bearbeitbar (W45/W46)
- Suche in Einheiten/Rollen/Zwecken (clientseitig; serverseitige Volltextsuche folgt)
- Konsistenz-Report (Tab „Bericht“ + `GET /api/documents/{uuid}/report`): Referat ohne Leitung, doppelte Leitungsrollen, N.N.-Markierungen, fehlende Elterndaten
- Export: SVG (Datei), PDF (A0–A4 wählbar, Wasserzeichen „ENTWURF“ oder eigener Text), JSON + TTL (W22), Originaldatei-Download
- Editor-Tab (eigener Button): Syntax-Check & Formatieren für JSON/TTL (`POST /api/check`,
  `POST /api/format`), Vorschau mit markierten Änderungen (`POST /api/preview`), Bearbeiten und
  als neues Organigramm laden
- Tab „Erstellen“ (W13): Organigramm aus einem PDF auslesen, unsichere Erkennungen im
  Prüfschritt bestätigen, als JSON oder TTL speichern
- Assistent im Tab „Erstellen“ (W15): neues Organigramm in fünf Schritten, Ebenen und Rollen nach
  dem Organisationsmodell, Prüfung je Schritt, Vorschau, Speichern als JSON oder TTL
- Versionsvergleich (Tab „Versionsvergleich“): Diff zweier Stände als Bericht + farblich
  markierte Karte (`GET /api/compare?a=&b=`, `/svg?compare=`)
- REST-API: `POST/GET/DELETE /api/documents`, `GET /api/documents/{uuid}`,
  `/svg`, `/pdf`, `/file`, `/api/check`, `/api/format`, `/api/health`, `/api/meta` (OpenAPI: `/api/openapi.json`; `/api/v1` nur lesend, D-42)
- Hell/Dunkel-Umschalter in der Seitenleiste, persistiert; Suche per `Strg`+`K` (macOS `⌘`+`K`); Default folgt `prefers-color-scheme`
- Branding-Profile (W25): Oberfläche, auf Wunsch auch Karte und Exporte in Hausfarben, jede Farbe vor dem Speichern auf Kontrast geprüft (WCAG 2.1 AA); Profil und Logo nur im Daten-Volume
- Einstellungen-Tab (wie fox_netmap): Laufzeit-Einstellungen (Theme, Sprache, Upload-/History-Limits, Retention) per `GET/PATCH /api/settings` (admin only), persistiert im Daten-Volume; Container-Betrieb (Host, Port, Auth, Datenverzeichnis) bleibt Umgebungsvariable

Weitere Use Cases (Versionsvergleich, Konsistenz-Reports, Kennzahlen, PDF/A,
Pseudonymisierung, Freigabeprozess mit Rollen) sind in
[docs/01-anforderungen.md](docs/01-anforderungen.md) als Wellen W2–W8 geplant.

## Dokumentation

- [Anforderungen & Use Cases](docs/01-anforderungen.md)
- [Benutzerhandbuch](docs/02-benutzerhandbuch.md) für alle, die mit der App arbeiten (mit Bildern, auch als Online-Hilfe in der App) · [User manual (en)](docs/02-benutzerhandbuch.en.md)
- [Technikhandbuch](docs/05-technikhandbuch.md) für Installation, Betrieb, Konfiguration und Schnittstellen · [Technical manual (en)](docs/05-technikhandbuch.en.md)
- [Sicherheit](docs/03-sicherheit.md) · [Datenschutz](docs/04-datenschutz.md)
- [Architektur](docs/06-architektur.md) · [Entscheidungen](docs/entscheidungen.md)
- [Organisationsmodell der Verwaltung](docs/08-organisationsmodell.md) · [Dateiformate JSON, TTL und KIRAS](docs/09-dateiformate.md)
- [Mandantenfähigkeit](docs/10-mandantenfaehigkeit.md): mehrere Behörden in einem Betrieb, Trennung der Mandanten
- [Prüfung der Mandantentrennung](docs/11-pruefung-mandantentrennung.md): Proxy-Prüfliste, Penetrationstest, Restrisiken
- [Kubernetes-Beispiel](deploy/kubernetes/): Manifeste für den Mandantenbetrieb (Anleitung im Technikhandbuch)
- [Mitmachen (Contributing)](CONTRIBUTING.md) · [Security Policy](SECURITY.md) · [Changelog](CHANGELOG.md)

## Lizenz

MIT, siehe [LICENSE](LICENSE). Fremdkomponenten siehe [THIRD_PARTY.md](THIRD_PARTY.md).
