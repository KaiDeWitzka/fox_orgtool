# User manual

fox_orgtool v0.1.0 — internal tool for publishing org charts from JSON/TTL files.

Illustrated introduction with screenshots and examples: [docs/07-benutzerhandbuch-bilder.en.md](07-benutzerhandbuch-bilder.en.md).

The **online help** (`/help`) is linked at the bottom of the sidebar: the full user manual directly in the app, no repository needed.

## 1. Upload

Drag files anywhere onto the window (a "Drop to upload" hint appears while dragging), into the
drop zone in the **Org chart** tab, or click **+ Upload** in the header or **Choose files** in the
drop zone. The upload
starts right after selecting; there is no separate "Upload" button any more. Multiple files
at once are possible (max. 20 per upload, 25 MB each, configurable). Accepted: JSON exports
and TTL/RDF files (`.json`, `.ttl`, `.rdf`, `.n3`, `.txt`). Invalid files are reported
with an error message; valid ones are still stored.

## 2. History

At the top of every page is the **Current org chart** bar (D-56). It applies to all tabs: map,
report, editor, pseudonymise, approval and as "New" in the version comparison. Switching there
shows the other version in the open tab right away; there is no separate select per tab any more.
The browser address contains the org chart and the open tab (`#doc=…&tab=editor`); reloading or
a shared link opens the same tab again. The list shows the **approved** versions first, then the whole history (newest first), each with
name, version, date, format and **ID** (short form of the UUID, also in the first column of the
table). The approval status is shown next to it.

On opening, an org chart opens automatically: the one from the link (`#doc=`), otherwise the one
viewed last, otherwise the newest approved version, otherwise the newest entry. As soon as there
are org charts, the upload area shrinks to one line so the map starts high up. With an empty
history, two **View example** buttons offer a pseudonymous federal ministry or a sample town
(`POST /api/examples/bund` or `/kommune`; an example is added to the history as a draft, like an
upload).

The **History: uploaded org charts** table sits below the map and lists uploads with ID, title,
version, **approval status** (draft, in review, approved), format, units, positions, timestamp and **auto-delete on** (auto-deletion after
`ORGT_RETENTION_DAYS`, default 90 days). The last 5 entries are shown, the rest via scroll;
at most `ORGT_MAX_DOCUMENTS` (default 20) org charts are kept — the oldest are deleted
automatically (including the file) on upload/startup. Actions per row: **View**, **Delete**.

## 3. Map (view)

The map uses the full screen width.

- **Zoom:** mouse wheel over the map, plus/minus keys (with focus on the map) or the zoom
  buttons; the percentage button (or the 0 key) resets to "fill window". **Pan:** drag with the
  mouse, scroll or use the **arrow keys** (with focus on the map). If the map extends beyond the
  window, a shadow at the edge and a sentence below the toolbar show in which direction it
  continues. On load, on layout/scheme change and when the window is resized the map always
  fills the viewport: a tall org chart uses the full width (scroll vertically), a flat one
  the full height (scroll horizontally). Zooming out down to the overall view stays
  possible; the map is then centered and the viewport carries the map background, so no
  empty area appears.
- **Details:** click a unit or focus it with `Tab` and press `Enter` — the detail panel opens on
  the right above the map (only while a unit is selected, otherwise the map uses the full area;
  close it with **×** or `Esc`). The panel
  shows name, type, short name, purpose, parent/subordinate units, positions (role,
  person, status badge: N.N./vacant = orange, deputy = green) plus address and contact.
- **Layout:** "Tree" (classic org chart, compact boxes — less scrolling), "Indented tree",
  **"Sunburst"** (rings: one ring per level, angular share by number of sub-units), **"Radial"**
  (node-link in a circle: root in the center, one circular orbit per level, edges as lines — like
  the reference image) or **"Treemap"** (W23/D-67: tiles, area proportional to the leaf count of
  the subtree, squarified recursively — parents as a box with a title band around their children) or **"Force"** (W24/D-68: nodes repel,
  edges attract — computed server-side; in radial/force, nodes can be dragged with the mouse and
  the edges follow; details in section 20). All layouts are rendered server-side, support zoom/pan and keyboard use.
  (indented list with generous row spacing, well suited for screen readers). Units with
  `suborganizationOrientation: "vertical"` in the source document stack their sub-units
  **below each other** in the tree instead of side by side — the tree stays narrow and
  becomes deeper. Units **without their own sub-units** (e.g. staff unit B1, council G1 from the example file)
  are stacked in a column to the right instead of side by side — that saves width, too.
  The same applies to **top-level units without their own sub-units** (they are separate
  roots in the file, e.g. unit B1, unit O3 from the example): they stack in a column
  to the right of the main organisation. **Vertically stacked columns** sit centered directly below their parent and are
  connected by a **straight center line through the gaps** between boxes (like the target PDF); leaf columns on the right and
  the indented tree use spine lines (a vertical line next to the boxes with short feeders) — so lines never overlap and never
  run through boxes. Long names or IDs are hard-wrapped so the text always fits inside the box (truncated text ends with "…"). In the **Sunburst**, labels (short name/code, otherwise the name) are always readable **inside the segment along its long side**: wide segments carry the text curved along the arc, narrow segments straight along the radius (right half read from the inside out, left half from the outside in — never upside down). The font shrinks to the segment's thickness and the text is truncated to its length ("…"); the ring height adapts to the longest code. Only segments too thin even for the minimum font (7 px) stay unlabeled — details via click or keyboard, and every segment carries its full name for screen readers.
- **Levels in the tree:** each level has its own row — head (minister, director, president),
  state secretary and parliamentary state secretary, department, sub-department/section group,
  section. A department directly below the head therefore sits on the same row as the
  departments below the state secretary (its connector runs through the empty row above),
  sections never sit on a department or sub-department row. **Staff units** (Stab,
  Stabsstelle) sit on the level of the unit they are attached to, **beside** it (alternating
  right/left), connected horizontally. Units without a level type (project group, working
  group, other …) sit one level below their parent.
- **Color scheme:** "Off" (document colors), "By level" (one color per level as above; staff units in the color of their unit), "By branch"
  (color per top-level branch) or "By type" (own color per unit type — department, sub-department,
  section group, section, etc.). A selected scheme replaces the document colors; "Off" shows
  them — contrast-checked palettes, light/dark automatic.
  Applies to the map, SVG export and PDF.
- **Ordering:** sub-units are sorted naturally by their short name/code (e.g. "DS I 1" before
  "DS I 2" before "DS I 10", then by name) — as in the target PDF. The main organisation
  is always first.
- **Search:** typing in the search field (server-side full-text search across units, short
  name, type, purpose, URI, position roles/persons/status and contact/address fields)
  highlights matching units in the map, dims the rest and shows a result list with count,
  path and matched fields. Clicking a result selects the unit in the map and scrolls it into
  view. The detail panel also shows reachability: the unit's contact/address and the deputy
  chain up to the first actual office holder
  (API: `GET /api/documents/{uuid}/search?q=…`, `GET /api/documents/{uuid}/reachability?unit=…`).
  The search field sits in the header; `Ctrl`+`K` (macOS: `⌘`+`K`) jumps into it from anywhere
  and switches to the Org chart tab. Clicking into the search field alone does not switch tabs;
  typing a search term shows the map. Results drop down below the field. Layout, color scheme and
  zoom live in the floating view bar at the bottom of the map (section 18).

## 4. Export

- **SVG:** downloads the current view as a standalone SVG file — always with the currently selected layout and color scheme (own light/dark via
  `prefers-color-scheme` or `data-theme` on the `<svg>` element).
- Both are in the **Export** menu on the right of the header (opens on click, closes with `Esc`
  or a click outside).
- **PDF:** choose the DIN size (DIN A4 to DIN A0) and click **PDF** — the PDF always uses the currently selected layout (tree, indented tree, sunburst, radial, treemap, force); — pre-filled with the
  document's paper size (default A0 landscape); the tree is scaled to fit the chosen page
  (fit-to-page, multiple pages for very large trees; up to 160 units on one page; the available page area is used fully — upscaled on A0, downscaled on A4, page margin ~10 mm). In the
  PDF, **positions are inline in the box** (person + role, up to 2 positions) like in the
  target PDF; in the interactive map a click is enough for details.
- **JSON / TTL (W22, D-66):** downloads the checked model as JSON or TTL — also for org charts imported from a PDF (whose source PDF remains available via `/file`). Useful, e.g., to pass on a result read from a PDF and checked as both JSON **and** TTL. API: `GET /api/documents/{uuid}/export?format=json|ttl`.
- Original file: `GET /api/documents/{uuid}/file`.

## 5. Light/Dark (L/D)

The **Light / Dark** switch at the bottom of the sidebar toggles light and dark mode, with
`aria-pressed` for screen readers. The choice is stored in `localStorage`; without a choice the app follows
the OS (`prefers-color-scheme`). The org chart map follows the switch (even when it differs
from the OS); an exported SVG file keeps following the viewer's OS setting. Both modes meet
WCAG 2.1 AA (contrast ≥ 4.5:1).

## 6. REST API

| Method | Path                                       | Description                        |
| ------ | ------------------------------------------ | ---------------------------------- |
| GET    | `/api/health`                              | health check                       |
| GET    | `/api/meta`                                | name + version                     |
| GET    | `/api/documents`                           | history (list)                     |
| POST   | `/api/documents`                           | upload (multipart `files[]`)       |
| GET    | `/api/documents/{uuid}`                    | parsed model (JSON)                |
| GET    | `/api/documents/{uuid}/svg?layout=`        | SVG (all layouts)                  |
| GET    | `/api/documents/{uuid}/pdf?paper=`         | PDF/A-3b (A0–A4, ?layout=&scheme=) |
| GET    | `/api/documents/{uuid}/file`               | original file                      |
| GET    | `/api/documents/{uuid}/export?format=`     | model as JSON/TTL (W22, D-66)      |
| GET    | `/api/documents/{uuid}/report`             | consistency report + key figures   |
| GET    | `/api/documents/{uuid}/metrics`            | key figures (JSON)                 |
| GET    | `/api/documents/{uuid}/metrics.csv`        | key figures (CSV/Excel)            |
| GET    | `/api/documents/{uuid}/search?q=`          | full-text search (UC 3)            |
| GET    | `/api/documents/{uuid}/reachability?unit=` | reachability finder (UC 3)         |
| POST   | `/api/documents/{uuid}/pseudonymize`       | pseudonymized version (UC 5)       |
| DELETE | `/api/documents/{uuid}`                    | delete                             |

`svg`, `pdf`, `file` and `export` accept `?pseudo=1` for pseudonymized exports (UC 5).

OpenAPI schema: `/api/openapi.json`. **Versioned contract v1:** `/api/v1/...` (own schema `/api/v1/openapi.json`, health public, auth/CSRF apply) — since W10 **read-only** (D-40/D-42): own router with an explicit GET list (health, meta, documents, …/svg, …/pdf, …/file, …/export, …/report, …/metrics, …/metrics.csv, …/search, …/reachability, compare); write access returns 404/405. v0 remains the full contract (D-35, corrected in D-42). In `GET /documents` (v0 and v1) `expires_at` is `null` for the current approved version of each org chart, otherwise a timestamp (D-48).

## 7. Accessibility

Skip link ("Skip to content"), visible focus (3px outline), all interactive elements
keyboard reachable (the map can be moved with the arrow keys), disabled buttons visibly disabled, SVG nodes as `role="button"` with `tabindex="0"` and `aria-label`,
status messages via `aria-live`, `prefers-reduced-motion` respected, text scales to 200 %
without breaking layout.

## 8. Privacy notice

Uploaded files stay local in the container's data volume (`./data`). No original data ends
up in the repo or in logs; the samples in `examples/` are pseudonymized. See
[docs/04-datenschutz.md](docs/04-datenschutz.md).

## 9. Report (consistency report)

The **Report** tab applies to the current org chart (name and version appear above the
heading). At the top are five key-figure tiles (units with depth, positions with vacancies,
Ø Referate per Abteilung, vacancy rate, width); below, on the left, the **findings** grouped by
severity (warnings first, then notes) and filterable via **All / Warnings / Notes**, on the right
**Units per level** as bars with numbers. Each finding shows abbreviation, unit, check and detail:
**unit of type Referat without a
leadership role**, **duplicate leadership role**, **N.N. marker**, **missing parent data**
(TTL: `org:unitOf` pointing to an unknown unit), **unit without positions**. **Show in map →**
jumps straight to the highlighted unit in the map. API:
`GET /api/documents/{uuid}/report`.

Notes from the [organisation model](08-organisationsmodell.md) (D-52, German) are added:
**unknown type** (the type fits no category and is kept anyway), **type variants** (similar
types, one of them an RDF class name, typically after a TTL import) and, for federal ministries
only, **Abteilung or Unterabteilung below the GGO guideline** (fewer than 5 Referate). These are
notes, not errors. A duplicate leadership role is a note as well, since joint leadership is
allowed. `by_kategorie` counts the units per category (line, staff, leadership function, board,
commissioner etc.).

The report also shows a **Key figures** block (UC 4): total units, total positions,
depth/width of the tree, **units at level …** per D-30 level with name (e.g. Leitung/Abteilung/Referat — the same levels as the color scheme and tree, W10/R4; deeper units are labelled "unter Referat"), plus **units of type Abteilung** and **of type Referat** exactly by type. The two numbers can differ because the Abteilung level also holds units of other types (Referatsgruppe/Stabsreferat do not count as Referat), Ø Referate per department,
vacant positions and vacancy rate. **"Export key figures as CSV (for Excel)"** downloads them as
CSV (UTF-8 BOM, semicolon — opens directly in Excel; `?sep=comma` optional).
API: `GET /api/documents/{uuid}/metrics` (JSON), `GET /api/documents/{uuid}/metrics.csv`
(CSV); the figures are also included in the report under `metrics`.

## 10. Editor (syntax check & format)

In the **Editor** tab (own button in the menu bar) you see the file of the current org chart
("Edit" in the history or the select at the top; **Load current org chart** reloads it).
Switching tabs does not overwrite unsaved changes. You can edit the content directly in the text
field:

- **Check syntax**: `POST /api/check` with `{filename, content}` — validates JSON (with
  line/column) or TTL (rdflib) and then the org-chart model; errors are shown as text
  (never as HTML) with line/column, valid files report units/positions. Checking **stores
  nothing**.
- **Format**: `POST /api/format` — JSON neatly indented (2 spaces), TTL canonical via
  rdflib (prefixes sorted; note: comments in the TTL are lost).
- **Load as org chart**: sends the edited content as a new upload (`POST /api/documents`) —
  a **new version appears in the history** and the map switches to it automatically.

## 11. Version comparison

In the **Version compare** tab, choose two snapshots from the history ("Old (base)" vs. "New
(compare)"). The org chart you are viewing is preselected as "New" and the previous version of the
same org chart as "Old"; with only one version, **Compare** is disabled. Then click **Compare**: the change report lists **new/removed
units, moves, renames, type and position changes** (role/person/status) with details.
**Mark in map** shows the new snapshot in the map with colored frames: green = new,
amber dashed = moved, blue = changed; removed units appear in the report only. API:
`GET /api/compare?a=<uuid>&b=<uuid>`, `GET /api/documents/{uuid}/svg?compare=<old-uuid>`.
Units are matched by their stable `id`, otherwise by `uri`.

## 12. PDF/A & pseudonymization

- **Upload PDF & accessibility (W14, D-50):** `.pdf` files can be uploaded like JSON/TTL (the file select accepts `.pdf`). On upload the PDF is **remediated for accessibility** with pikepdf (BITV 2.0 / PDF/UA basics): document title (DocInfo + XMP), language (`/Lang`, default `de`), `MarkInfo/Marked`, structure tree (`StructTreeRoot` if missing) and reading order (`/Tabs /S` per page). The remediated version is stored and served via `/file` (`application/pdf`); the upload response includes the check report (`pdfua`). Invalid or encrypted PDFs are rejected with a sanitized message. Full content tagging follows with W13 (re-render from the machine-readable source); pseudonymizing PDFs also only after W13 (409).
- **PDF/A-3b (D-6):** The PDF export is now archival-grade: XMP metadata (`pdfaid:part=3`, `conformance=B`), sRGB ICC output intent, embedded TTF fonts (Vera instead of the standard 14), PDF 1.7, no encryption — and the machine-readable source file (JSON/TTL) is embedded as an attachment with `AFRelationship=Source` (only PDF/A-3 allows arbitrary attachments). Digitally generated PDFs are text-based; OCR is only needed for scans. API: `GET /api/documents/{uuid}/pdf` (returns PDF/A-3b).
- **Pseudonymize:** three steps in the tab (D-56): **1. Choose the org chart** — the current org chart at the top is used ("Pseudonymize" in the history opens the tab with that file); **2. View the pseudonymised version** — **"Load into history and view"** saves a pseudonymised copy (`POST /api/documents/{uuid}/pseudonymize`) and shows it in the map right away; **3. Export** — download directly in pseudonymised form, without a history entry: source file (`/file?pseudo=1`, as `<name>-pseudonymized.<ext>` in the source format), SVG (`/svg?pseudo=1`), PDF/A (`/pdf?pseudo=1`). Persons are replaced deterministically ("Person 1", "Person 2", … in sha256 order of the names — stable per document, but not alphabetical, W9), person URIs are mapped to `example.org/pseudo/...`; the mapping lives server-side in the data volume (`{data_dir}/pseudonym/<uuid>.json`), never in the repo. The pseudonymized source file downloads as `<name>-pseudonymized.<ext>` in the source format (JSON/TTL). **W9 (review R5):** replacement longest names first plus name slugs — email addresses like `erika.beispiel@…` become `person-1@…`, no name residues; TTL/RDF is pseudonymized graph-based (rdflib: person labels and URIs), not only by literal replacement; and a pseudonymized PDF (`/pdf?pseudo=1`) embeds **only the pseudonymized source file** as attachment (`<name>-pseudonymized.<ext>`) — never the original with clear-text names (release blocker, D-40). **Process (D-45):** pseudonymizing
  is allowed from role `editor` (no four-eyes step needed — since W9 exports contain no clear-text
  names); the mapping applies per document and is deleted together with the document (manually and
  by auto-deletion); the `pseudonym/` directory in the data volume is readable only by the app UID
  (`chmod 700/600`).
- **Setting the pseudonym and plain text (W29, D-74):** under **Settings › Pseudonymisation**
  (`admin` only), applies to all pseudonymised versions and exports. The tab shows the rule in
  force.
  - **Pseudonym:** template with `{n}` for the running number, e.g. `Person {n}` (default) or
    `pseudonymisiert {n}`. Without `{n}` all persons get the same name; it is then no longer
    visible that one person holds several posts. Allowed are letters, digits, spaces and
    `.,:()/+-`, at most 40 characters. Numbers stay the same per document even if the template
    changes; person URIs stay numbered.
  - **Keep in plain text:** nobody (default), head, down to state secretary or Dezernat, down to
    head of directorate or office, or down to head of sub-directorate or Referatsgruppe. The
    unit's level counts as in the colour scheme "Levels" (section 15). Only head posts and their
    deputies (roles containing Leitung, Leiter, Minister, Staatssekretär, Präsident, Direktor,
    Bürgermeister, Landrat, Beigeordnete, Dezernent or Vertreter) in line and leadership units
    stay in plain text. Personal assistants, secretariats, staff units and commissioners stay
    pseudonymised. Anyone shown in plain text on such a post is shown in plain text throughout
    the document, including remarks and contact details.
  - Which level may stay in plain text is a data protection decision for your organisation. The
    default is to pseudonymise everyone.

## 13. Approval process

**Approval** tab (before "Settings"): status per org chart — **draft → in review → approved**,
enforced server-side (`POST /api/documents/{uuid}/status`; invalid transition → 409).
"Submit for review" from role **editor**, "Approve" and "Back to draft" **admin** only. Only
the buttons possible for the current status and your role are active; disabled buttons are shown
faded. The table lists all org charts with a status badge; the status also appears in the history
and next to the map title. Applies identically to `/api/v1`.

## 14. Settings

The **Settings** tab has two framed groups (like fox_netmap, D-38):

- **General / Data & limits:** runtime settings as a form — theme (`auto`/`light`/`dark`),
  language (de/en), max. upload size (MB), max. files per upload, delete history after (days),
  max. org charts in history. **Save** sends `PATCH /api/settings` (**admin** only, else 403;
  invalid values → 422) and persists into the `settings` table in the data volume — on the next
  start the stored value wins over the environment. `GET /api/settings` returns only these
  fields, never secrets or container variables. Theme/language apply immediately (H/D toggle /
  UI language). **W10/R9:** lowering retention/cap asks first — `PATCH /api/settings?dry_run=1`
  returns `would_delete`, the UI confirms with that number; auto-deletion now runs only on upload
  and startup, not on every list call (no data loss without confirmation). **Current version (D-48):**
  per org chart (same title) the **newest approved** version is spared from retention and cap,
  even beyond the retention period. Everything else is removed automatically: older approved
  versions, drafts and versions in review. When a newer version is approved it takes over, and
  the previous one falls under the normal retention. The cap applies to the other versions only;
  protected ones do not count. The history shows "kept (current version)" instead of a deletion
  date for the protected version. An admin can delete any version by hand.
  Limits capped: max. 64 MB per file, 20 files per upload (container `mem_limit: 512m`).
  **Container settings** (host, port, data directory, auth, proxy trust:
  `ORGT_HOST`, `ORGT_PORT`, `ORGT_DATA_DIR`, `ORGT_AUTH_*`, `ORGT_FORWARDED_ALLOW_IPS`) stay
  environment variables and are not offered in the tab (hint in the form, see `.env.example`
  and docs/05-betrieb.md).
- **Users & roles** (only with `ORGT_AUTH_ENABLED=true`, visible to **admin** only): manage
  users with roles — `view` (read only), `editor` (+ upload/edit/submit), `admin`
  (+ delete/approve/user management). API: `GET/POST/DELETE /api/users` (admin only; last admin
  cannot be deleted). The user store with pbkdf2 hashes lives in the data volume
  (`{data_dir}/users.json`), never in the repo and never plaintext in API/logs. Without a store
  the env fallback applies (`ORGT_AUTH_USER`/`ORGT_AUTH_PASS`, role admin).

## 15. Organisation model (authority, municipality, supervision)

The rules are in [docs/08-organisationsmodell.md](08-organisationsmodell.md) (German, D-52,
D-54). Source files may carry additional, optional fields:

- **On the organisation:** administrative level (federal, state, municipal, indirect), authority
  tier, federal state, municipality key (AGS) and legal form. For a **municipality** the tool
  uses Verwaltungsspitze → Dezernat → Amt/Fachbereich → Fachdienst/Abteilung/Sachgebiet, so a
  municipal Abteilung sits below the Amt in the tree, the "levels" colour scheme and the key
  figures. Federal Abteilung/Referat counts are then shown as "—".
- **On the unit:** level label (wins over the type) and KGSt code.
- **On the position:** deputy and remark. A status text such as "Stellvertretung" or
  "Vorsitzender" is not a status; it is kept and also used as the remark.
- **Relations outside the hierarchy:** service, legal and technical supervision and "oversees".
  Supervision may point to an organisation outside the document, e.g. the district supervising
  a town. If a responsibility is only part of a leadership unit's name ("Parlamentarische
  Staatssekretärin (Abteilungen A und B)"), the tool creates the relation and marks it as
  derived.
- **Attachment** (`angebunden`): a free-standing unit, such as a parliamentary state secretary, a
  committee or officers, is drawn in the tree beside the unit it is attached to and connected to it
  by a line, like a staff unit. It is not subordinate to that unit: report, metrics and levels still
  count it as a root of its own. This only works for units without a parent and without sub-units,
  not for the main organisation and not as a chain; otherwise the report shows "Attachment not
  drawn". In the PDF the unit stays on its target's page. The other layouts still show it
  free-standing.

The map's detail panel shows these fields when the source provides them, plus the relations of
the selected unit. Search also covers deputy and remark; the version comparison reports a change
of deputy. The report checks the fields (duplicate IDs, cycles, dangling relations, `org:unitOf`
vs. `org:hasUnit` conflicts, differing abbreviations, among others); in TTL a missing direction
of `org:unitOf`/`org:hasUnit` is filled in. Example: `examples/kommune-beispiel.json`. When
pseudonymising, the deputy is replaced like a person's name.

## 16. Create: org chart from a PDF (W13)

In the **Create** tab (D-57) a PDF is turned back into a machine-readable org chart (JSON or TTL).
Upload the PDF in the Org chart tab first. After uploading a PDF, the status line offers **Read org
chart from this PDF**; in the history every PDF row has the action **Read out**.

1. **Read out.** If the PDF contains the embedded source file (all PDFs from fox_orgtool), it is
   taken over unchanged: **Take over source file**. Otherwise the tool reads the layout: text in a
   box gives name, type, abbreviation and positions; the parent comes from the abbreviations
   ("Referat DS I 5" below "Unterabteilung DS I"), otherwise from the connector lines, finally from
   the position on the page.
2. **Check.** A bar shows how many units are already checked. Each unit is a card with its
   **certainty** and reason and the fields name, type, abbreviation, parent and attached to.
   **Show only uncertain** is preselected. In the field **Attached to** a free-standing unit (without a parent) can be attached to another one,
   see section 15. A unit is
   **uncertain** if its parent was only inferred from the position, several connections were
   possible, abbreviation and line contradict each other, the type was not recognised or the text
   is truncated in the PDF. The fields can be corrected in the card; **Exclude** takes a unit out
   (**Include again** undoes it).
3. **Confirm and save.** Each uncertain unit is confirmed with **Confirm** or excluded
   individually; there is deliberately no "confirm all" button (rule "never guess"). The bar at the
   bottom says what is still open. Only then **Save confirmed version**
   becomes available, as JSON or TTL. The server checks this again. The new org chart is added to the
   history as a draft and opens in the map.

**Org charts of the German federal administration** have a fixed box layout: the abbreviation or
type word in bold at the top ("Abteilung S", "SB I 2", "Stabstelle"), the name below, and the person
with official title in bold below that. The tool reads it like this:

- The **type** comes from the type word or the abbreviation ("S 1" is a Referat, "SB I" an
  Unterabteilung), the **person** only from the bold line with an official title (MinDir, MinR, RD,
  ORR, TB …). "N.N." becomes a vacant post, an asterisk with footnote ("\* Ansprechperson bis auf
  Weiteres") a remark on the post.
- Leadership boxes (minister, state secretary, parliamentary state secretaries) give title, person,
  personal assistant ("Pers. Ref.") and the responsibility "(Abteilungen …)". For the state secretary
  the listed departments are reliably placed below him; for parliamentary state secretaries it is
  only a remark.
- A **dashed line** across a box separates two units. The box **Ständige Vertretung der
  Abteilungsleitung** becomes a post of the department, not a unit of its own.
- Invisible text that Office adds when exporting a PDF is ignored; hyphenated words are joined
  ("Parlaments-" and "angelegenheiten"), "Stand: DD.MM.YYYY" becomes the version.

**Additional information.** Free text without a box about officers, staff council, equal
opportunities, data protection and similar appears as a row of its own marked **Additional
information**, always uncertain and without a parent. Entries such as "Beauftragter für den
Datenschutz - RD …" or "ORR … (Vors.)" become posts with role and person.

The tool only takes people from these fixed places; everything else stays role text. Limits: at
most 20 pages and 2000 units per PDF. API: `POST /api/import/pdf/{uuid}/analyse` (proposal, saves
nothing) and `POST /api/import/pdf/{uuid}/save` (`{format, title, version, units}` or
`{embedded: true}`), both from role editor.

## 17. Create: org chart with the assistant (W15)

In the **Create** tab, **With the assistant** leads in five steps to a new org chart without needing
(and with a **matrix organisation** ticked in step 1, in six steps — step 6 is the matrix grid with
title, responsible unit and rows/columns as unit keys, W33).
a file. Suggested levels, names and head roles come from the organisation model (section 15). The
assistant adds nothing you do not enter. Every step is checked before you can continue; errors
appear in the **Please check** box at the top and the cursor jumps to the affected field.

1. **Organisation.** Name and level of government are required (federal, state, municipality,
   indirect administration). Depending on that, the authority tier (federal, state), federal state
   (state, municipality), municipality key (municipality) or legal form (indirect) are added. Title
   and version are prefilled.
2. **Levels.** The levels below the leadership, for example Leitungsfunktion, Abteilung,
   Unterabteilung and Referat for federal bodies, Dezernat, Amt and Sachgebiet for municipalities.
   Required levels are fixed; Unterabteilung starts unticked because it is only intended where
   needed. Where several names exist (Amt or Fachbereich), you choose one.
3. **Units.** **+ Sub-unit** adds a unit directly below, with the type of the next level
   preselected. Staff units, project groups, officers, committees and staff council can be added to
   any unit. **Remove** takes out the unit with all sub-units and can be undone. Abbreviations must
   be unique.
4. **Posts and contact.** Each unit has the usual head role suggested (for example
   Referatsleitung). Status is only filled, vacant or covered by deputy. Only enter people if the
   information may be published; a post without a person is valid. Optionally email, phone, web
   address and postal address.
5. **Review and save.** Summary, notes from the consistency report (for example fewer than five
   Referate per Abteilung for federal bodies) and a preview. **Save to history** stores the org
   chart as JSON or TTL as a draft and opens it in the map.

Entries are only kept in the browser's memory, not in local storage; reloading the page discards
them. **Start over** asks once. Relations outside the line (supervision, "betreut") are not created
by the assistant; use the editor for those. API: `GET /api/create/vorlagen`, `POST
/api/create/check` (checks, saves nothing) and `POST /api/create/save`, all from role editor.

## 18. Interface (design "calm workbench", W20)

Since W20 (D-62) the app has a calm, matter-of-fact shell:

- **Sidebar on the left:** the areas in three groups, **View** (Org chart, Report, Version
  comparison), **Create** (Create, Editor, Pseudonymize) and **Manage** (Approval, Settings). At
  the bottom a note that all data stays local, and the **Light / Dark** switch. In narrow windows
  (below 900 px) the sidebar moves to the top.
- **Header:** the current org chart with its status, **+ Upload**, search with the shortcut
  `Ctrl`+`K` (`⌘`+`K` on a Mac; the field shows the matching shortcut) and the **Export** menu
  (paper size, PDF/A, SVG). The shortcut does nothing while focus is in an input field, so it never
  interferes with typing.
- **Map:** takes the full area. The floating **view bar** with layout, color scheme and zoom sits
  at the bottom centre. The detail panel appears only while a unit is selected.
- **Type and colours:** Inter, shipped locally (no fonts from external servers), and new base
  values for light and dark. All text and focus colours are contrast-checked (WCAG 2.1 AA, test
  `tests/test_ui_tokens.py`).
- **Cards (W21):** each unit is a card with a header of abbreviation and type (small, upper case)
  and the name below. The main organisation is shown in the accent colour. A colour scheme colours
  the abbreviation chip (a dot when there is no abbreviation), not the whole card; the document's
  own colours still fill the card. The selected unit has an accent border with a soft ring. Lines
  reach at least 3:1 contrast. The PDF print keeps its boxes with positions.
- **Report and check step (W21):** key-figure tiles, grouped findings and bars per level (section
  9); in the check step one card per unit with a fixed bottom bar (section 16).
- **Motion:** panels and menus fade in within 150–200 ms. With "reduce motion" set in the OS, they
  only cross-fade.

## 19. Appearance: branding profiles (W25)

Under **Settings › Appearance** the interface can be coloured in an organisation's colours
(admin only).

- **Import profile (.json):** the profile defines 18 colour roles each for light and dark
  (background, surface, sidebar, text, accent, primary button, error, lines, focus and so on),
  up to 10 branch colours for the colour schemes, the font (Inter or Open Sans), the button shape
  (rounded or pill) and the name in the sidebar.
- **Check before saving:** every colour is checked against its background: text 4.5:1, lines and
  focus 3:1 (WCAG 2.1 AA). If a pair misses its rule, the profile is **not** applied; the check
  table shows which pair fails and by how much.
- **Download profile:** returns the active profile, or the standard as a template to adapt. A
  neutral example is in `examples/branding-beispiel.json`.
- **Logo:** SVG or PNG, up to 512 KB, shown in the sidebar and on the login page.
- **Colour the org chart:** "Colour the org chart on screen with the profile" (default on)
  colours cards, lines and selection; "Also colour SVG and PDF exports" (default off) applies to
  exports. Both switches are applied with **Save**. The PDF uses the profile's light colours.
- **Reset to standard** removes the profile; the logo stays until removed separately.

Profiles, logos and in-house fonts stay in the data volume (`./data/branding/`) and do not belong
in the repo.

## 20. Force view (W26)

The force view (layout **Force**) shows the org chart as a network: units as circles, reporting
lines as lines. Since W26 (D-70):

- **Tidy from the start:** the computation starts from the tree arrangement, so branches do not
  twist. Referate sit as a star around their (sub-)department, larger subtrees get more room.
  Circles do not overlap. Free-standing units stay close to the main organisation, attached units
  (section 15) sit next to their target and are joined by a dashed line.
- **Labels:** placed on the side facing away from the parent, avoiding other labels, circles and
  lines. Where there is no room, the abbreviation is shown. The full name is in the tooltip on
  hover. The main organisation is shown in the accent colour.
- **Fit:** the map fits the window completely when opened.
- **Neighbours:** hovering, focusing or selecting a unit highlights its direct neighbours and
  lines; everything else fades back.
- **Moving:** drag nodes with the mouse; connected units follow with a spring (Referate more than
  branching units). With the keyboard: focus a unit and press `Alt`+arrow keys (with `Shift` in
  small steps). **Reset arrangement** in the view bar restores the computed arrangement. Moved
  positions apply to this session only; SVG and PDF exports use the computed arrangement.

## 21. Adjusting the appearance (W28)

The order and colour of individual boxes can be changed directly in the map, without editing the
file in the editor (D-73). This works for JSON and TTL from role `editor`.

- **Order:** click a unit, then under **Appearance** in the detail panel click **◀ Move left** or
  **Move right ▶**. The unit swaps places with its neighbour under the same parent unit. In
  vertical columns this means up or down. Without an order, units are sorted by short code as
  before (D2 before D10). The order applies to all views and the PDF. In the file it is stored as
  `layout.order` (JSON) or `orgt:reihenfolge` (TTL).
- **Colour:** pick a colour under **Colour** or click **Remove colour**. The text automatically
  turns dark or white, whichever is easier to read. If neither reaches 4.5:1 (WCAG 2.1 AA), the
  colour is not applied and the reason is shown. Own colours appear with the colour scheme
  **Off (document colors)**, which is selected when you pick a colour. In the file it is stored
  as `layout.bgColor` or `orgt:hintergrundfarbe`.
- **Saving:** changes appear as a preview right away; nothing is saved yet. The map then shows
  **Save as new version** and **Discard** at the top. Saving creates a new document in the
  history (status draft, title with the suffix "Darstellung angepasst"). The original stays
  unchanged, even if it is approved.
- **Unique IDs:** units without their own `id` get a fallback ID when the file is read, and it can
  repeat. For such units the detail panel shows a note instead of the buttons. Fix: give every
  unit an `id` in the **Editor** tab.
- **Cross relations:** "betreut" (support), administrative, technical and legal supervision
  (section 15) are drawn as dashed lines with their own pattern per kind, in the tree with an
  arrow towards the supported or supervised unit. The legend sits below the title; name and
  direction also appear in the tooltip and the detail panel. The **Cross relations** switch in
  the view bar hides them; SVG and PDF export follow the setting. Relations to units outside the
  document appear only in the detail panel. A unit still has exactly one parent unit; a full
  matrix organisation with two reporting lines is not supported.
- **Colours from the file:** since W28, document colours (`layout.bgColor`) also show in the map
  in the browser. Before, only the PDF showed them, because the card colour from the style sheet
  covered them.

## 22. Matrix organisation (W30)

Some organisations cross two lines, for example layers (rows) and streams (columns) of a
programme organisation (D-75). The tool shows this as a grid.

- **In the file:** a `matrix` block with rows and columns as unit IDs, see
  `docs/08-organisationsmodell.md` and `examples/matrix-beispiel.json`. Rows and columns are
  ordinary units of the document (with posts, short code, colour). Each of them needs its own
  unique `id`. Without this block nothing changes.
- **Errors in the block:** unknown, duplicate or repeated IDs are left out and reported in the
  report (warning "Matrix block") and by **Check** in the editor. If no row or column remains,
  the "Matrix" view is disabled and a note below the map gives the reason.
- **"Matrix" view:** selectable in the view bar as soon as the document has a matrix. A note below
  the map points to it. At the top, the leadership down to the owning unit is shown as bars,
  below it the grid with column and row headers, on the right the other units under the
  leadership (e.g. a programme office). Headers and bars can be clicked and reached by keyboard
  as in the tree; screen readers read the grid as a table.
- **Cells:** empty for now. The file can already carry cells with `row`, `column` and `label`;
  tasks in the cells follow in a later wave.
- **Order:** as in the file. **◀ Move left** / **Move right ▶** in the detail panel (section 21)
  also moves columns and rows in the grid.
- **Tree:** under the owning unit, the other units come first, then the columns, then the rows,
  no longer mixed.
- **Export:** SVG and PDF in the "Matrix" view (PDF always on one page); JSON and TTL keep the
  block.
