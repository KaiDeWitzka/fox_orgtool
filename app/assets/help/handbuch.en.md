# User manual

This manual explains how to view, check, edit and publish org charts with fox_orgtool. It is for
everyone who works with the user interface. Installation, operation, interfaces and file formats
are covered in the [technical manual](05-technikhandbuch.en.md).

In the app, **Online help** at the bottom of the sidebar opens this manual.

## 1. What it is for

fox_orgtool turns an org chart file into a map that you can view, search, check and share as a
PDF or image. The data stays on your server.

A few terms come up again and again:

- **Org chart:** an uploaded file (JSON, TTL or PDF) with units and posts.
- **Version:** every uploaded or saved state. If you change something, a new version is created
  and the old one stays in the history.
- **Unit:** a box in the org chart, for example a directorate or a division (Referat).
- **Post:** a role in a unit, such as the head of division, with or without a person.
- **User roles:** **Read** (`view`) may view and export everything. **Edit** (`editor`) may also
  upload, change and submit for review. **Manage** (`admin`) may also approve, delete, change
  settings and create users. Buttons your role does not allow are greyed out.

## 2. Signing in and first steps

1. Open the address you were given by your IT staff and sign in with your account. Each account
   has one session: if you sign in on a second device, the session on the first one ends.
2. If the history is still empty, the start page offers **View example**, matching the type of
   organisation (section 17): a fictitious federal ministry or a sample town, a company or an adult
   education centre. An example lands in the history as a draft, like your own upload,
   and can be deleted again.
3. Load your own files with **+ Upload** or by dragging them into the window (section 4).
4. The map opens immediately. Click a unit to see its details.

You have to sign in again after 12 hours and after the server has been restarted. **Log out** is
at the bottom of the sidebar.

**Two-factor sign-in:** if you have set up two-factor sign-in for your account, the login page
asks for the six-digit code from your authenticator app after the password. Each code works only
once; if it has expired, enter the next one.

**Your authority's sign-in service:** if your administration has set up a sign-in service, the
login page shows **Sign in with …**. You then sign in there with your work account; your role in
the tool follows from your groups. If you see "no access", you lack the matching group: contact
your administration. With OpenID Connect, **Sign out** also signs you out of the sign-in service
and takes you back to the sign-in page.

**Account from your authority's directory (AD/LDAP):** if your administration has set up the
directory service, sign in in the normal sign-in form with your Windows or directory account.

**First access via a one-time link:** if a service provider runs the tool for several
authorities, your authority's administration receives a link ending in `/einrichten#…`. Open it,
set a password of at least 12 characters and then sign in. The link is valid for 72 hours and
only once; the operator issues a new one if needed.

## 3. The user interface

![The user interface with the sidebar on the left, the header at the top, the map in the Tree layout and the details of a division on the right](screenshots/uebersicht.en.png)

- **Sidebar on the left:** the areas in three groups. **View**: Org chart, Report, Version
  compare. **Create**: Create, Editor, Pseudonymize. **Manage**: Approval, Settings. Below them
  **Light / Dark**, **Online help** and **Log out**. If your administration runs several tenants,
  the tenant you are signed in to is shown below **Log out**. In narrow windows the bar moves to
  the top.
- **Header:** the **current org chart** with its status, **+ Upload**, the **search** and the
  **Export** menu.
- **Map:** takes up the whole area. At the bottom floats the **view bar** with layout, colour
  scheme, cross relations and zoom.
- **Details:** appear on the right as soon as you select a unit and close with **✕** or `Esc`.
- **History:** the table of all versions is below the map.

The current org chart at the top applies to all areas: Report, Editor, Pseudonymize and Approval
always work with this version. If you switch it, you stay in the open area.

## 4. Uploading and selecting org charts

**Upload:** drag one or more files anywhere into the window ("Release to upload") or click
**+ Upload**. The upload starts immediately. Allowed are JSON exports, TTL/RDF files (`.json`,
`.ttl`, `.rdf`, `.n3`, `.txt`) and PDF. How many files and how large is set by the administrators
(usually 20 files of 25 MB each). Faulty files are reported, the others are saved anyway. A PDF is
made accessible when it is uploaded; how to turn a PDF back into an editable org chart is
described in section 13.

**KIRAS files:** a file from KIRAS (allocation of responsibilities of the BMUV data lab) is
recognised on upload and saved as a **new** org chart in JSON format, even if one already exists.
The directorate and sub-directorate entries become the structure, each unit becomes a division with
its tasks. KIRAS knows no head, staff units, posts, persons or relations, so they are missing.
Notes (such as units without a name or entries of the wrong type) appear in the message after the
upload; they are also kept in the file's note, but not in the report of the new org chart. Only JSON and TTL are suitable for exchange between two installations of this
tool, because nothing is lost.

**Select:** the **current org chart** list at the top shows the approved versions first, then all
others, newest first, each with name, version, date, format and a short ID. If the name is too long
for the header, it ends with “…”; point at it with the mouse to see the full name. When you open the app,
the org chart you viewed last appears, otherwise the newest approved version. **✕** clears the
selection.

**History:** the table below the map lists all versions with status, format, number of units and
posts and the date on which the version will be deleted. Actions per row: **View**, **Edit**
(opens the editor), **Pseudonymize**, for PDFs **Read out**, and **Delete** (administrators only).

**Retention:** versions are deleted automatically after a period (usually 90 days), and there is
a maximum number (usually 20). The **newest approved version** of an org chart is always kept;
the history then shows "kept (current version)". Save versions you need for longer as an export
(section 10).

**Sharing the address:** the browser's address bar contains the org chart and the open area.
Anyone who opens the address and is signed in sees the same version in the same area.

## 5. Viewing an org chart

- **Move:** drag with the mouse, scroll, or use the arrow keys when the map has the focus. If the
  map extends beyond the window, a shadow at the edge and a note at the top show in which
  direction it continues.
- **Zoom:** mouse wheel, the **–** and **+** buttons in the view bar or the `+` and `-` keys.
  Clicking the percentage or pressing `0` fits the map into the window again.
- **Details:** click a unit, or jump to it with `Tab` and press `Enter`. The details show type,
  short code, purpose, parent and child units, the posts with status (vacant, deputy), contact and
  address, relations to other units and the **reachability**: who deputises for the unit, up to
  the first filled post.
- **Tasks:** if the file contains an allocation of responsibilities (Geschäftsverteilungsplan),
  the details list the unit's tasks with their subtasks under **Tasks (allocation of
  responsibilities)**. Tasks whose unit is missing from the org chart (for example after a
  reorganisation) are not lost: the report lists them so that you can assign them again. **Edit
  tasks** takes you straight to editing (section 13).
- **Order:** child units are sorted by short code ("DS I 2" before "DS I 10") unless someone has
  set their own order (section 8).
- **Levels in the tree:** each level has its own row: head, state secretaries, directorate,
  sub-directorate or division group, division. In municipalities: administration head,
  department (Dezernat), office (Amt) or service area, below that section. Staff units sit next to
  the unit they belong to. Units without child units are stacked on top of each other to save
  space.

## 6. Layouts and colours

In the view bar you choose how the org chart is shown:

| Layout            | Use                                                                               |
| ----------------- | --------------------------------------------------------------------------------- |
| **Tree**          | the classic org chart with boxes and lines                                        |
| **Indented tree** | a list indented per level, good for screen readers and long names                 |
| **Sunburst**      | rings from the inside out, one ring per level; good for proportions               |
| **Radial tree**   | circles and lines around the head                                                 |
| **Treemap**       | tiles whose area matches the number of units                                      |
| **Force**         | a network whose nodes you can move with the mouse                                 |
| **Matrix**        | the grid of a matrix organisation (only if the file contains a matrix, section 9) |

![The same org chart in the Sunburst layout: rings from the head in the middle to the divisions on the outside](screenshots/sunburst.en.png)

**Force:** drag a circle with the mouse; connected units follow like springs. With the keyboard:
focus a unit and press `Alt` + arrow key (with `Shift` in small steps). **Reset arrangement**
restores the calculated arrangement. Moved positions only last while the page is open; exports
use the calculated arrangement.

**Colour scheme:**

- **Off (document colors):** the colours from the file or from section 8.
- **By level:** one colour per level. Which unit types stand on which level depends on the
  **type of organisation** in the settings (section 17).
- **By branch:** one colour per main branch.
- **By type:** one colour per unit type.

All colours are checked for readability and also apply to SVG and PDF.

**Cross relations:** support ("betreut"), administrative, technical and legal supervision are
drawn as dashed lines with their own pattern per kind, in the tree with an arrow towards the
supported or supervised unit. The legend is below the title. The **Cross relations** tick box
hides them; exports follow this setting.

**Light / Dark:** the switch in the sidebar changes the colour theme. Without your own choice the
app follows your operating system.

## 7. Searching

Click into the search at the top or press `Ctrl` + `K` (Mac: `⌘` + `K`). As soon as you type, the
app switches to the map, highlights matching units and dims the others. The search finds names,
short codes, types, purposes, roles, persons, deputies, remarks and contact and address details.
The result list below the field shows the path of each unit and the matching field; a click
selects the unit and moves it to the centre. Clear the field and the map is complete again.

## 8. Adjusting the appearance

You change the order and colour of individual boxes directly in the details under
**Appearance** (from the Edit role, for JSON and TTL files).

- **Order:** **◀ Move left** and **Move right ▶** swap the unit with its neighbour. In vertical
  columns this means up or down. The order applies to all layouts, the PDF and the matrix.
- **Colour:** pick a colour or **Remove colour**. The text automatically turns dark or white. If
  a colour is not readable with either (contrast below 4.5:1), it is not applied and the reason is
  shown below. When you pick a colour, the colour scheme switches to **Off (document colors)** so
  that you can see it.
- **Saving:** changes appear as a preview right away. The map then shows **Save as new version**
  and **Discard** at the top. Saving creates a new version with the suffix "Darstellung
  angepasst", as a draft. The original stays unchanged.

If a note about a **missing unique ID** appears instead of the buttons, the unit has no ID of its
own in the file. Add one in the editor (section 14) or ask the person who maintains the file.

## 9. Matrix organisation

Some organisations cross two lines, for example the layers and streams of a programme. If the file
contains such a matrix, the org chart opens straight in the **Matrix** layout.

![Matrix layout: the project and the operational project management as bars at the top, below them the grid of streams (columns) and layers (rows); three cells contain a task with a responsible person](screenshots/matrix.en.png)

- **At the top** the leadership down to the owning unit is shown as bars, **below** the grid with
  column and row headers, **on the right** other units such as a programme office.
- Headers and bars open the details as in the tree. Screen readers read the grid as a table.
- Each cell can hold a **task** with a **responsible person**. Both are shown in the cell, also in
  the PDF and the SVG. Empty cells are dashed.
- In the **Tree** layout, the other units come first under the leadership, then the columns, then
  the rows.
- If the matrix block in the file is faulty, the **Matrix** layout is disabled and a note below
  the map gives the reason. The details are in the report (section 11).

**Editing a task in the map:** click a cell, or reach it with the Tab key and press Enter. The
details show the task and the responsible person. From the Edit role you can change both under
**Edit task** and bring them into the map with **Apply**. Saving works as for adjusting the
appearance (section 8) with **Save as new version**: a new version is created as a draft, the
original stays unchanged. Leave both fields empty to clear a cell.

![The details of a cell with task and responsible person and the fields for editing](screenshots/matrix-zelle.en.png)

Tasks can also be maintained in the assistant (section 13) and directly in the file. How to describe
a matrix in the file is explained in the technical manual.

## 10. Exporting and printing

![The open Export menu with paper size and the buttons PDF, SVG, JSON, TTL, KIRAS, Wiki text and Markdown](screenshots/export.en.png)

The **Export** menu at the top right offers:

- **PDF:** for printing and archiving. Choose the paper size first (A4 to A0). The PDF uses the
  chosen layout and colour scheme, shows posts with persons directly in the box and fits the org
  chart onto the page; very large org charts are spread across several pages. It is an archive
  PDF (PDF/A-3b) and contains the source file as an attachment.
- **Watermark in the PDF:** For drafts and versions in review the **Watermark** field already
  says “DRAFT”. The text then lies diagonally and semi-transparent across every page, so nobody
  takes a draft for the released version. You can change the text, for example to “Restricted”
  (60 characters at most), or empty the field, then the PDF has no watermark. For released
  versions the field is empty; your own text is still possible.
- **SVG:** an image in the chosen layout, for embedding in web pages or presentations. It follows
  the viewer's light or dark mode.
- **JSON** and **TTL:** the checked org chart as a file, also for org charts taken over from a
  PDF.
- **KIRAS:** the allocation of responsibilities as a JSON file for KIRAS, the tool of the BMUV
  data lab that suggests which divisions to involve for a given text. It contains all units of
  the org chart; the tool fills in directorate and sub-directorate from the org chart. Units
  without tasks have no task list (`tasks: null`), KIRAS leaves them out when comparing. Posts,
  persons, relations and layout are not included. Units with the same name get their short code
  added, tasks whose unit is missing from the org chart are left out. If the org chart has no
  allocation of responsibilities, the menu says so; the file then contains only the units and is
  usable for comparison in KIRAS only once it has tasks. When a KIRAS file is read back,
  management, staff units and further organisations return as divisions under the top unit,
  because KIRAS only knows directorates and sub-directorates. Each file carries the
  time of export, so KIRAS also picks up a second file from the same day. KIRAS leaves out texts
  containing "des Referats" when comparing.

- **Wiki text** and **Markdown:** the org chart as structured text, for example for a wiki page,
  a memo or an e-mail. It contains title, version and approval status, the structure as a nested
  list with abbreviation, type and posts (role, person, deputy), the relations, for a matrix
  organisation the grid as a table with the tasks and, if present, the allocation of
  responsibilities. Ticking **with contact details and remarks** adds purpose, contact details,
  address and remarks. Colours and arrangement are not part of the text; PDF and SVG cover them.
  - **Wiki text** is meant for **BlueSpice** and other MediaWiki wikis: open the wiki page in
    source editing, paste the content of the file and save. List and tables then appear formatted
    as usual.
  - **Markdown** suits other tools, for example GitLab, Obsidian or a diff tool that compares two
    versions line by line.

  A text export cannot be read back in; use JSON and TTL for further editing.

Pseudonymised exports are in the **Pseudonymize** area (section 15).

## 11. Report and key figures

![The report with key figure tiles, the findings grouped into warnings and notes and the units per level as bars](screenshots/bericht.en.png)

The **Report** checks the current org chart for gaps and contradictions.

- **Key figures** at the top: units and depth, posts and vacant posts, divisions per directorate,
  vacancy rate, width. **All key figures as a table** expands the full list; **Export key figures
  as CSV (for Excel)** downloads it as a table.
- **Export report** downloads the whole report as **Wiki text** (for BlueSpice) or **Markdown**:
  key figures as a table, followed by the findings grouped into warnings and notes.
- **Findings** on the left, first **warnings** (should be fixed), then **notes** (for
  information), with a filter. Examples: division without a head, duplicate head roles, vacant
  posts, units without posts, duplicate IDs, relations pointing nowhere, unknown types,
  directorates below the guideline of five divisions, errors in the matrix block.
- **Show in map →** jumps to the unit concerned.
- **Units per level** on the right as bars.

## 12. Comparing versions

![Version compare with the selection of the old and the new version](screenshots/vergleich.en.png)

In **Version compare** you choose two versions: **Old (base)** and **New (compare)**. The current
org chart is preselected as the new version and its predecessor as the old one. **Compare** lists
new and removed units, moves, renames and changes of type, posts, persons and deputies. **Mark in
map** shows the new version with coloured frames: green for new, dashed for moved, blue for
changed. Removed units only appear in the list.

## 13. Creating an org chart

The **Create** area offers two ways to create an org chart and a third one for the allocation of
responsibilities.

**With the assistant** you create an org chart without a template, in five steps. The result is a
JSON or TTL file in the history: you can view and export it as an org chart or add an allocation of
responsibilities (outside public administration: allocation of tasks).

![The assistant in its first step with the fields name, abbreviation and level of government](screenshots/assistent.en.png)

1. **Organisation:** first the **type of organisation** (public administration, company,
   education, own organisation). It is preset with the default of your organisation (section 17),
   can be changed for this org chart and is saved with the file; colours and figures then follow it
   everywhere. Then name and level of government (federal, state, municipal, indirect public
   administration), plus further details depending on the level. With the type of organisation
   company or education there is no level of government and no authority tier; the
   levels come from the template of the type (for example division, department, team), plus the
   legal form if wanted. With **Own organisation** you name the levels yourself in the next step.
   If the organisation is a matrix
   (section 9), tick **Matrix organisation** here.
2. **Levels:** which levels exist below the head; the assistant suggests the usual ones. For an
   own organisation you enter up to four levels from top to bottom (prefilled as for an
   association: Ressort, Arbeitskreis); **+ Level** adds one, **↑** moves a level up, **Remove**
   takes it out. The levels are saved with the org chart; colours and figures follow them even
   after downloading.
3. **Units:** build the structure with **+ Sub-unit**, plus staff units, project groups, boards.
4. **Posts and contact:** the usual head role is suggested. Only enter persons if the information
   may be published.
5. **Review and save:** summary, notes and preview, then **Save to history**.

For a matrix organisation, the step **Matrix grid** follows **Posts and contact**, and **Review and
save** becomes step 6. In the grid you enter a title, choose the responsible unit and tick the units
that form the grid in the lists **Rows** and **Columns**. The lists show all units from the step
**Units** with their abbreviation, indented as in the tree. A unit may be in both lists. Below them a
table with the chosen rows and columns appears: enter a **task** and the **responsible person** per
cell there. Both are optional, empty cells stay empty.

![The step Matrix grid with the lists Rows and Columns and below them the table for the tasks per cell](screenshots/assistent-matrix.en.png)

Each step is checked before you continue. The entries only live in the browser; reloading the
page discards them.

**From PDF** reads an uploaded PDF back into an org chart (in the history: **Read out**):

1. **Read out:** if the PDF comes from fox_orgtool, the embedded source file is taken over.
   Otherwise the tool reads boxes, lines and short codes.
2. **Check:** each unit appears as a card with certainty and reason. **Show only uncertain** is
   preselected. Fields can be corrected and units excluded.
3. **Confirm and save:** every uncertain unit must be confirmed or excluded individually; the
   tool never guesses. With many uncertain units (W60): **Confirm all uncertain** confirms them
   all at once. Then **Save confirmed version** as JSON or TTL.

The tool only takes persons from fixed places in the box, such as the bold line with the official
title.

### Editing the allocation of responsibilities

Under **Allocation of responsibilities** (outside public administration **Allocation of tasks**) you create and change the tasks of the units. The fastest
way is from a unit's details with **Edit tasks** (or **Add tasks** if it has none yet): the tool
opens this area with that unit.

- **On the left** are all units with the number of their tasks; **Search unit** filters the list.
  **On the right** are the tasks of the selected unit with their subtasks.
- **Add task** and **Add subtask** create a new field and put the cursor in it. **Up** and **Down**
  sort; this also works with the keyboard, the focus stays on the button.
- Use **Unit** to assign a task to another unit. **Delete** asks once: only the second press
  deletes.
- **Orphaned tasks**, whose unit is missing from the org chart, are listed in their own section.
  Assign them to a unit or delete them.
- **Check** shows whether the plan can be saved like this. **Save as draft** stores it as a new
  version in the history (status draft, approval as usual); the original stays unchanged.
  **Discard changes** reloads the saved version.
- As long as changes are not saved, the org chart at the top cannot be switched.

Editors and admins may edit. Take org charts from a PDF over as JSON or TTL first (**From PDF**).

## 14. Editing the file in the editor

![The editor with the content of the JSON file and the buttons Check syntax, Format and Load as org chart](screenshots/editor.en.png)

The **Editor** shows the file of the current org chart as text. **Load current org chart** fetches
it again; switching areas does not discard your changes.

- **Check syntax:** checks the file and the org chart in it and shows errors with line and column.
  Warnings (for example about a matrix block) appear in yellow; the file is still valid. Nothing is
  saved.
- **Format:** indents JSON cleanly or orders TTL. Comments in TTL are lost in the process.
- **Load as org chart:** saves the content as a new version and shows it in the map.

### Preview

Next to the text field (below it on narrow screens) the **Preview** shows how the org chart will
look once loaded. It refreshes about a second after you stop typing; nothing is saved.

- **Layout and colour scheme** are chosen above the preview; they start with the map's values.
- **Mark changes:** new units get a green outline, moved ones a yellow dashed one, renamed or
  otherwise changed ones a blue one, as in the version comparison. Removed units are listed below
  the preview. The comparison is with the org chart you loaded into the editor.
- Below the heading you see the number of units, of findings from the report and of changes.
- **Errors in the file:** the last valid preview stays, greyed out, with the line of the error
  above it. As soon as the file is valid again, the preview is up to date.
- **Large files** (over 500 KB) are refreshed with **Refresh preview**, so typing stays smooth.

## 15. Pseudonymising

![The Pseudonymize area with the rule in force and the three steps choose org chart, view version and export](screenshots/pseudonym.en.png)

Pseudonymising replaces names of persons before an org chart leaves the circle of authorised
people.

1. **Choose org chart:** the current org chart applies.
2. **View pseudonymised version:** **Load into history and view** creates a copy and shows it in
   the map.
3. **Export:** download the source file, SVG, PDF, Wiki text or Markdown pseudonymised straight
   away, without an entry in the history.

The same person always gets the same pseudonym in the same org chart ("Person 1", "Person 2" …),
also in deputies, remarks, e-mail addresses and for the responsible persons in matrix cells. A pseudonymised PDF only contains the pseudonymised
source file. The mapping stays on the server and is deleted with the org chart.

At the top of the area you see the rule in force: what the pseudonyms are called and whether head
posts stay in plain text. Both are set by the administrators under **Settings** (section 17).

## 16. Approval

![The Approval area with the list of org charts, their status and the buttons for the next step](screenshots/freigabe.en.png)

Every org chart goes through **draft → in review → approved**.

- **Submit for review:** from the Edit role.
- **Approve** and **Back to draft:** administrators only.

Only the buttons possible in the current status and with your role are active. The status is also
shown next to the org chart at the top and in the history. Approved versions are listed first in
the selection at the top, and the newest approved version is never deleted automatically.

## 17. Settings

![The settings with the groups General, Data and limits and Pseudonymisation](screenshots/einstellungen.en.png)

Only administrators may change the **Settings**. **Save** applies all groups.

- **General:** colour theme (automatic, light, dark), language (German, English) and **type of
  organisation (default)**. It applies to the texts, to uploaded org charts without their own
  setting and as the preset in the assistant; there you choose the type per org chart (section 13).
  It sets which unit types stand on which level. This affects the colour scheme
  “By level”, the rows in the tree and the units per level in the report:

  | Type of organisation                     | Levels from top to bottom                                          |
  | ---------------------------------------- | ------------------------------------------------------------------ |
  | Public administration, federal and state | head, state secretaries, directorate, subdirectorate, division     |
  | Public administration, municipal         | head of administration, department, office, service/section        |
  | Company                                  | management, division/business unit, department, team/group         |
  | Education                                | head, faculty/department, programme area/institute, team           |
  | Own organisation                         | the levels named in the assistant; without them only the structure |

  Types that a kind does not know stand one level below their parent unit; staff units stand on
  the level of their unit. Outside public administration the texts speak of your company,
  institution or organisation instead of the authority, the assistant does not ask for a level of
  government, the examples match the type, and the report neither reports a missing level of
  government nor the types of the kind as unknown. The setting applies to all org charts of your organisation. The
  report counts divisions per directorate only for federal and state administration.

- **Data & limits:** size and number of files per upload, retention period and maximum number of
  versions. If a shorter period or a lower maximum would delete versions right away, the app asks
  first and shows the number. If a service provider runs the tool for several authorities, it can
  set limits; they are then shown below the fields. If your authority's storage is full, the upload
  reports **Speicher voll** (storage full); delete old versions or ask the operator.
- **Pseudonymisation:** the template for pseudonyms (`Person {n}`; `{n}` is the running number,
  without `{n}` everybody gets the same name) and **Keep in plain text**: nobody (default) or head
  posts down to a level. Personal assistants, secretariats, staff units and commissioners always
  stay pseudonymised. Which level may stay in plain text is a decision for your organisation (data
  protection).
- **Appearance:** import a branding profile in your organisation's colours, upload a logo and
  decide whether the map and the exports are coloured. Every profile is checked for contrast before
  it is applied; the check table shows what is missing.
- **Two-factor sign-in (your account):** for all local accounts. **Set up** shows a key (on a
  smartphone also as a link straight into the app); enter it in your authenticator app and confirm
  with the current code. Switching it off needs a valid code. Strongly recommended for
  administrators. Afterwards Basic Auth no longer works for this account.
- **Users & roles:** create and delete accounts and set their role. Here you also set a new password
  for an existing account: enter the name and the new password, choose the role, save. Passwords
  have at least 12 characters. The last administrator account
  cannot be deleted. Accounts with two-factor sign-in show **Reset two-factor**, for example when a
  smartphone was lost.
- **Sign-in service:** set up sign-in via your authority's sign-in service (OpenID Connect, OAuth
  2.0 or SAML 2.0): address, client ID and secret, the fields for user name and groups and which groups
  get which role. Register the callback address shown at the sign-in service, with OpenID Connect
  also the address after sign-out. Local accounts
  remain as emergency access, optionally for administrators only. With several authorities, the
  operator must approve the service's address first.
- **Directory service (AD/LDAP):** address of the directory (encrypted only), service account with
  read rights, search base and search filter and which groups get which role (as DN or just the
  group name). Applies when no local account matches.
- **Usage log:** the latest sign-ins and changes in your authority with time, account and action,
  and **Download log** for all retained entries below. The status line shows whether the log is
  intact. If it reports a broken chain, the file was changed: inform information security. The log
  is kept as long as the versions (retention period).

The server's address, sign-in and storage location are set by the IT staff; they are not shown
here.

## 18. Keyboard and accessibility

| Key                      | Effect                                        |
| ------------------------ | --------------------------------------------- |
| `Tab` / `Shift`+`Tab`    | to the next / previous element, also to units |
| `Enter`                  | open a unit, trigger a button                 |
| `Esc`                    | close details, menu or result list            |
| Arrow keys               | move the map (focus on the map)               |
| `+` / `-` / `0`          | zoom in / zoom out / fit                      |
| `Ctrl`+`K` (Mac `⌘`+`K`) | to the search                                 |
| `Alt`+arrow keys         | move a unit in the Force layout               |

The user interface meets WCAG 2.1 AA and BITV 2.0: everything can be operated by keyboard, the
focus is visible, text and lines have enough contrast, status messages are read out, units carry
their full name for screen readers, and the system's "reduce motion" setting is respected. The
**Indented tree** layout works best with screen readers. The page can be zoomed to 200 %.

## 19. Frequently asked questions

**How do I change the password of an account, including the emergency admin?** As an
administrator, enter the name and the new password (at least 12 characters) under **Settings →
Users & roles**, choose the role and save. Two-factor sign-in stays in place. If no administrator
can sign in any more, operations reset the password (technical manual, section 4).

**A button is greyed out.** Your role does not allow the action, or the status does not fit
(approval). Contact your administrators.

**After an update you see "This page is from the previous version".** Your browser still shows
the old page from its cache. Reload the page once with Ctrl+F5 (Mac: Cmd+Shift+R).

**I was signed out.** You signed in with the same account on another device or browser, the
session expired after 12 hours, or the server was restarted. If this happens while saving, your
entries stay and a notice appears at the top: sign in through its link in a new tab, then save
again in the old tab.

**A version has disappeared.** It fell outside the retention period or the maximum number
(section 4). Only the newest approved version is kept for sure.

**A file is rejected.** The message gives the reason, for example a JSON error with its line or a
file that is too large. In the editor, **Check syntax** shows the exact place.

**The Matrix layout is disabled.** The file has no matrix block or a faulty one. The note below
the map and the report give the reason.

**The appearance buttons are missing.** The unit has no unique ID in the file, or the org chart is
a PDF. See section 8.

**A colour is not applied.** Neither dark nor white text would be readable on it. Choose a lighter
or darker colour.

**Further questions** about installation, interfaces and file formats are answered in the
[technical manual](05-technikhandbuch.en.md).
