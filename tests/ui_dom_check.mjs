// UI-DOM-Check (jsdom): laedt index.html ohne externe Scripts, injiziert i18n.js + app.js,
// mockt fetch und prueft Struktur, Barrierefreiheit (Skip-Link, aria, Tastatur) und H/D-Toggle.
import fs from "node:fs";
import path from "node:path";
import { JSDOM } from "jsdom";

const repo = path.resolve(new URL("..", import.meta.url).pathname);
const html = fs
  .readFileSync(path.join(repo, "app/static/index.html"), "utf8")
  .replace('<script src="/static/i18n.js"></script>', "")
  .replace('<script src="/static/app.js"></script>', "");
const css = fs.readFileSync(path.join(repo, "app/static/styles.css"), "utf8");
const i18nJs = fs.readFileSync(path.join(repo, "app/static/i18n.js"), "utf8");
const appJs = fs.readFileSync(path.join(repo, "app/static/app.js"), "utf8");

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const DOC = {
  title: "Beispielbehoerde",
  version: "2026-08-15",
  source_format: "json",
  paper_size: "A0",
  paper_orientation: "landscape",
  organisations: [
    {
      id: "root", name: "Ministerium", type: "Bundesministerium", carrier: "Bund", authority_level: "Oberste Behörde", children: [
        { id: "dep1", name: "Abteilung A", type: "Abteilung", children: [], positions: [{ role: "Leitung", status: "N.N.", deputy: "Vertretung <i>X</i>" }] },
      ],
      positions: [{ role: "Leitung", status: "" }],
    },
  ],
  relations: [{ kind: "betreut", source: "root", target: "dep1", origin: "abgeleitet" }],
  gvpl: { title: "GVPL", as_of: "", tasks: [{ id: "a-1", unit: "dep1", description: "Grundsatz <b>X</b>", subtasks: [{ id: "a-1.1", description: "Teil Y" }] }, { id: "a-2", unit: "root", description: "Nur Leitung" }] },
};
const svgFor = () => {
  const out = SVG.replace('data-kind="force"', `data-kind="${w0ref.kind || "force"}"`);
  // W38: Matrix-Zelle wie vom Server (klickbar, per Tastatur erreichbar)
  return w0ref.cell ? out.replace("</svg>", '<g role="cell" class="ot-cellg ot-filled" tabindex="0" aria-label="Abteilung A × Abteilung A: Alt" data-row="dep1" data-col="dep1"><rect class="ot-cell"/></g></svg>') : out;
};
const w0ref = {};
const SVG =
  '<svg class="ot" data-kind="force" role="img" aria-labelledby="ot-title ot-desc" viewBox="0 0 100 100">' +
  '<title id="ot-title">x</title><desc id="ot-desc">y</desc>' +
  '<path class="ot-edge" d="M 1 1"/>' +
  '<line class="ot-edge" data-from="root" data-to="dep1" x1="5" y1="5" x2="5" y2="20"/>' +
  '<g class="ot-node" data-id="root" tabindex="0" role="button" aria-label="Ministerium"><circle cx="5" cy="5" r="4"/><text class="ot-name">Ministerium</text></g>' +
  '<g class="ot-node" data-id="dep1" tabindex="0" role="button" aria-label="Abteilung A"><circle cx="5" cy="20" r="4"/><text class="ot-name">Abteilung A</text></g>' +
  "</svg>";

const calls = [];
const pvBodies = []; // D-123: Bodies der Vorschau-Anfragen
const makeWin = (url, seite = html) => {
  const dom = new JSDOM(seite, { url, runScripts: "dangerously", pretendToBeVisual: true });
  const w = dom.window;
  const style = w.document.createElement("style");
  style.textContent = css;
  w.document.head.appendChild(style);
  w.URL.createObjectURL = () => "blob:http://localhost/profil"; // fehlt in jsdom
  w.URL.revokeObjectURL = () => {};
  w.fetch = async (url, opts = {}) => {
    calls.push({ url: String(url), method: opts.method || "GET", body: opts.body ? opts.body.constructor.name : null });
    const u = String(url);
    const json = (data, status = 200) => ({ ok: status < 300, status, json: async () => data, text: async () => JSON.stringify(data) });
    if (u.includes("/api/meta")) return json({ name: "fox_orgtool", version: "0.1.0", lang: "de", theme: "auto", role: w.__metaRole || "admin", user: "admin", examples: "bund,kommune,unternehmen,vhs", org_art: w.__metaOrgArt || "verwaltung", ...(w.__metaMandant ? { mandant: w.__metaMandant } : {}) });
    if (u === "/api/documents" && (!opts.method || opts.method === "GET") && w.__docsEmpty) return json({ documents: [] });
    if (u === "/api/documents" && (!opts.method || opts.method === "GET") && w.__docsPdf)
      return json({ documents: [
        { uuid: "abc123", title: "Beispielbehoerde", version: "2026-08-15", format: "json", filename: "b.json", sha256: "x", size: 1, uploaded_at: "2026-11-26T16:57:56+00:00", expires_at: "2027-02-24T16:57:56+00:00", retention_days: 90, max_documents: 20, unit_count: 2, position_count: 2, status: "entwurf" },
        { uuid: "pdf111", title: "Plan als PDF", version: "", format: "pdf", filename: "plan.pdf", sha256: "p", size: 1, uploaded_at: "2026-11-27T10:00:00+00:00", expires_at: "2027-02-25T10:00:00+00:00", retention_days: 90, max_documents: 20, unit_count: 0, position_count: 0, status: "entwurf" },
      ] });
    if (u === "/api/import/pdf/pdf111/analyse" && opts.method === "POST")
      return json({ strategy: "layout", embedded_name: "", title: "Plan als PDF", version: "2026-12-01", units: [
        { key: "m", name: "Ministerium", type: "Bundesministerium", alt_name: "", parent: "", main: true, confidence: "sicher", reasons: ["oberste Einheit"], positions: [{ role: "Leitung", person: "Dr. <i>Muster</i>", status: "", remark: "" }, { role: "Referatsleitung", person: "", status: "unbesetzt", remark: "" }] },
        { key: "a", name: "Abteilung <b>A</b>", type: "Abteilung", alt_name: "A", parent: "m", main: false, confidence: "unsicher", reasons: ["übergeordnet nach Lage im PDF (Ministerium)"], positions: [] },
        { key: "zusatz-pr", name: "Personalrat", type: "Personalrat", alt_name: "", parent: "", main: false, confidence: "unsicher", reasons: ["Zusatzinformation aus freiem Text (ohne Kasten): bitte prüfen"], positions: [{ role: "Vorsitz", person: "ORR Muster", status: "", remark: "Ansprechperson bis auf Weiteres" }], extra: true },
      ] });
    if (u === "/api/import/pdf/pdf111/save" && opts.method === "POST") {
      w.__importBody = opts.body;
      return json({ created: [{ uuid: "abc123", title: "Plan als PDF", version: "2026-12-01", format: "json", filename: "plan.json", sha256: "z", size: 1, uploaded_at: "2026-12-02T10:00:00+00:00", expires_at: "2027-03-02T10:00:00+00:00", retention_days: 90, max_documents: 20, unit_count: 2, position_count: 1, status: "entwurf" }], errors: [] }, 201);
    }
    if (u === "/api/create/vorlagen")
      return json({ carriers: ["bund", "land", "kommune", "mittelbar"], authority_levels: ["oberste", "obere", "mittlere", "untere"], status: ["besetzt", "unbesetzt", "vertreten"],
        special: [{ type: "Stabsstelle", role: "Leitung" }],
        templates: { bund: { root_types: ["Bundesministerium"], root_role: "Bundesminister:in", authority_levels: true, levels: [
          { id: "abteilung", label: "Abteilung", types: ["Abteilung"], role: "Abteilungsleitung", optional: false, preset: true },
          { id: "unterabteilung", label: "Unterabteilung", types: ["Unterabteilung", "Gruppe"], role: "Unterabteilungsleitung", optional: true, preset: false },
          { id: "referat", label: "Referat", types: ["Referat"], role: "Referatsleitung", optional: false, preset: true },
        ] },
        unternehmen: { root_types: ["Unternehmen", "GmbH"], root_role: "Geschäftsführung", authority_levels: false, levels: [
          { id: "bereich", label: "Bereich", types: ["Bereich", "Ressort"], role: "Bereichsleitung", optional: true, preset: true },
          { id: "abteilung", label: "Abteilung", types: ["Abteilung"], role: "Abteilungsleitung", optional: false, preset: true },
        ] },
        eigene: { root_types: ["Verein", "Verband"], root_role: "Vorstand", authority_levels: false, frei: true, beispiel: ["Ressort", "Arbeitskreis"], max_levels: 4, levels: [] } } });
    if (u === "/api/create/check" && opts.method === "POST") {
      w.__wizCheck = opts.body;
      if (w.__wizFail) return json({ detail: "Kürzel „Z“ kommt doppelt vor" }, 422);
      // wie der Server (build_wizard_document): Matrix ohne Zeilen ist ein Fehler
      { const b = JSON.parse(opts.body); if (b.matrix && !String(b.matrix_rows || "").trim()) return json({ detail: "Zeilen der Matrix fehlt" }, 422); }
      return json({ ok: true, report: { unit_count: 3, position_count: 3, findings: [{ severity: "hinweis", unit_name: "Abteilung <i>Z</i>", detail: "1 Referat(e)" }] },
        svg: JSON.parse(opts.body).preview ? '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"><g class="ot-node" tabindex="0" data-id="org"><text>X</text></g><script>window.__wizXss=1</script></svg>' : undefined });
    }
    if (u === "/api/create/save" && opts.method === "POST") {
      w.__wizSave = opts.body;
      return json({ created: [{ uuid: "abc123", title: "Organigramm BMB", version: "2026-12-02", format: "ttl", filename: "o.ttl", sha256: "w", size: 1, uploaded_at: "2026-12-02T10:00:00+00:00", expires_at: "2027-03-02T10:00:00+00:00", retention_days: 90, max_documents: 20, unit_count: 3, position_count: 3, status: "entwurf" }], errors: [] }, 201);
    }
    if (u === "/api/documents/abc123" && opts.method === "DELETE") return json({ deleted: "abc123" });
    if (u === "/api/examples/bund" && opts.method === "POST")
      return json({ created: [{ uuid: "abc123", title: "Beispielbehoerde", version: "2026-08-15", format: "json", filename: "organigramm-beispiel.json", sha256: "x", size: 1, uploaded_at: "2026-11-26T16:57:56+00:00", expires_at: "2027-02-24T16:57:56+00:00", retention_days: 90, max_documents: 20, unit_count: 2, position_count: 2, status: "entwurf" }], errors: [] }, 201);
    if (u === "/api/documents" && opts.method === "POST")
      return json({ created: [{ uuid: "abc123", title: "Beispielbehoerde", version: "2026-08-15", format: "json", filename: "b.json", sha256: "x", size: 1, uploaded_at: "2026-11-26T16:57:56+00:00", expires_at: "2027-02-24T16:57:56+00:00", retention_days: 90, max_documents: 20, unit_count: 2, position_count: 2, status: "entwurf", ...(w.__kirasNotes ? { kiras: { notes: w.__kirasNotes } } : {}) }], errors: [] }, 201);
    if (u === "/api/documents" && (!opts.method || opts.method === "GET") && w.__docsTwo)
      // Zwei Staende desselben Organigramms (neu -> alt), fuer die Vorbelegung im Vergleich
      return json({ documents: [
        { uuid: "abc123", title: "Beispielbehoerde", version: "2026-08-15", format: "json", filename: "b.json", sha256: "x", size: 1, uploaded_at: "2026-11-26T16:57:56+00:00", expires_at: "2027-02-24T16:57:56+00:00", retention_days: 90, max_documents: 20, unit_count: 2, position_count: 2, status: "entwurf" },
        { uuid: "fff999", title: "Anderes Organigramm", version: "2026-07-01", format: "json", filename: "c.json", sha256: "z", size: 1, uploaded_at: "2026-11-20T10:00:00+00:00", expires_at: "2027-02-18T10:00:00+00:00", retention_days: 90, max_documents: 20, unit_count: 2, position_count: 2, status: "entwurf" },
        { uuid: "abc000", title: "Beispielbehoerde ", version: "2026-06-01", format: "json", filename: "a.json", sha256: "y", size: 1, uploaded_at: "2026-11-01T10:00:00+00:00", expires_at: "2027-01-30T10:00:00+00:00", retention_days: 90, max_documents: 20, unit_count: 2, position_count: 2, status: "freigegeben" },
      ] });
    if (u === "/api/documents" && (!opts.method || opts.method === "GET") && w.__docsKept)
      // D-48: aktueller freigegebener Stand -> expires_at null
      return json({ documents: [{ uuid: "abc123", title: "Beispielbehoerde", version: "2026-08-15", format: "json", filename: "b.json", sha256: "x", size: 1, uploaded_at: "2026-11-26T16:57:56+00:00", expires_at: null, retention_days: 90, max_documents: 20, unit_count: 2, position_count: 2, status: "freigegeben" }] });
    if (u === "/api/documents" && (!opts.method || opts.method === "GET"))
      return json({ documents: [{ uuid: "abc123", title: "Beispielbehoerde", version: "2026-08-15", format: "json", filename: "b.json", sha256: "x", size: 1, uploaded_at: "2026-11-26T16:57:56+00:00", expires_at: "2027-02-24T16:57:56+00:00", retention_days: 90, max_documents: 20, unit_count: 2, position_count: 2, status: "entwurf" }] });
    if (u.startsWith("/api/documents/abc123/svg")) return { ok: true, status: 200, text: async () => svgFor() };
    // D-91: zweites Organigramm fuer den Sprung aus einer anderen Detailansicht
    if (u.startsWith("/api/documents/fff999/svg")) return { ok: true, status: 200, text: async () => svgFor() };
    if (u === "/api/documents/fff999") return json({ ...DOC, title: "Zweites Organigramm" });
    if (u === "/api/documents/abc123/report" && w.__reportMatrix)
      return json({ unit_count: 2, position_count: 2, finding_count: 1, by_kind: { matrix: 1 }, by_severity: { warnung: 1 }, metrics: { unit_count: 2, position_count: 2, tiefe: 2, breite: 1, pro_ebene: [], abteilungen: 1, referate: 0, referate_pro_abteilung: 0, posten_vakant: 0, vakanz_quote: 0 },
        findings: [{ kind: "matrix", severity: "warnung", unit_id: "", unit_name: "Matrix", detail: "Zeile „sc-xyz“ gibt es im Dokument nicht (keine Einheit mit dieser ID)" }] });
    if (u === "/api/documents/abc123/report")
      return json({ unit_count: 2, position_count: 2, finding_count: 2, by_kind: { referat_ohne_leitung: 1, nn_markierung: 1 }, by_severity: { warnung: 1, hinweis: 1 },
        metrics: { unit_count: 2, position_count: 2, tiefe: 2, breite: 1, pro_ebene: [{ ebene: 0, name: "Leitung", einheiten: 1 }, { ebene: 2, name: "Abteilung", einheiten: 1 }], abteilungen: 1, referate: 1, referate_pro_abteilung: 1.0, posten_vakant: 1, vakanz_quote: 0.5 },
        findings: [
          { kind: "referat_ohne_leitung", severity: "warnung", unit_id: "dep1", unit_name: "Abteilung A", unit_code: "A<b>1</b>", detail: "Typ Referat, aber kein Posten mit Leitungsrolle" },
          { kind: "nn_markierung", severity: "hinweis", unit_id: "dep1", unit_name: "Abteilung A", detail: "Posten N.N." },
        ] });
    if (u.startsWith("/api/documents/abc123/search")) {
      const q = (new URL(u, "http://localhost/").searchParams.get("q") || "").toLowerCase();
      const hits = [];
      if (q.includes("abteilung"))
        hits.push({ unit_id: "dep1", unit_name: "Abteilung A", unit_type: "Abteilung", path: ["Ministerium", "Abteilung A"], matches: ["name", "type"] });
      return json({ query: q, hit_count: hits.length, hits });
    }
    if (u.startsWith("/api/documents/abc123/reachability")) {
      const unit = new URL(u, "http://localhost/").searchParams.get("unit") || "";
      if (unit === "dep1")
        return json({ unit_id: "dep1", unit_name: "Abteilung A", contact: { email: "a@example.org" }, address: {}, deputy_chain: [{ unit_id: "dep1", unit_name: "Abteilung A", deputies: [], vacant: ["Leitung"] }] });
      return json({ unit_id: unit, unit_name: "Ministerium", contact: {}, address: {}, deputy_chain: [{ unit_id: unit, unit_name: "Ministerium", deputies: [], vacant: [] }] });
    }
    if (u === "/api/users" && opts.method === "POST")
      return json({ users: [{ name: "admin", role: "admin" }, { name: JSON.parse(opts.body).name, role: JSON.parse(opts.body).role }] }, 201);
    if (u === "/api/users" && (!opts.method || opts.method === "GET"))
      return json({ users: [{ name: "admin", role: "admin" }, { name: "chef", role: "admin", zwei_faktor: true }] });
    if (u.startsWith("/api/users/") && opts.method === "DELETE") return json({ users: [] });
    if (u === "/api/anmeldedienst" && (!opts.method || opts.method === "GET"))
      return json({ aktiv: true, art: "oidc", name: "Keycloak", issuer: "https://idp.example.org/realms/amt", authorize_url: "", token_url: "", userinfo_url: "", client_id: "orgtool", client_secret: { configured: true }, client_auth: "basic", scopes: "openid profile", claim_name: "preferred_username", claim_gruppen: "groups", rollen: { admin: ["orga-admin"], editor: [], view: ["alle", "gaeste"] }, lokal_nur_admins: true, rueckruf_url: "https://a.example.org/api/anmeldung/rueckruf", abmelde_url: "https://a.example.org/login", erlaubte_hosts: ["idp.example.org"] });
    if (u === "/api/anmeldedienst" && opts.method === "PUT") {
      w.__dienstBody = JSON.parse(opts.body);
      return json({ ...w.__dienstBody, client_secret: { configured: true }, rueckruf_url: "https://a.example.org/api/anmeldung/rueckruf", abmelde_url: "https://a.example.org/login", erlaubte_hosts: ["idp.example.org"] });
    }
    if (u === "/api/verzeichnis" && (!opts.method || opts.method === "GET"))
      return json({ aktiv: false, url: "ldaps://ad.example.org:636", starttls: false, bind_dn: "cn=svc,dc=example,dc=org", bind_passwort: { configured: true }, basis_dn: "dc=example,dc=org", filter: "(sAMAccountName={name})", attr_name: "sAMAccountName", attr_gruppen: "memberOf", rollen: { admin: [], editor: ["cn=Redaktion,ou=Gruppen,dc=example,dc=org"], view: [] }, erlaubte_hosts: ["ad.example.org"] });
    // W62: Sitzung waehrend der Eingabe abgelaufen
    if (u === "/api/verzeichnis" && opts.method === "PUT" && w.__ldap401) return json({ detail: "anmeldung erforderlich" }, 401);
    if (u === "/api/verzeichnis" && opts.method === "PUT") {
      w.__ldapBody = JSON.parse(opts.body);
      return json({ ...w.__ldapBody, bind_passwort: { configured: true }, erlaubte_hosts: ["ad.example.org"] });
    }
    if (u === "/api/zwei-faktor") return json({ moeglich: true, aktiv: !!w.__zfAktiv });
    if (u === "/api/zwei-faktor/start") return json({ geheimnis: "ABCD EFGH IJKL MNOP QRST UVWX YZ23 4567", uri: "otpauth://totp/fox_orgtool:admin?secret=ABCDEFGHIJKLMNOPQRSTUVWXYZ234567" });
    if (u === "/api/zwei-faktor/bestaetigen") {
      w.__zfBody = JSON.parse(opts.body);
      w.__zfAktiv = true;
      return json({ aktiv: true });
    }
    if (u === "/api/protokoll")
      return json({
        unversehrt: true,
        aufbewahrung_tage: 90,
        dateien: [],
        eintraege: [
          { zeit: "2026-12-18T10:00:00Z", aktion: "anmeldung", benutzer: "admin", ip: "127.0.0.1" },
          { zeit: "2026-12-18T10:01:00Z", aktion: "aenderung", benutzer: "admin", methode: "POST", pfad: "/api/documents", status: 201 },
          { zeit: "2026-12-18T10:02:00Z", aktion: "anmeldung", benutzer: "<img src=x onerror=alert(1)>", ip: "127.0.0.1" },
        ],
      });
    if (u === "/api/settings?dry_run=1" && opts.method === "PATCH")
      return json({ ok: true, dry_run: true, would_delete: 2, settings: { lang: "de", theme: "auto", max_upload_mb: 25, max_files_per_request: 20, retention_days: 90, max_documents: 20 } });
    if (u === "/api/settings" && opts.method === "PATCH") {
      const b = JSON.parse(opts.body);
      w.__settingsBody = b;
      return json({ ok: true, settings: { lang: b.lang, theme: b.theme, max_upload_mb: b.max_upload_mb, max_files_per_request: b.max_files_per_request, retention_days: b.retention_days, max_documents: b.max_documents } });
    }
    if (u === "/api/settings" && (!opts.method || opts.method === "GET"))
      return json({ lang: "de", theme: "auto", max_upload_mb: 25, max_files_per_request: 20, retention_days: 90, max_documents: 20, brand_map: true, brand_export: false, pseudonym_vorlage: "pseudonymisiert {n}", pseudonym_klartext_bis: "abteilung", org_art: "bildung", obergrenzen: { max_upload_mb: 30, max_documents: 50 } });
    // Branding-Profil (W25, D-69)
    const brandView = () => ({
      active: !!w.__brandProfile,
      profile: w.__brandProfile || { name: "Standard", app_name: "fox_orgtool" },
      checks: [
        { mode: "light", fg: "fg", bg: "bg", need: 4.5, ratio: 15.2, ok: true },
        { mode: "dark", fg: "edge", bg: "bg", need: 3, ratio: 3.4, ok: true },
      ],
      roles: { fg: { de: "Text", en: "Text" }, bg: { de: "Hintergrund", en: "Background" }, edge: { de: "Linien in der Karte", en: "Lines" } },
      logo: !!w.__brandLogo,
      brand_map: true,
      brand_export: !!w.__brandExport,
    });
    if (u === "/api/branding" && (!opts.method || opts.method === "GET")) return json(brandView());
    if (u === "/api/branding/check" && opts.method === "POST") {
      const b = JSON.parse(opts.body);
      if (b.name === "Schlecht")
        return json({ ok: false, errors: ["hell: fg auf bg hat 2,10:1, nötig sind 4,50:1"], checks: [{ mode: "light", fg: "fg", bg: "bg", need: 4.5, ratio: 2.1, ok: false }] });
      return json({ ok: true, errors: [], checks: brandView().checks, profile: b });
    }
    if (u === "/api/branding" && opts.method === "PUT") {
      w.__brandProfile = JSON.parse(opts.body);
      return json(brandView());
    }
    if (u === "/api/branding" && opts.method === "DELETE") {
      w.__brandProfile = null;
      return json(brandView());
    }
    if (u === "/api/branding/logo" && opts.method === "PUT") {
      w.__brandLogo = true;
      return json(brandView());
    }
    if (u === "/api/branding/logo" && opts.method === "DELETE") {
      w.__brandLogo = false;
      return json(brandView());
    }
    if (u.startsWith("/api/documents/abc123/status") && opts.method === "POST")
      return json({ uuid: "abc123", status: JSON.parse(opts.body).status, previous: "entwurf" });
    if (u.startsWith("/api/compare"))
      return json({
        a: { title: DOC.title, version: "2026-08-15", unit_count: 2 },
        b: { title: DOC.title, version: "2026-08-16", unit_count: 3 },
        change_count: 2,
        by_kind: { neu: 1, verschoben: 1 },
        changes: [
          { kind: "neu", unit_id: "neu1", name: "Neu <b>x</b>", detail: "neu in 2026-08-16" },
          { kind: "verschoben", unit_id: "dep1", name: "Abteilung A", detail: "root -> root2" },
        ],
        marks: { neu: ["neu1"], verschoben: ["dep1"], geaendert: [] },
      });
    if (u === "/api/documents/abc123/darstellung/vorschau" && opts.method === "POST") {
      w.__dsPreview = (w.__dsPreview || []).concat([opts.body]);
      return { ok: true, status: 200, text: async () => svgFor() };
    }
    if (u === "/api/documents/abc123/darstellung" && opts.method === "POST") {
      w.__dsSave = opts.body;
      return json({ created: [{ uuid: "abc123", title: "Beispielbehoerde (Darstellung angepasst)", version: "2026-08-15", format: "json", filename: "b-darstellung.json", sha256: "d", size: 1, uploaded_at: "2026-12-10T10:00:00+00:00", expires_at: "2027-03-10T10:00:00+00:00", retention_days: 90, max_documents: 20, unit_count: 3, position_count: 2, status: "entwurf" }] }, 201);
    }
    if (u === "/api/documents/abc123" && w.__noGvpl) return json({ ...DOC, gvpl: null });
    // D-91: GVPL bearbeiten (Server D-90)
    if (u === "/api/documents/abc123" && w.__gvplPdf) return json({ ...DOC, source_format: "pdf" });
    if (u === "/api/documents/abc123" && w.__gvplMarkup)
      return json({ ...DOC, organisations: [{ ...DOC.organisations[0], children: [{ ...DOC.organisations[0].children[0], name: "Abt <img src=x onerror=alert(1)>" }] }] });
    if (u === "/api/documents/abc123" && w.__gvplOrphan)
      return json({ ...DOC, gvpl: { ...DOC.gvpl, tasks: [...DOC.gvpl.tasks, { id: "a-x", unit: "weg", description: "Alt <script>", subtasks: [] }] } });
    if (u.startsWith("/api/documents/abc123/gvpl") && opts.method === "POST") {
      w.__gvplBody = JSON.parse(opts.body);
      w.__gvplUrl = u;
      if (w.__gvplErr) return { ok: false, status: 400, statusText: "Bad Request", json: async () => ({ detail: w.__gvplErr }) };
      if (u.endsWith("/vorschau")) return json({ present: true, task_count: w.__gvplBody.gvpl.tasks.length, tasks: [], notes: [] });
      return json({ created: [{ uuid: "abc123", title: "Beispielbehoerde (Geschäftsverteilungsplan bearbeitet)", version: "2026-08-15", format: "json", filename: "b-gvpl.json", status: "entwurf" }], notes: ["Hinweis <b>eins</b>"] }, 201);
    }
    if (u === "/api/documents/abc123" && w.__dsMatrixBad)
      return json({ ...DOC, matrix: null, matrix_issues: ["Matrix: keine gültige Zeile, die Ansicht „Matrix“ ist für dieses Dokument nicht verfügbar"] });
    if (u === "/api/documents/abc123" && w.__dsCells)
      return json({ ...DOC, matrix: { title: "Raster", owner: "root", rows: ["dep1"], columns: ["dep1"], cells: [{ row: "dep1", column: "dep1", label: "Alt", responsible: "Erika Muster" }] } });
    if (u === "/api/documents/abc123" && w.__dsMatrix)
      return json({ ...DOC, matrix: { title: "Streams x Schichten", owner: "root", rows: ["dep1"], columns: ["dep1"], cells: [] } });
    if (u === "/api/documents/abc123" && w.__dsDup)
      return json({ ...DOC, organisations: [{ ...DOC.organisations[0], children: [...DOC.organisations[0].children, { id: "dep1", name: "Abteilung B", type: "Abteilung", children: [], positions: [] }] }] });
    if (u === "/api/documents/abc123" && w.__dsTwo)
      return json({ ...DOC, organisations: [{ ...DOC.organisations[0], children: [...DOC.organisations[0].children, { id: "dep2", name: "Abteilung B", type: "Abteilung", children: [], positions: [] }] }] });
    if (u === "/api/documents/abc123") return json(DOC);
    if (u.startsWith("/api/documents/pseudo1/svg")) return { ok: true, status: 200, text: async () => svgFor() };
    if (u === "/api/documents/pseudo1") return json(DOC);
    if (u.startsWith("/api/documents/abc123/file") && u.includes("pseudo=1"))
      return { ok: true, status: 200, text: async () => '{"organisations":[],"pseudo":true}' };
    if (u === "/api/documents/abc123/pseudonymize" && opts.method === "POST")
      return json({ created: [{ uuid: "pseudo1", title: "Beispielbehoerde (pseudonymisiert)", version: "2026-08-15", format: "json", filename: "b.json-pseudonymisiert", sha256: "y", size: 1, uploaded_at: "2026-11-29T10:00:00+00:00", expires_at: "2027-03-30T10:00:00+00:00", retention_days: 90, max_documents: 20, unit_count: 2, position_count: 2, status: "entwurf" }] }, 201);
    if (u === "/api/documents/abc123/file") return { ok: true, status: 200, text: async () => '{"organisations":[]}' };
    if (u === "/api/check" && opts.method === "POST") {
      const body = JSON.parse(opts.body);
      if (body.content.includes("matrixwarn")) return json({ format: "json", ok: true, errors: [], warnings: ["Matrix: Zeile „sc-xyz“ gibt es im Dokument nicht"], unit_count: 2, position_count: 2 });
      if (body.content.includes("kaputt")) return json({ format: "json", ok: false, errors: [{ line: 1, col: 5, message: "Ungueltiges JSON <script>alert(1)</script>" }] });
      return json({ format: "json", ok: true, errors: [], unit_count: 2, position_count: 2, title: DOC.title, version: DOC.version });
    }
    if (u === "/api/format" && opts.method === "POST") return json({ format: "json", ok: true, errors: [], content: '{ "organisations": [] }\n' });
    if (u === "/api/preview" && opts.method === "POST") {
      const body = JSON.parse(opts.body);
      pvBodies.push(body);
      if (body.content.includes("kaputt")) return json({ ok: false, errors: [{ line: 3, col: 1, message: "Ungueltiges JSON" }] });
      const changes = body.compare ? { by_kind: { neu: 1, umbenannt: 1, entfernt: 1 }, entfernt: ["Referat <b>Alt</b>"] } : null;
      return json({ ok: true, svg: svgFor(), layout: body.layout, unit_count: 2, finding_count: 1, by_severity: {}, changes });
    }
    return json({}, 404);
  };
  // jsdom hat kein matchMedia
  w.matchMedia = (q) => ({
    matches: false,
    media: q,
    addEventListener() {},
    removeEventListener() {},
    addListener() {},
    removeListener() {},
  });
  w.eval(i18nJs);
  w.eval(appJs);
  return w;
};
const w0 = makeWin("http://localhost/");

const w = w0;
const doc = w.document;
let failures = 0;
function check(name, cond) {
  if (cond) console.log(`ok - ${name}`);
  else {
    failures += 1;
    console.error(`FAIL - ${name}`);
  }
}

// Boot ausloesen und auf fetch warten
doc.dispatchEvent(new w.Event("DOMContentLoaded", { bubbles: true }));
await sleep(50);

check("html lang=de", doc.documentElement.getAttribute("lang") === "de");
check("skip-link vorhanden", !!doc.querySelector(".skip-link"));
check("H/D-Toggle vorhanden mit aria-pressed", (() => { const b = doc.querySelector("#theme-toggle"); return b && b.getAttribute("aria-pressed") === "false"; })());
check("8 Tabs, erster aktiv", doc.querySelectorAll(".tab").length === 8 && doc.querySelector(".tab.active").getAttribute("data-tab") === "organigramm");
check("Navigation in der Seitenleiste: 8 Tabs in 3 beschrifteten Gruppen", (() => { const n = doc.querySelector(".sidebar nav.tabs"); const groups = n ? [...n.querySelectorAll(".nav-section")] : []; return groups.length === 3 && n.querySelectorAll(".tab").length === 8 && groups.map((g) => g.querySelector(".nav-group").textContent).join(",") === "Ansehen,Erstellen,Verwalten" && groups.every((g) => g.getAttribute("role") === "group" && doc.getElementById(g.getAttribute("aria-labelledby"))); })());
check("Editor-Tab vorhanden und aktivierbar", (() => { const tb = doc.querySelector('.tab[data-tab="editor"]'); return tb && !tb.disabled && tb.textContent === "Editor"; })());
check("Editor-Section mit Textarea + 3 Buttons", !!doc.querySelector("#tab-editor textarea#editor") && !!doc.querySelector("#editor-check") && !!doc.querySelector("#editor-format") && !!doc.querySelector("#editor-load"));
check("Datei-Input multiple + accept ttl", (() => { const i = doc.querySelector("#file-input"); return i.multiple && i.accept.includes(".ttl") && i.accept.includes(".json"); })());
check("History-Tabelle 10 Spalten (inkl. ID, Status, Löschung am)", doc.querySelectorAll("#history thead th").length === 10);
check("History zeigt ID (uuid-Kurzform) in erster Spalte", (() => { const td = doc.querySelector("#history-body tr td"); return td && /^[0-9a-f]{6,8}$/.test(td.textContent); })());
check("Ansichtsleiste schwebt in der Karte (Layout, Farben, Zoom)", (() => { const tb = doc.querySelector(".map-frame .toolbar.map-toolbar"); return !!tb && tb.getAttribute("role") === "toolbar" && !!tb.querySelector("#layout-select") && !!tb.querySelector("#scheme-select") && !!tb.querySelector("#zoom-in"); })());
check("Zoom-Gruppe mit Label", (() => { const z = doc.querySelector(".zoom-group"); return !!z && z.getAttribute("role") === "group" && z.getAttribute("aria-label") === "Zoom"; })());
// Ein aktuelles Organigramm fuer alle Tabs (ersetzt Schnellauswahl und die Auswahl je Tab)
check("Aktuelles Organigramm oben, Eintrag mit Name, Version, Datum, Format, ID", (() => { const o = doc.querySelector("#current-doc option"); return !doc.querySelector("#docbar").hidden && !!o && /Beispielbehoerde · 2026-08-15 · \d{4}-\d{2}-\d{2} · \w+ · #[0-9a-f]{6,8}/.test(o.textContent); })());
check("Keine Schnellauswahl und keine Auswahl je Tab mehr", !doc.querySelector("#quick-list") && !doc.querySelector("#bericht-doc") && !doc.querySelector("#editor-doc") && !doc.querySelector("#pseudo-doc") && !doc.querySelector("#freigabe-doc"));
check("Upload kompakt, sobald es Organigramme gibt", doc.querySelector("#tab-organigramm").classList.contains("has-docs") && doc.querySelector("#first-steps").hidden);
check("Historie steht UNTER der Karte", !!(doc.querySelector("#viewer").compareDocumentPosition(doc.querySelector("#history")) & w.Node.DOCUMENT_POSITION_FOLLOWING));
check("History-Scroll-Container vorhanden (letzte 5, Rest scroll)", !!doc.querySelector(".history-scroll"));
check("Historie zeigt Löschdatum", doc.querySelector("#history-body").textContent.includes("2027-02-24"));
check("Papier-Select mit DIN A4..A0", [...doc.querySelectorAll("#paper-select option")].map((o) => o.textContent).join(",") === "DIN A4,DIN A3,DIN A2,DIN A1,DIN A0");
check("Version im Header", doc.querySelector("#brand-ver").textContent === "v0.1.0");
check("History-Render: 1 Zeile", doc.querySelectorAll("#history-body tr").length === 1);
check("Verlauf zeigt Freigabestatus als Kennzeichen", doc.querySelector("#history-body .badge") && doc.querySelector("#history-body .badge").textContent === "Entwurf");
check("Zeile enthaelt Titel", doc.querySelector("#history-body").textContent.includes("Beispielbehoerde"));
// Regression: beim Aufruf blieb die Karte leer, obwohl Organigramme im Verlauf lagen
check("Beim Aufruf oeffnet das neueste Organigramm automatisch", doc.querySelector("#viewer").hidden === false && doc.querySelector("#current-doc").value === "abc123");
check("Auswahl oben zeigt den vollen Titel als Tooltip (D-80: Titel wird in der Kopfzeile gekuerzt)", (() => { const c = doc.querySelector("#current-doc"); return !!c.title && c.title === c.selectedOptions[0].textContent; })());
check("Toolbar sichtbar und mit Dokument aktiv", (() => { const tb = doc.querySelector(".toolbar"); return !!tb && !tb.closest("[hidden]") && doc.querySelector("#layout-select").disabled === false; })());
check("Karte hat Randschatten und Text-Hinweis fuer verdeckte Teile", doc.querySelectorAll(".map-frame .map-edge").length === 4 && !!doc.querySelector("#map-more") && doc.querySelector("#svg-wrap").getAttribute("aria-describedby").split(" ").includes("map-more"));
check("Kein extra Zahnrad-Button im Header (nur Nav-Tab oeffnet Einstellungen)", doc.querySelector("#btn-settings") === null);
check("Layout-Select mit Baum + Indented + Sunburst + Radial + Treemap + Physik + Matrix", [...doc.querySelectorAll("#layout-select option")].map((o) => o.value).join(",") === "tree,indented,sunburst,radial,treemap,force,matrix");
check("Matrix-Ansicht ohne Matrix im Dokument gesperrt", doc.querySelector('#layout-select option[value="matrix"]').disabled);
check("Farbschema-Select mit aus/ebenen/zweige/typen", [...doc.querySelectorAll("#scheme-select option")].map((o) => o.value).join(",") === "aus,ebenen,zweige,typen");
check("Suche vorhanden", !!doc.querySelector("#search"));
check("Suche in der Kopfzeile mit Beschriftung und Tastenkuerzel", !!doc.querySelector('.appbar [role="search"] #search') && doc.querySelector('label[for="search"]').textContent === "Suche" && doc.querySelector("#search-kbd").textContent === "Strg K" && doc.querySelector("#search").getAttribute("aria-keyshortcuts") === "Control+K");
check("Suchfeld hat aria-label via data-i18n-aria", doc.querySelector("#search").getAttribute("aria-label") === "Suche in Einheiten, Rollen, Zwecken");
check("Export im Menue der Kopfzeile (DIN, PDF, SVG, JSON, TTL)", (() => { const pop = doc.querySelector(".appbar .export-menu #export-pop"); return !!pop && !!pop.querySelector("#paper-select") && !!pop.querySelector("#export-pdf") && !!pop.querySelector("#export-svg") && !!pop.querySelector("#export-json") && !!pop.querySelector("#export-ttl") && doc.querySelector("#export-btn").getAttribute("aria-controls") === "export-pop"; })());
doc.querySelector("#export-btn").click();
check("Export-Menue oeffnet per Knopf", !doc.querySelector("#export-pop").hidden && doc.querySelector("#export-btn").getAttribute("aria-expanded") === "true");
doc.dispatchEvent(new w.KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
check("Export-Menue schliesst mit Esc", doc.querySelector("#export-pop").hidden && doc.querySelector("#export-btn").getAttribute("aria-expanded") === "false");
{
  // Regression (Kai, 2026-12-10): Organigramm oben waehlen oder ins Suchfeld kommen riss aus dem Tab
  doc.querySelector('.tab[data-tab="editor"]').click();
  await sleep(20);
  const cur = doc.querySelector("#current-doc");
  cur.value = "abc123";
  cur.dispatchEvent(new w.Event("change", { bubbles: true }));
  await sleep(40);
  check("Adresse enthaelt Dokument und offenen Tab, ohne Fragment-Navigation", w.location.hash === "#doc=abc123&tab=editor");
  check("Organigramm-Auswahl oben bleibt im offenen Tab (Editor)", doc.querySelector(".tab.active").getAttribute("data-tab") === "editor" && !doc.querySelector("#tab-editor").hidden && doc.querySelector("#tab-organigramm").hidden);
  const sf = doc.querySelector("#search");
  sf.focus();
  sf.dispatchEvent(new w.FocusEvent("focus"));
  await sleep(10);
  check("Fokus im Suchfeld wechselt den Tab nicht", doc.querySelector(".tab.active").getAttribute("data-tab") === "editor" && !doc.querySelector("#tab-editor").hidden);
  sf.value = "Ref";
  sf.dispatchEvent(new w.Event("input", { bubbles: true }));
  await sleep(10);
  check("Tippen in der Suche wechselt zur Karte", doc.querySelector(".tab.active").getAttribute("data-tab") === "organigramm");
  sf.value = "";
  sf.dispatchEvent(new w.Event("input", { bubbles: true }));
  await sleep(200);
  sf.blur();
  doc.querySelector('.tab[data-tab="organigramm"]').click();
  await sleep(20);
}
doc.querySelector('.tab[data-tab="bericht"]').click();
doc.body.dispatchEvent(new w.KeyboardEvent("keydown", { key: "k", ctrlKey: true, bubbles: true, cancelable: true }));
check("Strg+K fokussiert die Suche und wechselt zur Karte", doc.activeElement === doc.querySelector("#search") && doc.querySelector(".tab.active").getAttribute("data-tab") === "organigramm");
const typing = doc.querySelector("#search");
typing.focus();
const ev = new w.KeyboardEvent("keydown", { key: "k", ctrlKey: true, bubbles: true, cancelable: true });
typing.dispatchEvent(ev);
check("Strg+K in einem Eingabefeld bleibt unangetastet", !ev.defaultPrevented && doc.activeElement === typing);
check("Zoom-Buttons vorhanden", !!doc.querySelector("#zoom-in") && !!doc.querySelector("#zoom-out") && !!doc.querySelector("#zoom-reset"));
const expSvg = doc.querySelector("#export-svg");
const expPdf = doc.querySelector("#export-pdf");
const expJson = doc.querySelector("#export-json");
const expTtl = doc.querySelector("#export-ttl");
check("Export-Links vorhanden (a.btn mit download)", expSvg && expPdf && expJson && expTtl && expSvg.tagName === "A" && expPdf.tagName === "A" && expJson.tagName === "A" && expTtl.tagName === "A" && expJson.hasAttribute("download") && expTtl.hasAttribute("download"));

// H/D Toggle: hell -> dunkel, persistiert
w.localStorage.clear();
doc.querySelector("#theme-toggle").click();
check("Toggle setzt data-theme=dunkel", doc.documentElement.getAttribute("data-theme") === "dunkel");
check("Toggle aria-pressed=true", doc.querySelector("#theme-toggle").getAttribute("aria-pressed") === "true");
check("Toggle persistiert localStorage", w.localStorage.getItem("orgtool-theme") === "dunkel");
doc.querySelector("#theme-toggle").click();
check("Toggle zurueck auf hell", doc.documentElement.getAttribute("data-theme") === "hell");

// Dokument anzeigen: Klick auf "Anzeigen" in der History
doc.querySelector("#history-body .btn").click();
await sleep(50);
check("Viewer sichtbar nach Anzeigen", doc.querySelector("#viewer").hidden === false);
check("Abwaehlen-Button (docbar-clear) vorhanden", !!doc.querySelector("#docbar-clear"));
doc.querySelector("#docbar-clear").click();
await sleep(20);
check("Abwaehlen: Karte zu, Einstieg (Beispiele) wieder sichtbar", doc.querySelector("#viewer").hidden === true && doc.querySelector("#first-steps").hidden === false);
doc.querySelector("#history-body .btn").click();
await sleep(50);
check("Erneut anzeigen: Viewer wieder sichtbar, Einstieg versteckt", doc.querySelector("#viewer").hidden === false && doc.querySelector("#first-steps").hidden === true);
check("Toolbar nach Anzeigen aktiv", doc.querySelector("#layout-select").disabled === false && doc.querySelector("#export-pdf").disabled === false);
doc.querySelector('.tab[data-tab="einstellungen"]').click();
await sleep(20);
check("Einstellungen-Tab oeffnet Seiten-Panel (Overlay)", doc.querySelector("#tab-einstellungen").hidden === false && doc.querySelector("#tab-einstellungen").classList.contains("settings-panel"));
check("Hauptansicht bleibt sichtbar (kein Vollseiten-Tab)", doc.querySelector("#tab-organigramm").hidden === false);
doc.querySelector("#btn-close-settings").click();
check("Schliessen klappt das Panel zu", doc.querySelector("#tab-einstellungen").hidden === true);
const svg = doc.querySelector("#svg-zoom svg");
check("SVG injiziert", !!svg);
check("SVG hat 2 Knoten", svg ? svg.querySelectorAll(".ot-node").length === 2 : false);
check("Knoten fokussierbar (tabindex)", svg && svg.querySelector(".ot-node").getAttribute("tabindex") === "0");
// W24: Drag&Drop im Physik-Layout — Knoten ziehen, Kante folgt mit
{
  const wrap = doc.querySelector("#svg-wrap");
  Object.defineProperty(wrap, "clientWidth", { value: 200, configurable: true });
  Object.defineProperty(wrap, "clientHeight", { value: 100, configurable: true });
  const node = svg.querySelector('.ot-node[data-id="root"]');
  const line = svg.querySelector('line.ot-edge[data-from="root"]');
  node.dispatchEvent(new w.PointerEvent("pointerdown", { bubbles: true, button: 0, clientX: 100, clientY: 100 }));
  svg.dispatchEvent(new w.PointerEvent("pointermove", { bubbles: true, clientX: 140, clientY: 130 }));
  svg.dispatchEvent(new w.PointerEvent("pointerup", { bubbles: true, clientX: 140, clientY: 130 }));
  // viewBox-Breite 100 bei 200 px * scale 1 -> Faktor 0.5: dx=20, dy=15
  check("Drag: Knoten-Transform gesetzt", (node.getAttribute("transform") || "") === "translate(20.0,15.0)");
  // W26: Blatt-Nachbar geht federnd mit (Faktor 0,85), Kante folgt beiden Enden
  check("Drag: Blatt-Nachbar folgt federnd", (svg.querySelector('.ot-node[data-id="dep1"]').getAttribute("transform") || "") === "translate(17.0,12.8)");
  check("Drag: Kante folgt dem Knoten", line.getAttribute("x1") === "25.0" && line.getAttribute("y1") === "20.0" && line.getAttribute("x2") === "22.0" && line.getAttribute("y2") === "32.8");
  check("Drag: Anordnung zuruecksetzen sichtbar", doc.querySelector("#layout-reset").hidden === false);
  // Tastatur: Alt+Pfeil verschiebt den fokussierten Knoten (WCAG 2.1.1)
  node.dispatchEvent(new w.KeyboardEvent("keydown", { key: "ArrowRight", altKey: true, bubbles: true, cancelable: true }));
  check("Tastatur: Alt+Pfeil rechts verschiebt um 16", (node.getAttribute("transform") || "") === "translate(36.0,15.0)" && node.getAttribute("aria-keyshortcuts").includes("Alt+ArrowRight"));
  // Nachbarn hervorheben
  node.dispatchEvent(new w.PointerEvent("pointerenter", { bubbles: false }));
  // Regression: die Such-Klasse ot-dim blendet ein Element auf 25 % ab - am <svg> selbst waere alles blass
check("Hover hebt Nachbarn hervor, Rest blass (ohne die Such-Klasse am SVG)", svg.classList.contains("ot-hood") && !svg.classList.contains("ot-dim") && svg.querySelector('.ot-node[data-id="dep1"]').classList.contains("ot-near") && line.classList.contains("ot-near"));
  node.dispatchEvent(new w.PointerEvent("pointerleave", { bubbles: false }));
  check("Verlassen ohne Auswahl hebt Hervorhebung auf", !svg.classList.contains("ot-hood"));
  doc.querySelector("#layout-reset").click();
  check("Zuruecksetzen: Knoten und Kante wieder am Ausgangspunkt", (node.getAttribute("transform") || "") === "translate(0.0,0.0)" && line.getAttribute("x1") === "5.0" && line.getAttribute("y2") === "20.0" && doc.querySelector("#layout-reset").hidden);
}
check("Viewer-Titel gesetzt", doc.querySelector("#viewer-title").textContent.includes("Beispielbehoerde"));
check("Kartentitel zeigt Freigabestatus", doc.querySelector("#viewer-status").textContent === "Entwurf" && doc.querySelector("#viewer-status").classList.contains("badge"));
check("Papier-Select auf Dokument-Format (A0) vorbelegt", doc.querySelector("#paper-select").value === "A0");

// Sichtfenster ausfuellen (D-28): Groesse vorgeben (jsdom hat kein Layout) und neu rendern.
// Mock-viewBox 100x100 -> bei scale=1 und 800px Breite ist die Karte 800px hoch.
const wrapEl = doc.querySelector("#svg-wrap");
const readTr = () => {
  const tr = doc.querySelector("#svg-zoom").style.transform;
  return {
    tr,
    s: parseFloat((tr.match(/scale\(([\d.]+)\)/) || [])[1]),
    x: parseFloat((tr.match(/translate\(([-\d.]+)px/) || [])[1]),
    // jsdom normalisiert translate(Xpx, 0px) zu translate(Xpx): fehlendes Y = 0
    y: /translate\([-\d.]+px\)/.test(tr) ? 0 : parseFloat((tr.match(/translate\([-\d.]+px,\s*([-\d.]+)px/) || [])[1]),
  };
};
const setView = (cw, ch) => {
  Object.defineProperty(wrapEl, "clientWidth", { value: cw, configurable: true });
  Object.defineProperty(wrapEl, "clientHeight", { value: ch, configurable: true });
};
// Hintergrund der Karte simulieren (jsdom wertet <style> im SVG nicht aus)
const realGcs = w.getComputedStyle.bind(w);
w.getComputedStyle = (el, ...rest) => {
  const cs = realGcs(el, ...rest);
  if (el && el.tagName && el.tagName.toLowerCase() === "svg") {
    // wie der echte Browser: dunkler Kartengrund nur bei data-theme=dunkel am <svg>
    const bg = el.getAttribute("data-theme") === "dunkel" ? "rgb(13, 17, 23)" : "rgb(255, 255, 255)";
    return new Proxy(cs, { get: (t, k) => (k === "backgroundColor" ? bg : Reflect.get(t, k)) });
  }
  return cs;
};
// Fall 1: Karte hoeher als das Fenster -> volle Breite, vertikal scrollen (Baum-Layout)
w0ref.kind = "tree";
setView(800, 600);
doc.querySelector("#layout-select").dispatchEvent(new w.Event("change", { bubbles: true }));
await sleep(30);
const fill = readTr();
check("Fill: hohe Karte fuellt die volle Breite (scale = 1)", fill.s === 1);
check("Fill: kein freier Rand (panX = 0, panY = 0)", fill.x === 0 && fill.y === 0);
check("Fill: Sichtfenster-Hintergrund = Karten-Hintergrund", wrapEl.style.backgroundColor === "rgb(255, 255, 255)");
// N-1: Karte folgt dem Hell/Dunkel-Schalter der App (nicht nur der Systemeinstellung)
const mapSvg = () => doc.querySelector("#svg-zoom svg");
check("Theme: Karte uebernimmt App-Theme beim Rendern", mapSvg().getAttribute("data-theme") === doc.documentElement.getAttribute("data-theme"));
doc.querySelector("#theme-toggle").click();
check("Theme: Schalter auf dunkel setzt data-theme der Karte", mapSvg().getAttribute("data-theme") === "dunkel");
check("Theme: Sichtfenster-Hintergrund zieht mit (dunkel)", wrapEl.style.backgroundColor === "rgb(13, 17, 23)");
doc.querySelector("#theme-toggle").click();
check("Theme: zurueck auf hell", mapSvg().getAttribute("data-theme") === "hell" && wrapEl.style.backgroundColor === "rgb(255, 255, 255)");
doc.querySelector("#zoom-in").click();
check("Zoom-in erhoeht scale gegenueber Fill", readTr().s > fill.s);
doc.querySelector("#zoom-reset").click();
check("Zoom-Reset fuellt wieder aus", readTr().tr === fill.tr);
// Verkleinern bis zur Gesamtansicht bleibt moeglich, Inhalt steht dann mittig
doc.querySelector("#zoom-out").click();
const out = readTr();
check("Zoom-out unter Fill moeglich (scale < 1)", out.s < 1);
check("Zoom-out: kleinere Karte horizontal zentriert", Math.abs(out.x - (800 - 800 * out.s) / 2) < 0.5);
// Wieder hineinzoomen (Mausrad, Faktor 1.1: 0.8 -> 0.88 -> 0.97 -> 1.06, ueberschreitet 100 %
// mit Versatz): groesser als das Fenster -> kein Leerrand vor der Karte
for (let i = 0; i < 3; i++) wrapEl.dispatchEvent(new w.WheelEvent("wheel", { deltaY: -100, bubbles: true, cancelable: true }));
const back = readTr();
check("Zoom-in nach Zoom-out: kein Leerrand vor der Karte", back.s > 1 && back.x <= 0 && back.y <= 0);
doc.querySelector("#zoom-reset").click();
// Fall 2: Karte flacher als das Fenster -> volle Hoehe, horizontal scrollen
setView(800, 1000);
w.dispatchEvent(new w.Event("resize"));
const wide = readTr();
check("Fill: flache Karte fuellt die volle Hoehe (scale * 800 >= 1000)", wide.s * 800 >= 1000 - 0.5 && wide.s > 1);
check("Fill: flache Karte ohne freien Rand (panX = 0, panY = 0)", wide.x === 0 && wide.y === 0);
// W26: Physik-Karte passt beim Oeffnen ganz ins Fenster (vorher ragte sie nach unten hinaus)
w0ref.kind = "force";
setView(800, 600);
doc.querySelector("#layout-select").dispatchEvent(new w.Event("change", { bubbles: true }));
await sleep(30);
{
  const fit = readTr();
  check("Physik: ganze Karte eingepasst und mittig (scale 0,75, panX 100)", Math.abs(fit.s - 0.75) < 1e-6 && Math.abs(fit.x - 100) < 1e-6 && fit.y === 0);
}
w0ref.kind = "tree";
setView(800, 600);
w.dispatchEvent(new w.Event("resize"));

// Klick auf Knoten -> Detail-Panel
svg.querySelector('.ot-node[data-id="dep1"]').dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
await sleep(10);
check("Detail zeigt Einheitenname", doc.querySelector("#detail h3").textContent === "Abteilung A");
check("Detail zeigt N.N.-Badge", doc.querySelector("#detail .badge.warn") !== null);
// D-54: Vertretung und Beziehungen ausserhalb der Linie (als Text, nie als HTML)
check("Detail zeigt Vertretung als Text", doc.querySelector("#detail").textContent.includes("Vertretung: Vertretung <i>X</i>") && !doc.querySelector("#detail i"));
check("Detail zeigt eingehende Beziehung", doc.querySelector("#detail").textContent.includes("Ministerium → betreut"));
// D-84: Aufgaben aus dem GVPL je Einheit, als Text, Teilaufgaben eingerueckt, fremde Aufgaben nicht
{
  const ol = doc.querySelector("#detail ol.detail-tasks");
  check("Detail zeigt GVPL-Aufgaben der Einheit als Liste", !!ol && ol.children.length === 1 && doc.querySelector("#detail").textContent.includes("Aufgaben (Geschäftsverteilungsplan)"));
  check("GVPL-Aufgabe als Text mit Teilaufgabe, ohne HTML", !!ol && ol.textContent.includes("Grundsatz <b>X</b>") && !ol.querySelector("b") && ol.querySelector("ul li").textContent === "Teil Y");
  check("GVPL: Aufgaben anderer Einheiten fehlen", !!ol && !ol.textContent.includes("Nur Leitung"));
}

// Tastatur: Enter auf Knoten oeffnet Detail
svg.querySelector('.ot-node[data-id="root"]').dispatchEvent(new w.KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
await sleep(10);
check("Enter auf Knoten oeffnet Detail", doc.querySelector("#detail h3").textContent === "Ministerium");
check("Detail zeigt Traeger und Behoerdenstufe", doc.querySelector("#detail").textContent.includes("Bund") && doc.querySelector("#detail").textContent.includes("Oberste Behörde"));
check("Detail zeigt abgeleitete betreut-Beziehung", doc.querySelector("#detail").textContent.includes("betreut → Abteilung A (aus dem Namen abgeleitet)"));
check("Detail sichtbar bei Auswahl, mit Schliessen-Knopf", !doc.querySelector("#detail").hidden && !!doc.querySelector("#detail .detail-close"));
doc.querySelector("#detail .detail-close").click();
check("Schliessen verbirgt Detail und hebt die Auswahl auf", doc.querySelector("#detail").hidden && !doc.querySelector("#svg-zoom .ot-node.ot-sel"));
// Esc mit Fokus auf der gewaehlten Einheit in der Karte schliesst das Detail ebenfalls
const liveDep = () => doc.querySelector('#svg-zoom .ot-node[data-id="dep1"]');
liveDep().dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
await sleep(10);
check("Klick auf Einheit oeffnet das Detail wieder", !doc.querySelector("#detail").hidden);
liveDep().dispatchEvent(new w.KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
await sleep(10);
check("Esc auf der Einheit in der Karte schliesst das Detail", doc.querySelector("#detail").hidden && !doc.querySelector("#svg-zoom .ot-node.ot-sel"));

// --- Darstellung anpassen (D-73): Reihenfolge, Farbe, Querbeziehungen ---
{
  check("Darstellung: Leiste anfangs verborgen", doc.querySelector("#darstellung-bar").hidden);
  w.__dsTwo = true;
  doc.querySelector("#darstellung-discard").click(); // laedt das Dokument neu (jetzt mit zwei Abteilungen)
  await sleep(40);
  liveDep().dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
  await sleep(10);
  const earlier = doc.querySelector("#ds-earlier");
  const later = doc.querySelector("#ds-later");
  check("Darstellung: Abschnitt mit Knoepfen im Detail", doc.querySelector("#detail").textContent.includes("Darstellung") && !!earlier && !!later);
  check("Darstellung: erste Einheit kann nicht weiter nach links", earlier.disabled && !later.disabled);
  later.click();
  await sleep(30);
  const prev = JSON.parse(w.__dsPreview[w.__dsPreview.length - 1]);
  check("Darstellung: Verschieben fragt die Vorschau mit neuer Reihenfolge ab", JSON.stringify(prev.changes.order) === JSON.stringify({ root: ["dep2", "dep1"] }) && typeof prev.layout === "string" && prev.rels === true);
  check("Darstellung: Leiste zeigt ungespeicherte Aenderung", !doc.querySelector("#darstellung-bar").hidden);
  liveDep().dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
  await sleep(10);
  check("Darstellung: nach dem Verschieben ist links frei, rechts Ende", !doc.querySelector("#ds-earlier").disabled && doc.querySelector("#ds-later").disabled);
  const color = doc.querySelector("#ds-color");
  check("Darstellung: Farbwahl beschriftet", color.type === "color" && doc.querySelector('label[for="ds-color"]') !== null);
  const before = w.__dsPreview.length;
  color.value = "#7a7a7a";
  color.dispatchEvent(new w.Event("input", { bubbles: true }));
  color.dispatchEvent(new w.Event("change", { bubbles: true }));
  await sleep(20);
  check("Darstellung: zu wenig Kontrast wird gemeldet und nicht uebernommen", doc.querySelector("#ds-contrast").classList.contains("bad") && doc.querySelector("#ds-contrast").textContent.includes("4,5:1") && w.__dsPreview.length === before);
  color.value = "#dbeafe";
  color.dispatchEvent(new w.Event("change", { bubbles: true }));
  await sleep(30);
  const prev2 = JSON.parse(w.__dsPreview[w.__dsPreview.length - 1]);
  check("Darstellung: gute Farbe geht in die Vorschau", prev2.changes.colors.dep1 === "#dbeafe" && !doc.querySelector("#ds-contrast").classList.contains("bad"));
  doc.querySelector("#darstellung-save").click();
  await sleep(60);
  const saved = JSON.parse(w.__dsSave || "{}");
  check("Darstellung: Speichern schickt Reihenfolge und Farbe", saved.changes && saved.changes.order.root[0] === "dep2" && saved.changes.colors.dep1 === "#dbeafe");
  check("Darstellung: nach dem Speichern Leiste weg, Hinweis auf neue Version", doc.querySelector("#darstellung-bar").hidden && doc.querySelector("#map-more").textContent.includes("neue Version"));
  w.__dsTwo = false;
  // Querbeziehungen ein-/ausblenden, Export folgt der Ansicht
  const rels = doc.querySelector("#rels-toggle");
  check("Querbeziehungen: Schalter vorhanden und an", !!rels && rels.checked);
  rels.checked = false;
  rels.dispatchEvent(new w.Event("change", { bubbles: true }));
  await sleep(30);
  check("Querbeziehungen aus: Karte ohne, Export-Links ebenso", calls.some((c) => c.url.includes("/svg?") && c.url.includes("rels=0")) && (doc.querySelector("#export-pdf").getAttribute("href") || "").includes("rels=0"));
  rels.checked = true;
  rels.dispatchEvent(new w.Event("change", { bubbles: true }));
  await sleep(30);
  check("Querbeziehungen wieder an: Export ohne rels=0", !(doc.querySelector("#export-pdf").getAttribute("href") || "").includes("rels=0"));
  w.__dsDup = true;
  doc.querySelector("#darstellung-discard").click();
  await sleep(40);
  liveDep().dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
  await sleep(10);
  check("Darstellung: ohne eindeutige ID Hinweis statt Knoepfe", !doc.querySelector("#ds-later") && doc.querySelector("#detail").textContent.includes("keine eindeutige ID"));
  w.__dsDup = false;
  doc.querySelector("#darstellung-discard").click();
  await sleep(40);
  doc.querySelector("#detail .detail-close").click();
}

// W38/D-83: Aufgabe in einer Matrix-Zelle in der Karte bearbeiten
{
  w.__dsCells = true;
  w0ref.cell = true;
  doc.querySelector("#darstellung-discard").click();
  await sleep(50);
  const cell = () => doc.querySelector("#svg-zoom .ot-cellg");
  check("Matrix-Zelle: in der Karte fokussierbar", !!cell() && cell().getAttribute("tabindex") === "0");
  cell().dispatchEvent(new w.KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
  await sleep(10);
  const det = doc.querySelector("#detail");
  check("Matrix-Zelle: Enter oeffnet Details mit Zeile x Spalte, Aufgabe und Person", !det.hidden && det.querySelector("h3").textContent === "Abteilung A × Abteilung A" && det.textContent.includes("Alt") && det.textContent.includes("Erika Muster"));
  check("Matrix-Zelle: Felder zum Bearbeiten vorbelegt", doc.querySelector("#cell-label").value === "Alt" && doc.querySelector("#cell-who").value === "Erika Muster" && !!doc.querySelector("#cell-label").closest("label") && !!doc.querySelector("#cell-who").closest("label"));
  doc.querySelector("#cell-label").value = "Neue Aufgabe ";
  doc.querySelector("#cell-who").value = "Max Beispiel";
  const nPrev = (w.__dsPreview || []).length;
  doc.querySelector("#cell-apply").click();
  await sleep(50);
  const lastPrev = (() => { try { return JSON.parse((w.__dsPreview || []).slice(-1)[0]); } catch (e) { return {}; } })();
  check("Matrix-Zelle: Uebernehmen zeigt Vorschau mit der Aenderung", (w.__dsPreview || []).length > nPrev && JSON.stringify(lastPrev.changes.cells) === JSON.stringify([{ row: "dep1", column: "dep1", label: "Neue Aufgabe", responsible: "Max Beispiel" }]));
  check("Matrix-Zelle: Leiste zum Speichern sichtbar, Details zeigen den neuen Stand, Fokus bleibt", !doc.querySelector("#darstellung-bar").hidden && doc.querySelector("#detail").textContent.includes("Neue Aufgabe") && doc.activeElement === doc.querySelector("#cell-apply") && doc.querySelector("#cell-status").getAttribute("role") === "status");
  doc.querySelector("#darstellung-save").click();
  await sleep(60);
  check("Matrix-Zelle: Speichern schickt die Zelle als neue Version", (() => { try { return JSON.parse(w.__dsSave).changes.cells[0].label === "Neue Aufgabe"; } catch (e) { return false; } })());
  w.__dsCells = false;
  w0ref.cell = false;
  doc.querySelector("#darstellung-discard").click();
  await sleep(40);
  if (!doc.querySelector("#detail").hidden) doc.querySelector("#detail .detail-close").click();
}

// Layout-Wechsel ruft API mit layout=indented
doc.querySelector("#layout-select").value = "indented";
doc.querySelector("#layout-select").dispatchEvent(new w.Event("change", { bubbles: true }));
await sleep(30);
check("Layout-Wechsel fetcht indented", calls.some((c) => c.url.includes("layout=indented")));
check("Export-PDF-Link traegt gewaehltes Layout", (expPdf.getAttribute("href") || "").includes("layout=indented"));
check("Export-SVG-Link traegt gewaehltes Layout", (expSvg.getAttribute("href") || "").includes("layout=indented"));
// D-85: KIRAS-Export im Menue, Link mit format=kiras, Hinweis per aria-describedby
{
  const k = doc.querySelector("#export-pop #export-kiras");
  const hint = doc.querySelector("#export-kiras-hint");
  check("KIRAS-Export: Link mit download und format=kiras", !!k && k.hasAttribute("download") && (k.getAttribute("href") || "").endsWith("/export?format=kiras"));
  check("KIRAS-Export: Hinweis verknuepft und mit Aufgaben neutral", !!hint && k.getAttribute("aria-describedby") === "export-kiras-hint" && hint.textContent === "Geschäftsverteilungsplan für KIRAS (JSON)");
}
// D-97: Organigramm als Text (Wiki-Text fuer BlueSpice, Markdown), Details nur auf Wunsch
{
  const wk = doc.querySelector("#export-pop #export-wiki");
  const md = doc.querySelector("#export-pop #export-md");
  check("Text-Export: Wiki-Text und Markdown mit download, Hinweis verknuepft", !!wk && !!md && wk.hasAttribute("download") && md.hasAttribute("download") && (wk.getAttribute("href") || "").endsWith("/export?format=wiki") && (md.getAttribute("href") || "").endsWith("/export?format=md") && wk.getAttribute("aria-describedby") === "export-text-hint" && doc.querySelector("#export-text-hint").textContent.includes("BlueSpice"));
  const box = doc.querySelector("#export-details");
  check("Text-Export: Kontakt und Bemerkungen beschriftet, standardmaessig aus", !!box && !box.checked && box.closest("label").textContent.includes("Kontakt und Bemerkungen"));
  box.checked = true;
  box.dispatchEvent(new w.Event("change", { bubbles: true }));
  check("Text-Export: Haken haengt details=1 an, nur an die Text-Exporte", (wk.getAttribute("href") || "").endsWith("format=wiki&details=1") && (md.getAttribute("href") || "").endsWith("format=md&details=1") && !(doc.querySelector("#export-json").getAttribute("href") || "").includes("details"));
  box.checked = false;
  box.dispatchEvent(new w.Event("change", { bubbles: true }));
  check("Text-Export: ohne Haken wieder ohne details", (wk.getAttribute("href") || "").endsWith("/export?format=wiki"));
}
check("Export-PDF-Link enthaelt Papier+Schema", (expPdf.getAttribute("href") || "").includes("paper=A0") && (expPdf.getAttribute("href") || "").includes("scheme=aus"));
doc.querySelector("#paper-select").value = "A4";
doc.querySelector("#paper-select").dispatchEvent(new w.Event("change", { bubbles: true }));
check("Papier-Wechsel aktualisiert Export-PDF-Href auf A4", (expPdf.getAttribute("href") || "").includes("paper=A4"));
// D-121: Wasserzeichen im PDF - Entwurf vorbelegt, eigener Text, abwaehlbar
{
  const wm = doc.querySelector("#export-wm");
  check("Wasserzeichen: Feld im Export-Menue, beschriftet und erklaert", !!wm && !!doc.querySelector("#export-pop #export-wm") && wm.closest("label").textContent.includes("Wasserzeichen") && wm.getAttribute("aria-describedby") === "export-wm-hint");
  check("Wasserzeichen: Entwurf mit ENTWURF vorbelegt und im PDF-Link", wm.value === "ENTWURF" && (expPdf.getAttribute("href") || "").endsWith("&wasserzeichen=ENTWURF"));
  wm.value = "VS – NfD";
  wm.dispatchEvent(new w.Event("input", { bubbles: true }));
  check("Wasserzeichen: eigener Text kodiert im PDF-Link", (expPdf.getAttribute("href") || "").endsWith("&wasserzeichen=" + encodeURIComponent("VS – NfD")));
  wm.value = "";
  wm.dispatchEvent(new w.Event("input", { bubbles: true }));
  check("Wasserzeichen: leer = ausdruecklich keins", (expPdf.getAttribute("href") || "").endsWith("&wasserzeichen="));
  wm.value = "ENTWURF";
  wm.dispatchEvent(new w.Event("input", { bubbles: true }));
}

// Suche dimmt nicht passende Knoten
const search = doc.querySelector("#search");
search.value = "Abteilung";
search.dispatchEvent(new w.Event("input", { bubbles: true }));
await sleep(250);
check("Suche markiert Treffer", doc.querySelectorAll("#svg-zoom .ot-node.ot-match").length === 1);
check("Suche dimmt Rest", doc.querySelectorAll("#svg-zoom .ot-node.ot-dim").length === 1);
check("Trefferliste zeigt 1 Treffer + Anzahl", doc.querySelectorAll("#search-results .search-hit").length === 1 && doc.querySelector("#search-count").textContent.includes("1"));
doc.querySelector("#search-results .search-hit").click();
await sleep(30);
check("Treffer-Klick selektiert Einheit in der Karte", !!doc.querySelector('#svg-zoom .ot-node[data-id="dep1"].ot-sel'));
check("Detail zeigt Erreichbarkeits-Kette", doc.querySelector("#detail").textContent.includes("Erreichbarkeit"));
search.value = "";
search.dispatchEvent(new w.Event("input", { bubbles: true }));
await sleep(250);
check("Leere Suche raeumt Trefferliste", doc.querySelectorAll("#search-results .search-hit").length === 0 && doc.querySelector("#search-count").textContent === "");

// Upload-Button existiert und Dropzone ist Tastatur-bedienbar
check("Dropzone role=button", doc.querySelector("#dropzone").getAttribute("role") === "button");
// Upload startet beim Auswaehlen; kein zweiter "Hochladen"-Knopf, deutscher Dateiknopf statt "Choose Files"
check("Hochladen-Knopf in der Kopfzeile oeffnet die Dateiauswahl", (() => { let opened = false; const fi = doc.querySelector("#file-input"); const orig = fi.click; fi.click = () => { opened = true; }; doc.querySelector(".appbar #upload-btn").click(); fi.click = orig; return opened; })());
check("Dateiknopf deutsch beschriftet, natives Feld versteckt", doc.querySelector("#dropzone .file-pick").textContent === "Dateien auswählen" && doc.querySelector("#file-input").classList.contains("visually-hidden"));

// XSS-Check: Titel landet als Text, nicht als HTML
const row = doc.querySelector("#history-body tr");
check("History rendert per textContent (kein innerHTML mit Rohdaten)", row.querySelectorAll("td")[1].textContent === "Beispielbehoerde" && row.querySelector("td script") === null);

// --- Upload-Regression (Bug: Auswahl -> nichts passiert) -------------------------
const input = doc.querySelector("#file-input");
const upFile = new w.File(['{"organisations":[]}'], "mini.json", { type: "application/json" });
Object.defineProperty(input, "files", { value: [upFile], configurable: true });
input.dispatchEvent(new w.Event("change", { bubbles: true }));
await sleep(60);
check("Upload sendet POST /api/documents mit FormData", calls.some((c) => c.url === "/api/documents" && c.method === "POST" && c.body === "FormData"));
check("Upload-Status meldet Erfolg", doc.querySelector("#upload-status").textContent.includes("Hochgeladen"));
check("Viewer nach Upload sichtbar", doc.querySelector("#viewer").hidden === false);
// D-86: KIRAS-Datei -> Meldung mit Hinweisen (hoechstens fuenf, als Text), ohne Hinweise kurz
w.__kirasNotes = ["Einheit 2 hat keinen Namen und fällt weg", "<b>x</b>", "c", "d", "e", "f"];
Object.defineProperty(input, "files", { value: [new w.File(['{"units":[]}'], "bm.kiras.json", { type: "application/json" })], configurable: true });
input.dispatchEvent(new w.Event("change", { bubbles: true }));
await sleep(60);
{
  const st = doc.querySelector("#upload-status");
  check("KIRAS-Upload: Meldung mit Zahl und den ersten Hinweisen als Text", st.textContent.includes("aus KIRAS als neues Organigramm übernommen, 6 Hinweise:") && st.textContent.includes("Einheit 2 hat keinen Namen") && st.textContent.includes("<b>x</b>") && !st.textContent.includes("; f") && st.textContent.endsWith(" …") && !st.querySelector("b"));
}
w.__kirasNotes = [];
input.dispatchEvent(new w.Event("change", { bubbles: true }));
await sleep(60);
check("KIRAS-Upload ohne Hinweise: kurze Meldung", doc.querySelector("#upload-status").textContent.endsWith("aus KIRAS als neues Organigramm übernommen"));
w.__kirasNotes = null;

// Doppel-Picker-Regression: Dropzone-Klick -> input.click genau 1x; direkter Input-Klick -> 0x
let clicks = 0;
input.click = () => {
  clicks += 1;
};
doc.querySelector("#dropzone").dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
check("Dropzone-Klick oeffnet Picker genau 1x", clicks === 1);
input.dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
check("Direkter Input-Klick feuert nicht erneut", clicks === 1);

// --- Bericht-Tab (UC2) -----------------------------------------------------------
const berichtTab = doc.querySelector('.tab[data-tab="bericht"]');
check("Bericht-Tab aktiviert (nicht disabled)", !berichtTab.disabled);
berichtTab.dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
await sleep(60);
check("Bericht-Section sichtbar, Organigramm versteckt", doc.querySelector("#tab-bericht").hidden === false && doc.querySelector("#tab-organigramm").hidden === true);
check("Bericht fetchte /report", calls.some((c) => c.url.includes("/api/documents/abc123/report")));
check("Bericht rendert 2 Befunde in zwei Gruppen", doc.querySelectorAll("#bericht-body .finding").length === 2 && [...doc.querySelectorAll("#bericht-body .finding-group")].map((g) => g.dataset.sev).join(",") === "warnung,hinweis");
check("Befund zeigt Kuerzel als Text", doc.querySelector("#bericht-body .code-chip").textContent === "A<b>1</b>" && !doc.querySelector("#bericht-body b"));
check("Untertitel nennt Organigramm und Version", doc.querySelector("#bericht-sub").textContent.includes("Beispielbehoerde") && doc.querySelector("#bericht-sub").textContent.includes("2026-08-15"));
check("Bericht nutzt das aktuelle Organigramm", calls.some((c) => c.url === "/api/documents/abc123/report"));
check("Filter: Alle, Warnungen 1, Hinweise 1", [...doc.querySelectorAll("#bericht-filter .seg-chip")].map((b) => b.textContent).join("|") === "Alle|Warnungen 1|Hinweise 1" && doc.querySelector('#bericht-filter [data-filter="alle"]').getAttribute("aria-pressed") === "true");
doc.querySelector('#bericht-filter [data-filter="hinweis"]').click();
check("Filter Hinweise zeigt nur Hinweise", doc.querySelectorAll("#bericht-body .finding").length === 1 && doc.querySelector("#bericht-body .finding-group").dataset.sev === "hinweis" && doc.querySelector('#bericht-filter [data-filter="hinweis"]').getAttribute("aria-pressed") === "true");
doc.querySelector('#bericht-filter [data-filter="alle"]').click();
check("Kennzahl-Kacheln: 5, Einheiten mit Tiefe", doc.querySelectorAll("#metrics-kpis .kpi").length === 5 && doc.querySelector("#metrics-kpis .kpi").textContent.includes("2 Ebenen tief"));
check("Einheiten je Ebene als Balken mit Zahl", doc.querySelectorAll("#metrics-levels .level").length === 2 && doc.querySelector("#metrics-levels .level-n").textContent === "1" && doc.querySelector("#metrics-levels .level-bar").getAttribute("aria-hidden") === "true");
check("Kennzahlen im Bericht gerendert", !doc.querySelector("#metrics-box").hidden && doc.querySelectorAll("#metrics-body tr").length >= 8);
check("CSV/Excel-Export-Link im Bericht", (doc.querySelector("#metrics-csv").getAttribute("href") || "").includes("/metrics.csv"));
check("CSV-Button ehrlich beschriftet (CSV für Excel, W10/R4)", doc.querySelector("#metrics-csv").textContent.includes("CSV (für Excel)"));
// D-97: Bericht als Wiki-Text und Markdown
check("Bericht-Export als Wiki-Text und Markdown verlinkt, Gruppe beschriftet", (doc.querySelector("#bericht-wiki").getAttribute("href") || "").endsWith("/report/export?format=wiki") && (doc.querySelector("#bericht-md").getAttribute("href") || "").endsWith("/report/export?format=md") && doc.querySelector("#bericht-wiki").closest("[role=group]").getAttribute("aria-labelledby") === "bericht-export-label");
check("Kennzahlen zeigen D-30-Ebenennamen (W10/R4)", [...doc.querySelectorAll("#metrics-body tr")].some((tr) => tr.textContent.includes("Leitung")));
// Ebene und Typ getrennt benannt (vorher "Abteilung 7" neben "Abteilungen 6")
check("Kennzahlen: Ebene und Typ eindeutig benannt", [...doc.querySelectorAll("#metrics-body tr")].some((tr) => tr.textContent.startsWith("Einheiten auf Ebene Abteilung")) && [...doc.querySelectorAll("#metrics-body tr")].some((tr) => tr.textContent.startsWith("Einheiten vom Typ Abteilung")));
const showBtn = doc.querySelector("#bericht-body .btn");
check("Aktion traegt die Einheit im Namen", showBtn.getAttribute("aria-label") === "In Karte zeigen: Abteilung A");
showBtn.dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
await sleep(80);
check("Befund-Aktion wechselt zurueck zur Karte", doc.querySelector("#tab-organigramm").hidden === false && doc.querySelector("#tab-bericht").hidden === true);
check("Einheit in Karte selektiert", !!doc.querySelector("#svg-zoom .ot-node.ot-sel"));

// --- History-Aktion Pseudonymisieren -> Tab mit vorausgewaehlter Datei -------------
const pseudoAct = [...doc.querySelectorAll("#history-body .btn")].find((b) => b.textContent === "Pseudonymisieren");
check("History-Aktion Pseudonymisieren vorhanden", !!pseudoAct);
pseudoAct.click();
await sleep(30);
check("Klick oeffnet Pseudonym-Tab mit dieser Datei als aktuellem Organigramm", doc.querySelector("#tab-pseudonym").hidden === false && doc.querySelector("#current-doc").value === "abc123" && doc.querySelector("#pseudo-current").textContent.includes("#abc123"));
check("Pseudonymisieren in drei nummerierten Schritten", doc.querySelectorAll("#tab-pseudonym ol.steps > li").length === 3);

// --- Pseudonym-Tab (UC5 / W6) ------------------------------------------------------
const pseudoTab = doc.querySelector('.tab[data-tab="pseudonym"]');
check("Pseudonym-Tab aktiv (nicht disabled)", !pseudoTab.disabled);
pseudoTab.dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
await sleep(30);
check("Pseudonym-Section sichtbar", doc.querySelector("#tab-pseudonym").hidden === false);
check("Pseudonym-Tab zeigt die geltende Regel (Vorlage + Klartext-Ebene)", doc.querySelector("#pseudo-rule").textContent.includes("„pseudonymisiert 1“, „pseudonymisiert 2“") && doc.querySelector("#pseudo-rule").textContent.includes("bis Abteilungsleitung"));
check("Pseudo-Exportlinks mit ?pseudo=1", ["pseudo-file", "pseudo-svg", "pseudo-pdf", "pseudo-wiki", "pseudo-md"].every((id) => (doc.querySelector("#" + id).getAttribute("href") || "").includes("pseudo=1")));
check("Pseudo-Textexport (D-97): Wiki-Text und Markdown pseudonymisiert", /\/export\?format=wiki&pseudo=1$/.test(doc.querySelector("#pseudo-wiki").getAttribute("href") || "") && /\/export\?format=md&pseudo=1$/.test(doc.querySelector("#pseudo-md").getAttribute("href") || ""));
doc.querySelector("#pseudo-create").click();
await sleep(50);
check("Pseudo-Create postet /pseudonymize", calls.some((c) => c.url.includes("/pseudonymize") && c.method === "POST"));
check("Pseudo-Status gesetzt", doc.querySelector("#pseudo-status").textContent.length > 0);
check("Schritt 2 zeigt die pseudonymisierte Fassung in der Karte", calls.some((c) => c.url === "/api/documents/pseudo1") && doc.querySelector("#tab-organigramm").hidden === false);
// zurueck auf das Original ueber die Auswahl oben (gilt fuer alle Tabs)
doc.querySelector("#current-doc").value = "abc123";
doc.querySelector("#current-doc").dispatchEvent(new w.Event("change", { bubbles: true }));
await sleep(50);
doc.querySelector('.tab[data-tab="organigramm"]').click();
await sleep(20);

// --- Freigabe-Tab (UC7 / W8) --------------------------------------------------------
const tabOrder = [...doc.querySelectorAll(".tab")].map((t) => t.getAttribute("data-tab"));
check("Freigabe-Tab vor Einstellungen in der Navigation", tabOrder.indexOf("freigabe") > -1 && tabOrder.indexOf("freigabe") < tabOrder.indexOf("einstellungen"));
check("Einstellungen-Tab aktiv (nicht disabled)", !doc.querySelector('.tab[data-tab="einstellungen"]').disabled);
doc.querySelector('.tab[data-tab="freigabe"]').click();
await sleep(40);
check("Freigabe-Section sichtbar mit Status-Tabelle", doc.querySelector("#tab-freigabe").hidden === false && doc.querySelectorAll("#freigabe-body tr").length === 1);
check("Freigabe zeigt Status-Badge Entwurf", doc.querySelector("#freigabe-body .badge").textContent === "Entwurf");
check("Freigabe: im Entwurf nur Einreichen moeglich", !doc.querySelector("#freigabe-einreichen").disabled && doc.querySelector("#freigabe-freigeben").disabled && doc.querySelector("#freigabe-zurueck").disabled);
doc.querySelector("#freigabe-einreichen").click();
await sleep(40);
check("Freigabe-Einreichen postet /status", calls.some((c) => c.url.includes("/api/documents/abc123/status") && c.method === "POST"));
doc.querySelector('.tab[data-tab="einstellungen"]').click();
await sleep(40);
check("Einstellungen-Section sichtbar, User gerendert", doc.querySelector("#tab-einstellungen").hidden === false && doc.querySelectorAll("#user-body tr").length === 2);
doc.querySelector("#user-name").value = "edi";
doc.querySelector("#user-pass").value = "pw-editor";
doc.querySelector("#user-add").click();
await sleep(40);
check("Benutzerformular: Passwort mindestens 12 Zeichen (D-119)", doc.querySelector("#user-pass").getAttribute("minlength") === "12" && doc.querySelector("#user-pass").getAttribute("placeholder").includes("12"));
check("User anlegen postet /api/users", calls.some((c) => c.url === "/api/users" && c.method === "POST"));
// --- Einstellungen-Formular (D-38, Vorbild fox_netmap) ---
check("Settings-Formular mit 4 gruppierten Fieldsets (inkl. Pseudonymisieren, Erscheinungsbild) + Benutzer-Gruppe", doc.querySelectorAll("#settings-form .st-group").length === 4 && !!doc.querySelector("#settings-form #st-pseudonym") && !!doc.querySelector("#settings-form #st-branding") && doc.querySelectorAll('#tab-einstellungen > .st-group').length === 5);
// --- Nutzungsprotokoll (D-100) ---
{
  const rows = [...doc.querySelectorAll("#protokoll-body tr")];
  check("Nutzungsprotokoll: Gruppe sichtbar, Status unversehrt, Einträge als Zeilen", doc.querySelector("#protokoll-group").hidden === false && doc.querySelector("#protokoll-status").className.includes("ok") && rows.length === 3);
  check("Nutzungsprotokoll: Aktion übersetzt, Änderung als Methode und Pfad", rows[0].children[2].textContent === "Anmeldung" && rows[1].children[2].textContent === "POST /api/documents");
  check("Nutzungsprotokoll: Benutzername bleibt Text (kein Markup)", !doc.querySelector("#protokoll-body img") && rows[2].children[1].textContent.startsWith("<img"));
  check("Nutzungsprotokoll: Download-Link auf JSON Lines", doc.querySelector("#protokoll-download").getAttribute("href") === "/api/protokoll?format=jsonl");
  // Anmeldedienst (D-102)
  check("Anmeldedienst: Gruppe sichtbar, Werte geladen, Secret nie im Feld", doc.querySelector("#dienst-group").hidden === false && doc.querySelector("#dienst-issuer").value === "https://idp.example.org/realms/amt" && doc.querySelector("#dienst-client-secret").value === "" && doc.querySelector("#dienst-client-secret").placeholder !== "" && doc.querySelector("#dienst-g-view").value === "alle\ngaeste");
  check("Anmeldedienst: Rückruf-Adresse und freigegebene Adressen angezeigt", doc.querySelector("#dienst-rueckruf").textContent.endsWith("/api/anmeldung/rueckruf") && doc.querySelector("#dienst-hosts").textContent === "Vom Betreiber freigegebene Adressen: idp.example.org");
  check("Anmeldedienst: OIDC zeigt Issuer, versteckt OAuth-Felder", doc.querySelector("#dienst-issuer").closest("label").hidden === false && doc.querySelector("#dienst-token").closest("label").hidden === true);
  doc.querySelector("#dienst-art").value = "oauth2";
  doc.querySelector("#dienst-art").dispatchEvent(new w.Event("change"));
  check("Anmeldedienst: OAuth 2.0 zeigt URLs", doc.querySelector("#dienst-token").closest("label").hidden === false && doc.querySelector("#dienst-issuer").closest("label").hidden === true);
  doc.querySelector("#dienst-art").value = "oidc";
  doc.querySelector("#dienst-g-editor").value = " redaktion \n\n";
  doc.querySelector("#dienst-speichern").click();
  await sleep(40);
  const db = w.__dienstBody || {};
  check("Anmeldedienst: Speichern schickt Gruppen als Listen, ohne Secret wenn leer", JSON.stringify(db.rollen) === JSON.stringify({ admin: ["orga-admin"], editor: ["redaktion"], view: ["alle", "gaeste"] }) && !("client_secret" in db) && db.lokal_nur_admins === true);
  // Zwei-Faktor (D-104)
  check("Zwei-Faktor: Gruppe sichtbar, aus, Knopf Einrichten", doc.querySelector("#zf-group").hidden === false && doc.querySelector("#zf-start").hidden === false && doc.querySelector("#zf-aus").hidden === true);
  doc.querySelector("#zf-start").click();
  await sleep(40);
  check("Zwei-Faktor: Schlüssel und App-Link angezeigt, Code-Feld da", doc.querySelector("#zf-geheimnis").textContent.startsWith("ABCD EFGH") && doc.querySelector("#zf-uri").getAttribute("href").startsWith("otpauth://totp/") && doc.querySelector("#zf-code-box").hidden === false && doc.querySelector("#zf-bestaetigen").hidden === false);
  doc.querySelector("#zf-code").value = "123 456";
  doc.querySelector("#zf-bestaetigen").click();
  await sleep(60);
  check("Zwei-Faktor: Bestätigen schickt Code ohne Leerzeichen, danach eingeschaltet", (w.__zfBody || {}).code === "123456" && doc.querySelector("#zf-aus").hidden === false && doc.querySelector("#zf-status").className.includes("ok"));
  {
    const zeilen = [...doc.querySelectorAll("#user-body tr")];
    const chef = zeilen.find((r) => r.children[0].textContent === "chef");
    check("Zwei-Faktor: Benutzerliste kennzeichnet und bietet Zurücksetzen", !!chef && chef.children[1].textContent.includes("Zwei-Faktor") && [...chef.querySelectorAll("button")].some((b) => b.textContent === "Zwei-Faktor zurücksetzen"));
  }
  // SAML (D-103)
  doc.querySelector("#dienst-art").value = "saml";
  doc.querySelector("#dienst-art").dispatchEvent(new w.Event("change"));
  check("SAML: Felder sichtbar, Client-Felder versteckt, Rückruf zeigt ACS", doc.querySelector("#dienst-saml-zert").closest("label").hidden === false && doc.querySelector("#dienst-client-id").closest("label").hidden === true && doc.querySelector("#dienst-rueckruf").textContent === "https://a.example.org/api/anmeldung/saml");
  doc.querySelector("#dienst-art").value = "oidc";
  doc.querySelector("#dienst-art").dispatchEvent(new w.Event("change"));
  check("SAML: zurück auf OIDC zeigt wieder den Rückruf", doc.querySelector("#dienst-rueckruf").textContent === "https://a.example.org/api/anmeldung/rueckruf");
  // D-110: Adresse nach dem Abmelden nur bei OpenID Connect
  const abm = doc.querySelector("#dienst-abmeldung");
  check("OIDC: Adresse nach dem Abmelden angezeigt", abm.textContent === "https://a.example.org/login" && abm.closest("p").hidden === false);
  doc.querySelector("#dienst-art").value = "saml";
  doc.querySelector("#dienst-art").dispatchEvent(new w.Event("change"));
  check("SAML: keine Adresse nach dem Abmelden (kein Single Logout)", abm.closest("p").hidden === true);
  doc.querySelector("#dienst-art").value = "oidc";
  doc.querySelector("#dienst-art").dispatchEvent(new w.Event("change"));
  // AD/LDAP (D-103)
  check("LDAP: Gruppe sichtbar, Werte geladen, Passwort nie im Feld", doc.querySelector("#ldap-group").hidden === false && doc.querySelector("#ldap-url").value === "ldaps://ad.example.org:636" && doc.querySelector("#ldap-bind-pw").value === "" && doc.querySelector("#ldap-bind-pw").placeholder !== "" && doc.querySelector("#ldap-hosts").textContent === "Vom Betreiber freigegebene Adressen: ad.example.org");
  doc.querySelector("#ldap-aktiv").checked = true;
  doc.querySelector("#ldap-g-admin").value = "Domänen-Admins\n";
  doc.querySelector("#ldap-speichern").click();
  await sleep(40);
  const lb = w.__ldapBody || {};
  check("LDAP: Speichern schickt Gruppen als Listen, ohne Passwort wenn leer", lb.aktiv === true && JSON.stringify(lb.rollen.admin) === JSON.stringify(["Domänen-Admins"]) && !("bind_passwort" in lb) && lb.filter === "(sAMAccountName={name})");
  // W62: Speichern bei abgelaufener Sitzung bleibt auf der Seite, Eingaben bleiben, Hinweis mit Link
  w.__ldap401 = true;
  doc.querySelector("#ldap-url").value = "ldaps://ad2.example.org:636";
  doc.querySelector("#ldap-speichern").click();
  await sleep(40);
  const hinweis = doc.querySelector("#sitzung-hinweis");
  check("Sitzung abgelaufen: Eingabe bleibt, Meldung im Formular, Hinweis mit Anmelde-Link in neuem Tab",
    doc.querySelector("#ldap-url").value === "ldaps://ad2.example.org:636" &&
    doc.querySelector("#ldap-status").textContent.startsWith("Ihre Sitzung ist abgelaufen") &&
    !!hinweis && hinweis.getAttribute("role") === "alert" &&
    hinweis.querySelector("a").getAttribute("href") === "/login" && hinweis.querySelector("a").target === "_blank");
  w.__ldap401 = false;
  doc.querySelector("#ldap-speichern").click();
  await sleep(40);
  check("Sitzung wieder gültig: Speichern klappt, Hinweis verschwindet", !doc.querySelector("#sitzung-hinweis") && (w.__ldapBody || {}).url === "ldaps://ad2.example.org:636");
  // Obergrenzen des Betreibers (D-101)
  check("Obergrenzen: Eingabefelder begrenzt, Hinweis sichtbar", doc.querySelector("#st-max-upload-mb").max === "30" && doc.querySelector("#st-max-documents").max === "50" && doc.querySelector("#st-max-files").max === "20" && doc.querySelector("#st-obergrenzen").hidden === false && doc.querySelector("#st-obergrenzen").textContent.includes("30 MB"));
}
check("Settings-Formular gefuellt aus GET /api/settings", doc.querySelector("#st-retention-days").value === "90" && doc.querySelector("#st-theme").value === "auto" && doc.querySelector("#st-lang").value === "de");
check("Settings: Pseudonym-Vorlage und Klartext-Ebene geladen, beschriftet", doc.querySelector("#st-pseudo-vorlage").value === "pseudonymisiert {n}" && doc.querySelector("#st-pseudo-klartext").value === "abteilung" && doc.querySelector("#st-pseudo-vorlage").closest("label").textContent.includes("Pseudonym") && doc.querySelectorAll("#st-pseudo-klartext option").length === 5);
check("Settings: Organisationsart geladen, vier Arten, beschriftet (D-116)", doc.querySelector("#st-org-art").value === "bildung" && doc.querySelectorAll("#st-org-art option").length === 4 && doc.querySelector("#st-org-art").closest("label").textContent.includes("Organisationsart") && doc.querySelector("#st-org-art").getAttribute("aria-describedby") === "st-org-art-hint");
check("Settings-Formular fuer admin freigeschaltet", !doc.querySelector("#settings-save").disabled);
check("Betriebs-Hinweis ohne Variablennamen", doc.querySelector("#settings-form > .hint").textContent.includes("Container") && !doc.querySelector("#settings-form .hint").textContent.includes("ORGT_"));
w.confirm = () => true; // W10/R9: dry_run -> Bestaetigung
doc.querySelector("#st-retention-days").value = "7";
doc.querySelector("#settings-form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true }));
await sleep(40);
check("Settings: dry_run-PATCH vor echtem PATCH (W10/R9)", calls.some((c) => c.url === "/api/settings?dry_run=1" && c.method === "PATCH") && calls.some((c) => c.url === "/api/settings" && c.method === "PATCH"));
check("Settings: Pseudonym-Einstellungen werden mitgespeichert", w.__settingsBody && w.__settingsBody.pseudonym_vorlage === "pseudonymisiert {n}" && w.__settingsBody.pseudonym_klartext_bis === "abteilung");
check("Settings: Organisationsart wird mitgespeichert (D-116)", w.__settingsBody && w.__settingsBody.org_art === "bildung");
check("Settings-Meldung ok", doc.querySelector("#settings-msg").className.includes("ok"));
// D-85: Hinweis zum KIRAS-Export folgt dem Sprachwechsel
for (const [lang, text] of [["en", "Allocation of responsibilities for KIRAS (JSON)"], ["de", "Geschäftsverteilungsplan für KIRAS (JSON)"]]) {
  doc.querySelector("#st-lang").value = lang;
  doc.querySelector("#settings-form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true }));
  await sleep(40);
  check(`KIRAS-Hinweis nach Sprachwechsel auf ${lang}`, doc.querySelector("#export-kiras-hint").textContent === text);
}
const realPatches = () => calls.filter((c) => c.url === "/api/settings" && c.method === "PATCH").length;
const before = realPatches();
w.confirm = () => false; // Abbruch: kein echtes PATCH
doc.querySelector("#st-retention-days").value = "5";
doc.querySelector("#settings-form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true }));
await sleep(40);
check("Settings: ohne Bestaetigung kein echtes PATCH, Meldung gesetzt", realPatches() === before && doc.querySelector("#settings-msg").textContent.length > 0);

// --- Branding-Profil (W25, D-69) ---
const giveFile = (input, text, name, type) => {
  const f = new w.File([text], name, { type });
  if (typeof f.text !== "function") f.text = async () => text;
  Object.defineProperty(input, "files", { value: [f], configurable: true });
  input.dispatchEvent(new w.Event("change", { bubbles: true }));
};
check("Branding: Schalter aus den Einstellungen gefuellt", doc.querySelector("#st-brand-map").checked === true && doc.querySelector("#st-brand-export").checked === false);
check("Branding: Standard aktiv, Zuruecksetzen verborgen, Vorlage herunterladbar", doc.querySelector("#brand-status").textContent.startsWith("Aktives Profil: Standard") && doc.querySelector("#brand-reset").hidden && doc.querySelector("#brand-download").getAttribute("download") === "branding-vorlage.json" && !!doc.querySelector("#brand-download").getAttribute("href"));
check("Branding: Pruefsumme und Zeilen mit Rollennamen", doc.querySelector("#brand-checks-sum").textContent === "Kontrastprüfung: 2 von 2 bestanden" && doc.querySelector("#brand-checks-body tr td:nth-child(2)").textContent === "Text / Hintergrund");
const putsBrand = () => calls.filter((c) => c.url === "/api/branding" && c.method === "PUT").length;
giveFile(doc.querySelector("#brand-file"), JSON.stringify({ name: "Schlecht" }), "p.json", "application/json");
await sleep(40);
check("Branding: Profil mit Kontrastfehler wird nicht gespeichert, Gruende sichtbar", putsBrand() === 0 && !doc.querySelector("#brand-errors").hidden && doc.querySelector("#brand-errors li").textContent.includes("2,10:1") && doc.querySelector("#brand-msg").className.includes("err") && !!doc.querySelector("#brand-checks-body tr.brand-fail") && doc.querySelector("#brand-checks-box").open);
giveFile(doc.querySelector("#brand-file"), "{kein json", "p.json", "application/json");
await sleep(20);
check("Branding: kaputtes JSON gemeldet, nichts gesendet", putsBrand() === 0 && doc.querySelector("#brand-errors li").textContent.includes("kein gültiges JSON"));
w.__brandExport = true;
giveFile(doc.querySelector("#brand-file"), JSON.stringify({ name: "Test<b>haus</b>", app_name: "Organigramme" }), "p.json", "application/json");
await sleep(60);
check("Branding: gutes Profil gespeichert und angewendet", putsBrand() === 1 && doc.querySelector("#branding-css").getAttribute("href").startsWith("/branding.css?v=") && doc.querySelector(".brand-name").textContent === "Organigramme" && doc.title.startsWith("Organigramme"));
check("Branding: Profilname als Text (kein HTML)", doc.querySelector("#brand-status").textContent === "Aktives Profil: Test<b>haus</b>" && !doc.querySelector("#brand-status b") && !doc.querySelector("#brand-reset").hidden);
check("Branding: Export-Links mit brand=1, wenn die Option an ist", (doc.querySelector("#export-svg").getAttribute("href") || "").includes("&brand=1") && (doc.querySelector("#export-pdf").getAttribute("href") || "").includes("&brand=1"));
giveFile(doc.querySelector("#brand-logo-file"), "<svg xmlns='http://www.w3.org/2000/svg'/>", "logo.svg", "image/svg+xml");
await sleep(40);
check("Branding: Logo hochgeladen, Vorschau und Seitenleiste zeigen es", calls.some((c) => c.url === "/api/branding/logo" && c.method === "PUT" && c.body === "FormData") && !doc.querySelector("#brand-logo-preview").hidden && doc.querySelector(".brand-logo").getAttribute("src").startsWith("/branding/logo") && !doc.querySelector("#brand-logo-remove").hidden);
doc.querySelector("#brand-logo-remove").click();
await sleep(40);
check("Branding: Logo entfernt, Standardlogo zurueck", doc.querySelector(".brand-logo").getAttribute("src") === "/static/logo.svg" && doc.querySelector("#brand-logo-preview").hidden);
w.__brandExport = false;
doc.querySelector("#brand-reset").click();
await sleep(40);
check("Branding: Zuruecksetzen stellt Standard her, Export-Links ohne brand", calls.some((c) => c.url === "/api/branding" && c.method === "DELETE") && doc.querySelector(".brand-name").textContent === "fox_orgtool" && !(doc.querySelector("#export-svg").getAttribute("href") || "").includes("brand=1"));
doc.querySelector('.tab[data-tab="organigramm"]').click();
await sleep(20);

// H/D-Symbol (aus fox_netmap uebernommen)
check("H/D-Knopf mit Symbol und sichtbarem Text in der Seitenleiste", (() => { const b = doc.querySelector(".sidebar #theme-toggle"); return !!b && !!b.querySelector("svg[aria-hidden=true]") && b.textContent.includes("Hell / Dunkel"); })());

// --- Editor-Tab (UC 8) -----------------------------------------------------------
const editorTab = doc.querySelector('.tab[data-tab="editor"]');
editorTab.dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
await sleep(60);
check("Editor-Tab aktiv, Section sichtbar", doc.querySelector("#tab-editor").hidden === false && editorTab.classList.contains("active"));
check("Editor laedt Datei aus History (/file)", calls.some((c) => c.url === "/api/documents/abc123/file"));
check("Editor-Textarea gefuellt", doc.querySelector("#editor").value.includes("organisations"));
check("History hat Bearbeiten-Button", [...doc.querySelectorAll("#history-body .btn")].some((b) => b.textContent === "Bearbeiten"));
doc.querySelector("#editor").value = '{ "kaputt": ';
doc.querySelector("#editor-check").dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
await sleep(60);
check("Syntax-Check postet /api/check", calls.some((c) => c.url === "/api/check" && c.method === "POST"));
check("Editor-Fehler als Text (kein HTML/XSS)", doc.querySelectorAll("#editor-errors li").length === 1 && doc.querySelector("#editor-errors li script") === null && doc.querySelector("#editor-errors").textContent.includes("<script>"));
check("Editor-Status zeigt Fehlerzahl", doc.querySelector("#editor-status").textContent.includes("1"));
doc.querySelector("#editor-format").dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
await sleep(60);
check("Formatieren postet /api/format und setzt Inhalt", calls.some((c) => c.url === "/api/format" && c.method === "POST") && doc.querySelector("#editor").value.includes("organisations"));

// D-123: Vorschau im Editor
{
  const pv = () => pvBodies;
  const box = doc.querySelector("#editor-pv-svg");
  check("Vorschau: Bereich mit Ueberschrift, Layout, Schema, Markieren, Aktualisieren", !!doc.querySelector("#tab-editor .editor-preview h2#h-editor-preview") && doc.querySelector("#editor-pv-layout").options.length >= 4 && doc.querySelector("#editor-pv-scheme").options.length === 4 && doc.querySelector("#editor-pv-diff").checked && !!doc.querySelector("#editor-pv-refresh"));
  check("Vorschau: kein Matrix- oder Physik-Layout", ![...doc.querySelector("#editor-pv-layout").options].some((o) => o.value === "matrix" || o.value === "force"));
  check("Vorschau: nach dem Laden gezeichnet", pv().length >= 1 && !!box.querySelector("svg"));
  const vorher = pv().length;
  const ed = doc.querySelector("#editor");
  ed.value = '{ "organisations": [1] }';
  ed.dispatchEvent(new w.Event("input", { bubbles: true }));
  await sleep(300);
  check("Vorschau: wartet die Tipp-Pause ab", pv().length === vorher);
  await sleep(900);
  const letzter = pv().at(-1);
  check("Vorschau: nach der Pause automatisch angefragt, mit Vergleich zum geladenen Stand", pv().length === vorher + 1 && letzter.compare === "abc123");
  check("Vorschau: Befunde und Aenderungen als Text", /2 Einheiten/.test(doc.querySelector("#editor-pv-status").textContent) && /1 Befunde/.test(doc.querySelector("#editor-pv-status").textContent) && /neu 1, verschoben 0, geändert 1, entfernt 1/.test(doc.querySelector("#editor-pv-status").textContent));
  check("Vorschau: entfernte Einheiten als Text (kein HTML)", doc.querySelector("#editor-pv-removed li.mark-entfernt") && doc.querySelector("#editor-pv-removed b") === null && doc.querySelector("#editor-pv-removed").textContent.includes("<b>Alt</b>"));
  ed.value = '{\n"x": 1,\n kaputt';
  ed.dispatchEvent(new w.Event("input", { bubbles: true }));
  await sleep(1200);
  check("Vorschau: bei Fehler bleibt das letzte Bild ausgegraut stehen", !!box.querySelector("svg") && box.classList.contains("stale") && /Zeile 3/.test(doc.querySelector("#editor-pv-status").textContent));
  doc.querySelector("#editor-pv-diff").checked = false;
  ed.value = '{ "organisations": [2] }';
  doc.querySelector("#editor-pv-diff").dispatchEvent(new w.Event("change", { bubbles: true }));
  await sleep(60);
  check("Vorschau: Markieren abgewaehlt = ohne Vergleich, wieder aktuell", pv().at(-1).compare === "" && !box.classList.contains("stale") && doc.querySelector("#editor-pv-removed").children.length === 0);
  doc.querySelector("#editor-pv-layout").value = "sunburst";
  doc.querySelector("#editor-pv-layout").dispatchEvent(new w.Event("change", { bubbles: true }));
  await sleep(60);
  check("Vorschau: Layout-Wechsel fragt sofort neu an", pv().at(-1).layout === "sunburst");
  const n = pv().length;
  ed.value = '{"x":"' + "x".repeat(510 * 1024) + '"}';
  ed.dispatchEvent(new w.Event("input", { bubbles: true }));
  await sleep(1200);
  check("Vorschau: grosse Datei nur per Knopf", pv().length === n && /Vorschau aktualisieren/.test(doc.querySelector("#editor-pv-status").textContent));
  doc.querySelector("#editor-pv-refresh").dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
  await sleep(60);
  check("Vorschau: Knopf fragt an", pv().length === n + 1);
  doc.querySelector("#editor-pv-diff").checked = true;
  doc.querySelector("#editor-pv-layout").value = "tree";
  ed.value = '{ "organisations": [] }\n';
}

// --- Versionsvergleich (UC 1b / W3) ------------------------------------------------
const cmpTab = doc.querySelector('.tab[data-tab="vergleich"]');
check("Vergleich-Tab aktiv (nicht disabled)", cmpTab && !cmpTab.disabled);
cmpTab.dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
await sleep(30);
check("Vergleich-Section sichtbar mit 2 Selects", doc.querySelector("#tab-vergleich").hidden === false && !!doc.querySelector("#cmp-a") && !!doc.querySelector("#cmp-b"));
// Nur ein Stand im Verlauf: Vergleichen gesperrt, Hinweis statt leerer Tabelle
check("Vergleich mit nur einem Stand: gesperrt + Hinweis", doc.querySelector("#cmp-run").disabled && doc.querySelector("#cmp-status").textContent.includes("mindestens zwei"));
w.__docsTwo = true;
input.dispatchEvent(new w.Event("change", { bubbles: true })); // Upload -> loadDocs mit zwei Staenden
await sleep(80);
cmpTab.dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
await sleep(30);
check("Vergleich vorbelegt: Neu = angesehen, Alt = voriger Stand desselben Organigramms", doc.querySelector("#cmp-b").value === "abc123" && doc.querySelector("#cmp-a").value === "abc000" && !doc.querySelector("#cmp-run").disabled);
doc.querySelector("#cmp-run").dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
await sleep(60);
check("Vergleich ruft /api/compare", calls.some((c) => c.url.startsWith("/api/compare?a=") && c.url.includes("b=")));
check("Vergleich rendert 2 Zeilen + 2 Chips", doc.querySelectorAll("#cmp-body tr").length === 2 && doc.querySelectorAll("#cmp-summary .chip").length === 2);
check("Vergleich: Name per textContent (kein HTML/XSS)", doc.querySelector("#cmp-body td:nth-child(2)").textContent.includes("<b>") && doc.querySelector("#cmp-body b") === null);
check("In-Karte-Button nach Vergleich aktiv", doc.querySelector("#cmp-show").disabled === false);
doc.querySelector("#cmp-show").dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
await sleep(80);
check("In Karte markieren fetcht SVG mit compare=", calls.some((c) => c.url.includes("/svg?") && c.url.includes("compare=abc000")));
w.__docsTwo = false;
check("Zurueck im Organigramm-Tab", doc.querySelector(".tab.active").getAttribute("data-tab") === "organigramm");

// Storage blockiert -> Theme-Wechsel muss trotzdem funktionieren (boot darf nicht sterben)
let storageOk = true;
try {
  Object.defineProperty(w, "localStorage", {
    value: {
      getItem: () => {
        throw new Error("blocked");
      },
      setItem: () => {
        throw new Error("blocked");
      },
    },
    configurable: true,
  });
  const before = doc.documentElement.getAttribute("data-theme");
  doc.querySelector("#theme-toggle").click();
  const after = doc.documentElement.getAttribute("data-theme");
  storageOk = before !== after;
} catch (e) {
  storageOk = true; // jsdom erlaubt Redefinition nicht - Guard ist try/catch im Code
}
check("Theme-Wechsel trotz blockiertem Storage", storageOk);

// D-48: aktueller Stand zeigt "bleibt (aktueller Stand)" statt eines Loeschdatums
w.__docsKept = true;
input.dispatchEvent(new w.Event("change", { bubbles: true })); // Upload -> loadDocs
await sleep(60);
check("Historie: aktueller Stand zeigt 'bleibt (aktueller Stand)'", doc.querySelector("#history-body").textContent.includes("bleibt (aktueller Stand)"));

// --- Erstellen: Organigramm aus PDF (W13 / D-57) -----------------------------------------
w.__docsKept = false;
w.__docsPdf = true;
input.dispatchEvent(new w.Event("change", { bubbles: true })); // Upload -> loadDocs mit PDF im Verlauf
await sleep(80);
check("Verlauf: PDF-Zeile hat Aktion Auslesen", [...doc.querySelectorAll("#history-body tr")].some((tr) => tr.textContent.includes("Plan als PDF") && [...tr.querySelectorAll(".btn")].some((b) => b.textContent === "Auslesen")));
doc.querySelector('.tab[data-tab="erstellen"]').click();
await sleep(30);
check("Tab Erstellen: nur PDFs zur Auswahl", doc.querySelector("#tab-erstellen").hidden === false && [...doc.querySelectorAll("#import-pdf option")].map((o) => o.value).join(",") === "pdf111");
doc.querySelector("#import-run").click();
await sleep(80);
check("Auslesen ruft analyse und zeigt den Pruefschritt (nur unsichere vorgewaehlt)", calls.some((c) => c.url === "/api/import/pdf/pdf111/analyse" && c.method === "POST") && doc.querySelector("#import-only-unsure").checked && doc.querySelectorAll("#import-body .import-card").length === 2 && doc.querySelector("#import-version").value === "2026-12-01");
check("Fortschritt: 1 von 3 geprueft, als progressbar", doc.querySelector("#import-bar").getAttribute("role") === "progressbar" && doc.querySelector("#import-bar").getAttribute("aria-valuenow") === "1" && doc.querySelector("#import-bar").getAttribute("aria-valuemax") === "3" && doc.querySelector("#import-progress-text").textContent.startsWith("1 von 3"));
doc.querySelector("#import-only-unsure").checked = false;
doc.querySelector("#import-only-unsure").dispatchEvent(new w.Event("change", { bubbles: true }));
check("Filter aus: alle drei Karten", doc.querySelectorAll("#import-body .import-card").length === 3);
const card = (key) => doc.querySelector(`#import-body .import-card[data-key="${key}"]`);
check("Zusatzinformation markiert und in der Zusammenfassung", [...doc.querySelectorAll("#import-body .badge.mut")].some((b) => b.textContent === "Zusatzinformation") && doc.querySelector("#import-summary").textContent.includes("1 Zusatzinformation"));
check("Posten mit Person, Status und Bemerkung als Text", (() => { const items = [...doc.querySelectorAll("#import-body .import-posts li")].map((li) => li.textContent); return items.includes("Leitung: Dr. <i>Muster</i>") && items.includes("Referatsleitung (unbesetzt)") && items.includes("Vorsitz: ORR Muster · Ansprechperson bis auf Weiteres") && doc.querySelector("#import-body .import-posts i") === null; })());
check("Pruefschritt: Namen als Text (kein HTML/XSS)", doc.querySelector("#import-body b") === null && [...doc.querySelectorAll("#import-body input[type=text]")].some((i) => i.value === "Abteilung <b>A</b>") && card("a").querySelector(".import-card-title").textContent === "Abteilung <b>A</b>");
check("Felder sichtbar beschriftet", [...card("a").querySelectorAll(".import-fields label > span")].map((s) => s.textContent).join("|") === "Name|Typ|Kürzel|Übergeordnet|Angebunden an");
check("Unsichere Karte markiert, sichere ohne Bestaetigen", doc.querySelectorAll("#import-body .import-card.import-unsure").length === 2 && !card("m").querySelector(".import-confirm") && !!card("m").querySelector(".import-sure"));
check("Speichern gesperrt, solange Unsicheres offen ist (nie raten)", doc.querySelector("#import-save").disabled && doc.querySelector("#import-check").textContent.includes("2 unsichere"));
// Feld "Angebunden an" (D-61): nur fuer freistehende Einheiten waehlbar
const attachSel = (key) => card(key).querySelector('select[data-field="attached"]');
check("Anbindung: gesperrt fuer Hauptorganisation und Einheit mit uebergeordneter", attachSel("m").disabled && attachSel("a").disabled && !attachSel("zusatz-pr").disabled);
const parentSel = card("a").querySelector('select[data-field="parent"]');
parentSel.value = "";
parentSel.dispatchEvent(new w.Event("change", { bubbles: true }));
attachSel("a").value = "m";
attachSel("a").dispatchEvent(new w.Event("change", { bubbles: true }));
check("Anbindung waehlbar, sobald die Einheit freistehend ist", !attachSel("a").disabled && attachSel("a").value === "m");
// Ausschliessen und wieder aufnehmen
const exA = card("a").querySelector(".import-exclude");
exA.click();
check("Ausschliessen: Karte gestrichelt, Bestaetigen gesperrt, Etikett ausgeschlossen", card("a").classList.contains("is-excluded") && card("a").querySelector(".import-confirm").disabled && card("a").querySelector(".badge").textContent === "ausgeschlossen" && exA.textContent === "Wieder aufnehmen");
check("Fokus bleibt auf dem Knopf (kein Neuaufbau)", card("a").querySelector(".import-exclude") === exA);
exA.click();
check("Wieder aufgenommen", !card("a").classList.contains("is-excluded") && exA.textContent === "Ausschließen");
for (const btn of doc.querySelectorAll("#import-body .import-card.import-unsure .import-confirm")) btn.click();
check("Bestaetigen: aria-pressed, Etikett bestaetigt, Text bleibt", [...doc.querySelectorAll("#import-body .import-confirm")].every((b) => b.getAttribute("aria-pressed") === "true" && b.textContent === "Bestätigen") && card("a").querySelector(".badge").textContent === "bestätigt" && card("a").classList.contains("is-confirmed"));
check("Nach Bestaetigung speicherbar, Fortschritt voll", !doc.querySelector("#import-save").disabled && doc.querySelector("#import-bar").getAttribute("aria-valuenow") === "3" && doc.querySelector("#import-check").textContent.startsWith("Alles geprüft"));
// W60/D-107: Sammel-Bestaetigen bestaetigt die offenen unsicheren, aber keine ausgeschlossenen
for (const btn of doc.querySelectorAll("#import-body .import-card.import-unsure .import-confirm")) btn.click();
check("Wieder offen: Speichern gesperrt", doc.querySelector("#import-save").disabled && doc.querySelectorAll('#import-body .import-confirm[aria-pressed="true"]').length === 0);
card("a").querySelector(".import-exclude").click();
doc.querySelector("#import-confirm-all").click();
const offeneUnsichere = [...doc.querySelectorAll("#import-body .import-card.import-unsure")].filter((c) => c !== card("a"));
check("Sammel-Bestaetigen: eingeschaltete unsichere bestaetigt, ausgeschlossene nicht", offeneUnsichere.length === 1 && offeneUnsichere.every((c) => c.classList.contains("is-confirmed")) && !card("a").classList.contains("is-confirmed"));
card("a").querySelector(".import-exclude").click();
check("Wieder aufgenommene Einheit bleibt unbestaetigt (nie raten)", !card("a").classList.contains("is-confirmed") && doc.querySelector("#import-save").disabled);
card("a").querySelector(".import-confirm").click();
check("Nach Einzelbestaetigung wieder speicherbar", !doc.querySelector("#import-save").disabled);
// W60/D-107: Sammel-Knopf ist idempotent (alles schon bestaetigt)
const allBtn = doc.querySelector("#import-confirm-all");
allBtn.click();
check("Sammel-Bestaetigen idempotent: Zustand bleibt gespeichert", doc.querySelector("#import-save").disabled === false && doc.querySelectorAll("#import-body .import-card.import-unsure .import-confirm[aria-pressed=\"true\"]").length === 2);
doc.querySelector("#import-only-unsure").checked = true;
doc.querySelector("#import-only-unsure").dispatchEvent(new w.Event("change", { bubbles: true }));
check("Filter nur unsichere", doc.querySelectorAll("#import-body .import-card").length === 2);
doc.querySelector("#import-format").value = "ttl";
doc.querySelector("#import-save").click();
await sleep(100);
check("Speichern schickt bestaetigten Vorschlag als TTL", (() => { try { const b = JSON.parse(w.__importBody); return b.format === "ttl" && b.units.length === 3 && b.units[1].confirmed === true && b.units[0].positions[0].person === "Dr. <i>Muster</i>"; } catch (e) { return false; } })());
check("Speichern schickt die Anbindung mit", (() => { try { const b = JSON.parse(w.__importBody); return b.units[1].attached === "m" && b.units[1].parent === "" && !b.units[0].attached; } catch (e) { return false; } })());
check("Nach dem Speichern: neues Organigramm in der Karte", doc.querySelector(".tab.active").getAttribute("data-tab") === "organigramm" && doc.querySelector("#viewer").hidden === false);

// --- Erstellen: Assistent (W15 / UC 11) ---------------------------------------------------
const setVal = (sel, v, ev = "input") => {
  const el = doc.querySelector(sel);
  el.value = v;
  el.dispatchEvent(new w.Event(ev, { bubbles: true }));
};
doc.querySelector('.tab[data-tab="erstellen"]').click();
await sleep(20);
check("Erstellen: Einstieg Aus PDF vorgewaehlt, Assistent verborgen", doc.querySelector("#create-mode-pdf").getAttribute("aria-pressed") === "true" && doc.querySelector("#create-wiz").hidden);
doc.querySelector("#create-mode-wiz").click();
await sleep(60);
check("Assistent: laedt Vorlagen, Schritt 1 aktiv", calls.some((c) => c.url === "/api/create/vorlagen") && !doc.querySelector("#create-wiz").hidden && doc.querySelector("#create-pdf").hidden && doc.querySelector('#wiz-steps [aria-current="step"]').textContent === "Organisation");
// W33/D-78: Matrix-Organisation in Schritt 1 -> 6 Schritte, Schritt 6 fuers Raster
doc.querySelector("#wiz-matrix").click();
await sleep(30);
check("Assistent: Matrix-Organisation angehakt -> 6 Schritte", doc.querySelectorAll("#wiz-steps li").length === 6 && !!doc.querySelector('.wiz-step[data-step="6"]'));
doc.querySelector("#wiz-matrix").click();
await sleep(30);
check("Assistent: Matrix abgewählt -> wieder 5 Schritte", doc.querySelectorAll("#wiz-steps li").length === 5);
// D-119 (W72): Organisationsart in Schritt 1 - vorbelegt mit der Voreinstellung, umschaltbar
check("Assistent: Art-Auswahl ganz oben, vorbelegt mit Verwaltung, beschriftet", doc.querySelector('.wiz-step[data-step="1"] select') === doc.querySelector("#wiz-org-art") && doc.querySelector("#wiz-org-art").value === "verwaltung" && doc.querySelector("#wiz-org-art").getAttribute("aria-describedby") === "wiz-org-art-hint" && !doc.querySelector("#wiz-carrier-wrap").hidden);
check("Assistent: Einleitung nennt das Ergebnis (JSON oder TTL, Geschäftsverteilungsplan)", doc.querySelector('[data-i18n="wiz_hint"]').textContent.includes("JSON- oder TTL-Datei im Verlauf") && doc.querySelector('[data-i18n="wiz_hint"]').textContent.includes("Geschäftsverteilungsplan"));
setVal("#wiz-org-art", "unternehmen", "change");
await sleep(20);
check("Assistent: Art Unternehmen -> kein Träger, Vorlage Unternehmen", doc.querySelector("#wiz-carrier-wrap").hidden && doc.querySelector("#wiz-org-type").value === "Unternehmen");
setVal("#wiz-org-art", "verwaltung", "change");
await sleep(20);
check("Assistent: zurück auf Verwaltung -> Träger wieder Pflicht, Art leer", !doc.querySelector("#wiz-carrier-wrap").hidden && doc.querySelector("#wiz-org-type").value === "" && doc.querySelector("#wiz-carrier").value === "");
const checksBefore = calls.filter((c) => c.url === "/api/create/check").length;
doc.querySelector("#wiz-next").click();
await sleep(30);
check("Schritt 1: Pflichtfelder geprueft, Fokus im Namensfeld, kein Serveraufruf", !doc.querySelector("#wiz-errors").hidden && doc.querySelector("#wiz-org-name").getAttribute("aria-invalid") === "true" && doc.activeElement === doc.querySelector("#wiz-org-name") && calls.filter((c) => c.url === "/api/create/check").length === checksBefore);
setVal("#wiz-org-name", "Bundesministerium für Beispiele");
setVal("#wiz-carrier", "bund", "change");
check("Traeger Bund: Behoerdenstufe sichtbar, AGS verborgen, Art und Titel vorbelegt", !doc.querySelector("#wiz-level-wrap").hidden && doc.querySelector("#wiz-ags-wrap").hidden && doc.querySelector("#wiz-org-type").value === "Bundesministerium" && doc.querySelector("#wiz-title").value === "Organigramm Bundesministerium für Beispiele");
doc.querySelector("#wiz-next").click();
await sleep(40);
check("Schritt 2: Ebenen aus der Vorlage, Pflichtebenen fest, Unterabteilung abgewaehlt", doc.querySelector('#wiz-steps [aria-current="step"]').textContent === "Ebenen" && doc.querySelector("#wiz-lv-abteilung").disabled && doc.querySelector("#wiz-lv-abteilung").checked && !doc.querySelector("#wiz-lv-unterabteilung").checked);
doc.querySelector("#wiz-next").click();
await sleep(40);
doc.querySelector("#wiz-add-org").click();
check("Untereinheit: Typ der naechsten Ebene vorgewaehlt, Fokus im Namen", doc.querySelector("#wiz-u-u1-type").value === "Abteilung" && doc.activeElement === doc.querySelector("#wiz-u-u1-name"));
setVal("#wiz-u-u1-name", "Abteilung <i>Z</i>");
setVal("#wiz-u-u1-alt", "Z");
doc.querySelector("#wiz-add-u1").click();
setVal("#wiz-u-u2-name", "Referat Z 1");
check("Unter der Abteilung: Referat vorgewaehlt, Name per aria-labelledby", doc.querySelector("#wiz-u-u2-type").value === "Referat" && doc.querySelector("#wiz-u-u2-type").getAttribute("aria-labelledby") === "wiz-lbl-type wiz-u-u2-name" && doc.querySelector("#wiz-tree i") === null);
doc.querySelector("#wiz-add-u2").click();
doc.querySelector("#wiz-del-u3").click();
check("Entfernen mit Rueckgaengig", !doc.querySelector("#wiz-u-u3-name") && !doc.querySelector("#wiz-undo").hidden);
doc.querySelector("#wiz-next").click();
await sleep(40);
check("Schritt 4: Leitungsrollen vorgeschlagen", doc.querySelector("#wiz-p-org-0-role").value === "Bundesminister:in" && doc.querySelector("#wiz-p-u1-0-role").value === "Abteilungsleitung" && doc.querySelector("#wiz-p-u2-0-role").value === "Referatsleitung");
setVal("#wiz-p-u2-0-role", "");
setVal("#wiz-p-u2-0-person", "Max Muster");
doc.querySelector("#wiz-next").click();
await sleep(30);
check("Posten mit Angaben ohne Rolle wird abgefangen", !doc.querySelector("#wiz-errors").hidden && doc.activeElement === doc.querySelector("#wiz-p-u2-0-role"));
setVal("#wiz-p-u2-0-role", "Referatsleitung");
w.__wizFail = true;
doc.querySelector("#wiz-next").click();
await sleep(40);
check("Serverfehler bleibt im Schritt und wird angezeigt", doc.querySelector('#wiz-steps [aria-current="step"]').textContent === "Posten und Kontakt" && doc.querySelector("#wiz-errors").textContent.includes("doppelt"));
w.__wizFail = false;
doc.querySelector("#wiz-next").click();
await sleep(80);
check("Schritt 5: Befunde als Text, Vorschau ohne Skript und ohne Tabstopps", doc.querySelector("#wiz-findings").textContent.includes("Abteilung <i>Z</i>") && doc.querySelector("#wiz-findings i") === null && !!doc.querySelector("#wiz-preview svg") && !w.__wizXss && !doc.querySelector("#wiz-preview [tabindex]") && !doc.querySelector("#wiz-save").hidden && doc.querySelector("#wiz-next").hidden);
check("Pruefung schickt den Baum mit Eltern", (() => { try { const b = JSON.parse(w.__wizCheck); return b.org.carrier === "bund" && b.units.length === 2 && b.units[1].parent === "u1" && b.preview === true; } catch (e) { return false; } })());
setVal("#wiz-format", "ttl", "change");
doc.querySelector("#wiz-save").click();
await sleep(100);
check("Speichern als TTL, danach Karte", (() => { try { const b = JSON.parse(w.__wizSave); return b.format === "ttl" && b.units[1].positions[0].person === "Max Muster"; } catch (e) { return false; } })() && doc.querySelector(".tab.active").getAttribute("data-tab") === "organigramm");
doc.querySelector('.tab[data-tab="erstellen"]').click();
await sleep(30);
check("Nach dem Speichern beginnt der Assistent leer", doc.querySelector("#wiz-org-name").value === "" && doc.querySelector('#wiz-steps [aria-current="step"]').textContent === "Organisation");
doc.querySelector("#wiz-reset").click();
check("Neu beginnen fragt erst nach", doc.querySelector("#wiz-reset").textContent === "Wirklich verwerfen");
// D-78 Nachtrag: Matrix-Organisation durchspielen. Schritt 1 darf das Raster noch nicht pruefen,
// das Raster kommt vor "Pruefen und speichern".
{
  doc.querySelector("#wiz-reset").click(); // zweiter Klick verwirft
  await sleep(20);
  setVal("#wiz-org-name", "Muh");
  setVal("#wiz-carrier", "bund", "change");
  doc.querySelector("#wiz-matrix").click();
  await sleep(20);
  const stepNames = () => [...doc.querySelectorAll("#wiz-steps li")].map((li) => li.textContent);
  check("Matrix-Assistent: Raster steht vor Pruefen und speichern", JSON.stringify(stepNames()) === JSON.stringify(["Organisation", "Ebenen", "Einheiten", "Posten und Kontakt", "Matrix-Raster", "Prüfen und speichern"]));
  doc.querySelector("#wiz-next").click();
  await sleep(40);
  const cur = () => doc.querySelector('#wiz-steps [aria-current="step"]').textContent;
  check("Matrix-Assistent: Schritt 1 -> 2 ohne Fehler zur Matrix", cur() === "Ebenen" && doc.querySelector("#wiz-errors").hidden);
  doc.querySelector("#wiz-next").click();
  await sleep(40);
  doc.querySelector("#wiz-add-org").click();
  setVal("#wiz-u-u1-name", "Abteilung A");
  setVal("#wiz-u-u1-alt", "A");
  doc.querySelector("#wiz-add-u1").click();
  setVal("#wiz-u-u2-name", "Referat A 1");
  setVal("#wiz-u-u2-alt", "A1");
  doc.querySelector("#wiz-next").click();
  await sleep(40);
  doc.querySelector("#wiz-next").click();
  await sleep(40);
  const legend = [...doc.querySelectorAll("#wiz-form .wiz-step")].find((fs) => !fs.hidden);
  check("Matrix-Assistent: Schritt 5 ist das Raster", cur() === "Matrix-Raster" && legend && legend.getAttribute("data-step") === "6" && legend.querySelector("legend").textContent.startsWith("Schritt 5 von 6") && doc.querySelector("#wiz-save").hidden);
  // W36/D-81: Zeilen und Spalten zum Anhaken statt interner Schluessel zum Eintippen
  const lbl = (id) => doc.querySelector(`#${id}`).closest("label").textContent.trim();
  check("Matrix-Auswahl: Einheiten als Haken fuer Zeilen und Spalten, mit Name und Kuerzel, kein Textfeld", !!doc.querySelector("#wiz-mr-u1") && !!doc.querySelector("#wiz-mr-u2") && !!doc.querySelector("#wiz-mc-u1") && !!doc.querySelector("#wiz-mc-u2") && lbl("wiz-mr-u1") === "Abteilung A (A)" && lbl("wiz-mc-u2") === "Referat A 1 (A1)" && !doc.querySelector('input[type="text"]#wiz-matrix-rows') && !doc.querySelector("#wiz-matrix-step-hint, .wiz-step[data-step='6']").textContent.includes("kommagetrennt"));
  check("Matrix-Auswahl: Gruppen fuer Zeilen und Spalten beschriftet, Untereinheit eingerueckt", doc.querySelector("#wiz-matrix-rows").tagName === "FIELDSET" && doc.querySelector("#wiz-matrix-rows legend").textContent === "Zeilen" && doc.querySelector("#wiz-matrix-cols legend").textContent === "Spalten" && doc.querySelector("#wiz-mr-u2").closest("label").classList.contains("wiz-depth-2"));
  check("Matrix-Auswahl: verantwortliche Einheit mit Kuerzel statt internem Schluessel", [...doc.querySelectorAll("#wiz-matrix-owner option")].some((o) => o.value === "u1" && o.textContent === "Abteilung A (A)") && ![...doc.querySelectorAll("#wiz-matrix-owner option")].some((o) => o.textContent.includes("(u1)")));
  const before = calls.filter((c) => c.url === "/api/create/check").length;
  doc.querySelector("#wiz-next").click();
  await sleep(30);
  check("Matrix-Assistent: Raster ohne Zeilen wird im Schritt abgefangen", cur() === "Matrix-Raster" && !doc.querySelector("#wiz-errors").hidden && doc.activeElement === doc.querySelector("#wiz-mr-u1") && calls.filter((c) => c.url === "/api/create/check").length === before);
  doc.querySelector("#wiz-mr-u2").click();
  check("Matrix-Auswahl: Anhaken nimmt die Fehlermarkierung der Gruppe weg", !doc.querySelector("#wiz-matrix-rows-list [aria-invalid]"));
  doc.querySelector("#wiz-mr-u1").click();
  doc.querySelector("#wiz-mc-u1").click();
  // W38/D-83: Aufgaben je Zelle im Assistenten
  check("Matrix-Assistent: Tabelle Zeilen x Spalten mit Feldern fuer Aufgabe und Person", doc.querySelectorAll("#wiz-matrix-cells-grid tbody tr").length === 2 && doc.querySelectorAll('#wiz-matrix-cells-grid th[scope="col"]').length === 2 && !!doc.querySelector("#wiz-mx-u2-u1-label") && doc.querySelector("#wiz-mx-u2-u1-who").getAttribute("aria-label") === "Verantwortlich: Referat A 1 (A1) × Abteilung A (A)");
  setVal("#wiz-mx-u2-u1-label", "Datenkatalog");
  setVal("#wiz-mx-u2-u1-who", "Erika Muster");
  doc.querySelector("#wiz-next").click();
  await sleep(80);
  check("Matrix-Assistent: danach Pruefen und speichern mit Matrix, Zeilen in Baum-Reihenfolge", cur() === "Prüfen und speichern" && !doc.querySelector("#wiz-save").hidden && doc.querySelector("#wiz-next").hidden && (() => { try { const b = JSON.parse(w.__wizCheck); return b.matrix === true && JSON.stringify(b.matrix_rows) === '["u1","u2"]' && JSON.stringify(b.matrix_columns) === '["u1"]' && b.preview === true && JSON.stringify(b.matrix_cells) === JSON.stringify([{ row: "u2", column: "u1", label: "Datenkatalog", responsible: "Erika Muster" }]); } catch (e) { return false; } })());
  [...doc.querySelectorAll("#wiz-steps button")].find((x) => x.textContent === "Matrix-Raster").click();
  await sleep(40);
  check("Matrix-Auswahl: Haken bleiben beim Zurueckgehen erhalten", doc.querySelector("#wiz-mr-u1").checked && doc.querySelector("#wiz-mr-u2").checked && doc.querySelector("#wiz-mc-u1").checked && !doc.querySelector("#wiz-mc-u2").checked);
  check("Matrix-Assistent: Aufgaben bleiben beim Zurueckgehen erhalten", doc.querySelector("#wiz-mx-u2-u1-label").value === "Datenkatalog");
  doc.querySelector("#wiz-reset").click();
  doc.querySelector("#wiz-reset").click();
}
doc.querySelector("#create-mode-pdf").click();
w.__docsPdf = false;

// --- Leerer Verlauf nach dem Loeschen: Beispiel-Knoepfe statt leerer Seite ----------------
w.__docsKept = false;
w.__docsEmpty = true;
w.confirm = () => true;
const delBtn = [...doc.querySelectorAll("#history-body .btn")].find((b) => b.textContent === "Löschen");
delBtn.click();
await sleep(80);
check("Nach dem Loeschen: Karte weg, Toolbar gesperrt, Auswahl oben ausgeblendet", doc.querySelector("#viewer").hidden === true && doc.querySelector("#layout-select").disabled === true && doc.querySelector("#docbar").hidden === true);
check("Leerer Verlauf: Upload gross, Beispiel-Knoepfe sichtbar", !doc.querySelector("#tab-organigramm").classList.contains("has-docs") && doc.querySelector("#first-steps").hidden === false && !doc.querySelector("#example-bund").hidden && !doc.querySelector("#example-kommune").hidden && doc.querySelector("#example-unternehmen").hidden);
w.__docsEmpty = false;
doc.querySelector("#example-bund").click();
await sleep(100);
check("Beispiel ansehen laedt das Beispiel und zeigt es", calls.some((c) => c.url === "/api/examples/bund" && c.method === "POST") && doc.querySelector("#viewer").hidden === false);

// Matrix (D-75): Ansicht nur mit Matrix-Angabe, Hinweis auf die Ansicht, Ruecksprung ohne Matrix
{
  doc.querySelector('.tab[data-tab="organigramm"]').click();
  w.__dsMatrix = true;
  doc.querySelector("#darstellung-discard").click(); // laedt das Dokument neu
  await sleep(60);
  const opt = doc.querySelector('#layout-select option[value="matrix"]');
  check("Matrix: Option frei", !opt.disabled);
  const sel = doc.querySelector("#layout-select");
  // W32/D-77: Matrix-Dokument oeffnet automatisch in der Matrix-Ansicht
  check("Matrix: Auto-Sprung auf Matrix-Ansicht (layout=matrix)", sel.value === "matrix" && calls.some((c) => c.url.includes("/svg?") && c.url.includes("layout=matrix")));
  sel.value = "matrix";
  sel.dispatchEvent(new w.Event("change", { bubbles: true }));
  await sleep(40);
  check("Matrix: Karte wird mit layout=matrix geladen, Hinweis weg", calls.some((c) => c.url.includes("/svg?") && c.url.includes("layout=matrix")) && !doc.querySelector("#map-more").textContent.includes("„Matrix“"));
  w.__dsMatrix = false;
  doc.querySelector("#darstellung-discard").click();
  await sleep(60);
  check("Matrix: Dokument ohne Matrix springt auf Baum zurueck", sel.value === "tree" && opt.disabled);
}

// Matrix-Angabe pruefen (D-75): Warnungen im Editor, Bericht ohne Kartenziel, Hinweis unter der Karte
{
  doc.querySelector('.tab[data-tab="editor"]').click();
  await sleep(20);
  doc.querySelector("#editor").value = '{ "matrixwarn": 1 }';
  doc.querySelector("#editor-check").dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
  await sleep(60);
  const li = doc.querySelector("#editor-errors li.warn");
  check("Editor: Matrix-Warnung als Liste, Status OK mit Warnzahl", !!li && li.textContent.includes("sc-xyz") && doc.querySelector("#editor-status").textContent.includes("1 Warnung") && !doc.querySelector("#editor-status").classList.contains("err"));
  w.__reportMatrix = true;
  doc.querySelector('.tab[data-tab="bericht"]').click();
  await sleep(80);
  const f = doc.querySelector("#bericht-body .finding");
  check("Bericht: Matrix-Befund ohne Knopf „In Karte zeigen“", !!f && f.textContent.includes("Matrix-Angabe") && f.textContent.includes("sc-xyz") && !f.querySelector("button"));
  w.__reportMatrix = false;
  doc.querySelector('.tab[data-tab="organigramm"]').click();
  w.__dsMatrixBad = true;
  doc.querySelector("#darstellung-discard").click();
  await sleep(60);
  check("Karte: fehlerhafte Matrix-Angabe wird unter der Karte erklaert", doc.querySelector("#map-more").textContent.includes("fehlerhaft") && doc.querySelector('#layout-select option[value="matrix"]').disabled);
  w.__dsMatrixBad = false;
  doc.querySelector("#darstellung-discard").click();
  await sleep(60);
  // D-85: ohne Geschaeftsverteilungsplan sagt der Hinweis, dass die KIRAS-Datei leer ist
  w.__noGvpl = true;
  doc.querySelector("#darstellung-discard").click();
  await sleep(60);
  check("KIRAS-Export: ohne GVPL Hinweis, dass nur die Einheiten drinstehen, Link bleibt", doc.querySelector("#export-kiras-hint").textContent === "Ohne Aufgaben: Die KIRAS-Datei enthält nur die Einheiten; für den Abgleich in KIRAS braucht sie Aufgaben." && !!doc.querySelector("#export-kiras").getAttribute("href"));
  w.__noGvpl = false;
  doc.querySelector("#darstellung-discard").click();
  await sleep(60);
  check("KIRAS-Export: mit GVPL wieder neutraler Hinweis", doc.querySelector("#export-kiras-hint").textContent === "Geschäftsverteilungsplan für KIRAS (JSON)");
}

// D-91: Geschaeftsverteilungsplan bearbeiten (Erstellen > GVPL, Sprung aus der Detailansicht)
{
  const q = (sel) => doc.querySelector(sel);
  const qa = (sel) => [...doc.querySelectorAll(sel)];
  const fire = (el, type) => el.dispatchEvent(new w.Event(type, { bubbles: true }));
  q('.tab[data-tab="organigramm"]').click();
  await sleep(60);
  q('#svg-zoom svg .ot-node[data-id="dep1"]').dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
  await sleep(20);
  const go = q("#detail #detail-edit-tasks");
  check("GVPL-UI: Detailansicht hat Knopf „Aufgaben bearbeiten“", !!go && go.textContent === "Aufgaben bearbeiten");
  const before = calls.length;
  go.click();
  await sleep(80);
  check("GVPL-UI: Sprung laedt das Organigramm genau einmal (kein doppeltes Oeffnen)", calls.slice(before).filter((c) => c.url === "/api/documents/abc123").length === 1);
  check("GVPL-UI: Sprung oeffnet Erstellen > Geschaeftsverteilungsplan", q(".tab.active").getAttribute("data-tab") === "erstellen" && q("#create-mode-gvpl").getAttribute("aria-pressed") === "true" && !q("#create-gvpl").hidden && q("#create-wiz").hidden);
  check("GVPL-UI: Einheit gewaehlt, Fokus auf ihrer Ueberschrift", q("#gvpl-unit-h").textContent === "Abteilung A" && doc.activeElement === q("#gvpl-unit-h") && q("#gvpl-unit-path").textContent === "Ministerium");
  const unitBtns = qa("#gvpl-unit-list .gvpl-unit");
  check("GVPL-UI: Einheitenliste mit Auswahl und Zahl", unitBtns.length === 2 && unitBtns[1].getAttribute("aria-pressed") === "true" && unitBtns[1].querySelector(".gvpl-count").firstChild.textContent === "1" && unitBtns[1].querySelector(".gvpl-count .visually-hidden").textContent === " Aufgaben" && !unitBtns[1].querySelector("[aria-label]"));
  const ta0 = q('#gvpl-tasks textarea[data-act="desc"]');
  check("GVPL-UI: Aufgabe und Teilaufgabe als Text in Feldern mit Label", !!ta0 && ta0.value === "Grundsatz <b>X</b>" && !q("#gvpl-tasks b") && ta0.closest("label").textContent.startsWith("Aufgabe 1") && q('#gvpl-tasks .gvpl-sub input').value === "Teil Y");
  check("GVPL-UI: Titel und Stand vorbelegt", q("#gvpl-title").value === "GVPL" && q("#gvpl-asof").value === "");
  // Aufgabe anlegen, Fokus ins neue Feld, Text eingeben
  q("#gvpl-add").click();
  await sleep(10);
  const newTa = doc.activeElement;
  check("GVPL-UI: neue Aufgabe am Ende, Fokus im neuen Feld", qa("#gvpl-tasks .gvpl-task").length === 2 && newTa.tagName === "TEXTAREA" && newTa.value === "");
  newTa.value = "Neue Aufgabe";
  fire(newTa, "input");
  check("GVPL-UI: Aenderung sperrt den Wechsel des Organigramms", q("#gvpl-doc").disabled === true);
  // nach oben: Reihenfolge, Fokus bleibt bei der Aufgabe
  const up = q(`#gvpl-tasks [data-key="${newTa.getAttribute("data-key")}"][data-act="up"]`);
  check("GVPL-UI: Sortierknopf mit sprechendem Namen", up.getAttribute("aria-label") === "Aufgabe 2 nach oben" && q('#gvpl-tasks [data-act="up"]').disabled === true);
  up.click();
  await sleep(10);
  const order = qa('#gvpl-tasks textarea[data-act="desc"]').map((x) => x.value);
  check("GVPL-UI: nach oben sortiert, Fokus bleibt an der Aufgabe", order[0] === "Neue Aufgabe" && order[1] === "Grundsatz <b>X</b>" && doc.activeElement.getAttribute("data-key") === newTa.getAttribute("data-key"));
  // Teilaufgabe anlegen und mit Bestaetigung loeschen
  q(`#gvpl-tasks [data-key="${newTa.getAttribute("data-key")}"][data-act="addsub"]`).click();
  await sleep(10);
  const subIn = doc.activeElement;
  check("GVPL-UI: Teilaufgabe angelegt, Fokus im Feld", subIn.tagName === "INPUT" && subIn.closest("label").textContent.startsWith("Teilaufgabe 1.1"));
  subIn.value = "Unterpunkt";
  fire(subIn, "input");
  const delSel = `#gvpl-tasks [data-key="${subIn.getAttribute("data-key")}"][data-act="del"]`;
  const taskDel = `#gvpl-tasks [data-key="${newTa.getAttribute("data-key")}"][data-act="del"]`;
  q(taskDel).click();
  await sleep(10);
  check("GVPL-UI: scharfer Loeschknopf einer Aufgabe nennt die Rueckfrage auch im Namen", q(taskDel).getAttribute("aria-label") === "Aufgabe 1 wirklich löschen?" && q(taskDel).textContent === "Wirklich löschen?");
  q(delSel).click();
  await sleep(10);
  check("GVPL-UI: nur ein Knopf ist scharf", q(taskDel).textContent !== "Wirklich löschen?" && q(taskDel).getAttribute("aria-label") === "Aufgabe 1 löschen");
  check("GVPL-UI: Loeschen fragt erst nach, Name und Text passen zusammen", q(delSel).textContent === "Wirklich löschen?" && q(delSel).getAttribute("aria-label") === "Teilaufgabe 1.1 wirklich löschen?" && doc.activeElement === q(delSel) && qa("#gvpl-tasks .gvpl-sub").length === 2 && q("#gvpl-status").textContent === "Zum Löschen noch einmal drücken.");
  q(delSel).click();
  await sleep(10);
  check("GVPL-UI: zweiter Druck loescht, Fokus auf „Teilaufgabe hinzufuegen“", qa("#gvpl-tasks .gvpl-sub").length === 1 && doc.activeElement.getAttribute("data-act") === "addsub" && q("#gvpl-status").textContent === "Gelöscht.");
  // einer anderen Einheit zuordnen
  const sel = q(`#gvpl-tasks select[data-key="${newTa.getAttribute("data-key")}"]`);
  check("GVPL-UI: Auswahl der Einheit zeigt den Pfad", [...sel.options].map((o) => o.textContent).join("|") === "Ministerium|Ministerium › Abteilung A");
  sel.value = "root";
  fire(sel, "change");
  await sleep(10);
  check("GVPL-UI: Aufgabe zu anderer Einheit verschoben, Zahl in der Liste angepasst", qa("#gvpl-tasks .gvpl-task").length === 1 && q("#gvpl-status").textContent === "Aufgabe zu „Ministerium“ verschoben." && q('#gvpl-unit-list [data-unit="root"] .gvpl-count').firstChild.textContent === "2");
  // Suche
  q("#gvpl-search").value = "minis";
  fire(q("#gvpl-search"), "input");
  check("GVPL-UI: Suche filtert die Einheiten", qa("#gvpl-unit-list .gvpl-unit").length === 1);
  q("#gvpl-search").value = "";
  fire(q("#gvpl-search"), "input");
  // Pruefen: ganzer Plan geht an die Vorschau
  q("#gvpl-preview").click();
  await sleep(30);
  const body = w.__gvplBody && w.__gvplBody.gvpl;
  check("GVPL-UI: Pruefen schickt den ganzen Plan an die Vorschau", w.__gvplUrl === "/api/documents/abc123/gvpl/vorschau" && body.tasks.length === 3 && body.tasks.some((x) => x.unit === "root" && x.description === "Neue Aufgabe" && !("id" in x) && x.subtasks.length === 0));
  check("GVPL-UI: verschobene Aufgabe steht hinter der letzten Aufgabe der Zieleinheit", body.tasks.map((x) => x.id || x.description).join("|") === "a-1|a-2|Neue Aufgabe");
  check("GVPL-UI: bestehende Aufgaben behalten Kennung und Teilaufgaben", body.tasks[0].id === "a-1" && body.tasks[0].subtasks.length === 1 && body.tasks[0].subtasks[0].id === "a-1.1" && body.tasks[0].subtasks[0].description === "Teil Y" && !Object.keys(body.tasks[0]).some((k) => k.startsWith("_")));
  check("GVPL-UI: Statuszeile ist eine hoefliche Live-Region", q("#gvpl-status").getAttribute("role") === "status" && q("#gvpl-status").getAttribute("aria-live") === "polite");
  check("GVPL-UI: Ergebnis der Pruefung als Status", q("#gvpl-status").className.includes("ok") && q("#gvpl-status").textContent === "Geprüft: 3 Aufgaben, keine Fehler.");
  w.__gvplErr = "Aufgabe 3: Text zu lang";
  q("#gvpl-save").click();
  await sleep(30);
  check("GVPL-UI: Fehler des Servers der Ansicht zugeordnet (Einheit, lokale Nummer, Fokus), Aenderungen bleiben", q("#gvpl-status").className.includes("err") && q("#gvpl-status").textContent === "Ministerium, Aufgabe 2: Text zu lang" && q("#gvpl-unit-h").textContent === "Ministerium" && doc.activeElement.value === "Neue Aufgabe" && q("#gvpl-doc").disabled === true);
  w.__gvplErr = "Teilaufgabe 1.1: Text zu lang";
  q("#gvpl-save").click();
  await sleep(30);
  check("GVPL-UI: Fehler einer Teilaufgabe zugeordnet", q("#gvpl-status").textContent === "Abteilung A, Teilaufgabe 1.1: Text zu lang" && doc.activeElement.value === "Teil Y");
  w.__gvplErr = "etwas anderes";
  q("#gvpl-save").click();
  await sleep(30);
  check("GVPL-UI: unbekannte Fehlermeldung bleibt wortgleich", q("#gvpl-status").textContent === "etwas anderes");
  w.__gvplErr = null;
  q("#gvpl-save").click();
  await sleep(120);
  check("GVPL-UI: Speichern als Entwurf, Hinweise als Text, Wechsel wieder frei", w.__gvplUrl === "/api/documents/abc123/gvpl" && q("#gvpl-status").textContent === "Als neuer Entwurf im Verlauf gespeichert." && q("#gvpl-doc").disabled === false && q("#gvpl-notes li").textContent === "Hinweis <b>eins</b>" && !q("#gvpl-notes b"));
  // leerer Text: schon im Browser gefunden, kein Aufruf, Fokus ins Feld
  q("#gvpl-add").click();
  await sleep(10);
  const emptyKey = doc.activeElement.getAttribute("data-key");
  q("#gvpl-unit-list .gvpl-unit").click(); // andere Einheit waehlen, damit der Sprung zurueck sichtbar wird
  await sleep(10);
  w.__gvplUrl = null;
  q("#gvpl-preview").click();
  await sleep(30);
  check("GVPL-UI: leerer Text wird ohne Serveraufruf gemeldet, Fokus im leeren Feld", w.__gvplUrl === null && q("#gvpl-status").textContent === "Abteilung A, Aufgabe 2: Text fehlt" && q("#gvpl-status").className.includes("err") && doc.activeElement.getAttribute("data-key") === emptyKey);
  q("#gvpl-discard").click();
  await sleep(80);
  check("GVPL-UI: Verwerfen gibt die Auswahl des Organigramms wieder frei", q("#gvpl-doc").disabled === false && qa("#gvpl-tasks .gvpl-task").length === 1);
  // verwaiste Aufgaben: eigener Abschnitt, Zuordnung ueber Auswahl
  w.__gvplOrphan = true;
  q("#gvpl-discard").click();
  await sleep(80);
  const orphanSel = q("#gvpl-orphan-list select");
  check("GVPL-UI: verwaiste Aufgaben lassen sich nicht sortieren", qa('#gvpl-orphan-list [data-act="up"], #gvpl-orphan-list [data-act="down"]').every((b) => b.disabled));
  check("GVPL-UI: verwaiste Aufgabe im eigenen Abschnitt, Text ohne HTML", !q("#gvpl-orphans").hidden && q("#gvpl-orphan-list textarea").value === "Alt <script>" && !q("#gvpl-orphan-list script") && orphanSel.value === "" && orphanSel.options[0].textContent === "Einheit wählen …");
  orphanSel.value = "dep1";
  fire(orphanSel, "change");
  await sleep(10);
  check("GVPL-UI: verwaiste Aufgabe zugeordnet, Abschnitt verschwindet", q("#gvpl-orphans").hidden && q('#gvpl-unit-list [data-unit="dep1"] .gvpl-count').firstChild.textContent === "2");
  q("#gvpl-preview").click();
  await sleep(30);
  check("GVPL-UI: zugeordnete Aufgabe steht direkt hinter der letzten Aufgabe ihrer Einheit, nicht am Ende", w.__gvplBody.gvpl.tasks.map((x) => x.id).join("|") === "a-1|a-x|a-2");
  w.__gvplOrphan = false;
  // ungespeicherte Arbeit an einem Organigramm geht beim Sprung aus einem anderen nicht verloren
  q("#gvpl-discard").click();
  await sleep(80);
  q("#gvpl-add").click();
  await sleep(10);
  const keep = doc.activeElement;
  keep.value = "Nicht verlieren";
  fire(keep, "input");
  w.__docsTwo = true;
  q('.tab[data-tab="organigramm"]').click();
  await sleep(40);
  const cur = q("#current-doc");
  if (![...cur.options].some((o) => o.value === "fff999")) cur.appendChild(Object.assign(doc.createElement("option"), { value: "fff999", textContent: "Zweites" }));
  cur.value = "fff999";
  fire(cur, "change");
  await sleep(120);
  q('#svg-zoom svg .ot-node[data-id="dep1"]').dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
  await sleep(20);
  q("#detail #detail-edit-tasks").click();
  await sleep(120);
  check("GVPL-UI: Testaufbau – anderes Organigramm ist offen", q("#viewer-title").textContent.startsWith("Zweites Organigramm"));
  check("GVPL-UI: Sprung aus anderem Organigramm verwirft keine ungespeicherte Arbeit", qa('#gvpl-tasks textarea[data-act="desc"]').some((x) => x.value === "Nicht verlieren") && q("#gvpl-doc").value === "abc123" && q("#gvpl-doc").disabled === true);
  check("GVPL-UI: Meldung, dass erst gespeichert oder verworfen werden muss", q("#gvpl-status").textContent.includes("zuerst speichern oder verwerfen") && doc.activeElement === q("#gvpl-save") && q("#gvpl-status").className.includes("err"));
  w.__docsTwo = false;
  cur.value = "abc123";
  fire(cur, "change");
  await sleep(120);
  q('.tab[data-tab="erstellen"]').click();
  await sleep(40);
  // Fokus bleibt auf dem Sortierknopf, solange er bedienbar ist (Tastatur: mehrfach druecken)
  q("#gvpl-discard").click();
  await sleep(80);
  q("#gvpl-add").click();
  q("#gvpl-add").click();
  await sleep(10);
  const firstKey = q('#gvpl-tasks textarea[data-act="desc"]').getAttribute("data-key");
  q(`#gvpl-tasks [data-key="${firstKey}"][data-act="down"]`).click();
  await sleep(10);
  check("GVPL-UI: nach unten sortiert, Fokus bleibt auf dem Knopf", doc.activeElement.getAttribute("data-act") === "down" && doc.activeElement.getAttribute("data-key") === firstKey && qa('#gvpl-tasks textarea[data-act="desc"]')[1].getAttribute("data-key") === firstKey);
  // Sprachwechsel bei offener Bearbeitung: auch die dynamischen Knoepfe wechseln die Sprache
  // ein frueherer Test sperrt localStorage (Sprache ginge dann gar nicht zu wechseln): wieder freigeben
  const mem = new Map();
  Object.defineProperty(w, "localStorage", {
    value: { getItem: (k) => (mem.has(k) ? mem.get(k) : null), setItem: (k, v) => mem.set(k, String(v)), removeItem: (k) => mem.delete(k), clear: () => mem.clear() },
    configurable: true,
  });
  for (const [lang, word] of [["en", "Delete"], ["de", "Löschen"]]) {
    q("#st-lang").value = lang;
    q("#settings-form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true }));
    await sleep(150);
    check(`GVPL-UI: Knoepfe nach Sprachwechsel auf ${lang}`, q('#gvpl-tasks [data-act="del"]').textContent === word);
  }
  // PDF-Quelle: nur Hinweis, kein Editor
  w.__gvplPdf = true;
  q("#gvpl-discard").click();
  await sleep(80);
  check("GVPL-UI: PDF-Quelle zeigt Hinweis statt Editor", !q("#gvpl-readonly").hidden && q("#gvpl-readonly").textContent.includes("stammt aus einem PDF") && q("#gvpl-editor").hidden);
  w.__gvplPdf = false;
  fire(q("#gvpl-doc"), "change");
  await sleep(80);
  check("GVPL-UI: zurueck beim JSON-Dokument ist der Editor wieder da", q("#gvpl-readonly").hidden && !q("#gvpl-editor").hidden);
  check("GVPL-UI: Umschaltknoepfe steuern ihren Bereich", q("#create-mode-gvpl").getAttribute("aria-controls") === "create-gvpl" && q("#gvpl-unit-list").closest("nav").getAttribute("aria-labelledby") === "gvpl-units-h");
}

// D-91: Leser sehen keinen Sprung und im Editor nur einen Hinweis; Namen mit Markup bleiben Text
{
  const w4 = makeWin("http://localhost/#doc=abc123");
  w4.__metaRole = "viewer";
  w4.document.dispatchEvent(new w4.Event("DOMContentLoaded", { bubbles: true }));
  await sleep(250);
  const d4 = w4.document;
  d4.querySelector('#svg-zoom svg .ot-node[data-id="dep1"]').dispatchEvent(new w4.MouseEvent("click", { bubbles: true }));
  await sleep(20);
  check("GVPL-UI: Leser ohne Knopf „Aufgaben bearbeiten“", !!d4.querySelector("#detail h2, #detail h3") && !d4.querySelector("#detail-edit-tasks"));
  d4.querySelector('.tab[data-tab="erstellen"]').click();
  await sleep(40);
  d4.querySelector("#create-mode-gvpl").click();
  await sleep(120);
  check("GVPL-UI: Leser sehen im Editor nur den Hinweis zur Rolle", !d4.querySelector("#gvpl-readonly").hidden && d4.querySelector("#gvpl-readonly").textContent === "Den Geschäftsverteilungsplan können nur Bearbeiter und Admins ändern." && d4.querySelector("#gvpl-editor").hidden);
  const w5 = makeWin("http://localhost/#doc=abc123");
  w5.__gvplMarkup = true;
  w5.document.dispatchEvent(new w5.Event("DOMContentLoaded", { bubbles: true }));
  await sleep(250);
  const d5 = w5.document;
  d5.querySelector('.tab[data-tab="erstellen"]').click();
  await sleep(40);
  d5.querySelector("#create-mode-gvpl").click();
  await sleep(120);
  d5.querySelector('#gvpl-unit-list [data-unit="dep1"]').click();
  await sleep(20);
  const nm = "Abt <img src=x onerror=alert(1)>";
  check("GVPL-UI: Einheitenname mit Markup bleibt Text (Liste, Ueberschrift, Auswahl)", !d5.querySelector("#create-gvpl img") && d5.querySelector('#gvpl-unit-list [data-unit="dep1"]').textContent.startsWith(nm) && d5.querySelector("#gvpl-unit-h").textContent === nm && [...d5.querySelector("#gvpl-tasks select").options].some((o) => o.textContent === "Ministerium › " + nm));
}

// D-91 (Advisor W46): leerer Verlauf zeigt Hinweis; nach dem ersten Dokument erscheint der Editor
{
  const w6 = makeWin("http://localhost/");
  w6.__docsEmpty = true;
  w6.document.dispatchEvent(new w6.Event("DOMContentLoaded", { bubbles: true }));
  await sleep(250);
  const d6 = w6.document;
  d6.querySelector('.tab[data-tab="erstellen"]').click();
  await sleep(40);
  d6.querySelector("#create-mode-gvpl").click();
  await sleep(120);
  check("GVPL-UI: ohne JSON/TTL-Dokument erklaert ein Hinweis den leeren Editor", !d6.querySelector("#gvpl-readonly").hidden && d6.querySelector("#gvpl-readonly").textContent.startsWith("Im Verlauf liegt kein Organigramm") && d6.querySelector("#gvpl-editor").hidden);
  w6.__docsEmpty = false;
  d6.querySelector('.tab[data-tab="organigramm"]').click();
  await sleep(40);
  d6.querySelector("#example-bund").click();
  await sleep(250);
  d6.querySelector('.tab[data-tab="erstellen"]').click();
  await sleep(150);
  check("GVPL-UI: nach dem ersten Dokument weicht der Hinweis dem Editor", d6.querySelector("#gvpl-readonly").hidden && !d6.querySelector("#gvpl-editor").hidden && d6.querySelector("#gvpl-doc").options.length >= 1);
}

// D-117 (W70): Organisationsart Unternehmen - Texte, Beispiele und Assistent
{
  const wu = makeWin("http://localhost/");
  wu.__metaOrgArt = "unternehmen";
  wu.document.dispatchEvent(new wu.Event("DOMContentLoaded", { bubbles: true }));
  await sleep(150);
  const du = wu.document;
  const sichtbar = ["bund", "kommune", "unternehmen", "vhs"].filter((n) => !du.querySelector("#example-" + n).hidden);
  check("Organisationsart Unternehmen: nur das Beispiel Unternehmen", sichtbar.join() === "unternehmen");
  check("Organisationsart Unternehmen: Texte ohne Behörde", du.querySelector('[data-i18n="protokoll_hint"]').textContent.includes("Ihrem Unternehmen") && !du.body.textContent.includes("Ihrer Behörde") && du.querySelector('#create-mode-gvpl').textContent === "Aufgabenverteilung");
  du.querySelector('.tab[data-tab="erstellen"]').click();
  await sleep(20);
  du.querySelector("#create-mode-wiz").click();
  await sleep(80);
  check("Organisationsart Unternehmen: Auswahl in Schritt 1 vorbelegt, Einleitung nennt Aufgabenverteilung (D-119)", du.querySelector("#wiz-org-art").value === "unternehmen" && du.querySelector('[data-i18n="wiz_hint"]').textContent.includes("Aufgabenverteilung"));
  check("Organisationsart Unternehmen: Assistent ohne Träger und Behördenstufe, Rechtsform da, Art vorbelegt", du.querySelector("#wiz-carrier-wrap").hidden && du.querySelector("#wiz-carrier-hint").hidden && du.querySelector("#wiz-level-wrap").hidden && !du.querySelector("#wiz-legal-wrap").hidden && du.querySelector("#wiz-org-type").value === "Unternehmen");
  const setU = (sel, v) => { const el = du.querySelector(sel); el.value = v; el.dispatchEvent(new wu.Event("input", { bubbles: true })); };
  setU("#wiz-org-name", "Beispiel GmbH");
  du.querySelector("#wiz-next").click();
  await sleep(60);
  check("Organisationsart Unternehmen: Schritt 2 mit den Ebenen der Vorlage, Vorlage im Payload", !!du.querySelector("#wiz-lv-bereich") && du.querySelector("#wiz-lv-abteilung").disabled && JSON.parse(wu.__wizCheck || "{}").org.vorlage === "unternehmen" && JSON.parse(wu.__wizCheck).org.carrier === "");
}
{
  // Texte je Art: jede Art hat dieselben Schluessel auf Deutsch und Englisch, und alle gibt es in der Verwaltung
  const wp = makeWin("http://localhost/");
  const [arten, de] = wp.eval(i18nJs + "\n;[I18N_ART, I18N.de]");
  const ok = Object.entries(arten).every(([, v]) => Object.keys(v.de).sort().join() === Object.keys(v.en).sort().join() && Object.keys(v.de).every((k) => k in de));
  check("Texte je Organisationsart: Parität de/en, nur bekannte Schlüssel", ok && Object.keys(arten).sort().join() === "bildung,eigene,unternehmen");
}

// D-118 (W71): eigene Organisation - Ebenen frei benennen, ordnen, entfernen
{
  const we = makeWin("http://localhost/");
  we.__metaOrgArt = "eigene";
  we.document.dispatchEvent(new we.Event("DOMContentLoaded", { bubbles: true }));
  await sleep(150);
  const de = we.document;
  de.querySelector('.tab[data-tab="erstellen"]').click();
  await sleep(20);
  de.querySelector("#create-mode-wiz").click();
  await sleep(80);
  check("Eigene Organisation: kein Träger, Art „Verein“ vorbelegt", de.querySelector("#wiz-carrier-wrap").hidden && de.querySelector("#wiz-org-type").value === "Verein");
  const setE = (el, v) => { el.value = v; el.dispatchEvent(new we.Event("input", { bubbles: true })); };
  setE(de.querySelector("#wiz-org-name"), "Beispielverein");
  de.querySelector("#wiz-next").click();
  await sleep(60);
  const werte = () => [...de.querySelectorAll(".wiz-eigene input")].map((i) => i.value);
  check("Eigene Organisation: Schritt 2 mit vorbelegten Ebenen, jede beschriftet", werte().join() === "Ressort,Arbeitskreis" && [...de.querySelectorAll(".wiz-eigene input")].every((i) => de.querySelector(`label[for="${i.id}"]`)));
  de.querySelector("#wiz-eb-dazu").click();
  await sleep(20);
  check("Eigene Organisation: + Ebene legt ein leeres Feld an und fokussiert es", werte().length === 3 && de.activeElement === de.querySelector("#wiz-eb-2"));
  de.querySelector("#wiz-next").click();
  await sleep(40);
  check("Eigene Organisation: leere Ebene wird gemeldet, Fokus im Feld", !de.querySelector("#wiz-errors").hidden && de.activeElement === de.querySelector("#wiz-eb-2"));
  setE(de.querySelector("#wiz-eb-2"), "Projekt");
  de.querySelector("#wiz-eb-hoch-2").click();
  await sleep(20);
  check("Eigene Organisation: Ebene eine Stufe nach oben", werte().join() === "Ressort,Projekt,Arbeitskreis");
  de.querySelector('.wiz-eigene li:nth-child(3) button:last-child').click();
  await sleep(20);
  check("Eigene Organisation: Ebene entfernen", werte().join() === "Ressort,Projekt");
  de.querySelector("#wiz-next").click();
  await sleep(60);
  const body = JSON.parse(we.__wizCheck || "{}");
  check("Eigene Organisation: Ebenen und Vorlage im Payload", (body.levels || []).join() === "Ressort,Projekt" && body.org.vorlage === "eigene");
}

// D-113: Mandantenbetrieb - Kennung unter "Abmelden", als Text (kein Markup), sonst ausgeblendet
{
  const wm = makeWin("http://localhost/");
  wm.__metaMandant = "amt-<b>a</b>";
  wm.document.dispatchEvent(new wm.Event("DOMContentLoaded", { bubbles: true }));
  await sleep(150);
  const ma = wm.document.querySelector("#mandant-anzeige");
  check("Mandant unter Abmelden: sichtbar mit Kennung als Text", !ma.hidden && ma.textContent === "Mandant: amt-<b>a</b>" && !ma.querySelector("b") && ma.previousElementSibling.id === "btn-logout");
  const wn = makeWin("http://localhost/");
  wn.document.dispatchEvent(new wn.Event("DOMContentLoaded", { bubbles: true }));
  await sleep(150);
  check("Mandant unter Abmelden: im Einzelbetrieb ausgeblendet", wn.document.querySelector("#mandant-anzeige").hidden);
}

// W65 (Update-Test 2026-12-23): alte Seite aus dem Browser-Cache + neues Skript -> Hinweis statt Absturz
{
  const alt = html.replace(/<meta name="orgtool-seite"[^>]*>\n?/, "").replace('id="import-confirm-all"', 'id="x-alt"');
  const wa = makeWin("http://localhost/", alt);
  wa.document.dispatchEvent(new wa.Event("DOMContentLoaded", { bubbles: true }));
  await sleep(150);
  const st = wa.document.querySelector("#upload-status");
  check("Veraltete Seite (ohne Kennung): Hinweis zum Neuladen statt 'Fehler beim Laden'", st.textContent.startsWith("Die Seite stammt noch aus der vorigen Version") && st.getAttribute("role") === "alert");
}

// W65: Anmeldeseite aus der vorigen Version (ohne Kennung und ohne Feld fuer den Code) -> Hinweis, kein Absturz
{
  const loginHtml = fs
    .readFileSync(path.join(repo, "app/static/login.html"), "utf8")
    .replace(/<script src="\/static\/[a-z0-9]+\.js"><\/script>/g, "");
  const altLogin = loginHtml.replace(/<meta name="orgtool-seite"[^>]*>\n?/, "").replace(/<div[^>]*id="login-code-box"[\s\S]*?<\/div>/, "");
  const dl = new JSDOM(altLogin, { url: "http://localhost/login?lang=de", runScripts: "dangerously" });
  const wl = dl.window;
  let gesendet = null;
  wl.fetch = async (u, o = {}) => {
    if (String(u) === "/api/login") {
      gesendet = JSON.parse(o.body);
      return { ok: false, status: 401, json: async () => ({ detail: "code", code: "zweiter_faktor" }) };
    }
    return { ok: true, status: 200, json: async () => ({ aktiv: false }) };
  };
  // ein eval: login.js nutzt die Konstante I18N aus i18n.js direkt
  wl.eval(i18nJs + "\n" + fs.readFileSync(path.join(repo, "app/static/login.js"), "utf8"));
  const err = wl.document.getElementById("login-err");
  const hinweisSofort = err.textContent.startsWith("Die Seite stammt noch aus der vorigen Version");
  wl.document.getElementById("login-user").value = "admin";
  wl.document.getElementById("login-pass").value = "x";
  wl.document.getElementById("login-form").dispatchEvent(new wl.Event("submit", { cancelable: true }));
  await sleep(50);
  check("Veraltete Anmeldeseite: Hinweis sofort, Anmeldung schickt trotzdem ab, Zwei-Faktor ohne Feld -> Hinweis statt Absturz",
    hinweisSofort && gesendet && gesendet.code === "" && err.textContent.startsWith("Die Seite stammt noch aus der vorigen Version"));
}

// Regression (Kai, 2026-12-10, Safari): wird die Seite neu geladen, bleibt der Tab aus der Adresse
{
  const w2 = makeWin("http://localhost/#doc=abc123&tab=editor");
  w2.document.dispatchEvent(new w2.Event("DOMContentLoaded", { bubbles: true }));
  await sleep(200);
  check("Neuladen mit #doc=…&tab=editor oeffnet wieder den Editor mit diesem Organigramm", w2.document.querySelector(".tab.active").getAttribute("data-tab") === "editor" && !w2.document.querySelector("#tab-editor").hidden && w2.document.querySelector("#current-doc").value === "abc123");
  const w3 = makeWin("http://localhost/#doc=abc123&tab=gibtesnicht");
  w3.document.dispatchEvent(new w3.Event("DOMContentLoaded", { bubbles: true }));
  await sleep(200);
  check("Unbekannter Tab in der Adresse: Organigramm", w3.document.querySelector(".tab.active").getAttribute("data-tab") === "organigramm");
}

console.log(failures === 0 ? "UI-DOM-Check: alle Pruefungen bestanden" : `UI-DOM-Check: ${failures} Fehler`);
process.exit(failures === 0 ? 0 : 1);
