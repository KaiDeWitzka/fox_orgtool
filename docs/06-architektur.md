# Architektur

## Überblick

```
Browser (Vanilla-JS, i18n de/en, H/D-Theme)
   │  HTTP + /api/* (FastAPI)
   ▼
app/web.py ── Security-Header, optionale Basic-Auth, CSRF-Origin-Check
app/api.py ─── Upload/History/SVG/PDF/File/Health/Meta
app/parsers.py ─ JSON-Export + TTL/RDF (rdflib) → OrgDocument   ← beide Formate, eine Modell
app/writer.py ── OrgDocument → JSON/TTL (Gegenstück zu parsers.py, verlustfrei, W13; Personen/Kontakt/AGS seit W15)
app/pdfimport.py ─ PDF → Vorschlag (eingebettete Quelle oder Layout via pdfminer.six, ohne unsichtbaren
                   Text; Bundesschema Kopf/Name/Person, geteilte Kästen, Zusatzinformationen), Prüfregeln
app/wizard.py ─── Assistent (W15): Vorlagen je Träger aus dem Organisationsmodell, Antworten → OrgDocument
app/models.py ─ Unit/Position/OrgDocument (pydantic)
app/layout.py ─ tidy Tree + Indented Tree → Boxen (Anbindung „angebunden“ seitlich wie ein Stab, D-61)
app/svg.py ───── barrierefreies SVG (eigene Theme-CSS-Variablen)
app/pdf.py ───── reportlab, Papier A0–A4, Metadaten
app/db.py + app/storage.py ─ SQLite (Metadaten) + uploads/ (Originaldateien) im Daten-Volume
```

## Datenfluss

1. Upload (multipart) → `parsers.parse_document` (Format per Endung/Inhalt) → `OrgDocument`
2. Originaldatei → `data/uploads/{uuid}{endung}` (Originalname nur in der DB; ältere Einträge behalten `{uuid}_{name}`), Metadaten (Titel, Version, sha256,
   Counts, Status) → SQLite `documents`
3. Ansicht → `GET /api/documents/{uuid}/svg?layout=...` rendert serverseitig; das Frontend
   injiziert die SVG inline (damit Theme + Tastatur-Events greifen), Zoom/Pan/Detail
   clientseitig
4. Export → SVG (Datei) oder PDF (reportlab) aus derselben Layout-Logik

## Formate

- **JSON:** `export`/`document`/`organisations` (rekursiv über `departments` +
  `organisations`), Posten unter `positions` (`positionType`, `positionStatus`,
  `person`), Layout/Adresse/Kontakt pro Einheit, `document.version` = Stand
- **TTL:** `bundorgs:Organogram` (Titel, `bundorgs:contains` Wurzel),
  `org:OrganizationalUnit`/`org:Organization` mit `rdfs:label`/`skos:altLabel`,
  `org:unitOf` (Eltern), `org:hasUnit` (Kinder), `org:hasPost` → `org:Post` mit
  `rdfs:label` + `org:role`, `bundorgs:positionsstatus` (z. B. `Unbesetzt`,
  `VertretenDurchAnsprechperson`), `org:purpose`. Namespace-URIs werden über lokale
  Namen aufgelöst (Basis-URI egal, z. B. `example.org` in Tests)
- **Normalisierung:** beide Formate landen in `OrgDocument`; URI-Sets der Beispiele sind
  teilmengengleich (`tests/test_parsers.py::test_json_ttl_parity`). Bekannte Abweichung:
  Unit-Typen aus TTL ohne Vokabular-Label werden als lokaler Name übernommen (JSON hat
  Klartext-Labels)

## Barrierefreiheit (WCAG 2.1 AA / BITV 2.0)

- Skip-Link, sichtbarer Fokus, alle Aktionen per Tastatur; SVG-Knoten
  `role="button" tabindex="0" aria-label`, `aria-live` für Status/Detail
- Kontraste ≥ 4,5:1 in beiden Themes (hell/dunkel), H/D-Schalter persistiert die Wahl,
  Default `prefers-color-scheme`; `prefers-reduced-motion` deaktiviert Animationen
- Design-Details nach Design-Guide (emilkowalski/skills, pbakaus/impeccable): `scale(0.97)` auf `:active`,
  `ease-out`-Kurven ≤ 300 ms, keine `transition: all`, `tabular-nums`, Zeilenlänge ≤ 65ch
- Oberfläche (W20, D-62): Seitenleiste mit Gruppen (`role="group"`), Kopfzeile mit Suche
  (`role="search"`, `aria-keyshortcuts`), Export-Menü (`aria-expanded`/`aria-controls`),
  schwebende Ansichtsleiste (`role="toolbar"`), Detail-Panel nur bei Auswahl. Grundwerte als
  CSS-Variablen in `app/static/styles.css`, Schrift Inter lokal in `app/static/fonts/`;
  Kontrast in `tests/test_ui_tokens.py`
- Karten-Stil (W21, D-63): `app/svg.py::_card` zeichnet Kopfzeile (Kürzel-Chip, Typ) und Name in
  die Kastengeometrie aus `app/layout.py`; `layout.head_width` verbreitert nur die Bildschirm-Karte.
  Schatten und Auswahlring als SVG-Filter (`#ot-shadow`, `#ot-ring`), Hauptorganisation über
  `data-root`. Kontrast in `tests/test_karten_stil.py`
- Branding (W25, D-69): `app/branding.py` (Rollen, Kontrastregeln, Speicher in
  `{data_dir}/branding/`, CSS nur aus geprüften Hex-Werten). `/branding.css` überschreibt die
  CSS-Variablen der App und, mit `brand_map`, die `--ot-*`-Variablen der Karte (höhere
  Spezifität als die Regeln im SVG). Exporte: `render_svg(brand_css=…)`, `render_pdf(brand=…)`
  über eine ContextVar je Aufruf. API in `app/api.py`, Auslieferung in `app/web.py`
- Physik (W26, D-70): `force_layout` startet aus `radial_layout`, `_force_sim` (Raster-Abstoßung,
  Federn, Kollision, Kraft zur Mitte), `_resolve_overlaps`, `_place_labels` (Beschriftung mit
  Kollisionsprüfung gegen Kreise, Texte und Linien); `RadialLayout.links` für Anbindungen. Client:
  federndes Ziehen, Nachbarn, `Alt`+Pfeile, Zurücksetzen (`wireNodeDrag` in `app.js`)
- UI-Audit: `tests/ui_dom_check.mjs` (jsdom) prüft Struktur, aria-Attribute, Toggle,
  Tastatur- und Suche-Verhalten

## Sicherheit

siehe [03-sicherheit.md](03-sicherheit.md) — Header, Auth, CSRF, Upload-Limits,
Container-Härtung, Scans.

## Erweiterungspunkte (nächste Wellen)

- Mehrere Behörden in einem Betrieb: Konzept in [Mandantenfähigkeit](10-mandantenfaehigkeit.md) (D-98), noch nicht umgesetzt
- Layouts: Sunburst/Treemap (`app/layout.py` um weitere `*_layout`-Funktionen)
- Berichte/Diff/Metriken: neue Module neben `parsers.py`, gleiche `OrgDocument`-Basis
- PDF/A + Pseudonymisierung (W6), versionierte API `/api/v1` (W7), Benutzer/Rollen +
  Freigabe-Status in `documents.status` (W8)
