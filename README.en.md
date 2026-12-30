<img src="app/static/logo.svg" alt="fox_orgtool logo: fox head with an org chart" width="120" />

# fox_orgtool v1.5.0

Internal tool: **publish org charts from JSON or TTL (RDF) files** — as an interactive,
accessible SVG map in the web UI, as an SVG file and as PDF (print/poster, e.g. A0),
including an upload history and a REST API for other systems.

- **Source formats:** JSON export and TTL/RDF (W3C ORG + bundorgs vocabulary) of the
  open-source organigram tool — both are normalized into one common model.
- **Sample data:** `examples/` contains pseudonymized sample data only (a federal ministry and, since D-54, a sample town) (base URI
  `example.org`). **Original data never belongs in the repo** — a guard test
  (`tests/test_no_real_data.py`) and gitleaks in CI prevent that.
- **Accessibility:** WCAG 2.1 AA / BITV 2.0 — keyboard operation, visible focus, aria
  labels, contrast, `prefers-reduced-motion`, light/dark mode (switch in the sidebar).
- **Privacy/security:** data stays local in the data volume, hardened Docker image
  (non-root UID 10002, read-only root FS, no capabilities), optional HTTP basic auth,
  security headers, Trivy/Gitleaks/CodeQL in CI, SBOM with every release.
- **Supply chain:** GitHub Actions are pinned by commit SHA; Dependabot proposes updates monthly in a single grouped PR.

## Quick start

```bash
git clone https://github.com/KaiDeWitzka/fox_orgtool.git && cd fox_orgtool
uv sync
npm ci
bash scripts/gate.sh        # ruff + format + mypy + pytest+cov + UI-DOM + eslint + prettier + pip-audit
uv run python -m app web    # http://127.0.0.1:8477 (loopback only)
```

CLI without server: `uv run python -m app parse examples/organigramm-beispiel.json --svg out.svg --pdf out.pdf`

## Docker

```bash
docker compose up -d --build   # http://localhost:8477, data in ./data
```

Image: `ghcr.io/kaidewitzka/fox_orgtool` (tags see releases; SBOM + Trivy report are
attached to every GitHub release). All settings via `ORGT_*` environment variables, see
`.env.example` and the [technical manual](docs/05-technikhandbuch.en.md).

## Features (wave 1)

- Upload of single or multiple JSON/TTL files (drag & drop), history of all uploads
- Interactive SVG map: zoom (mouse wheel/keys/buttons), pan, click/keyboard details per
  unit (roles, deputies, purpose, contact), layouts "tree", "indented tree", "sunburst", "radial", "treemap" (W23) and "force" with drag & drop (W24/W26); order and colour per box, cross relations as dashed lines (W28); matrix organisation as a grid (W30)
- Search across units/roles/purposes (client-side; server-side full text follows)
- Consistency report ("Report" tab + `GET /api/documents/{uuid}/report`): Referat without leadership, duplicate leadership roles, N.N. markers, missing parent data
- Export: SVG (file), PDF (A0–A4 selectable, watermark “ENTWURF” or your own text), JSON + TTL (W22), original file download
- "Create" tab (W13): read an org chart from a PDF, confirm uncertain detections in a check step,
  save as JSON or TTL
- Assistant in the "Create" tab (W15): a new org chart in five steps, levels and roles from the
  organisation model, checks per step, preview, save as JSON or TTL
- REST API: `POST/GET/DELETE /api/documents`, `GET /api/documents/{uuid}`,
  `/svg`, `/pdf`, `/file`, `/api/health`, `/api/meta` (OpenAPI: `/api/openapi.json`; `/api/v1` read-only, D-42)
- Type of organisation per tenant: public administration (federal, state, municipal), company, education or own organisation; sets levels, colours and figures
- Light/dark switch in the sidebar, persisted; search via `Ctrl`+`K` (macOS `⌘`+`K`); default follows `prefers-color-scheme`
- Branding profiles (W25): interface and, on request, map and exports in an organisation's colours, every colour contrast-checked before saving (WCAG 2.1 AA); profile and logo only in the data volume
- Settings tab (like fox_netmap): runtime settings (theme, language, upload/history limits, retention) via `GET/PATCH /api/settings` (admin only), persisted in the data volume; container operation (host, port, auth, data dir) stays environment variables

Further use cases (version compare, consistency reports, metrics, PDF/A,
pseudonymization, approval workflow with roles) are planned as waves W2–W8 in
[docs/01-anforderungen.md](docs/01-anforderungen.md).

## Documentation

- [Requirements & use cases](docs/01-anforderungen.md)
- [User manual](docs/02-benutzerhandbuch.en.md) for everyone working with the app (with images, also as online help in the app) · [Benutzerhandbuch (de)](docs/02-benutzerhandbuch.md)
- [Technical manual](docs/05-technikhandbuch.en.md) for installation, operation, configuration and interfaces · [Technikhandbuch (de)](docs/05-technikhandbuch.md)
- [Security](docs/03-sicherheit.md) · [Privacy](docs/04-datenschutz.md)
- [Architecture](docs/06-architektur.md) · [Decisions](docs/entscheidungen.md)
- [Organisation model of German public administration (de)](docs/08-organisationsmodell.md) · [File formats JSON, TTL and KIRAS (de)](docs/09-dateiformate.md)
- [Multi-tenancy (de)](docs/10-mandantenfaehigkeit.md): several authorities in one deployment, tenant separation
- [Checking tenant separation (de)](docs/11-pruefung-mandantentrennung.md): proxy checklist, penetration test, residual risks
- [Kubernetes example](deploy/kubernetes/): manifests for multi-tenant operation (guide in the technical manual)
- [Contributing](CONTRIBUTING.md) · [Security Policy](SECURITY.md) · [Changelog](CHANGELOG.md)

## License

MIT, see [LICENSE](LICENSE). Third-party components see [THIRD_PARTY.md](THIRD_PARTY.md).
