# Benutzerhandbuch mit Bildern und Beispielen

fox_orgtool v0.1.0 — illustrated introduction. All examples use only the pseudonymized sample
data from `examples/` (base URI `example.org`). For full details see the
[text user manual](02-benutzerhandbuch.en.md).

## 1. Quick start with the example data

```bash
uv sync && npm ci
uv run python -m app web    # http://127.0.0.1:8477 (loopback only)
```

Drag `examples/organigramm-beispiel.json` onto the window or click **+ Upload** in the header. Without a server, use the CLI:

```bash
uv run python -m app parse examples/organigramm-beispiel.json --svg karte.svg --pdf karte.pdf
```

![Interactive SVG map of the sample document in tree layout: root "Beispielbehörde" on top, departments and units below as connected boxes](screenshots/organigramm-baum.svg)

## 2. The interface at a glance

- **Sidebar:** View (Org chart, Report, Version comparison) · Create (Create, Editor,
  Pseudonymize) · Manage (Approval, Settings), at the bottom the **Light / Dark** switch (persisted;
  default: system setting or the setting from the settings tab)
- **Header:** current org chart, **+ Upload**, search (`Ctrl`+`K`, macOS `⌘`+`K`) and the
  **Export** menu (DIN A4–A0, **PDF/A**, **SVG**)
- **Map:** full area, the floating view bar with layout, color scheme and zoom at the bottom; each
  unit as a card with abbreviation, type and name (manual section 18)

## 3. Exploring the map: layouts

Switch layouts via the **Layout** tool group: tree (default), indented tree, sunburst, radial —
the same sample data in four views:

![Sample data in tree layout](screenshots/organigramm-baum.svg)

![Sample data in indented tree layout: indentation instead of connector lines](screenshots/organigramm-indented.svg)

![Sample data as sunburst: circle segments from inside (root) to outside (leaves)](screenshots/organigramm-sunburst.svg)

![Sample data as radial: node-link diagram in a circle, root in the center](screenshots/organigramm-radial.svg)

- **Zoom:** mouse wheel over the map, plus/minus keys or zoom buttons; the map always fills the
  viewport (D-28), zooming out to the full overview is possible
- **Pan:** drag with the mouse or scroll
- **Details:** click (or keyboard + Enter) a unit to open the detail panel with roles, deputies,
  purpose, contact and the reachability chain

## 4. Search and find

Type e.g. `Referat` into the search in the header (`Ctrl`+`K`): the result list appears directly
below the field (server-side search: `GET /api/documents/{uuid}/search?q=...` across units,
roles, purposes, contacts). Clicking a hit jumps to the detail panel including the reachability
finder via the deputy chain (`GET .../reachability?unit=...`).

## 5. Export (SVG, PDF/A, source file)

**Export** menu in the header: choose **DIN A4–A0**, then click **PDF/A** or **SVG**. The PDF
is always **PDF/A-3b** with the source file embedded (D-34) — with `?pseudo=1` it embeds only the **pseudonymized** source (`-pseudonymisiert`, W9/D-41). The original file is available via
`GET /api/documents/{uuid}/file`; pseudonymized exports use `?pseudo=1` and the filename suffix
`-pseudonymisiert`.

## 6. Report and key figures

**Bericht** tab: consistency report (unit without leadership, duplicate leadership roles, N.N.
markers, missing parent data), grouped into warnings and notes and filterable, plus key-figure
tiles, units per level as bars, the full key-figure table to expand and a CSV download (`GET .../metrics.csv`, UTF-8 BOM, semicolon — opens
directly in Excel).

## 7. PDF/A and pseudonymization

- **PDF/A-3b:** XMP metadata, sRGB ICC profile, embedded Vera TTF fonts, source file embedded as
  attachment (`AFRelationship=Source`); with `?pseudo=1` the pseudonymized copy
  (`<name>-pseudonymized.<ext>`), never the original with clear-text names (W9/D-41)
- **Pseudonymisieren tab:** pick a file from the history → action **Pseudonymisieren** → in the
  tab either export (source file/SVG/PDF with `?pseudo=1`) or load it as a pseudonymized copy
  into the history. Persons are deterministically replaced with "Person 1", "Person 2", …; the
  mapping lives in the data volume (`{data_dir}/pseudonym/<uuid>.json`), never in the repo

## 8. Approval process and roles

![Status flow of the approval process: draft, in review, approved; transitions with the required roles](screenshots/freigabeprozess.svg)

**Freigabe** tab (before Einstellungen): status table per org chart with badge and action
buttons, enforced server-side (`POST /api/documents/{uuid}/status`, 409 on invalid transition,
403 on missing role). Roles: `view` (read only), `editor` (+ upload/submit), `admin` (+ approve/
back/delete/user management).

## 9. Settings (runtime vs. container)

**Einstellungen** tab (D-38, like fox_netmap): framed groups **General** (theme, language) and
**Data & limits** (max. upload MB, files per upload, retention days, history cap). Save sends
`PATCH /api/settings` (admin only) and persists in the data volume — on startup the stored value
wins over the environment. Lowering retention/cap asks first
(`PATCH /api/settings?dry_run=1` → `would_delete`, W10) — auto-deletion runs only on upload/startup;
per org chart the **newest approved** version is kept, everything else is removed automatically (D-48). Limits: max. 64 MB/file, 20 files/upload. **Container operation** (host, port, data directory, auth, proxy
trust) stays environment variables (`ORGT_*`, see `.env.example` and
[docs/05-betrieb.md](05-betrieb.md)). Below: the **Benutzer & Rollen** group.

## 10. Examples to go (JSON, TTL, CLI, API)

JSON source (excerpt from `examples/organigramm-beispiel.json`):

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

TTL/RDF source (excerpt from `examples/organigramm-beispiel.ttl`):

```ttl
@prefix org: <http://www.w3.org/ns/org#> .

organigram:orgtype-003af7a92a a rdfs:Class ;
    rdfs:label "Parlamentarische Staatssekretärin"@de ;
    rdfs:subClassOf org:OrganizationalUnit .
```

API examples against the local server (`http://127.0.0.1:8477`, `<uuid>` from the history):

```bash
curl -sS -F "files=@examples/organigramm-beispiel.json" http://127.0.0.1:8477/api/documents
curl -sS "http://127.0.0.1:8477/api/documents/<uuid>/svg" -o karte.svg
curl -sS "http://127.0.0.1:8477/api/documents/<uuid>/pdf?paper=A0" -o karte.pdf
curl -sS "http://127.0.0.1:8477/api/documents/<uuid>/search?q=Referat"
curl -sS -X POST -H "Content-Type: application/json" \
  -d '{"status":"in_pruefung"}' "http://127.0.0.1:8477/api/documents/<uuid>/status"
curl -sS http://127.0.0.1:8477/api/v1/health   # versioned API, read-only (D-42)
# with auth enabled (ORGT_AUTH_ENABLED=true), write calls need -u user:pass
# (at least role editor, e.g. -u admin:secret)
```

## 11. Accessibility

- All images in this doc have alt texts; the diagram SVG carries `title`/`desc` (`role="img"`)
- This doc exists in German and English with identical `##` headings — pinned by
  `tests/test_docs.py`
- The app itself is WCAG 2.1 AA / BITV 2.0: keyboard operation, visible focus, aria labels,
  contrast, `prefers-reduced-motion`, light/dark (details: [§7 of the manual](02-benutzerhandbuch.en.md))
