# Benutzerhandbuch mit Bildern und Beispielen

fox_orgtool v0.1.0 — bebilderte Einführung. Alle Beispiele nutzen ausschließlich die
pseudonymisierten Beispieldaten aus `examples/` (Basis-URI `example.org`). Die Referenz für alle
Details ist das [textuelle Benutzerhandbuch](02-benutzerhandbuch.md).

## 1. Schnellstart mit den Beispieldaten

```bash
uv sync && npm ci
uv run python -m app web    # http://127.0.0.1:8477 (loopback only)
```

Die Datei `examples/organigramm-beispiel.json` ins Fenster ziehen oder in der Kopfzeile auf
**+ Hochladen** klicken. Ohne Server geht es per CLI:

```bash
uv run python -m app parse examples/organigramm-beispiel.json --svg karte.svg --pdf karte.pdf
```

![Interaktive SVG-Karte des Beispieldokuments im Layout Baum: Wurzel „Beispielbehörde" oben, darunter Abteilungen und Referate als Kästen mit Verbindungslinien](screenshots/organigramm-baum.svg)

## 2. Die Oberfläche im Überblick

- **Seitenleiste:** Ansehen (Organigramm, Bericht, Versionsvergleich) · Erstellen (Erstellen,
  Editor, Pseudonymisieren) · Verwalten (Freigabe, Einstellungen), unten der Schalter
  **Hell / Dunkel** (persistiert; Default: Systemeinstellung bzw. Einstellung aus dem Tab
  Einstellungen)
- **Kopfzeile:** aktuelles Organigramm, **+ Hochladen**, Suche (`Strg`+`K`, macOS `⌘`+`K`) und
  das Menü **Exportieren** (DIN A4–A0, **PDF/A**, **SVG**)
- **Karte:** ganze Fläche, unten die schwebende Ansichtsleiste mit Layout, Farbschema und Zoom;
  jede Einheit als Karte mit Kürzel, Typ und Name (Handbuch Abschnitt 18)

## 3. Karte erkunden: Layouts

Über die Werkzeuggruppe **Layout** wechseln: Baum (Default), Indented Tree, Sunburst, Radial —
dieselben Beispieldaten in vier Ansichten:

![Beispieldaten im Layout Baum](screenshots/organigramm-baum.svg)

![Beispieldaten im Layout Indented Tree: Einrückung statt Verbindungslinien](screenshots/organigramm-indented.svg)

![Beispieldaten als Sunburst: Kreissegmente von innen (Wurzel) nach außen (Blätter)](screenshots/organigramm-sunburst.svg)

![Beispieldaten als Radial: Knoten-Link-Diagramm im Kreis, Wurzel in der Mitte](screenshots/organigramm-radial.svg)

- **Zoom:** Mausrad über der Karte, Plus/Minus-Tasten oder Zoom-Buttons; die Karte füllt das
  Sichtfenster immer aus (D-28), Verkleinern bis zur Gesamtansicht ist möglich
- **Pan:** Ziehen mit der Maus oder Scrollen
- **Details:** Klick (oder Tastatur + Enter) auf eine Einheit öffnet das Detail-Panel mit Rollen,
  Stellvertretung, Zweck, Kontakt und Erreichbarkeitskette

## 4. Suchen und finden

In der Suche der Kopfzeile (`Strg`+`K`) z. B. `Referat` eingeben: Die Trefferliste erscheint direkt
unter dem Feld (serverseitige Suche: `GET /api/documents/{uuid}/search?q=...` über Einheiten,
Rollen, Zwecke, Kontakte). Klick auf einen Treffer springt zum Detail-Panel inkl.
Erreichbarkeitsfinder über die Stellvertretungskette (`GET .../reachability?unit=...`).

## 5. Exportieren (SVG, PDF/A, Originaldatei)

Menü **Exportieren** in der Kopfzeile: **DIN A4–A0** wählen, dann **PDF/A** oder **SVG** klicken.
Das PDF ist immer **PDF/A-3b** mit eingebetteter Quelldatei (D-34) — mit `?pseudo=1` bettet es nur die **pseudonymisierte** Quelle ein (`-pseudonymisiert`, W9/D-41). Die Originaldatei gibt es
über `GET /api/documents/{uuid}/file`; pseudonymisierte Exporte tragen `?pseudo=1` und den
Dateinamen-Suffix `-pseudonymisiert`.

## 6. Bericht und Kennzahlen

Tab **Bericht**: Konsistenz-Report (Referat ohne Leitung, doppelte Leitungsrollen,
N.N.-Markierungen, fehlende Elterndaten), nach Warnungen und Hinweisen gruppiert und filterbar,
dazu Kennzahl-Kacheln, Einheiten je Ebene als Balken, die volle Kennzahlentabelle zum Aufklappen
und CSV-Download (`GET .../metrics.csv`, UTF-8-BOM,
Semikolon — öffnet direkt in Excel).

## 7. PDF/A und Pseudonymisieren

- **PDF/A-3b:** XMP-Metadaten, sRGB-ICC-Profil, eingebettete Vera-TTF-Fonts, eingebettete
  Quelldatei als Attachment (`AFRelationship=Source`); bei `?pseudo=1` die pseudonymisierte Kopie
  (`<name>-pseudonymisiert.<ext>`), nie das Original mit Klarnamen (W9/D-41)
- **Tab Pseudonymisieren:** Datei aus der History wählen → Aktion **Pseudonymisieren** → im Tab
  entweder exportieren (Quelldatei/SVG/PDF mit `?pseudo=1`) oder als pseudonymisierte Kopie in
  die History laden. Personen werden deterministisch als „Person 1", „Person 2", … ersetzt; das
  Mapping liegt im Daten-Volume (`{data_dir}/pseudonym/<uuid>.json`), nie im Repo

## 8. Freigabeprozess und Rollen

![Status-Flow des Freigabeprozesses: Entwurf, in Prüfung, freigegeben; Übergänge mit den nötigen Rollen](screenshots/freigabeprozess.svg)

Tab **Freigabe** (vor Einstellungen): Status-Tabelle pro Organigramm mit Badge und
Aktions-Buttons, die serverseitig erzwungen werden (`POST /api/documents/{uuid}/status`,
409 bei ungültiger Transition, 403 bei fehlender Rolle). Rollen: `view` (nur Lesen), `editor`
(+ Upload/Einreichen), `admin` (+ Freigeben/Zurück/Loeschen/User-Verwaltung).

## 9. Einstellungen (Laufzeit vs. Container)

Tab **Einstellungen** (D-38, wie fox_netmap): gerahmte Gruppen **Allgemein** (Theme, Sprache) und
**Daten & Limits** (max. Upload-MB, Dateien pro Upload, Retention-Tage, Historie-Cap). Speichern
sendet `PATCH /api/settings` (nur admin) und persistiert im Daten-Volume — beim Start gewinnt der
gespeicherte Wert vor der Umgebung. Senken von Retention/Cap fragt vorher nach
(`PATCH /api/settings?dry_run=1` → `would_delete`, W10) — die Auto-Löschung läuft nur bei Upload/Start;
je Organigramm bleibt der **neueste freigegebene** Stand erhalten, alles andere fällt automatisch raus (D-48). Limits: max. 64 MB/Datei, 20 Dateien/Upload. **Container-Betrieb** (Host, Port, Datenverzeichnis, Auth,
Proxy-Vertrauen) bleibt Umgebungsvariable (`ORGT_*`, siehe `.env.example` und
[docs/05-betrieb.md](05-betrieb.md)). Darunter die Gruppe **Benutzer & Rollen**.

## 10. Beispiele zum Mitnehmen (JSON, TTL, CLI, API)

JSON-Quelle (Ausschnitt aus `examples/organigramm-beispiel.json`):

```json
{
  "document": {
    "paperSize": "A0",
    "paperOrientation": "landscape",
    "uri": { "uri": "https://example.org/datensatz/organigram-3d812a05db" },
    "title": "Organisationsplan der Beispielbehörde",
    "version": "2026-08-15"
  }
}
```

TTL/RDF-Quelle (Ausschnitt aus `examples/organigramm-beispiel.ttl`):

```ttl
@prefix org: <http://www.w3.org/ns/org#> .

organigram:orgtype-003af7a92a a rdfs:Class ;
    rdfs:label "Parlamentarische Staatssekretärin"@de ;
    rdfs:subClassOf org:OrganizationalUnit .
```

API-Beispiele gegen den lokalen Server (`http://127.0.0.1:8477`, `<uuid>` aus der History):

```bash
curl -sS -F "files=@examples/organigramm-beispiel.json" http://127.0.0.1:8477/api/documents
curl -sS "http://127.0.0.1:8477/api/documents/<uuid>/svg" -o karte.svg
curl -sS "http://127.0.0.1:8477/api/documents/<uuid>/pdf?paper=A0" -o karte.pdf
curl -sS "http://127.0.0.1:8477/api/documents/<uuid>/search?q=Referat"
curl -sS -X POST -H "Content-Type: application/json" \
  -d '{"status":"in_pruefung"}' "http://127.0.0.1:8477/api/documents/<uuid>/status"
curl -sS http://127.0.0.1:8477/api/v1/health   # versionierte API, nur lesend (D-42)
# mit aktivierter Auth (ORGT_AUTH_ENABLED=true) brauchen schreibende Aufrufe -u user:pass
# (mindestens Rolle editor, z. B. -u admin:geheim)
```

## 11. Barrierefreiheit

- Alle Bilder in dieser Doku haben Alt-Texte; das Diagramm-SVG trägt `title`/`desc`
  (`role="img"`)
- Diese Doku existiert auf Deutsch und Englisch mit identischen `##`-Überschriften — per
  `tests/test_docs.py` testgesichert
- Die App selbst ist WCAG 2.1 AA / BITV 2.0: Tastaturbedienung, sichtbarer Fokus, aria-Labels,
  Kontraste, `prefers-reduced-motion`, Hell/Dunkel (Details: [§7 des Handbuchs](02-benutzerhandbuch.md))
