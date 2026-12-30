# Technical manual

This manual is for the technical staff who install, run and look after fox_orgtool. How to use
the app is described in the [user manual](02-benutzerhandbuch.en.md). Further documents (German):
[security](03-sicherheit.md), [data protection](04-datenschutz.md),
[architecture](06-architektur.md), [organisation model and data format](08-organisationsmodell.md),
[decisions](entscheidungen.md). Several authorities in one container (German):
[multi-tenancy](10-mandantenfaehigkeit.md) (concept and status) and
[checking tenant separation](11-pruefung-mandantentrennung.md) (proxy checklist, penetration test,
residual risks).

## 1. Overview

fox_orgtool is a web application in a single container.

- **Server:** Python 3.14 with FastAPI and Uvicorn, one process, port 8477.
- **User interface:** static HTML, CSS and JavaScript without a build step, fonts bundled in the
  image. The map is rendered as SVG on the server, PDFs with reportlab.
- **Storage:** SQLite database and files in one data directory (volume `/data`).
- **No outbound connections:** the app calls no external services and loads no fonts or scripts
  from third parties.
- **Sign-in:** login page with a session cookie, HTTP Basic Auth for scripts.

Flow of a request: upload → check and parse (JSON, TTL, PDF) → stored in `uploads/` and the
database → output as map, report, PDF/A, SVG, JSON or TTL. More in
[architecture](06-architektur.md).

## 2. Installation

### Docker Compose (recommended)

```bash
git clone https://github.com/KaiDeWitzka/fox_orgtool.git
cd fox_orgtool
cp .env.example .env          # adjust values, at least ORGT_AUTH_PASS
docker compose up -d --build  # http://<host>:8477
```

`docker-compose.yml` starts the container hardened: read-only file system, `/tmp` as tmpfs,
`no-new-privileges`, memory limit 512 MB, process as UID 10002 without capabilities, health check
every 30 seconds. The host port can be changed with `ORGTOOL_PORT`. The data directory `./data`
must be writable for UID 10002.

Ready-made images are published as `ghcr.io/kaidewitzka/fox_orgtool` (tags per release,
multi-arch). Every release comes with an SBOM (CycloneDX and SPDX) and a Trivy report.

### Runtipi

The app is listed in the Runtipi app store `foxhole` (repo `KaiDeWitzka/foxhole`), with the image
pinned by digest. After a release the store is updated; in Runtipi, **Update App Stores** and then
updating the app is enough. The Runtipi form asks for the most important settings.

**One tenant (default):** one DNS name (A record to the Runtipi host), entered as "Domain name"
when exposing the app in Runtipi; Traefik obtains the certificate. Nothing else is needed.

**Own settings** outside the form belong in
`runtipi/user-config/foxhole/fox_orgtool/docker-compose.yml`. Runtipi merges the file with the
store's compose file, and it survives updates
([Runtipi: Customize app config](https://runtipi.io/docs/guides/customize-app-config)). The folder
name `foxhole` is the store's name as listed under `runtipi/apps/`. Restart the app in Runtipi
afterwards.

```yaml
# runtipi/user-config/foxhole/fox_orgtool/docker-compose.yml
services:
  orgtool:
    environment:
      ORGT_FORWARDED_ALLOW_IPS: <traefik network, e.g. 172.18.0.0/16>
      SSL_CERT_FILE: /etc/orgtool/ca-bundle.crt # only with an own CA, see section 4
    volumes:
      - /opt/orgtool/ca-bundle.crt:/etc/orgtool/ca-bundle.crt:ro
```

- `ORGT_FORWARDED_ALLOW_IPS` **belongs to every publicly reachable instance.** Without it, the
  orgtool sees Traefik's address for every visitor; the log and the lockout after failed attempts
  then lump everyone together: if a bot tries a wrong password 20 times, sign-in is locked for all
  visitors for 15 minutes. Runtipi does not offer the value in its form; it goes into the file under
  `user-config`. The network is shown
  by `docker inspect fox-orgtool --format '{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{end}}'`
  (name) and `docker network inspect <name> --format '{{(index .IPAM.Config 0).Subnet}}'`.
- Operator commands run with `docker exec -u 10002:10002 fox-orgtool python -m app …`.

**Several tenants:** the orgtool recognises the tenant by the `Host` header only. Each authority
needs its own name, and all of them must reach the container:

1. **DNS:** one A or CNAME record per tenant pointing to the Runtipi host, or a wildcard record
   such as `*.orgtool.example.de`.
2. **Traefik:** Runtipi routes only the one "Domain name" to the app. For the other names add a
   router to the file above. Take entry point, certificate resolver and service from the labels
   Runtipi sets itself (`docker inspect fox-orgtool --format '{{json .Config.Labels}}'`):

   ```yaml
   services:
     orgtool:
       environment:
         ORGT_MANDANTEN_MODUS: mehrere
       labels:
         traefik.http.routers.orgtool-mandanten.rule: Host(`amt-a.orgtool.example.de`) || Host(`amt-b.orgtool.example.de`)
         traefik.http.routers.orgtool-mandanten.entrypoints: <as set by Runtipi>
         traefik.http.routers.orgtool-mandanten.tls.certresolver: <as set by Runtipi>
         traefik.http.routers.orgtool-mandanten.service: <as set by Runtipi>
   ```

3. **Certificates:** with Let's Encrypt over HTTP each name gets its own certificate. A wildcard
   certificate needs the DNS challenge in Traefik (separate guide at Runtipi).
4. **Create tenants** with exactly these names:
   `docker exec -u 10002:10002 fox-orgtool python -m app mandant anlegen amt-a --host amt-a.orgtool.example.de`.
   A name without a tenant gets 404, including the local Runtipi address.
5. **Sign-in services:** the callback address and the address after sign-out contain the name used
   (`https://amt-a.orgtool.example.de/api/anmeldung/rueckruf`). Sign-in via a sign-in service
   therefore does not work through the local Runtipi address or IP and port.

An existing single-tenant installation switches like this: stop the app in Runtipi, back up the
data folder (path under `Mounts` in `docker inspect fox-orgtool`), then run `mandant uebernehmen`
as in section 11 with the same image and data folder
(`docker run --rm -u 10002:10002 -v <data-folder>:/data -e ORGT_DATA_DIR=/data <image> mandant uebernehmen …`; without `python -m app`, the entrypoint adds it),
then create the file above and start the app.

### Kubernetes (several authorities)

Example manifests for the `mehrere` mode are in [`deploy/kubernetes/`](../deploy/kubernetes/)
(Kustomize): namespace with Pod Security Standard `restricted`, StatefulSet, Service, Gateway API
(Gateway and HTTPRoute), NetworkPolicy and a nightly backup as a CronJob. Adapt before use: image version with digest
(`kustomization.yaml`), addresses, TLS secret and gateway class (`gateway.yaml`),
`ORGT_FORWARDED_ALLOW_IPS` to the pod network of the gateway controller, the sign-in service addresses in the NetworkPolicy and
the volume sizes.

- **One instance = one pod.** Sessions, sign-in state and request limits live in the process
  memory, data in SQLite. Hence `replicas: 1`, a dedicated `ReadWriteOnce` volume on block
  storage, no NFS and no `ReadWriteMany`. If the pod fails, Kubernetes restarts it; the instance
  is briefly unavailable meanwhile.
- **More tenants: more instances.** Copy the folder per instance (or use it as an overlay) and
  adapt namespace, addresses and volumes. Each instance has its own register; which authority runs
  on which instance is defined by the HTTPRoutes. Determine how many tenants an instance
  carries with a load test.
- **Command line:** `kubectl -n <namespace> exec fox-orgtool-0 -- python -m app mandant …`. Add
  new addresses to the register first (`anlegen`, `adressen`), then to both HTTPRoutes. The pods
  run as 10002, so `kubectl exec` needs no `-u`.
- **Gateway API instead of Ingress:** ingress-nginx is no longer maintained since March 2026. The
  example therefore uses `gateway.networking.k8s.io/v1`; the class (`gatewayClassName`) and the
  listener ports depend on the controller (Traefik in k3s: class `traefik`, ports 8000/8443). The
  HTTPS route forwards only the registered addresses and removes `X-Forwarded-Host`, the HTTP
  route only redirects to HTTPS. The controller answers unknown addresses itself. Configure TLS
  versions and ciphers per BSI TR-02102-2 and the upload size limit (P7) on the controller;
  Gateway API has no common fields for them.
  The [checklist](11-pruefung-mandantentrennung.md#1-prüfliste-für-den-reverse-proxy) (German)
  applies accordingly (P1–P10, plus P11 and P12).
- **Backup:** the CronJob runs `mandant sicherung` for every tenant, stores the archives on a
  separate volume and deletes them after 14 days. It runs on the same node as the pod (the data
  volume is `ReadWriteOnce`). Pull them from there into the operator's backup system.
- **Moving a tenant** to another instance (the identifier stays the same):
  1. Target: `mandant anlegen <kennung> --host <address>`, then `mandant sperren <kennung>`. Do not
     pass on the one-time link; restoring replaces it.
  2. Source: `mandant sperren <kennung>`, `mandant sicherung <kennung> --ziel /tmp/<kennung>.tar.gz`,
     copy the archive to the target instance with `kubectl cp`.
  3. Target: `mandant wiederherstellen <kennung> --quelle … --bestaetigen <kennung>`. Limits and
     allowed sign-in service addresses live in the register, not in the backup: set them again
     with `limits` and `anmeldedienst-hosts`. Then `entsperren`.
  4. Move the address from the source's HTTPRoutes to the target instance's, delete the archives
     in `/tmp`.
  5. After checking, `mandant loeschen <kennung> --bestaetigen <kennung>` in the source.

### Without Docker (development)

```bash
uv sync && npm ci
uv run python -m app web      # http://127.0.0.1:8477, loopback only
```

### First sign-in

On first start the app creates the account `admin` (name via `ORGT_AUTH_USER`).

- If `ORGT_AUTH_PASS` is set, that password applies. It is set again on every start, which is also
  the way to reset a forgotten admin password.
- Otherwise the app generates a random password and writes it to
  `<data>/initial-admin-password.txt` (mode 0600). After the first sign-in, delete the file and
  create further accounts under **Settings › Users & roles**.

## 3. Configuration

All settings are environment variables with the prefix `ORGT_`. Template: `.env.example`.

| Variable                      | Default      | Meaning                                                                            | Changeable in the tab |
| ----------------------------- | ------------ | ---------------------------------------------------------------------------------- | --------------------- |
| `ORGT_DATA_DIR`               | `./data`     | data directory; `/data` in the container                                           | no                    |
| `ORGT_HOST`                   | `127.0.0.1`  | bind address; Compose sets `0.0.0.0`                                               | no                    |
| `ORGT_PORT`                   | `8477`       | port inside the container                                                          | no                    |
| `ORGT_AUTH_ENABLED`           | `true`       | sign-in required; `false` only for local development                               | no                    |
| `ORGT_AUTH_USER`              | `admin`      | name of the first admin account                                                    | no                    |
| `ORGT_AUTH_PASS`              | empty        | password of that account (secret, never commit)                                    | no                    |
| `ORGT_FORWARDED_ALLOW_IPS`    | empty        | IPs of an upstream proxy whose `X-Forwarded-*` headers are trusted                 | no                    |
| `ORGT_MANDANTEN_MODUS`        | `einzeln`    | `einzeln` (one authority) or `mehrere` (tenants by address, see below)             | no                    |
| `ORGT_LANG`                   | `de`         | interface language (`de`, `en`)                                                    | yes                   |
| `ORGT_THEME`                  | `auto`       | colour theme (`auto`, `hell`, `dunkel`)                                            | yes                   |
| `ORGT_MAX_UPLOAD_MB`          | `25`         | size per file in MB, at most 64                                                    | yes                   |
| `ORGT_MAX_FILES_PER_REQUEST`  | `20`         | files per upload, at most 20                                                       | yes                   |
| `ORGT_RETENTION_DAYS`         | `90`         | retention period of versions in days                                               | yes                   |
| `ORGT_MAX_DOCUMENTS`          | `20`         | maximum number of versions, at least 1                                             | yes                   |
| `ORGT_BRAND_MAP`              | `true`       | branding profile colours the map                                                   | yes                   |
| `ORGT_BRAND_EXPORT`           | `false`      | branding profile also colours SVG and PDF                                          | yes                   |
| `ORGT_PSEUDONYM_VORLAGE`      | `Person {n}` | form of the pseudonyms, `{n}` = running number                                     | yes                   |
| `ORGT_PSEUDONYM_KLARTEXT_BIS` | `keine`      | head posts in plain text down to `leitung`, `sts`, `abteilung` or `unterabteilung` | yes                   |
| `ORGT_ORG_ART`                | `verwaltung` | type of organisation: `verwaltung`, `unternehmen`, `bildung` or `eigene`           | yes                   |

**Precedence:** what the administrators save in the **Settings** tab is stored in the `settings`
table of the database and wins over the environment on the next start. The environment is only
the initial value. Invalid stored values are ignored with a warning in the log.
`GET /api/settings` only returns the changeable values, never secrets.

`docker-compose.yml` passes through all variables with their defaults (block `x-orgt-env`); your
own values go into `.env`. A test keeps the Compose file in line with `app/config.py`.

**Behind a reverse proxy:** terminate TLS at the proxy, make the app reachable internally only and
set `ORGT_FORWARDED_ALLOW_IPS` to the proxy's IP. The proxy must pass the `Host` header unchanged,
because writing requests require a matching `Origin` (CSRF protection).

### Several authorities (tenants)

With `ORGT_MANDANTEN_MODUS=mehrere` one container serves several authorities, strictly separated
(concept, German: [multi-tenancy](10-mandantenfaehigkeit.md)). All steps of the concept are
implemented. Before going live, work through the
[reverse proxy checklist](11-pruefung-mandantentrennung.md#1-prüfliste-für-den-reverse-proxy)
(German).

- **The address determines the tenant:** each authority gets its own address, for example
  `amt-a.orgtool.example.org`. The tenant is taken from the `Host` header only;
  `X-Forwarded-Host` does not count. The reverse proxy must therefore pass `Host` unchanged.
  Unknown or locked addresses get 404.
- **Data per tenant:** `ORGT_DATA_DIR/mandanten/<id>/` with its own database, uploads, pseudonym
  mappings, branding and users (mode `0700`). The register `ORGT_DATA_DIR/mandanten.json` (`0600`)
  holds only id, display name, addresses and status.
- **Id and display name:** the id (`kennung`) is the tenant's fixed identifier (folder, backup,
  log, all commands). Without a given id, `anlegen` assigns a UUID. Outwards, for example below
  “Log out”, the display name is shown, with capitals, spaces and umlauts (up to 120 characters,
  unique per tenant). After an election, `umbenennen` changes the name and `adressen` the address;
  no data is moved.
- **Sign-in:** each tenant has its own users and sessions. A session or Basic Auth credentials
  only work on their own address. `ORGT_AUTH_USER`/`ORGT_AUTH_PASS` apply to no tenant in mode
  `mehrere`. The mode refuses to start without `ORGT_AUTH_ENABLED=true`.
- **Settings** in the tab apply per tenant; the environment only provides the start values.
- **Administration** via the command line (section 11). Register changes take effect without a
  restart.
- **First administrator:** `anlegen` prints a one-time link `https://<address>/einrichten#…` (72
  hours, usable once). Only its hash is stored. Give the link to the authority only; a new link
  (`einladen`) invalidates the old one. The password must have at least 12 characters.
- **Health check:** `/api/health` answers on every address.
- **Session cookie:** on HTTPS with the prefix `__Host-` (`Secure` only, `Path=/`, no `Domain`); no
  other address can set it. Behind a proxy, therefore pass `X-Forwarded-Proto: https`.

### Type of organisation

Each tenant chooses a type of organisation in the **Settings** tab (`org_art`, default
`verwaltung`, environment variable `ORGT_ORG_ART` as default): `verwaltung`, `unternehmen`,
`bildung` or `eigene`. It sets which unit types stand on which level (`app/orgart.py`, tables in
`app/colors.py`). This applies to the colour scheme “By level”, rows in the tree, figures per
level, SVG, PDF and API v1. The middleware sets the type per request from the tenant's settings;
the command line and calls outside a request use the public administration rules.

- **Public administration (`verwaltung`):** as before by carrier, federal and state after the GGO,
  municipal after the organisation model (`docs/08-organisationsmodell.md`).
- **Company (`unternehmen`):** management (company, GmbH, executive board, management …) →
  division/business unit → department → team/group.
- **Education (`bildung`):** head (adult education centre, school, university, directorate …) →
  faculty/department → programme area/institute → team/chair.
- **Own organisation (`eigene`):** the levels the assistant writes into the file (`document.levels`
  or `orgt:ebenen`, `docs/09-dateiformate.md`); without them only the structure. Levels in a file
  apply in every type and every instance (profile `dokument` in `orgart.profil_von`).

Unknown types stand one level below the parent unit, staff units on the level of their unit. The
report gives directorate and division counts after the GGO only for federal and state
administration. The file format does not change.

**Type per org chart (D-119):** in the assistant the type is chosen in step 1 (preset with
`org_art`) and saved as `document.orgArt` or `orgt:organisationsart`. A type in the file takes
precedence over the tenant's default (`orgart.art_von`), also for the report and plain-text levels;
own levels (`levels`) take precedence over both. The setting `org_art` is thus the default for texts,
uploaded files without the field and the assistant.

Outside public administration, also:

- **Texts:** overrides per type in `app/static/i18n.js` (`I18N_ART`, de/en), for example “your
  company” instead of “your authority” and “allocation of tasks” instead of “allocation of
  responsibilities”. `/api/meta` returns `org_art`. The sign-in page is worded neutrally for all
  types (“your organisation's sign-in service”).
- **Assistant:** templates `unternehmen`, `bildung` and `eigene` (`app/wizard.py`, `ART_VORLAGEN`);
  with `eigene` the levels come as `levels` in the payload (up to four, strictly checked). The
  interface sends `org.vorlage` instead of `org.carrier`; the server then rejects level of
  government, authority tier, federal state and municipality key.
- **Report:** no hint `traeger_unklar`, types of the kind do not count as `typ_unbekannt`, in an own
  organisation no type at all.
- **Examples:** `examples/unternehmen-beispiel.json` and `examples/vhs-beispiel.json` (in the image,
  `example.org`); “View example” shows the examples of the type, with `eigene` all of them.

### Switching a single installation to tenants

The existing data becomes the first tenant; more are added with `mandant anlegen`. `uebernehmen`
moves database, uploads, pseudonym mappings, branding and users; the container must be stopped.
Back up the data folder first.

**Docker Compose from source** (installed as in section 2), all commands in the repository folder:

```bash
docker compose stop orgtool
sudo tar -czpf ~/orgtool-before-tenants.tar.gz data  # backup, keeps permissions
git pull && docker compose build orgtool
docker compose run --rm --no-deps -u 10002:10002 orgtool \
  mandant uebernehmen amt-a --name "Office A" --host amt-a.example.org  # without amt-a: UUID as id
echo "ORGT_MANDANTEN_MODUS=mehrere" >> .env           # if .env already has the value: change it there
docker compose up -d orgtool
docker compose exec -u 10002:10002 orgtool python -m app mandant liste
```

Git ignores `.env` and `data/`; later updates run as before with
`git pull && docker compose up -d --build orgtool`.

**Runtipi:** as in the Runtipi section (section 2), with `docker run` on the app's data folder and
the file in `user-config`.

**Command form:** With `docker run` and `docker compose run` the image's entrypoint adds
`python -m app` itself; the command starts with the subcommand (`mandant …`). With `docker exec`
and `docker compose exec` no entrypoint runs, so `python -m app` is needed there.

Every tenant needs a DNS name pointing to the machine; called through a name without a tenant or
through the IP address, the orgtool answers 404.

### Back to single-authority mode

`mandant uebernehmen` moves the data to `mandanten/<id>/`. If you only switch
`ORGT_MANDANTEN_MODUS` back, the orgtool therefore starts **empty**: single mode only reads the
data directory itself, the tenants stay untouched but invisible next to it. `mandant zurueckholen`
brings the wanted tenant back; all versions, including those from multi-tenant operation, users
and settings are kept.

```bash
docker compose stop orgtool
sudo tar -czpf ~/orgtool-before-single.tar.gz data   # backup, keeps permissions
docker compose run --rm --no-deps -u 10002:10002 orgtool \
  mandant zurueckholen amt-a --bestaetigen amt-a
# set ORGT_MANDANTEN_MODUS in .env to einzeln or remove the line
docker compose up -d orgtool
```

**Runtipi:** stop the app in Runtipi, then `docker run` as when switching, with
`mandant zurueckholen <id> --bestaetigen <id>`. In the file under `user-config` remove
`ORGT_MANDANTEN_MODUS` and the tenants' router labels, start the app.

- If the data directory already holds data from a new single-mode operation (`orgtool.db`,
  `users.json`, …), the command stops and changes nothing. Back up and move that data first.
- A usage log from before the switch is kept as `protokoll-bis-<time>/`; the tenant's log
  becomes `protokoll/`. The hash chains stay separate and verifiable.
- Other tenants stay under `mandanten/` and in the register but cannot be reached in single
  mode; the command lists them. Back them up first (`mandant sicherung`) or switch back to
  multi-tenant mode later.
- The command works in both modes and is written to the operator log.

### Logs

- **Operator log** `ORGT_DATA_DIR/betreiber-protokoll.jsonl`: every command-line action
  (`anlegen`, `einladen`, `adressen`, `sperren`, `entsperren`, `uebernehmen`, `loeschen`) with
  time, tenant and addresses, never one-time links. `python -m app mandant protokoll [--pruefen]`.
- **Usage log** per tenant `protokoll/nutzung-YYYY-MM.jsonl` in the tenant directory (in mode
  `einzeln` in the data directory): sign-ins (with account and IP; unknown names as
  "(unbekannt)"), sign-outs, set-up via the one-time link and every successful writing request
  with method, path, status and account, no content. Checks and previews write nothing. The
  authority's administrator sees it in the **Settings** tab and via
  `GET /api/protokoll[?format=jsonl]`. Retention as for the versions (`ORGT_RETENTION_DAYS`, per
  monthly file).
- **Hash chain:** every line carries the hash of the previous line; changing, deleting or inserting
  a line is detected when checking. Rewriting the whole file is not. For audit-proof storage,
  regularly ship the files to another system (for example a SIEM).

## 4. Users, roles and sign-in

- **Roles:** `view` (read and export), `editor` (additionally upload, edit, pseudonymise, submit),
  `admin` (additionally approve, delete, settings, users).
- **Accounts** are managed by the administrators in the interface or via `POST /api/users`
  (create, or change password and role) and `DELETE /api/users/{name}`. Name 2–32 characters
  (`A-Z a-z 0-9 _ . -`), password at least 12 characters (as with the one-time link). At least one admin account always
  remains.
- **Storage:** `<data>/users.json` with PBKDF2 hashes, never plain text.
- **Sessions:** cookie `orgtool_session` (HttpOnly, SameSite=Lax), valid for 12 hours, held in
  memory only: a restart signs everybody out. One session per account; a new sign-in ends the old
  one. At most 200 sessions in total.
- **Basic Auth:** for scripts and API clients, `Authorization: Basic …` works in parallel,
  independent of sessions.
- **Protection against guessing:** after 5 failed attempts per account or 20 per IP within 15
  minutes, sign-in is locked for 15 minutes. Only submitted, wrong credentials count as failed
  attempts (password, two-factor code, Basic Auth, one-time link), not requests without sign-in such
  as scanners probing `/.env` (D-120). The lockout lives in memory; a restart lifts it. Behind a
  proxy it needs the visitors' real address (`ORGT_FORWARDED_ALLOW_IPS`, section 2).
- **Reachable without sign-in:** `/api/health`, `/api/v1/health`, the login page, static files as
  well as `/branding.css` and `/branding/logo` (for the coloured login page, without org chart
  data), `/einrichten` and `/api/einrichten` (one-time link), `/api/anmeldung/start` and
  `/api/anmeldung/rueckruf` (sign-in service), `/api/anmeldung/saml` and
  `/api/anmeldung/saml/metadata` (SAML) and `/api/anmeldedienst/oeffentlich` (only enabled yes/no
  and display name).

### Changing passwords and emergency access

Passwords have at least 12 characters, in the form, via the API and with the one-time link
(`app/users.py`, `MIN_PASSWORT`). For the account `admin`, the emergency access next to a sign-in
service, there are three ways:

| Situation                               | Way                                                                                                             |
| --------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| An administrator can sign in            | **Settings → Users & roles**: name, new password, role, save (`POST /api/users`); two-factor stays              |
| Several tenants, nobody can sign in     | `python -m app mandant einladen <id> --benutzer admin`: one-time link, 72 hours; resets password and two-factor |
| Single installation, nobody can sign in | set `ORGT_AUTH_PASS` in `.env` and restart the container: the start overwrites the password of `ORGT_AUTH_USER` |

With Docker Compose from source:

```bash
docker compose exec -u 10002:10002 orgtool python -m app mandant einladen amt-a --benutzer admin
# single installation: enter the password in .env, then
docker compose up -d orgtool
```

`ORGT_AUTH_PASS` applies at every start; if the value stays, a later restart resets a password
changed in the interface. After the reset, remove the value from `.env` or keep it up to date
there. An administrator resets two-factor of an account under **Users & roles → Reset two-factor**
(`DELETE /api/users/{name}/zwei-faktor`).

### Two-factor sign-in (local accounts)

Every local account from user management can set up two-factor sign-in with an authenticator app
in the **Settings** tab (TOTP per RFC 6238: HMAC-SHA1, 6 digits, 30 seconds, one time step of
tolerance). Strongly recommended for administrators.

- Set up: enter the key or the `otpauth://` link in the app, confirm with a code
  (`POST /api/zwei-faktor/start`, `/bestaetigen`). Switching off needs a valid code (`/aus`).
- Sign-in: after the password the login page asks for the code. Each code works only once; wrong
  codes count as failed attempts (throttling).
- Basic Auth is blocked for accounts with two-factor sign-in because it cannot send a code. Create
  a separate account without administration rights for scripts.
- Lost device: another administrator resets two-factor sign-in in the user list
  (`DELETE /api/users/{name}/zwei-faktor`), or the operator issues a one-time link with
  `mandant einladen`; redeeming it resets password and two-factor sign-in.
- The key is stored in `users.json` (`0600`); accounts from a sign-in service or directory use
  their service's two-factor sign-in.

### Sign-in service (OpenID Connect, OAuth 2.0)

The authority's administrator sets up the sign-in service in the **Settings** tab
(`GET/PUT/DELETE /api/anmeldedienst`, `admin` only). The configuration is stored in
`anmeldedienst.json` (`0600`) in the data or tenant directory; the client secret is never returned.

- **Flow:** authorization code flow with PKCE (`S256`). `state` is stored on the server together
  with the tenant (10 minutes, single use) and also bound to the browser as cookie
  `orgtool_anmeldung` (path `/api/anmeldung`). Callback address:
  `https://<address>/api/anmeldung/rueckruf`; it is shown in the settings and registered at the
  sign-in service.
- **OpenID Connect:** discovery via `<issuer>/.well-known/openid-configuration`, ID token checked
  with the key from `jwks_uri` (asymmetric algorithms RS/PS/ES only, `iss`, `aud`, `exp`, `iat`,
  `sub`, `nonce`). If the group field is missing in the ID token, the user info endpoint is asked.
  Discovery and keys are cached for one hour.
- **Sign-out (OpenID Connect):** if discovery names an `end_session_endpoint` on an approved
  address, signing out of the tool redirects there (RP-initiated logout with `client_id`,
  `id_token_hint` and `post_logout_redirect_uri`). This also ends the session at the sign-in
  service. Register `https://<address>/login` at the service as an allowed address after sign-out
  (Keycloak: "Valid post logout redirect URIs"); it is shown in the settings. The ID token is kept
  for this only in the server's memory and is dropped with the session. OAuth 2.0 has no sign-out
  at the service, SAML single logout is not implemented (residual risk R6).
- **OAuth 2.0:** authorisation, token and user info URLs are entered; user name and groups come
  from the user info endpoint. Nested fields with a dot, for example `realm_access.roles`.
- **Roles:** groups per role; the highest matching role applies, no matching group means no
  access. The role is kept in the session. If the service is switched off or removed, these
  sessions end immediately.
- **Local accounts:** remain as emergency access. With "local sign-in for administrators only" the
  login page rejects other local accounts (Basic Auth for scripts stays).
- **Approved addresses (mode `mehrere`):** the server sends requests to the sign-in service. So
  that an authority's administrator cannot point it at arbitrary, even internal addresses, the
  operator approves the hosts per tenant:
  `python -m app mandant anmeldedienst-hosts amt-a --host anmeldung.example.org`. Without approval
  no service can be set up; the addresses from discovery must be approved as well. The command
  replaces the list: give all hosts of a tenant in one call (`--host` per host, including the
  directory service), otherwise an existing sign-in stops working. `https` only,
  no redirects, 10-second timeout, responses up to 1 MB.
- **SAML 2.0:** request via HTTP redirect, response via HTTP POST to `/api/anmeldung/saml`
  (assertion consumer service); the tool's metadata at `/api/anmeldung/saml/metadata`. Enter the
  sign-in service's SSO address, entity ID and signing certificate (PEM); without an entry, the
  tool's entity ID is the metadata address. `signxml` checks the signature (response or
  assertion); only the signed part is read (against signature wrapping), exactly one assertion.
  Status, issuer, `NotBefore`/`NotOnOrAfter`, `Audience`, `Recipient` and `InResponseTo` (own,
  single-use request) are checked. XML without DTD and entities. User name from an attribute or
  `NameID`, groups from an attribute. Encrypted assertions are not supported. **SAML needs
  HTTPS:** the cookie binding the sign-in to the browser must come along with the service's POST
  (`SameSite=None; Secure`).
- **Not planned:** citizen accounts such as BundID.

### Directory service (AD/LDAP)

In the **Settings** tab (`GET/PUT/DELETE /api/verzeichnis`, `admin` only; stored in
`verzeichnis.json`, `0600`). Sign-in in the normal sign-in form when no local account matches
(Basic Auth stays local).

- Encrypted only: `ldaps://` or `ldap://` with StartTLS; the certificate is always verified
  (system certificates of the image, own CA see below).
- Flow: bind with the service account (read-only), search the user with the filter (default
  `(sAMAccountName={name})`, the name is escaped for LDAP), exactly one hit, then bind as the user.
  Empty passwords are rejected beforehand (no anonymous bind).
- Groups from `memberOf`; entered as DN or CN, case-insensitive. Highest role wins, no group means
  no access. The role is kept in the session; switching off or removing ends these sessions.
- The password passes through the tool's server here (unlike OpenID Connect and SAML); it is
  neither stored nor logged.
- In mode `mehrere` the same host approval applies as for the sign-in service
  (`mandant anmeldedienst-hosts`).

### The authority's own certificate authority (CA)

The sign-in service and the directory service are only contacted with a valid certificate. If
the certificate comes from an internal CA of the authority, the container must trust it. Build a
CA bundle from the system certificates and the own CA and pass it with `SSL_CERT_FILE`. The
variable replaces the system certificates, so both belong in the bundle; otherwise sign-in
services with a public certificate fail.

```bash
cat /etc/ssl/certs/ca-certificates.crt authority-ca.crt > /opt/orgtool/ca-bundle.crt
```

```yaml
# docker-compose.override.yml
services:
  orgtool:
    environment:
      SSL_CERT_FILE: /etc/orgtool/ca-bundle.crt
    volumes:
      - /opt/orgtool/ca-bundle.crt:/etc/orgtool/ca-bundle.crt:ro
```

Applies to OpenID Connect, OAuth 2.0 and LDAPS/StartTLS alike (verified in test operation with
Keycloak and Windows Server 2022). In Kubernetes mount the bundle as a ConfigMap and set
`SSL_CERT_FILE` in the StatefulSet. After a change of CA rebuild the bundle and restart the
container.

## 5. Data and retention

Content of the data directory (`/data` in the container, access for UID 10002 only):

| Path                         | Content                                                       |
| ---------------------------- | ------------------------------------------------------------- |
| `orgtool.db`                 | SQLite (WAL): versions, status, settings                      |
| `uploads/<uuid><extension>`  | uploaded original files; the original name is only in the DB  |
| `pseudonym/<uuid>.json`      | mapping name → pseudonym per org chart (directory 0700)       |
| `branding/`                  | branding profile and logo (0600), only if set                 |
| `users.json`                 | accounts with password hashes                                 |
| `initial-admin-password.txt` | only without `ORGT_AUTH_PASS`, delete after the first sign-in |

**Retention:** versions older than `ORGT_RETENTION_DAYS` and everything beyond
`ORGT_MAX_DOCUMENTS` (oldest first) are deleted on upload and on start, together with the file and
the pseudonym mapping. Exempt is the newest approved version of each org chart (same title). If
the administrators shorten the period or lower the maximum, the interface first shows how many
versions would be removed.

**Examples:** the image contains the fictitious examples for **View example** under
`/app/examples/` (only `example.org`).

**Original data** never belongs in the repository, not in tickets or commit messages either. A
test (`tests/test_no_real_data.py`) and gitleaks check this in CI.

## 6. Backup and restore

- **Backup:** the whole data directory. The database runs in WAL mode; while running, back it up
  consistently with `sudo sqlite3 data/orgtool.db ".backup /backup/orgtool.db"` and copy `uploads/`,
  `pseudonym/`, `branding/` and `users.json` as well. Alternatively stop the container briefly and
  copy the directory.
- **Restore:** stop the container, put the directory back, set ownership to UID 10002, start the
  container.
- `sqlite3` is not in the image; the `.backup` command runs on the host (package `sqlite3`) and
  needs root there, because the files belong to UID 10002 only (directories `0700`, files
  `0600`). Simplest and always consistent is a backup with the app stopped:

  ```bash
  # Compose (in the folder with docker-compose.yml)
  docker compose stop orgtool
  sudo tar -czpf ~/orgtool-$(date +%F).tar.gz data
  docker compose start orgtool
  # Restore
  docker compose stop orgtool
  sudo rm -rf data && sudo tar -xzpf ~/orgtool-<date>.tar.gz
  docker compose start orgtool
  ```

  **Runtipi:** stop the app in Runtipi, then with the app's data folder
  (`runtipi/app-data/<store>/fox_orgtool/data`) the same `sudo tar -C <folder>/.. -czpf … data`,
  start the app. If you use Runtipi's own backup, open the archive once and check that
  `orgtool.db` is in it: the files are readable by UID 10002 only.

- `-p` keeps owner and permissions. Without `-p` (or after copying with other tools) run
  `sudo chown -R 10002:10002 data` and `sudo chmod -R u=rwX,go= data` before starting.
- The backup contains personal data and password hashes; keep it in a suitably protected place,
  encrypted when it leaves the machine (for example `gpg --symmetric` or an encrypted backup
  target; BSI IT-Grundschutz CON.3, GDPR Art. 32).
- **Practise restoring:** a backup only counts once it can be restored. At least after every
  switch of mode and otherwise regularly (for example quarterly) restore it on a test instance and
  sign in.
- **Several authorities:** per tenant `python -m app mandant sicherung <id> --ziel <file.tar.gz>`
  while running. The archive (`0600`) contains `manifest.json` with id, time and SHA-256 per file.
  Restore only into the same, locked tenant: `sperren`,
  `wiederherstellen <id> --quelle <file> --bestaetigen <id>`, `entsperren`. Id, every path (no
  absolute paths, no `..`, no links) and every checksum are checked before the directory is
  swapped. The archive also serves as an export when an authority changes operator.

## 7. Updating

- **Compose:** `docker compose pull && docker compose up -d` (or rebuild). The database is migrated
  automatically on start where needed.
- **Runtipi:** once `foxhole` has been updated, **Update App Stores**, then update the app. Runtipi
  detects updates by `tipi_version`.
- **Versions:** the version is in `app/__init__.py`; a tag `vX.Y.Z` triggers `release.yml`
  (multi-arch image, SBOM, Trivy report attached to the release). Changes are listed in
  `CHANGELOG.md`.
- **Browser cache:** pages and scripts are sent with `Cache-Control: no-cache`, so the browser
  checks back after an update. Versions up to 1.2.4 sent the pages without this header. After the
  first update from there a browser may still show the old page; the interface says so and asks
  for a reload with Ctrl+F5 (Mac: Cmd+Shift+R). Announce this to staff with the update.
- **Security updates:** base images are pinned by digest. Dependabot proposes new GitHub Actions
  versions monthly in a single grouped PR; Kai reviews and merges. A weekly Trivy rescan
  (`image-scan.yml`) reports new vulnerabilities.

## 8. Monitoring and troubleshooting

- **Health check:** `GET /api/health` (without sign-in) or `python -m app health` in the container;
  Compose and the Dockerfile check every 30 seconds.
- **Logs:** structured lines on stdout (`docker compose logs -f`). They contain titles, versions,
  counts and parser error messages, but no personal data and no secrets.
- **Typical API responses:**

| Code | Meaning                                                                                    |
| ---- | ------------------------------------------------------------------------------------------ |
| 400  | invalid input, e.g. layout `matrix` without a matrix block or an invalid appearance change |
| 401  | not signed in; the interface redirects to `/login`                                         |
| 403  | role not sufficient, or `Origin` does not match (CSRF; often a misconfigured proxy)        |
| 404  | version not found, for example after the retention period                                  |
| 409  | status transition not allowed, PDF cannot be pseudonymised, last admin account             |
| 413  | file too large (`ORGT_MAX_UPLOAD_MB`)                                                      |
| 422  | invalid value in the settings                                                              |
| 429  | sign-in locked after too many failed attempts                                              |

- **Common cases:**
  - All users signed out: the container was restarted (sessions are held in memory).
  - One user keeps being signed out: the same account is used in two places.
  - Container does not start, database locked: check the ownership of `./data` (UID 10002).
  - Very large org charts abort when creating a PDF: raise the memory limit (512 MB) or choose a
    smaller paper size.

## 9. Interfaces (REST API)

There are two contracts. Both require sign-in (session or Basic Auth); writing requests with a
cookie or Basic Auth need a matching `Origin` header.

- **`/api` (v0):** the full contract of the app's own interface, may change with the app. OpenAPI:
  `/api/openapi.json`.
- **`/api/v1`:** the stable contract for other systems. All read requests (list, model, SVG, PDF,
  file, export, report, key figures, search, reachability, allocation of responsibilities,
  compare); writing only upload
  (`POST /api/v1/documents`) and pseudonymisation (`POST /api/v1/documents/{uuid}/pseudonymize`),
  both from `editor`. OpenAPI: `/api/v1/openapi.json`.

Downloads (file, export, SVG, PDF, key figures as CSV) give the file name twice: as an ASCII
substitute in `filename` and in full in `filename*` (UTF-8 according to RFC 6266). Umlauts and
characters such as "–" in the name are therefore no problem.

Important requests (v0):

| Method    | Path                                                             | Purpose                                                                       |
| --------- | ---------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| GET       | `/api/health`, `/api/meta`                                       | health check, name and version                                                |
| GET       | `/api/documents`                                                 | history                                                                       |
| POST      | `/api/documents`                                                 | upload (multipart, field `files`)                                             |
| GET       | `/api/documents/{uuid}`                                          | parsed model as JSON                                                          |
| GET       | `/api/documents/{uuid}/svg`                                      | map; `layout`, `scheme`, `rels=0`, `pseudo=1`, `brand=1`                      |
| GET       | `/api/documents/{uuid}/pdf`                                      | PDF/A-3b; additionally `paper=A0…A4`, `orientation`, `wasserzeichen` (below)  |
| GET       | `/api/documents/{uuid}/file`                                     | original file (`pseudo=1` possible)                                           |
| GET       | `/api/documents/{uuid}/export?format=json\|ttl\|kiras\|wiki\|md` | checked model as a file                                                       |
| GET       | `/api/documents/{uuid}/report`                                   | report with findings and key figures                                          |
| GET       | `/api/documents/{uuid}/report/export?format=wiki\|md`            | report as wiki text (MediaWiki/BlueSpice) or Markdown, `pseudo=1` possible    |
| GET       | `/api/documents/{uuid}/metrics[.csv]`                            | key figures as JSON or CSV                                                    |
| GET       | `/api/documents/{uuid}/search?q=`                                | full-text search                                                              |
| GET       | `/api/documents/{uuid}/reachability?unit=`                       | deputy chain of a unit                                                        |
| GET       | `/api/documents/{uuid}/gvpl`                                     | allocation of responsibilities with unit name and path; `unit=`, `pseudo=1`   |
| GET       | `/api/compare?a=&b=`                                             | version compare                                                               |
| POST      | `/api/documents/{uuid}/status`                                   | set approval status                                                           |
| POST      | `/api/documents/{uuid}/pseudonymize`                             | pseudonymised copy in the history                                             |
| POST      | `/api/documents/{uuid}/darstellung[/vorschau]`                   | change order, colours, tasks in matrix cells (save or preview)                |
| POST      | `/api/documents/{uuid}/gvpl[/vorschau]`                          | edit the allocation of responsibilities (new draft or preview), editor and up |
| POST      | `/api/check`, `/api/format`                                      | check or format a file, saves nothing                                         |
| POST      | `/api/preview`                                                   | editor preview (SVG, findings, changes), saves nothing (below)                |
| POST      | `/api/import/pdf/{uuid}/analyse`, `…/save`                       | read out a PDF and save the confirmed version                                 |
| GET/POST  | `/api/create/vorlagen`, `/check`, `/save`                        | assistant                                                                     |
| GET/PATCH | `/api/settings`                                                  | settings (`PATCH` admin only, `?dry_run=1` counts deletions)                  |
| *         | `/api/branding…`, `/api/users…`                                  | branding profile and accounts (admin)                                         |
| DELETE    | `/api/documents/{uuid}`                                          | delete a version (admin)                                                      |

Layouts: `tree`, `indented`, `sunburst`, `radial`, `treemap`, `force`, `matrix`. Colour schemes:
`aus`, `ebenen`, `zweige`, `typen`.

Examples:

```bash
B=https://orgtool.example.org; A="-u admin:<password> -H Origin:$B"
curl -sS $A -F "files=@orgchart.json" $B/api/documents
curl -sS $A "$B/api/documents/<uuid>/pdf?paper=A3&layout=tree" -o orgchart.pdf
curl -sS $A "$B/api/v1/documents/<uuid>/report"
```

**Editor preview:** `POST /api/preview` takes the same body as `/api/check`
(`{filename, content}`, size limit `ORGT_MAX_UPLOAD_MB`) and optionally `layout`, `scheme` and
`compare` (UUID of a stored version). Response `{ok, svg, layout, unit_count, finding_count,
by_severity, changes}`; `changes` holds `by_kind` and the names of removed units when `compare`
is set. Syntax errors come as `{ok: false, errors}` as with `/api/check`. Role editor; saves
nothing. `matrix` without a matrix block falls back to `tree`.

**Watermark in the PDF:** Without `wasserzeichen`, drafts and versions in review get “ENTWURF”,
released versions none. `wasserzeichen=` (empty) turns it off, a text sets your own (one line,
60 characters at most, otherwise `400`). This also applies to `pseudo=1`.

## 10. File formats

The app reads JSON exports and RDF in Turtle (W3C ORG ontology), as well as PDF. The full data
model with all optional fields is described in
[organisation model and data format](08-organisationsmodell.md); the schematic structure of JSON,
TTL and KIRAS with an example and a mapping table is in [file formats (de)](09-dateiformate.md).
Important for operation:

- **IDs:** every unit should have its own unique `id` (TTL: a unique URI). Substitute IDs for units
  without an `id` may repeat; adjusting the appearance, the matrix and the version compare need
  unique IDs.
- **Appearance:** `layout.order` (order) and `layout.bgColor` (`#rrggbb`) per unit; in TTL
  `orgt:reihenfolge` and `orgt:hintergrundfarbe`.
- **Relations:** list `relations` with `type` (`betreut`, `dienstaufsicht`, `fachaufsicht`,
  `rechtsaufsicht`, `angebunden`), `from` and `to`; for an organisation outside the document
  `fromLabel` or `toLabel` with its name (in TTL a resource `extern/<short-name>` with
  `rdfs:label`, D-96).
- **Matrix:** block `matrix` with `rows`, `columns` (unit IDs), optionally `owner`, `title` and
  `cells`; in TTL `orgt:Matrix` with `orgt:zeilen` and `orgt:spalten` as RDF lists. The report lists
  faulty entries.
- **Tasks in matrix cells:** `cells` with `row`, `column`, `label` (task) and `responsible`
  (responsible person); in TTL `orgt:zelle [ orgt:zeile …; orgt:spalte …; rdfs:label …;
orgt:zustaendig … ]`. The persons are replaced when pseudonymising.
- **Allocation of responsibilities:** block `gvpl` with `title`, `asOf` (as of) and `tasks`;
  each task has `id`, `unit` (unit ID), `description` and `subtasks` (`id`, `description`). In TTL
  `orgt:Geschaeftsverteilungsplan` with `orgt:aufgabe` and `orgt:teilaufgabe`. Limits: 5000 tasks,
  200 subtasks per task, 2000 characters per text; the report lists corrections.
- **Allocation of responsibilities via the API:** `GET …/gvpl` (also under `/api/v1`) returns
  `present`, `title`, `as_of`, `document_version`, `task_count`, `orphan_count`, `issues` and
  `tasks`; each task with `id`, `unit`, `unit_name`, `unit_path` (names from the root down to the
  unit), `orphan`, `description` and `subtasks`. Names are read from the org chart on every
  request. `unit=<id>` returns only that unit's own tasks (unknown ID: 404), `pseudo=1` as for the
  exports.
- **Editing the allocation of responsibilities:** `POST …/gvpl` with
  `{"gvpl": {"title", "asOf", "tasks"}}` (tasks as in the JSON block, IDs may be missing) creates a
  new draft, the original stays; `POST …/gvpl/vorschau` returns the same answer as `GET …/gvpl`
  plus `notes`, without saving. In JSON only the `gvpl` block is replaced, in TTL only the GVPL
  statements. Rejected (400): wrong types, empty texts, exceeded limits, duplicate IDs and units
  that do not exist; a task that is already orphaned may stay with its ID. Additional limits: IDs
  at most 200 characters without control characters, at most 20,000 tasks and subtasks together,
  and the resulting file no larger than an upload (413). In TTL all previous GVPL statements are
  removed, including untyped tasks, blank nodes and references from other resources to tasks; the
  plan keeps its location. Units, organisations, posts and the organogram are left untouched, even if a GVPL reference points to them. Units
  given as blank nodes have no fixed ID; tasks on them cannot be edited (400). Editor and up, JSON and TTL only (otherwise 409), not under `/api/v1`.
- **KIRAS:** `GET …/export?format=kiras` returns the allocation of responsibilities in the KIRAS
  format (`name`, `abbreviation`, `last_exported`, `units` with `directorate_general_*`,
  `directorate_*` and `tasks`). The export derives directorate and sub-directorate from the levels
  of the org chart. `last_exported` is a UTC timestamp without colons (`2026-12-14T210533Z`),
  because KIRAS writes the value into a file name. An uploaded KIRAS file (recognised by `units`
  with `abbreviation` or `last_exported`, without `organisations`) is saved as a new org chart in
  JSON format; the response of `POST /api/documents` then contains `kiras.notes`. Limit: 5000
  units. KIRAS is not a storage format, it loses posts, relations and layout.
- **Wiki text and Markdown (export only):** `GET …/export?format=wiki|md` returns the org chart,
  `GET …/report/export?format=wiki|md` the report as text (`text/plain` or `text/markdown`, UTF-8,
  extension `.wiki` or `.md`); `details=1` adds purpose, contact, address and remarks to the org
  chart, `pseudo=1` pseudonymises. Wiki text is MediaWiki syntax for BlueSpice (the federal
  government's wiki): headings `= … =`, nested lists `*`, tables `{| class="wikitable"`. All text
  from the document is masked (character references such as `&#91;` in the wiki, `\` in
  Markdown) so that names cannot create links, templates, signatures, magic words or HTML. Both
  are also available under `/api/v1`. Neither can be read back in.
- **PDF:** made accessible on upload (title, language, structure). Exports are PDF/A-3b with the
  source file attached, pseudonymised ones only with the pseudonymised source.
- **Examples:** `examples/organigramm-beispiel.json` and `.ttl`, `examples/kommune-beispiel.json`,
  `examples/matrix-beispiel.json`, `examples/gvpl-beispiel.json`, `examples/branding-beispiel.json`.

## 11. Command line

```bash
python -m app web                     # start the server
python -m app health                  # health check against 127.0.0.1
python -m app parse FILE [--svg out.svg] [--pdf out.pdf] \
  [--layout tree|indented|sunburst|radial|treemap|force|matrix] \
  [--paper A0|A1|A2|A3|A4] [--orientation portrait|landscape]
```

`parse` works without a server and without a database, for example for batch processing. In the
container always as the app user: `docker compose exec -u 10002:10002 orgtool python -m app …` (with
`docker compose run` without `python -m app`, see “Switching a single installation to tenants”).
Without `-u` the command runs as root; the tenant commands refuse that, because their files would
then belong to root and be unreadable for the application.

Tenants (operator only, mode `mehrere`):

```bash
python -m app mandant liste                                   # id, name, status, addresses (header only on a terminal)
python -m app mandant anlegen --name "Office A" --host amt-a.example.org  # UUID as id, one-time link
python -m app mandant anlegen amt-a --host amt-a.example.org  # with your own id
python -m app mandant umbenennen amt-a --name "Office A (new)" # display name only
python -m app mandant einladen amt-a [--benutzer admin]       # new one-time link (old one expires)
python -m app mandant adressen amt-a --host neu.example.org   # replace addresses
python -m app mandant sperren amt-a                           # address answers with 404
python -m app mandant entsperren amt-a
python -m app mandant loeschen amt-a --bestaetigen amt-a      # locked only; all data gone
python -m app mandant uebernehmen amt-a --host amt-a.example.org  # data from mode einzeln
python -m app mandant zurueckholen amt-a --bestaetigen amt-a  # back to mode einzeln
python -m app mandant protokoll [--pruefen]                   # operator log
python -m app mandant limits amt-a --speicher-mb 500 --anfragen-pro-minute 600  # limits
python -m app mandant limits --standard --max-dokumente 50    # default for all tenants
python -m app mandant anmeldedienst-hosts amt-a --host anmeldung.example.org  # approval
python -m app mandant sicherung amt-a --ziel /backup/amt-a.tar.gz
python -m app mandant wiederherstellen amt-a --quelle /backup/amt-a.tar.gz --bestaetigen amt-a
```

**Limits** (`limits`, `0` removes one): `--max-dokumente` and `--max-upload-mb` cap what the
authority can choose in the Settings tab (a higher stored value is capped and applies again when
the limit rises; if the history exceeds a lowered maximum, the next upload deletes the oldest
versions). `--speicher-mb` caps all files of the tenant (saving then fails with "Speicher voll",
HTTP 507). `--anfragen-pro-minute` caps the API requests of all the tenant's users together (HTTP
429 with `Retry-After`; per process). A tenant's limits take precedence over the default limits;
changes take effect without a restart.

`anlegen` creates the administrator `ORGT_AUTH_USER` without a password and prints the one-time
link (section 3). `loeschen` removes the register entry and the directory and writes the number of
deleted files to the operator log; the operator deletes the tenant's backups after the agreed
period. `uebernehmen` moves
database, uploads, pseudonym mappings, branding and users from the data directory into the new
tenant; stop the container first and start it afterwards with `ORGT_MANDANTEN_MODUS=mehrere`. An
address is entered without a port.

## 12. Security and data protection in operation

The details are in [security](03-sicherheit.md) and [data protection](04-datenschutz.md). In short,
for operation:

- **Network:** the app belongs in the internal network or behind a proxy with TLS. It only speaks
  HTTP itself.
- **Headers:** strict Content Security Policy without inline scripts, `nosniff`, no framing, no
  referrer.
- **Container:** pinned base images, without pip, not as root, read-only, without capabilities.
- **Supply chain:** CodeQL, Trivy, gitleaks and pip-audit in CI, SBOM per release.
- **Personal data:** stays in the data directory, never appears in logs and is deleted with the
  retention. Pseudonymised exports contain no real names; which head level may stay in plain text
  is decided by the organisation (setting `ORGT_PSEUDONYM_KLARTEXT_BIS`, default: nobody).
- **Accessibility:** WCAG 2.1 AA and BITV 2.0, secured by tests (contrast, keyboard, ARIA).

## 13. Maintaining the repository

- **Gate:** `bash scripts/gate.sh` runs ruff, mypy, pytest with minimum coverage, the UI DOM test,
  eslint, prettier for the Markdown files and pip-audit. It must be green before every push.
- **CI:** tests with Python 3.14 (required) and 3.15 (early warning), Docker build with Trivy,
  CodeQL, gitleaks.
- **Rulesets:** `.github/rulesets/protect-main.json` and `protect-tags.json` are imported in GitHub
  under Settings › Rules: changes to `main` only via pull request with green required checks, tags
  only in the form `vX.Y.Z` and immutable.
- **Documentation:** this manual and the user manual exist in German and English with the same
  structure (test `tests/test_docs.py`). The user manual and its images are copied to
  `app/assets/help/` for the online help; a test checks that the copy is up to date. Images for the
  manuals are made with the fictitious examples, never with real data.
- **Decisions** are recorded in `docs/entscheidungen.md`, the state of work in
  `docs/produktionsreife/STAND.md`.
