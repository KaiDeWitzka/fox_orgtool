/* fox_orgtool · Frontend-Logik (Vanilla-JS, kein Inline-JS, textContent statt innerHTML). */
(function () {
  "use strict";

  const $ = (sel) => document.querySelector(sel);
  // Storage/MatchMedia duerfen boot() nicht toeten (z. B. Cookies blockiert, aeltere Browser)
  const storage = {
    get(k) {
      try {
        return window.localStorage.getItem(k);
      } catch (e) {
        return null;
      }
    },
    set(k, v) {
      try {
        window.localStorage.setItem(k, v);
      } catch (e) {
        /* ignoriert - Theme/Lang dann nur fuer die Sitzung */
      }
    },
    remove(k) {
      try {
        window.localStorage.removeItem(k);
      } catch (e) {
        /* ignoriert */
      }
    },
  };
  const state = {
    docs: [],
    current: null,
    doc: null,
    layout: "tree",
    scheme: "aus",
    scale: 1,
    panX: 0,
    panY: 0,
    selected: null,
    matches: new Set(),
    compare: null, // {base: uuid-alt, target: uuid-neu} fuer farbige Diff-Markierung
    lastCompare: null,
    userAdjusted: false, // true nach manuellem Zoom/Pan -> Resize passt nicht mehr automatisch ein
    editorDoc: null, // Dokument, dessen Datei gerade im Editor steht (nicht bei jedem Tabwechsel neu laden)
    examples: [], // im Image vorhandene Beispiele ("bund", "kommune")
    importDoc: null, // W13: PDF, das im Tab Erstellen ausgelesen wird
    importResult: null, // Vorschlag vom Server (Strategie, Einheiten, Titel, Version)
  };

  // --- Theme (H/D) -------------------------------------------------------------
  function initTheme() {
    const stored = storage.get("orgtool-theme");
    const metaTheme = window.__orgtool_meta_theme || "auto"; // Server-Default aus /api/meta (D-38)
    const prefersDark = typeof window.matchMedia === "function" && window.matchMedia("(prefers-color-scheme: dark)").matches;
    const theme = stored || (metaTheme !== "auto" ? metaTheme : prefersDark ? "dunkel" : "hell");
    setTheme(theme);
  }
  function setTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    const btn = $("#theme-toggle");
    btn.setAttribute("aria-pressed", theme === "dunkel" ? "true" : "false");
    storage.set("orgtool-theme", theme);
    applyMapTheme();
  }
  // Die Karte folgt dem Hell/Dunkel-Schalter der App, nicht nur der Systemeinstellung (N-1)
  function applyMapTheme() {
    const svg = $("#svg-zoom svg");
    if (!svg) return;
    svg.setAttribute("data-theme", document.documentElement.getAttribute("data-theme") || "auto");
    syncViewBackground();
  }
  function toggleTheme() {
    const cur = document.documentElement.getAttribute("data-theme");
    setTheme(cur === "dunkel" ? "hell" : "dunkel");
  }

  // --- API ---------------------------------------------------------------------
  async function apiJson(url, opts) {
    // Nur relative same-origin-URLs (CodeQL js/client-side-request-forgery)
    if (!/^\/[^/]/.test(url) || url.includes("://")) throw new Error("nur relative API-URLs erlaubt");
    const resp = await window.fetch(url, opts);
    if (!resp.ok) {
      let detail = resp.statusText;
      try {
        detail = (await resp.json()).detail || detail;
      } catch (e) {
        /* nicht-JSON-Fehler */
      }
      throw new Error(detail);
    }
    return resp.json();
  }

  // --- History -----------------------------------------------------------------
  async function loadDocs() {
    const data = await apiJson("/api/documents");
    state.docs = data.documents || [];
    renderHistory();
    renderViewerStatus();
  }

  // Freigabestatus als Kennzeichen (Verlauf, Kartentitel, Freigabe-Tab)
  function statusBadge(st) {
    const badge = document.createElement("span");
    const s = st || "entwurf";
    badge.className = "badge " + (s === "freigegeben" ? "ok" : s === "in_pruefung" ? "warn" : "mut");
    badge.textContent = t("status_" + s);
    return badge;
  }

  function renderHistory() {
    const body = $("#history-body");
    body.replaceChildren();
    $("#history-empty").hidden = state.docs.length > 0;
    const note = $("#history-note");
    if (note && state.docs.length) {
      const d0 = state.docs[0];
      note.textContent = t("history_note_full")
        .replace("{shown}", "5")
        .replace("{max}", String(d0.max_documents || 20))
        .replace("{days}", String(d0.retention_days || 90));
    }
    for (const d of state.docs) {
      const tr = document.createElement("tr");
      // D-48: aktueller freigegebener Stand laeuft nicht ab (expires_at null)
      const expiry = d.expires_at ? d.expires_at.slice(0, 10) : d.status === "freigegeben" ? t("hist_kept") : "—";
      const cells = [d.uuid.slice(0, 8), d.title, d.version || "—", null, d.format, String(d.unit_count), String(d.position_count), d.uploaded_at.slice(0, 19).replace("T", " "), expiry];
      for (const c of cells) {
        const td = document.createElement("td");
        if (c === null) td.appendChild(statusBadge(d.status));
        else td.textContent = c;
        if (typeof c === "string" && /^\d+$/.test(c)) td.className = "num";
        tr.appendChild(td);
      }
      const actions = document.createElement("td");
      const view = document.createElement("button");
      view.type = "button";
      view.className = "btn";
      view.textContent = t("action_view");
      view.addEventListener("click", () => viewDoc(d.uuid));
      const edit = document.createElement("button");
      edit.type = "button";
      edit.className = "btn";
      edit.textContent = t("action_edit");
      edit.addEventListener("click", () => editDoc(d.uuid));
      const pseudo = document.createElement("button");
      pseudo.type = "button";
      pseudo.className = "btn";
      pseudo.textContent = t("action_pseudo");
      pseudo.addEventListener("click", async () => {
        await viewDoc(d.uuid);
        activateTab("pseudonym");
      });
      const del = document.createElement("button");
      del.type = "button";
      del.className = "btn";
      del.textContent = t("action_delete");
      del.addEventListener("click", () => deleteDoc(d.uuid));
      actions.append(view, edit, pseudo);
      if (d.format === "pdf") {
        const imp = document.createElement("button");
        imp.type = "button";
        imp.className = "btn";
        imp.textContent = t("action_import");
        imp.addEventListener("click", () => openImport(d.uuid));
        actions.append(imp);
      }
      actions.append(del);
      tr.appendChild(actions);
      body.appendChild(tr);
    }
    fillCurrentDoc();
  }

  // Ein aktuelles Organigramm fuer alle Tabs (ersetzt Schnellauswahl und Auswahl je Tab).
  // Inhalt wie die fruehere Schnellauswahl (D-53): freigegebene Staende zuerst, jeder Eintrag mit ID.
  function docLabel(d) {
    const date = (d.uploaded_at || "").slice(0, 10);
    return `${d.title || d.filename} · ${d.version || "—"} · ${date} · ${d.format} · #${d.uuid.slice(0, 8)}`;
  }

  function fillCurrentDoc() {
    const sel = $("#current-doc");
    if (!sel) return;
    sel.replaceChildren();
    const released = state.docs.filter((d) => d.status === "freigegeben");
    const groups = [
      [t("docbar_released"), released],
      [t("docbar_all"), state.docs],
    ];
    for (const [label, docs] of groups) {
      if (!docs.length) continue;
      const og = document.createElement("optgroup");
      og.label = label;
      for (const d of docs) {
        const o = document.createElement("option");
        o.value = d.uuid;
        o.textContent = docLabel(d) + (d.status && d.status !== "entwurf" ? ` · ${t("status_" + d.status)}` : "");
        og.appendChild(o);
      }
      sel.appendChild(og);
    }
    if (state.current) sel.value = state.current;
    const has = state.docs.length > 0;
    $("#docbar").hidden = !has;
    $("#tab-organigramm").classList.toggle("has-docs", has);
    $("#first-steps").hidden = has || !state.examples.length;
    for (const name of ["bund", "kommune"]) {
      const b = $("#example-" + name);
      if (b) b.hidden = !state.examples.includes(name);
    }
  }

  // Organigramm fuer alle Tabs wechseln; der offene Tab zeigt sofort den neuen Stand
  async function selectCurrent(uuid) {
    if (!uuid) return;
    await viewDoc(uuid);
    const active = document.querySelector(".tab.active");
    const name = active ? active.getAttribute("data-tab") : "organigramm";
    if (name !== "organigramm" && name !== "einstellungen") activateTab(name);
  }

  // Beim Aufruf: Link (#doc=), sonst zuletzt angesehen, sonst neuester freigegebener Stand,
  // sonst neuester Eintrag. Vorher blieb die Karte leer, bis man etwas anklickte.
  function startDoc() {
    const hash = window.location.hash.match(/doc=([0-9a-f]+)/);
    const known = (u) => u && state.docs.some((d) => d.uuid === u);
    if (hash && known(hash[1])) return hash[1];
    const last = storage.get("orgt_last_doc");
    if (known(last)) return last;
    const released = state.docs.find((d) => d.status === "freigegeben");
    if (released) return released.uuid;
    return state.docs[0] ? state.docs[0].uuid : null;
  }

  async function loadExample(name) {
    const status = $("#upload-status");
    status.className = "status";
    status.textContent = "…";
    try {
      const data = await apiJson(`/api/examples/${encodeURIComponent(name)}`, { method: "POST" });
      await loadDocs();
      if (data.created && data.created.length) await viewDoc(data.created[0].uuid);
      status.textContent = "";
    } catch (err) {
      status.className = "status err";
      status.textContent = String(err.message || err);
    }
  }

  async function deleteDoc(uuid) {
    if (!window.confirm(t("confirm_delete"))) return;
    await apiJson(`/api/documents/${encodeURIComponent(uuid)}`, { method: "DELETE" });
    if (state.current === uuid) hideViewer();
    await loadDocs();
  }

  // --- Upload ------------------------------------------------------------------
  function selectedFiles() {
    return Array.from($("#file-input").files || []);
  }

  async function upload() {
    const files = selectedFiles();
    const status = $("#upload-status");
    if (!files.length) {
      status.className = "status err";
      status.textContent = "—";
      return;
    }
    const fd = new FormData();
    for (const f of files) fd.append("files", f, f.name);
    status.className = "status";
    status.textContent = "…";
    try {
      const resp = await window.fetch("/api/documents", { method: "POST", body: fd });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || resp.statusText);
      const n = (data.created || []).length;
      status.className = "status " + (n ? "ok" : "err");
      status.textContent = t("upload_ok").replace("{n}", String(n));
      for (const e of data.errors || []) {
        status.textContent += " · " + t("upload_err").replace("{file}", e.filename).replace("{err}", e.error);
      }
      $("#file-input").value = ""; // change feuert sonst beim erneuten Auswählen derselben Datei nicht
      await loadDocs();
      if (data.created && data.created.length) viewDoc(data.created[0].uuid);
      const pdf = (data.created || []).find((c) => c.format === "pdf");
      if (pdf) {
        // W13: hochgeladenes PDF direkt auslesen koennen (D-57)
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn";
        btn.id = "upload-import";
        btn.textContent = t("import_offer");
        btn.addEventListener("click", () => openImport(pdf.uuid));
        status.append(" ", btn);
      }
    } catch (err) {
      status.className = "status err";
      status.textContent = String(err.message || err);
    }
  }

  function wireDropzone() {
    const dz = $("#dropzone");
    dz.addEventListener("click", () => $("#file-input").click());
    dz.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        $("#file-input").click();
      }
    });
    $("#file-input").addEventListener("click", (ev) => ev.stopPropagation());
    $("#file-input").addEventListener("change", upload);
    for (const evName of ["dragenter", "dragover"]) {
      dz.addEventListener(evName, (ev) => {
        ev.preventDefault();
        dz.classList.add("dragover");
      });
    }
    for (const evName of ["dragleave", "drop"]) {
      dz.addEventListener(evName, (ev) => {
        ev.preventDefault();
        dz.classList.remove("dragover");
      });
    }
    dz.addEventListener("drop", (ev) => {
      const dt = ev.dataTransfer;
      if (dt && dt.files && dt.files.length) {
        $("#file-input").files = dt.files;
        upload();
      }
    });
  }

  // --- Viewer ------------------------------------------------------------------
  function hideViewer() {
    $("#viewer").hidden = true;
    storage.remove("orgt_last_doc");
    setToolbarEnabled(false);
    state.current = null;
    state.doc = null;
    state.selected = null;
  }

  async function viewDoc(uuid) {
    state.current = uuid;
    storage.set("orgt_last_doc", uuid);
    const cur = $("#current-doc");
    if (cur) cur.value = uuid;
    if (!state.compare || state.compare.target !== uuid) state.compare = null;
    const doc = await apiJson(`/api/documents/${encodeURIComponent(uuid)}`);
    state.doc = doc;
    $("#viewer").hidden = false;
    setToolbarEnabled(true);
    $("#viewer-title").textContent = `${doc.title || "—"} · ${doc.version || "—"}`;
    renderViewerStatus();
    const ps = $("#paper-select");
    if (ps && doc.paper_size && [...ps.options].some((o) => o.value === doc.paper_size.toUpperCase())) {
      ps.value = doc.paper_size.toUpperCase(); // DIN-Format aus dem Dokument vorbelegen
    }
    await renderSvg();
    window.location.hash = `#doc=${uuid}`;
  }

  function renderViewerStatus() {
    const el = $("#viewer-status");
    if (!el) return;
    const d = state.docs.find((x) => x.uuid === state.current);
    for (const target of [el, $("#docbar-status")]) {
      if (!target) continue;
      const b = statusBadge(d && d.status);
      target.className = b.className;
      target.textContent = d ? b.textContent : "";
    }
  }

  async function renderSvg() {
    if (!state.current) return;
    const params = new URLSearchParams({ layout: state.layout, scheme: state.scheme });
    if (state.selected) params.set("selected", state.selected);
    if (state.compare && state.current === state.compare.target) params.set("compare", state.compare.base);
    if (state.matches.size) params.set("match", Array.from(state.matches).join(","));
    const resp = await window.fetch(`/api/documents/${encodeURIComponent(state.current)}/svg?${params.toString()}`);
    if (!resp.ok) throw new Error(resp.statusText);
    const svgText = await resp.text();
    const wrap = $("#svg-zoom");
    wrap.replaceChildren();
    // DOMParser statt innerHTML (CodeQL js/xss-through-dom): SVG wird inert geparst, Skripte laufen nicht
    const parsed = new DOMParser().parseFromString(svgText.trim(), "image/svg+xml");
    const svg = document.importNode(parsed.documentElement, true);
    wrap.appendChild(svg);
    svg.setAttribute("data-theme", document.documentElement.getAttribute("data-theme") || "auto");
    state.userAdjusted = false;
    fitToView();
    wireSvg(svg);
    if (state.selected) renderDetail(state.selected);
    updateExportLinks();
  }

  function wireSvg(svg) {
    svg.querySelectorAll(".ot-node").forEach((node) => {
      const id = node.getAttribute("data-id");
      node.addEventListener("click", () => selectUnit(id));
      node.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          selectUnit(id);
        }
      });
    });
  }

  function selectUnit(id) {
    state.selected = id;
    const svg = $("#svg-zoom svg");
    if (svg) {
      svg.querySelectorAll(".ot-node").forEach((n) => n.classList.toggle("ot-sel", n.getAttribute("data-id") === id));
    }
    renderDetail(id);
  }

  function renderDetail(id) {
    const aside = $("#detail");
    aside.replaceChildren();
    const unit = findUnit(state.doc, id);
    if (!unit) return;
    const h = document.createElement("h3");
    h.textContent = unit.name || unit.id;
    aside.appendChild(h);
    const dl = document.createElement("dl");
    const rows = [
      [t("detail_type"), unit.type],
      [t("detail_alt"), unit.alt_name],
      [t("detail_purpose"), unit.purpose],
    ];
    // D-54: Angaben aus dem Organisationsmodell nur zeigen, wenn die Quelle sie liefert
    for (const [key, field] of [
      ["detail_carrier", "carrier"],
      ["detail_authority_level", "authority_level"],
      ["detail_federal_state", "federal_state"],
      ["detail_ags", "ags"],
      ["detail_legal_form", "legal_form"],
      ["detail_level_label", "level_label"],
      ["detail_kgst", "kgst_code"],
    ]) {
      if (unit[field]) rows.push([t(key), unit[field]]);
    }
    const parents = state.doc ? parentMap(state.doc) : {};
    const parent = parents[id] ? findUnit(state.doc, parents[id]) : null;
    rows.push([t("detail_parent"), parent ? parent.name : ""]);
    rows.push([t("detail_children"), String(unit.children ? unit.children.length : 0)]);
    for (const [k, v] of rows) {
      const dt = document.createElement("dt");
      dt.textContent = k;
      const dd = document.createElement("dd");
      dd.textContent = v || t("detail_none");
      dl.append(dt, dd);
    }
    aside.appendChild(dl);
    if (unit.positions && unit.positions.length) {
      const h4 = document.createElement("h4");
      h4.textContent = t("detail_roles");
      aside.appendChild(h4);
      const ul = document.createElement("ul");
      for (const p of unit.positions) {
        const li = document.createElement("li");
        li.textContent = p.role || "—";
        if (p.person_name) li.textContent += ` (${p.person_name})`;
        if (p.deputy) li.textContent += ` · ${t("detail_deputy")}: ${p.deputy}`;
        if (p.remark && p.remark !== p.status) li.textContent += ` · ${p.remark}`;
        if (p.status) {
          const b = document.createElement("span");
          b.className = "badge " + (isVacant(p.status) ? "warn" : "ok");
          b.textContent = p.status;
          li.appendChild(b);
        }
        ul.appendChild(li);
      }
      aside.appendChild(ul);
    }
    const rels = (state.doc && state.doc.relations) || [];
    const mine = rels.filter((r) => r.source === unit.id || r.target === unit.id);
    if (mine.length) {
      const h4 = document.createElement("h4");
      h4.textContent = t("detail_relations");
      aside.appendChild(h4);
      const ul = document.createElement("ul");
      const nameOf = (uid, label) => {
        const u = findUnit(state.doc, uid);
        return u ? u.name : label || uid;
      };
      for (const r of mine) {
        const li = document.createElement("li");
        const kk = "rel_" + String(r.kind).toLowerCase();
        const kind = t(kk) !== kk ? t(kk) : r.kind;
        li.textContent =
          r.source === unit.id
            ? `${kind} → ${nameOf(r.target, r.target_label)}`
            : `${nameOf(r.source, r.source_label)} → ${kind}`;
        if (r.origin === "abgeleitet") li.textContent += ` (${t("rel_abgeleitet")})`;
        ul.appendChild(li);
      }
      aside.appendChild(ul);
    }
    for (const [label, obj] of [
      [t("detail_address"), unit.address],
      [t("detail_contact"), unit.contact],
    ]) {
      const entries = obj ? Object.entries(obj).filter(([, v]) => v) : [];
      if (!entries.length) continue;
      const h4 = document.createElement("h4");
      h4.textContent = label;
      aside.appendChild(h4);
      const ul = document.createElement("ul");
      for (const [k, v] of entries) {
        const li = document.createElement("li");
        li.textContent = `${k}: ${typeof v === "string" ? v : JSON.stringify(v)}`;
        ul.appendChild(li);
      }
      aside.appendChild(ul);
    }
    renderReachability(id);
  }

  async function renderReachability(id) {
    const aside = $("#detail");
    if (!aside || !state.current) return;
    let r;
    try {
      r = await apiJson(`/api/documents/${encodeURIComponent(state.current)}/reachability?unit=${encodeURIComponent(id)}`);
    } catch (e) {
      return; // Erreichbarkeit ist optional
    }
    if (state.selected !== id) return; // inzwischen andere Einheit ausgewaehlt
    const h4 = document.createElement("h4");
    h4.textContent = t("reach_title");
    aside.appendChild(h4);
    const ul = document.createElement("ul");
    for (const c of r.deputy_chain || []) {
      const li = document.createElement("li");
      const bits = [c.unit_name || c.unit_id];
      for (const d of c.deputies || []) {
        bits.push(`${d.role}${d.person_name ? ` (${d.person_name})` : ""}${d.status ? ` [${d.status}]` : ""}`);
      }
      for (const v of c.vacant || []) bits.push(`${v} [${t("reach_vacant")}]`);
      li.textContent = bits.join(" · ");
      ul.appendChild(li);
    }
    aside.appendChild(ul);
  }

  function renderMetrics(uuid, m) {
    const box = $("#metrics-box");
    const body = $("#metrics-body");
    if (!box || !body) return;
    // D-53: Box bleibt immer sichtbar, sonst springt das Layout beim Select-Wechsel
    box.hidden = false;
    if (!m) {
      body.replaceChildren();
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.textContent = t("metrics_none");
      tr.appendChild(td);
      body.appendChild(tr);
      return;
    }
    $("#metrics-csv").setAttribute("href", `/api/documents/${encodeURIComponent(uuid)}/metrics.csv`);
    const de = currentLang() !== "en";
    const fmtN = (n) => (n === null || n === undefined ? "—" : String(n).replace(".", de ? "," : "."));
    const fmtQ = (q) => `${(q * 100).toFixed(1).replace(".", de ? "," : ".")} %`;
    const rows = [
      [t("m_units"), m.unit_count],
      [t("m_positions"), m.position_count],
      [t("m_tiefe"), m.tiefe],
      [t("m_breite"), m.breite],
    ];
    // W10/R4: Ebenen tragen den D-30-Namen (rank_map), Anzeige nutzt ihn wenn vorhanden
    // Ebene und Typ getrennt benennen: "Einheiten auf Ebene Abteilung" (7) ist etwas anderes als
    // "Einheiten vom Typ Abteilung" (6), weil auf der Ebene auch andere Typen stehen
    for (const pe of m.pro_ebene || []) {
      const name = pe.name || String(pe.ebene);
      rows.push([t("m_auf_ebene").replace("{name}", name), pe.einheiten]);
    }
    // D-54: in der Kommune gibt es keine Bundes-Abteilungen/-Referate (null -> "—")
    rows.push([t("m_abteilungen"), fmtN(m.abteilungen)]);
    rows.push([t("m_referate"), fmtN(m.referate)]);
    rows.push([t("m_referate_pro_abteilung"), fmtN(m.referate_pro_abteilung)]);
    rows.push([t("m_vacant"), m.posten_vakant]);
    rows.push([t("m_vakanz_quote"), fmtQ(m.vakanz_quote)]);
    body.replaceChildren();
    for (const [k, v] of rows) {
      const tr = document.createElement("tr");
      const td1 = document.createElement("td");
      td1.textContent = k;
      const td2 = document.createElement("td");
      td2.textContent = String(v);
      tr.append(td1, td2);
      body.appendChild(tr);
    }
  }

  function isVacant(status) {
    const s = String(status).toLowerCase();
    return s.includes("n.n") || s.includes("unbesetzt");
  }

  function findUnit(doc, id) {
    function walk(u) {
      if (u.id === id) return u;
      for (const c of u.children || []) {
        const f = walk(c);
        if (f) return f;
      }
      return null;
    }
    for (const r of doc.organisations || []) {
      const f = walk(r);
      if (f) return f;
    }
    return null;
  }

  function parentMap(doc) {
    const map = {};
    function walk(u, p) {
      if (p) map[u.id] = p;
      for (const c of u.children || []) walk(c, u.id);
    }
    for (const r of doc.organisations || []) walk(r, null);
    return map;
  }

  // --- Zoom / Pan ----------------------------------------------------------------
  // Sichtfenster ausfuellen (D-28): Die Karte fuellt das feste Sichtfenster immer aus
  // (hohe Karte: volle Breite, vertikal scrollen; flache Karte: volle Hoehe, horizontal
  // scrollen). Verkleinern bleibt bis zur Gesamtansicht moeglich; dann steht die Karte
  // mittig und das Sichtfenster traegt den Karten-Hintergrund, es entsteht keine Leerflaeche.
  function viewGeometry() {
    const svg = $("#svg-zoom svg");
    const wrap = $("#svg-wrap");
    const m = svg ? (svg.getAttribute("viewBox") || "").trim().split(/\s+/).map(Number) : null;
    if (!wrap || !m || m.length !== 4 || !m[2] || !m[3] || !wrap.clientWidth || !wrap.clientHeight) return null;
    const cw = wrap.clientWidth;
    // gerenderte Hoehe bei scale=1 (CSS width:100%)
    return { wrap, cw, ch: wrap.clientHeight, baseH: (cw * m[3]) / m[2] };
  }
  function syncViewBackground() {
    const svg = $("#svg-zoom svg");
    const wrap = $("#svg-wrap");
    if (!svg || !wrap) return;
    const bg = window.getComputedStyle(svg).backgroundColor;
    // transparent/leer: CSS-Standard (var(--card)) behalten
    if (bg && bg !== "transparent" && !/^rgba\(.*,\s*0\)$/.test(bg)) wrap.style.backgroundColor = bg;
  }
  // Kleiner als das Fenster: in dieser Richtung mittig. Groesser: Versatz so begrenzen,
  // dass kein Leerrand vor der Karte entsteht (z. B. Hineinzoomen nach dem Verkleinern).
  function centerSmaller(g) {
    const w = g.cw * state.scale;
    const h = g.baseH * state.scale;
    state.panX = w <= g.cw ? (g.cw - w) / 2 : Math.min(0, Math.max(g.cw - w, state.panX));
    state.panY = h <= g.ch ? (g.ch - h) / 2 : Math.min(0, Math.max(g.ch - h, state.panY));
  }
  function fitToView() {
    const g = viewGeometry();
    state.panX = 0;
    state.panY = 0;
    if (!g) {
      // kein Layout (z. B. jsdom ohne Groesse) oder kein viewBox: volle Breite
      state.scale = 1;
    } else {
      state.scale = Math.min(8, Math.max(1, g.ch / g.baseH));
      g.wrap.scrollLeft = 0;
      g.wrap.scrollTop = 0;
    }
    syncViewBackground();
    applyZoom();
  }
  function applyZoom() {
    const el = $("#svg-zoom");
    el.style.transform = `translate(${state.panX}px, ${state.panY}px) scale(${state.scale})`;
    $("#zoom-reset").textContent = `${Math.round(state.scale * 100)} %`;
    updateMapEdges();
  }

  // Ragt die Karte ueber das Fenster hinaus, zeigt ein Schatten am Rand und ein Satz unter der
  // Karte, wo es weitergeht (vorher war rechts abgeschnittener Inhalt nicht erkennbar).
  function updateMapEdges() {
    const frame = document.querySelector(".map-frame");
    const wrap = $("#svg-wrap");
    const zoom = $("#svg-zoom");
    const note = $("#map-more");
    if (!frame || !wrap || !zoom || !note) return;
    const r = zoom.getBoundingClientRect();
    const q = wrap.getBoundingClientRect();
    const tol = 2;
    const more = {
      left: r.left < q.left - tol,
      right: r.right > q.right + tol,
      top: r.top < q.top - tol,
      bottom: r.bottom > q.bottom + tol,
    };
    const any = q.width > 0 && Object.values(more).some(Boolean);
    for (const [k, v] of Object.entries(more)) frame.classList.toggle("more-" + k, any && v);
    if (!any) {
      note.textContent = "";
      return;
    }
    const dirs = Object.keys(more)
      .filter((k) => more[k])
      .map((k) => t("dir_" + k));
    note.textContent = t("map_more").replace("{dirs}", dirs.join(", "));
  }

  function panBy(dx, dy) {
    state.userAdjusted = true;
    state.panX += dx;
    state.panY += dy;
    const g = viewGeometry();
    if (g) centerSmaller(g);
    applyZoom();
  }
  function zoomBy(factor) {
    state.userAdjusted = true;
    state.scale = Math.min(8, Math.max(0.1, state.scale * factor));
    const g = viewGeometry();
    if (g) centerSmaller(g);
    applyZoom();
  }
  function resetZoom() {
    state.userAdjusted = false;
    fitToView();
  }
  function wireZoom() {
    $("#zoom-in").addEventListener("click", () => zoomBy(1.25));
    $("#zoom-out").addEventListener("click", () => zoomBy(0.8));
    $("#zoom-reset").addEventListener("click", resetZoom);
    window.addEventListener("resize", () => {
      if (!state.userAdjusted) fitToView();
    });
    const wrap = $("#svg-wrap");
    wrap.addEventListener("wheel", (ev) => {
      ev.preventDefault();
      zoomBy(ev.deltaY < 0 ? 1.1 : 0.9);
    }, { passive: false });
    wrap.addEventListener("keydown", (ev) => {
      if (ev.key === "+" || ev.key === "=") zoomBy(1.25);
      if (ev.key === "-") zoomBy(0.8);
      if (ev.key === "0") resetZoom();
      // Verschieben per Tastatur (vorher nur mit der Maus ziehen, WCAG 2.1.1)
      const step = 80;
      const moves = { ArrowLeft: [step, 0], ArrowRight: [-step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] };
      if (moves[ev.key] && ev.target === wrap) {
        ev.preventDefault();
        panBy(...moves[ev.key]);
      }
    });
    let drag = null;
    wrap.addEventListener("pointerdown", (ev) => {
      if (ev.target.closest(".ot-node")) return;
      drag = { x: ev.clientX, y: ev.clientY, px: state.panX, py: state.panY };
      wrap.setPointerCapture(ev.pointerId);
    });
    wrap.addEventListener("pointermove", (ev) => {
      if (!drag) return;
      state.userAdjusted = true;
      state.panX = drag.px + ev.clientX - drag.x;
      state.panY = drag.py + ev.clientY - drag.y;
      applyZoom();
    });
    wrap.addEventListener("pointerup", () => {
      drag = null;
    });
  }

  // --- Suche (serverseitig, UC3 / Welle 4) -----------------------------------------
  function wireSearch() {
    const input = $("#search");
    let timer = null;
    input.addEventListener("input", () => {
      window.clearTimeout(timer);
      timer = window.setTimeout(runSearch, 150);
    });
  }

  async function runSearch() {
    const q = $("#search").value.trim();
    state.matches = new Set();
    renderSearchResults([], q);
    if (q && state.current) {
      try {
        const r = await apiJson(`/api/documents/${encodeURIComponent(state.current)}/search?q=${encodeURIComponent(q)}`);
        state.matches = new Set((r.hits || []).map((h) => h.unit_id));
        renderSearchResults(r.hits || [], q);
      } catch (e) {
        renderSearchResults([], q);
      }
    }
    applySearchDim();
  }

  function renderSearchResults(hits, q) {
    const ul = $("#search-results");
    const count = $("#search-count");
    if (!ul || !count) return;
    ul.replaceChildren();
    if (!q) {
      count.textContent = "";
      return;
    }
    count.textContent = hits.length ? t("search_hits").replace("{n}", String(hits.length)) : t("search_no_hits");
    for (const h of hits) {
      const li = document.createElement("li");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "search-hit";
      btn.dataset.id = h.unit_id;
      const main = document.createElement("span");
      main.textContent = `${h.unit_name || h.unit_id}${h.unit_type ? " — " + h.unit_type : ""}`;
      const sub = document.createElement("span");
      sub.className = "search-fields";
      const bits = [];
      if (h.path && h.path.length > 1) bits.push(h.path.slice(0, -1).join(" › "));
      bits.push(...(h.matches || []).map((m) => t("f_" + m)));
      sub.textContent = bits.join(" · ");
      btn.append(main, sub);
      btn.addEventListener("click", () => {
        selectUnit(h.unit_id);
        const node = [...document.querySelectorAll("#svg-zoom .ot-node")].find((n) => n.getAttribute("data-id") === h.unit_id);
        if (node && node.scrollIntoView) node.scrollIntoView({ block: "center", inline: "center" });
      });
      li.appendChild(btn);
      ul.appendChild(li);
    }
  }

  function applySearchDim() {
    const svg = $("#svg-zoom svg");
    if (!svg) return;
    const any = state.matches.size > 0;
    svg.querySelectorAll(".ot-node").forEach((n) => {
      const id = n.getAttribute("data-id");
      const match = state.matches.has(id);
      n.classList.toggle("ot-match", match);
      n.classList.toggle("ot-dim", any && !match);
    });
  }

  // --- Toolbar -------------------------------------------------------------------
  function wireToolbar() {
    $("#layout-select").addEventListener("change", async (ev) => {
      state.layout = ev.target.value;
      await renderSvg();
    });
    $("#scheme-select").addEventListener("change", async (ev) => {
      state.scheme = ev.target.value;
      await renderSvg();
    });
    $("#paper-select").addEventListener("change", updateExportLinks);
  }

  // Export-Links sind echte <a href> (statt Button+location): immer mit dem gewaehlten
  // Layout/Schema/Papier, per Rechtsklick kopierbar, screenreader-tauglich als Link.
  function updateExportLinks() {
    const base = state.current ? `/api/documents/${encodeURIComponent(state.current)}` : "";
    const svg = $("#export-svg");
    const pdf = $("#export-pdf");
    if (svg) {
      if (base) svg.setAttribute("href", `${base}/svg?layout=${encodeURIComponent(state.layout)}&scheme=${encodeURIComponent(state.scheme)}`);
      else svg.removeAttribute("href");
    }
    if (pdf) {
      const paper = $("#paper-select") ? $("#paper-select").value : "";
      if (base) pdf.setAttribute("href", `${base}/pdf?paper=${encodeURIComponent(paper)}&scheme=${encodeURIComponent(state.scheme)}&layout=${encodeURIComponent(state.layout)}`);
      else pdf.removeAttribute("href");
    }
  }

  // --- Versionsvergleich (UC 1b / W3) ---------------------------------------------
  function wireVergleich() {
    $("#cmp-run").addEventListener("click", () => {
      runCompare().catch((e) => {
        $("#cmp-status").className = "status err";
        $("#cmp-status").textContent = String((e && e.message) || e);
      });
    });
    $("#cmp-show").addEventListener("click", async () => {
      const c = state.lastCompare;
      if (!c) return;
      state.compare = { base: c.a, target: c.b };
      await viewDoc(c.b);
      activateTab("organigramm");
    });
  }

  function _fillCmpSelect(sel, preferUuid) {
    sel.replaceChildren();
    for (const d of state.docs) {
      const o = document.createElement("option");
      o.value = d.uuid;
      o.textContent = `${d.title || d.filename} · ${d.version || "—"} · #${d.uuid.slice(0, 8)}`;
      sel.appendChild(o);
    }
    if (preferUuid && state.docs.some((d) => d.uuid === preferUuid)) sel.value = preferUuid;
  }

  // Titel wie serverseitig normalisiert (D-48): gleiche Organigramme erkennen
  function titleKey(d) {
    return String((d && (d.title || d.filename)) || "")
      .split(/\s+/)
      .filter(Boolean)
      .join(" ")
      .toLowerCase();
  }

  // Vorbelegung: Neu = gerade angesehenes (sonst neuestes) Organigramm, Alt = der vorige Stand
  // desselben Organigramms (sonst der naechste Eintrag im Verlauf). Verlauf ist neu -> alt sortiert.
  function defaultComparePair() {
    const docs = state.docs;
    if (docs.length < 2) return [docs[0] ? docs[0].uuid : "", docs[0] ? docs[0].uuid : ""];
    const target = docs.find((d) => d.uuid === state.current) || docs[0];
    const idx = docs.indexOf(target);
    const older = docs.slice(idx + 1);
    const same = older.find((d) => titleKey(d) === titleKey(target));
    const base = same || older[0] || docs.find((d) => d !== target);
    return [base.uuid, target.uuid];
  }

  function loadVergleich() {
    const [a, b] = defaultComparePair();
    _fillCmpSelect($("#cmp-a"), a);
    _fillCmpSelect($("#cmp-b"), b);
    const enough = state.docs.length >= 2;
    $("#cmp-run").disabled = !enough;
    const status = $("#cmp-status");
    status.className = "status";
    status.textContent = enough ? "" : t("cmp_need_two");
  }

  async function runCompare() {
    const a = $("#cmp-a").value;
    const b = $("#cmp-b").value;
    const status = $("#cmp-status");
    if (!a || !b) return;
    if (a === b) {
      status.className = "status err";
      status.textContent = t("cmp_same");
      return;
    }
    status.className = "status";
    status.textContent = "…";
    const res = await apiJson(`/api/compare?a=${encodeURIComponent(a)}&b=${encodeURIComponent(b)}`);
    state.lastCompare = { a, b };
    const chips = $("#cmp-summary");
    chips.replaceChildren();
    const list = Object.entries(res.by_kind || {}).map(([k, n]) => `${t("kind_" + k) || k} ${n}`);
    status.textContent = t("cmp_status").replace("{count}", String(res.change_count)).replace("{list}", list.join(", ") || "—");
    for (const [k, n] of Object.entries(res.by_kind || {})) {
      const chip = document.createElement("span");
      chip.className = `chip mark-${k}`;
      chip.textContent = `${t("kind_" + k) || k}: ${n}`;
      chips.appendChild(chip);
    }
    const body = $("#cmp-body");
    body.replaceChildren();
    $("#cmp-empty").hidden = res.change_count > 0;
    for (const c of res.changes || []) {
      const tr = document.createElement("tr");
      const tdKind = document.createElement("td");
      const chip = document.createElement("span");
      chip.className = `chip mark-${c.kind}`;
      chip.textContent = t("kind_" + c.kind) || c.kind;
      tdKind.appendChild(chip);
      const tdName = document.createElement("td");
      tdName.textContent = c.name; // textContent: nie HTML aus Daten
      const tdDetail = document.createElement("td");
      tdDetail.textContent = c.detail;
      tr.append(tdKind, tdName, tdDetail);
      body.appendChild(tr);
    }
    $("#cmp-show").disabled = res.change_count === 0;
  }

  // --- Tabs ----------------------------------------------------------------------
  function wireTabs() {
    document.querySelectorAll(".tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        if (tab.disabled) return;
        const name = tab.getAttribute("data-tab");
        if (name === "einstellungen") toggleSettingsPanel(); // wie fox_netmap: Seiten-Panel statt Vollseite
        else activateTab(name);
      });
    });
    $("#btn-close-settings").addEventListener("click", () => { $("#tab-einstellungen").hidden = true; });
  }

  function toggleSettingsPanel() {
    const panel = $("#tab-einstellungen");
    panel.hidden = !panel.hidden;
    if (!panel.hidden) loadEinstellungen();
  }

  // Optionen (Toolbar) wie fox_netmap immer sichtbar; ohne Dokument deaktiviert
  function setToolbarEnabled(on) {
    for (const id of ["layout-select", "scheme-select", "search", "paper-select", "zoom-in", "zoom-out", "zoom-reset", "export-svg", "export-pdf"]) {
      const el = document.getElementById(id);
      if (el) el.disabled = !on;
    }
  }

  function activateTab(name) {
    document.querySelectorAll(".tab").forEach((t) => {
      const on = t.getAttribute("data-tab") === name;
      t.classList.toggle("active", on);
      if (on) t.setAttribute("aria-current", "page");
      else t.removeAttribute("aria-current");
    });
    document.querySelectorAll("main > section").forEach((sec) => {
      sec.hidden = sec.id !== "tab-" + name;
    });
    if (name === "organigramm" && !state.userAdjusted) fitToView(); // war im verdeckten Tab ohne Groesse
    if (name === "erstellen") loadErstellen();
    if (name === "bericht") loadBericht();
    if (name === "editor") loadEditor();
    if (name === "vergleich") loadVergleich();
    if (name === "pseudonym") loadPseudo();
    if (name === "freigabe") loadFreigabe();
  }

  // --- Erstellen: Organigramm aus PDF (W13 / UC 9, D-57) ---------------------------------
  const IMPORT_TYPES = ["Bundesministerium", "Ministerium", "Behörde", "Staatssekretär", "Parlamentarischer Staatssekretär", "Abteilung", "Unterabteilung", "Referatsgruppe", "Gruppe", "Referat", "Stabsstelle", "Stabsreferat", "Projektgruppe", "Arbeitsgruppe", "Sonderaufgabe", "Beauftragte", "Gremium", "Personalrat", "Dezernat", "Amt", "Fachbereich", "Fachdienst", "Sachgebiet"];

  function wireErstellen() {
    $("#import-run").addEventListener("click", () => runImport().catch(() => {}));
    $("#import-save").addEventListener("click", () => saveImport(false).catch(() => {}));
    $("#import-save-embedded").addEventListener("click", () => saveImport(true).catch(() => {}));
    $("#import-only-unsure").addEventListener("change", renderImportTable);
    $("#import-pdf").addEventListener("change", (ev) => {
      state.importDoc = ev.target.value;
      state.importResult = null;
      $("#import-result").hidden = true;
      $("#import-status").textContent = "";
    });
    const dl = $("#import-types");
    for (const ty of IMPORT_TYPES) {
      const o = document.createElement("option");
      o.value = ty;
      dl.appendChild(o);
    }
  }

  function loadErstellen() {
    const pdfs = state.docs.filter((d) => d.format === "pdf");
    const sel = $("#import-pdf");
    sel.replaceChildren();
    for (const d of pdfs) {
      const o = document.createElement("option");
      o.value = d.uuid;
      o.textContent = docLabel(d);
      sel.appendChild(o);
    }
    $("#import-none").hidden = pdfs.length > 0;
    $("#import-run").disabled = pdfs.length === 0;
    const cur = state.docs.find((d) => d.uuid === state.current);
    const want = state.importDoc || (cur && cur.format === "pdf" ? cur.uuid : pdfs[0] && pdfs[0].uuid);
    if (want && pdfs.some((d) => d.uuid === want)) sel.value = want;
    state.importDoc = sel.value || null;
  }

  async function openImport(uuid) {
    state.importDoc = uuid;
    state.importResult = null;
    $("#import-result").hidden = true;
    activateTab("erstellen");
    await runImport();
  }

  async function runImport() {
    const uuid = $("#import-pdf").value || state.importDoc;
    const status = $("#import-status");
    if (!uuid) return;
    status.className = "status";
    status.textContent = t("import_running");
    try {
      const res = await apiJson(`/api/import/pdf/${encodeURIComponent(uuid)}/analyse`, { method: "POST" });
      for (const u of res.units || []) {
        u.include = true;
        u.confirmed = u.confidence !== "unsicher";
      }
      state.importDoc = uuid;
      state.importResult = res;
      status.textContent = "";
      renderImport();
    } catch (err) {
      status.className = "status err";
      status.textContent = String(err.message || err);
      $("#import-result").hidden = true;
    }
  }

  function renderImport() {
    const res = state.importResult;
    if (!res) return;
    $("#import-result").hidden = false;
    const embedded = res.strategy === "eingebettet";
    $("#import-embedded").hidden = !embedded;
    $("#import-layout").hidden = embedded;
    const n = res.units.length;
    const unsure = res.units.filter((u) => u.confidence === "unsicher").length;
    $("#import-summary").textContent = embedded
      ? t("import_sum_embedded").replace("{n}", String(n)).replace("{file}", res.embedded_name || "")
      : t("import_sum_layout").replace("{n}", String(n)).replace("{u}", String(unsure));
    if (!embedded) {
      $("#import-title").value = res.title || "";
      $("#import-version").value = res.version || "";
      renderImportTable();
    }
  }

  function importCheck() {
    const units = (state.importResult && state.importResult.units) || [];
    const used = units.filter((u) => u.include);
    const keys = new Set(used.map((u) => u.key));
    const open = used.filter((u) => u.confidence === "unsicher" && !u.confirmed).length;
    const orphan = used.filter((u) => u.parent && !keys.has(u.parent)).length;
    const msgs = [];
    if (!used.length) msgs.push(t("import_need_one"));
    if (open) msgs.push(t("import_open").replace("{n}", String(open)));
    if (orphan) msgs.push(t("import_orphan").replace("{n}", String(orphan)));
    $("#import-check").textContent = msgs.join(" ");
    $("#import-save").disabled = msgs.length > 0;
  }

  function renderImportTable() {
    const res = state.importResult;
    const body = $("#import-body");
    body.replaceChildren();
    if (!res) return;
    const only = $("#import-only-unsure").checked;
    const parentOptions = [["", t("import_top")], ...res.units.map((u) => [u.key, u.name])];
    for (const u of res.units) {
      if (only && u.confidence !== "unsicher") continue;
      const tr = document.createElement("tr");
      tr.className = u.confidence === "unsicher" ? "import-unsure" : "";
      const cell = (el) => {
        const td = document.createElement("td");
        td.appendChild(el);
        tr.appendChild(td);
        return td;
      };
      const take = document.createElement("input");
      take.type = "checkbox";
      take.checked = u.include;
      take.setAttribute("aria-label", t("import_col_take") + ": " + u.name);
      take.addEventListener("change", () => {
        u.include = take.checked;
        importCheck();
      });
      cell(take);
      const conf = document.createElement("div");
      const badge = document.createElement("span");
      badge.className = "badge " + (u.confidence === "unsicher" ? "warn" : "ok");
      badge.textContent = t("conf_" + u.confidence);
      conf.appendChild(badge);
      const why = document.createElement("div");
      why.className = "import-reasons";
      why.textContent = (u.reasons || []).join(" · ");
      conf.appendChild(why);
      cell(conf);
      for (const [field, label, list] of [
        ["name", "import_col_name", null],
        ["type", "import_col_type", "import-types"],
        ["alt_name", "import_col_code", null],
      ]) {
        const inp = document.createElement("input");
        inp.type = "text";
        inp.value = u[field] || "";
        inp.setAttribute("aria-label", t(label) + ": " + u.name);
        if (list) inp.setAttribute("list", list);
        inp.addEventListener("change", () => {
          u[field] = inp.value;
        });
        cell(inp);
      }
      const sel = document.createElement("select");
      sel.setAttribute("aria-label", t("import_col_parent") + ": " + u.name);
      for (const [k, label] of parentOptions) {
        if (k === u.key) continue;
        const o = document.createElement("option");
        o.value = k;
        o.textContent = label;
        sel.appendChild(o);
      }
      sel.value = u.parent || "";
      sel.addEventListener("change", () => {
        u.parent = sel.value;
        importCheck();
      });
      cell(sel);
      const ok = document.createElement("input");
      ok.type = "checkbox";
      ok.checked = !!u.confirmed;
      ok.disabled = u.confidence !== "unsicher";
      ok.setAttribute("aria-label", t("import_col_ok") + ": " + u.name);
      ok.addEventListener("change", () => {
        u.confirmed = ok.checked;
        importCheck();
      });
      cell(ok);
      const pos = document.createElement("span");
      pos.textContent = (u.positions || []).map((p) => p.role).join(", ") || "—";
      cell(pos);
      body.appendChild(tr);
    }
    importCheck();
  }

  async function saveImport(embedded) {
    const uuid = state.importDoc;
    const status = $("#import-status");
    if (!uuid || !state.importResult) return;
    const payload = embedded
      ? { embedded: true }
      : {
          format: $("#import-format").value,
          title: $("#import-title").value,
          version: $("#import-version").value,
          units: state.importResult.units,
        };
    status.className = "status";
    status.textContent = "…";
    try {
      const data = await apiJson(`/api/import/pdf/${encodeURIComponent(uuid)}/save`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      status.className = "status ok";
      status.textContent = t("import_saved");
      await loadDocs();
      if (data.created && data.created.length) {
        await viewDoc(data.created[0].uuid);
        activateTab("organigramm");
      }
    } catch (err) {
      status.className = "status err";
      status.textContent = String(err.message || err);
    }
  }

  // --- Bericht (UC2) ---------------------------------------------------------------
  function wireBericht() {
    /* Auswahl ueber das aktuelle Organigramm oben (selectCurrent) */
  }

  // --- Freigabeprozess (UC7 / Welle 8) ----------------------------------------------
  const STATUS_ORDER = { entwurf: 0, in_pruefung: 1, freigegeben: 2 };

  function wireFreigabe() {
    $("#freigabe-einreichen").addEventListener("click", () => setStatus("in_pruefung"));
    $("#freigabe-freigeben").addEventListener("click", () => setStatus("freigegeben"));
    $("#freigabe-zurueck").addEventListener("click", () => setStatus("entwurf"));
  }

  function loadFreigabe() {
    renderFreigabe();
  }

  function renderFreigabe() {
    const uuid = state.current;
    const body = $("#freigabe-body");
    body.replaceChildren();
    const role = state.role || "admin"; // ohne Auth: lokal alles erlaubt
    const rank = { view: 1, editor: 2, admin: 3 }[role] || 3;
    for (const d of state.docs) {
      const tr = document.createElement("tr");
      const tdT = document.createElement("td");
      tdT.textContent = d.title || d.filename;
      const tdV = document.createElement("td");
      tdV.textContent = d.version || "—";
      const tdS = document.createElement("td");
      tdS.appendChild(statusBadge(d.status));
      tr.append(tdT, tdV, tdS);
      body.appendChild(tr);
    }
    const cur = state.docs.find((d) => d.uuid === uuid);
    const st = (cur && cur.status) || "entwurf";
    $("#freigabe-einreichen").disabled = !(st === "entwurf" && rank >= 2);
    $("#freigabe-freigeben").disabled = !(st === "in_pruefung" && rank >= 3);
    $("#freigabe-zurueck").disabled = !(st !== "entwurf" && rank >= 3);
  }

  async function setStatus(next) {
    const uuid = state.current;
    const status = $("#freigabe-status");
    if (!uuid) return;
    status.className = "status";
    status.textContent = "…";
    try {
      await apiJson(`/api/documents/${encodeURIComponent(uuid)}/status`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: next }),
      });
      status.className = "status ok";
      status.textContent = `${t("freigabe_ok")}: ${t("status_" + next)}`;
      await loadDocs();
      loadFreigabe();
    } catch (err) {
      status.className = "status err";
      status.textContent = String(err.message || err);
    }
  }

  // --- Einstellungen: Laufzeit-Einstellungen (D-38, Vorbild fox_netmap) + Benutzer & Rollen (UC7 / W8) ---
  const SETTINGS_FIELDS = [
    ["#st-theme", "theme"],
    ["#st-lang", "lang"],
    ["#st-max-upload-mb", "max_upload_mb"],
    ["#st-max-files", "max_files_per_request"],
    ["#st-retention-days", "retention_days"],
    ["#st-max-documents", "max_documents"],
  ];

  function wireEinstellungen() {
    $("#settings-form").addEventListener("submit", saveSettings);
    $("#user-add").addEventListener("click", addUser);
  }

  async function loadSettings() {
    const msg = $("#settings-msg");
    const isAdmin = !state.role || state.role === "admin";
    try {
      const s = await apiJson("/api/settings");
      for (const [id, key] of SETTINGS_FIELDS) {
        const el = $(id);
        if (el && s[key] !== undefined) el.value = s[key];
      }
      msg.textContent = "";
    } catch (err) {
      msg.className = "status err";
      msg.textContent = String(err.message || err);
    }
    // nur admin darf aendern (ohne Auth: lokal alles erlaubt)
    $("#settings-form").querySelectorAll("input, select, button").forEach((el) => {
      el.disabled = !isAdmin;
    });
  }

  async function saveSettings(e) {
    e.preventDefault();
    const msg = $("#settings-msg");
    const body = {};
    for (const [id, key] of SETTINGS_FIELDS) {
      const el = $(id);
      body[key] = el.type === "number" ? Number(el.value) : el.value;
    }
    try {
      // W10/R9: Retention/Cap senken kann Dokumente loeschen — erst dry_run, dann mit Zahl nachfragen
      if ("retention_days" in body || "max_documents" in body) {
        const dry = await apiJson("/api/settings?dry_run=1", {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        });
        if (dry.would_delete > 0 && !window.confirm(t("st_confirm_delete").replace("{n}", String(dry.would_delete)))) {
          msg.className = "status";
          msg.textContent = t("st_aborted");
          return;
        }
      }
      await apiJson("/api/settings", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      msg.className = "status ok";
      msg.textContent = t("st_saved");
      // Theme + Sprache sofort anwenden
      if (body.theme === "auto") {
        storage.remove("orgtool-theme");
        document.documentElement.setAttribute("data-theme", "auto");
        applyMapTheme();
      } else if (body.theme) {
        setTheme(body.theme);
      }
      if (body.lang) {
        storage.set("orgtool-lang", body.lang);
        applyI18n();
        msg.textContent = t("st_saved");
      }
    } catch (err) {
      msg.className = "status err";
      msg.textContent = String(err.message || err);
    }
  }

  async function loadEinstellungen() {
    await loadSettings();
    const status = $("#einst-status");
    const body = $("#user-body");
    body.replaceChildren();
    if (state.role && state.role !== "admin") {
      status.className = "status err";
      status.textContent = t("einst_admin_only");
      return;
    }
    try {
      const r = await apiJson("/api/users");
      status.textContent = "";
      for (const u of r.users || []) {
        const tr = document.createElement("tr");
        const tdN = document.createElement("td");
        tdN.textContent = u.name;
        const tdR = document.createElement("td");
        tdR.textContent = t("role_" + u.role);
        const tdA = document.createElement("td");
        const del = document.createElement("button");
        del.type = "button";
        del.className = "btn";
        del.textContent = t("action_delete");
        del.addEventListener("click", async () => {
          try {
            await apiJson(`/api/users/${encodeURIComponent(u.name)}`, { method: "DELETE" });
            status.className = "status ok";
            status.textContent = t("user_deleted");
            loadEinstellungen();
          } catch (err) {
            status.className = "status err";
            status.textContent = String(err.message || err);
          }
        });
        tdA.appendChild(del);
        tr.append(tdN, tdR, tdA);
        body.appendChild(tr);
      }
    } catch (err) {
      status.className = "status err";
      status.textContent = String(err.message || err);
    }
  }

  async function addUser() {
    const status = $("#einst-status");
    const name = $("#user-name").value.trim();
    const password = $("#user-pass").value;
    const role = $("#user-role").value;
    try {
      await apiJson("/api/users", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, password, role }),
      });
      status.className = "status ok";
      status.textContent = t("user_saved");
      $("#user-name").value = "";
      $("#user-pass").value = "";
      loadEinstellungen();
    } catch (err) {
      status.className = "status err";
      status.textContent = String(err.message || err);
    }
  }

  // --- Pseudonymisieren (UC5 / Welle 6) ---------------------------------------------
  function wirePseudo() {
    $("#pseudo-create").addEventListener("click", async () => {
      const uuid = state.current;
      const status = $("#pseudo-status");
      if (!uuid) return;
      status.className = "status";
      status.textContent = "…";
      try {
        const data = await apiJson(`/api/documents/${encodeURIComponent(uuid)}/pseudonymize`, { method: "POST" });
        status.className = "status ok";
        status.textContent = t("pseudo_done");
        await loadDocs();
        // Schritt 2 heisst "ansehen": die neue Fassung gleich in der Karte zeigen
        if (data && data.created && data.created.length) {
          await viewDoc(data.created[0].uuid);
          activateTab("organigramm");
        }
      } catch (err) {
        status.className = "status err";
        status.textContent = String(err.message || err);
      }
    });
  }

  function loadPseudo() {
    const d = state.docs.find((x) => x.uuid === state.current);
    $("#pseudo-current").textContent = d ? docLabel(d) : t("no_doc");
    updatePseudoLinks();
  }

  function updatePseudoLinks() {
    const uuid = state.current;
    const base = uuid ? `/api/documents/${encodeURIComponent(uuid)}` : "";
    for (const [id, path] of [["pseudo-file", "/file"], ["pseudo-svg", "/svg"], ["pseudo-pdf", "/pdf"]]) {
      const a = $("#" + id);
      if (a) {
        if (base) a.setAttribute("href", `${base}${path}?pseudo=1`);
        else a.removeAttribute("href");
      }
    }
    $("#pseudo-create").disabled = !uuid;
  }

  // --- Editor (UC 8: Syntax-Check & Formatieren) --------------------------------
  function wireEditor() {
    $("#editor-reload").addEventListener("click", () => {
      loadEditorDoc().catch((e) => setEditorStatus(String((e && e.message) || e), true));
    });
    $("#editor-check").addEventListener("click", () => {
      runEditorCheck().catch((e) => setEditorStatus(String((e && e.message) || e), true));
    });
    $("#editor-format").addEventListener("click", () => {
      runEditorFormat().catch((e) => setEditorStatus(String((e && e.message) || e), true));
    });
    $("#editor-load").addEventListener("click", () => {
      loadEditorAsDoc().catch((e) => setEditorStatus(String((e && e.message) || e), true));
    });
  }

  // Beim Tabwechsel nur nachladen, wenn ein anderes Organigramm aktuell ist - sonst gingen
  // ungespeicherte Aenderungen im Textfeld verloren
  function loadEditor() {
    if (state.current && state.editorDoc !== state.current) loadEditorDoc().catch(() => {});
  }

  function editorFilename() {
    const d = state.docs.find((x) => x.uuid === state.editorDoc);
    return (d && d.filename) || "organigramm.json";
  }

  async function loadEditorDoc() {
    const uuid = state.current;
    if (!uuid) return;
    state.editorDoc = uuid;
    const resp = await window.fetch(`/api/documents/${encodeURIComponent(uuid)}/file`);
    if (!resp.ok) throw new Error(resp.statusText);
    $("#editor").value = await resp.text();
    const d = state.docs.find((x) => x.uuid === uuid);
    setEditorStatus(t("editor_loaded").replace("{filename}", d ? d.filename : uuid).replace("{format}", d ? d.format : ""));
  }

  async function editDoc(uuid) {
    await viewDoc(uuid);
    await loadEditorDoc();
    activateTab("editor");
  }

  function setEditorStatus(msg, isErr) {
    const s = $("#editor-status");
    s.className = isErr ? "status err" : "status ok";
    s.textContent = msg;
  }

  function renderEditorErrors(errors) {
    const ul = $("#editor-errors");
    ul.replaceChildren();
    for (const e of errors || []) {
      const li = document.createElement("li");
      // textContent statt innerHTML: Fehlermeldungen duerfen nie als HTML gerendert werden
      li.textContent = e.line
        ? t("editor_err_line").replace("{line}", String(e.line)).replace("{col}", String(e.col)).replace("{msg}", e.message)
        : t("editor_err_noline").replace("{msg}", e.message);
      ul.appendChild(li);
    }
  }

  function editorPayload() {
    return { filename: editorFilename(), content: $("#editor").value };
  }

  async function runEditorCheck() {
    setEditorStatus("…");
    const res = await apiJson("/api/check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(editorPayload()),
    });
    renderEditorErrors(res.errors);
    if (res.ok) {
      setEditorStatus(t("editor_ok").replace("{format}", res.format).replace("{units}", String(res.unit_count)).replace("{posts}", String(res.position_count)));
    } else {
      setEditorStatus(t("editor_err").replace("{count}", String((res.errors || []).length)), true);
    }
  }

  async function runEditorFormat() {
    setEditorStatus("…");
    const res = await apiJson("/api/format", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(editorPayload()),
    });
    renderEditorErrors(res.errors);
    if (res.ok) {
      $("#editor").value = res.content;
      setEditorStatus(t("editor_ok").replace("{format}", res.format).replace("{units}", String(res.unit_count || 0)).replace("{posts}", String(res.position_count || 0)));
    } else {
      setEditorStatus(t("editor_err").replace("{count}", String((res.errors || []).length)), true);
    }
  }

  async function loadEditorAsDoc() {
    setEditorStatus("…");
    const name = editorFilename();
    const file = new File([$("#editor").value], name, { type: name.endsWith(".json") ? "application/json" : "text/turtle" });
    const fd = new FormData();
    fd.append("files", file);
    const resp = await window.fetch("/api/documents", { method: "POST", body: fd });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || resp.statusText);
    if (data.errors && data.errors.length) {
      renderEditorErrors(data.errors.map((e) => ({ line: 0, col: 0, message: `${e.filename}: ${e.error}` })));
      setEditorStatus(t("editor_saved_err").replace("{msg}", data.errors.map((e) => e.error).join("; ")), true);
      return;
    }
    renderEditorErrors([]);
    await loadDocs();
    const c = data.created[0];
    setEditorStatus(t("editor_saved").replace("{title}", c.title || c.filename).replace("{version}", c.version || "—"));
    await viewDoc(c.uuid);
    activateTab("organigramm");
  }

  function loadBericht() {
    renderBericht().catch(() => {});
  }

  async function renderBericht() {
    const uuid = state.current;
    const status = $("#bericht-status");
    if (!uuid) {
      status.textContent = "";
      return;
    }
    status.className = "status";
    status.textContent = "…";
    try {
      const rep = await apiJson(`/api/documents/${encodeURIComponent(uuid)}/report`);
      renderBerichtData(uuid, rep);
      status.textContent = "";
    } catch (err) {
      status.className = "status err";
      status.textContent = String(err.message || err);
    }
  }

  function renderBerichtData(uuid, rep) {
    const chips = $("#bericht-summary");
    chips.replaceChildren();
    const chip = (label, cls) => {
      const el = document.createElement("span");
      el.className = "chip " + cls;
      el.textContent = label;
      chips.appendChild(el);
    };
    chip(`${rep.finding_count} ${t("bericht_findings")}`, rep.finding_count ? "warn" : "ok");
    for (const [k, n] of Object.entries(rep.by_kind || {})) chip(`${t("kind_" + k) || k}: ${n}`, "mut");
    renderMetrics(uuid, rep.metrics);
    const body = $("#bericht-body");
    body.replaceChildren();
    $("#bericht-empty").hidden = rep.finding_count > 0;
    for (const f of rep.findings || []) {
      const tr = document.createElement("tr");
      const sev = document.createElement("td");
      const badge = document.createElement("span");
      badge.className = "badge " + (f.severity === "warnung" ? "warn" : "ok");
      badge.textContent = t("sev_" + f.severity) || f.severity;
      sev.appendChild(badge);
      const kind = document.createElement("td");
      kind.textContent = t("kind_" + f.kind) || f.kind;
      const unit = document.createElement("td");
      unit.textContent = f.unit_name;
      const detail = document.createElement("td");
      detail.textContent = f.detail;
      const actions = document.createElement("td");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn";
      btn.textContent = t("action_show_map");
      btn.addEventListener("click", () => {
        activateTab("organigramm");
        viewDoc(uuid)
          .then(() => selectUnit(f.unit_id))
          .catch(() => {});
      });
      actions.appendChild(btn);
      tr.append(sev, kind, unit, detail, actions);
      body.appendChild(tr);
    }
  }

  // --- Boot ----------------------------------------------------------------------
  let booted = false;

  async function boot() {
    if (booted) return; // idempotent: doppeltes DOMContentLoaded darf Listener nicht doppelt anhaengen
    booted = true;
    try {
      await bootInner();
    } catch (err) {
      const status = $("#upload-status");
      if (status) {
        status.className = "status err";
        status.textContent = "Fehler beim Laden: " + (err && err.message ? err.message : String(err));
      }
    }
  }

  async function bootInner() {
    try {
      const meta = await apiJson("/api/meta");
      window.__orgtool_meta_lang = meta.lang; // Server-Default Sprache (Einstellungen-Tab, D-38)
      window.__orgtool_meta_theme = meta.theme; // Server-Default Theme
      $("#brand-ver").textContent = `v${meta.version}`;
      document.title = `fox_orgtool v${meta.version}`;
      state.role = meta.role || null; // UC7: Rolle aus der Auth-Middleware (null = Auth aus)
      state.examples = String(meta.examples || "")
        .split(",")
        .filter(Boolean);
      state.user = meta.user || null;
    } catch (e) {
      /* Meta optional */
    }
    initTheme();
    applyI18n();
    $("#theme-toggle").addEventListener("click", toggleTheme);
    wireDropzone();
    wireZoom();
    wireSearch();
    wireToolbar();
    wireTabs();
    setToolbarEnabled(false); // Toolbar sichtbar, aber ohne Dokument deaktiviert
    wireBericht();
    wireErstellen();
    wirePseudo();
    wireFreigabe();
    wireEinstellungen();
    wireEditor();
    wireVergleich();
    try {
      await loadDocs();
    } catch (e) {
      const status = $("#upload-status");
      status.className = "status err";
      status.textContent = String(e.message || e);
    }
    $("#current-doc").addEventListener("change", (ev) => {
      selectCurrent(ev.target.value).catch(() => {});
    });
    for (const name of ["bund", "kommune"]) {
      const b = $("#example-" + name);
      if (b) b.addEventListener("click", () => loadExample(name));
    }
    fillCurrentDoc();
    const start = startDoc();
    if (start) viewDoc(start).catch(() => {});
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
