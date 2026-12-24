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
    createMode: "pdf", // Tab Erstellen: "pdf" (W13) oder "wiz" (W15)
    vorlagen: null, // W15: Ebenen/Typen/Rollen je Traeger vom Server
    wiz: null, // W15: Antworten des Assistenten (nur im Speicher)
    pending: null, // D-73: ungespeicherte Darstellung {order: {eltern: [ids]}, colors: {id: "#rrggbb"}}
    showRels: true, // D-73: Querbeziehungen in der Karte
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
    if (resp.status === 401) {
      // Login-Pflicht: abgelaufen/fehlend. Beim Lesen zur Anmeldung; beim Speichern hier bleiben,
      // sonst gehen die Eingaben im Formular verloren (W62, D-109)
      const methode = String((opts && opts.method) || "GET").toUpperCase();
      if (methode === "GET" || methode === "HEAD") window.location.href = "/login";
      else {
        sitzungAbgelaufen(true);
        throw new Error(t("sitzung_abgelaufen"));
      }
    }
    if (!resp.ok) {
      let detail = resp.statusText;
      try {
        detail = (await resp.json()).detail || detail;
      } catch (e) {
        /* nicht-JSON-Fehler */
      }
      throw new Error(detail);
    }
    sitzungAbgelaufen(false); // wieder angemeldet (z. B. in einem anderen Tab): Hinweis weg
    return resp.json();
  }

  // Hinweis oben auf der Seite, wenn Speichern an einer abgelaufenen Sitzung scheitert (W62)
  function sitzungAbgelaufen(zeigen) {
    let el = document.getElementById("sitzung-hinweis");
    if (!zeigen) {
      if (el) el.remove();
      return;
    }
    if (!el) {
      el = document.createElement("p");
      el.id = "sitzung-hinweis";
      el.className = "status err";
      el.setAttribute("role", "alert");
      const link = document.createElement("a");
      link.href = "/login";
      link.target = "_blank";
      link.rel = "noopener";
      el.append(document.createElement("span"), " ", link);
      (document.getElementById("main") || document.body).prepend(el);
    }
    el.firstChild.textContent = t("sitzung_abgelaufen");
    el.lastChild.textContent = t("sitzung_neu_anmelden");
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
    // D-80: In der Kopfzeile wird ein langer Titel gekuerzt; der volle Titel steht im Tooltip
    sel.title = sel.selectedOptions[0] ? sel.selectedOptions[0].textContent : "";
    const has = state.docs.length > 0;
    $("#docbar").hidden = !has;
    $("#tab-organigramm").classList.toggle("has-docs", has);
    // Einstieg (Beispiele) bleibt erreichbar, solange kein Dokument ausgewaehlt ist (Kai)
    // D-117: Beispiele passend zur Organisationsart; bei der eigenen Organisation alle
    const passend = WIZ_BEISPIELE[aktiveOrgArt()] || WIZ_BEISPIELE.verwaltung;
    let sichtbar = 0;
    for (const name of ["bund", "kommune", "unternehmen", "vhs"]) {
      const b = $("#example-" + name);
      const zeigen = state.examples.includes(name) && passend.includes(name);
      if (b) b.hidden = !zeigen;
      if (zeigen) sichtbar++;
    }
    $("#first-steps").hidden = !!state.current || !sichtbar;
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
      // D-86: KIRAS-Datei als neues Organigramm uebernommen, Hinweise zaehlen
      for (const c of (data.created || []).filter((x) => x.kiras)) {
        const k = (c.kiras.notes || []).length;
        status.textContent += " · " + t(k ? "upload_kiras_notes" : "upload_kiras").replace("{n}", String(k));
        if (k) status.textContent += " " + c.kiras.notes.slice(0, 5).join("; ") + (k > 5 ? " …" : "");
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

  // --- App-Huelle (D-62): Hochladen, Export-Menue, Strg+K / Cmd+K, Ablegen im Fenster --------
  const IS_MAC = /mac|iphone|ipad/i.test(
    (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || navigator.userAgent || ""
  );

  function isTyping(el) {
    if (!el || el === document.body) return false;
    const tag = (el.tagName || "").toLowerCase();
    return tag === "input" || tag === "textarea" || tag === "select" || el.isContentEditable;
  }

  function setExportOpen(open) {
    const btn = $("#export-btn");
    const pop = $("#export-pop");
    if (!btn || !pop) return;
    pop.hidden = !open;
    btn.setAttribute("aria-expanded", open ? "true" : "false");
  }

  function labelShortcut() {
    const kbd = $("#search-kbd");
    if (kbd) kbd.textContent = IS_MAC ? "⌘K" : t("kbd_ctrl") + " K";
    $("#search").setAttribute("aria-keyshortcuts", IS_MAC ? "Meta+K" : "Control+K");
  }

  function wireShell() {
    $("#upload-btn").addEventListener("click", () => $("#file-input").click());
    // Kuerzel je System: Mac Cmd+K, sonst Strg+K (Ctrl+K in Englisch); nur ausserhalb von Eingabefeldern
    labelShortcut();
    document.addEventListener("keydown", (ev) => {
      const mod = IS_MAC ? ev.metaKey : ev.ctrlKey;
      if (mod && !ev.altKey && !ev.shiftKey && String(ev.key).toLowerCase() === "k" && !isTyping(ev.target)) {
        const input = $("#search");
        if (!input || input.disabled) return;
        ev.preventDefault();
        activateTab("organigramm");
        input.focus();
        input.select();
        return;
      }
      if (ev.key === "Escape") {
        const pop = $("#export-pop");
        if (pop && !pop.hidden) {
          setExportOpen(false);
          $("#export-btn").focus();
        } else if (!$("#detail").hidden && ($("#detail").contains(ev.target) || $("#svg-wrap").contains(ev.target))) {
          // Esc im Panel oder auf der Karte (nach Klick liegt der Fokus auf der Einheit)
          const fromPanel = $("#detail").contains(ev.target);
          closeDetail();
          if (fromPanel) $("#svg-wrap").focus();
        }
      }
    });
    // Zur Karte erst beim Tippen, nicht schon beim Fokus: Fokus kommt auch ungewollt ins Feld
    // (Tab-Taste nach der Organigramm-Auswahl, Klick, der nach dem Schliessen der Auswahlliste
    // durchfaellt) und riss dann aus Editor, Bericht usw. heraus (Kai, 2026-12-10).
    $("#export-btn").addEventListener("click", () => setExportOpen($("#export-pop").hidden));
    document.addEventListener("click", (ev) => {
      const menu = ev.target && ev.target.closest ? ev.target.closest(".export-menu") : null;
      if (!menu) setExportOpen(false);
    });
    // Dateien im ganzen Fenster ablegen, nicht nur auf der Upload-Flaeche
    const overlay = $("#drop-overlay");
    let depth = 0;
    const hasFiles = (ev) => ev.dataTransfer && Array.from(ev.dataTransfer.types || []).includes("Files");
    document.addEventListener("dragenter", (ev) => {
      if (!hasFiles(ev)) return;
      depth += 1;
      overlay.hidden = false;
    });
    document.addEventListener("dragleave", () => {
      depth = Math.max(0, depth - 1);
      if (!depth) overlay.hidden = true;
    });
    document.addEventListener("dragover", (ev) => {
      if (hasFiles(ev)) ev.preventDefault();
    });
    document.addEventListener("drop", (ev) => {
      depth = 0;
      overlay.hidden = true;
      if (!hasFiles(ev) || ev.defaultPrevented) return;
      ev.preventDefault();
      $("#file-input").files = ev.dataTransfer.files;
      activateTab("organigramm");
      upload();
    });
  }

  // --- Viewer ------------------------------------------------------------------
  function hideViewer() {
    $("#viewer").hidden = true;
    closeDetail();
    storage.remove("orgt_last_doc");
    setToolbarEnabled(false);
    state.current = null;
    state.doc = null;
    state.selected = null;
  }

  async function viewDoc(uuid) {
    if (state.current && state.current !== uuid) closeDetail(); // anderes Dokument: Auswahl gilt nicht mehr
    if (state.current !== uuid) setPending(null); // ungespeicherte Darstellung gilt nur fuer ihr Dokument
    state.current = uuid;
    storage.set("orgt_last_doc", uuid);
    const cur = $("#current-doc");
    if (cur) cur.value = uuid;
    if (!state.compare || state.compare.target !== uuid) state.compare = null;
    const doc = await apiJson(`/api/documents/${encodeURIComponent(uuid)}`);
    state.doc = doc;
    syncMatrixOption(doc);
    $("#viewer").hidden = false;
    setToolbarEnabled(true);
    $("#viewer-title").textContent = `${doc.title || "—"} · ${doc.version || "—"}`;
    renderViewerStatus();
    // PDF-Uploads (W14): das hochgeladene PDF selbst anzeigen statt leerer Organigramm-Karte (Kai)
    const isPdf = doc.source_format === "pdf";
    const mapToolbar = document.querySelector(".map-toolbar");
    if (mapToolbar) mapToolbar.hidden = isPdf;
    const ps = $("#paper-select");
    if (ps && doc.paper_size && [...ps.options].some((o) => o.value === doc.paper_size.toUpperCase())) {
      ps.value = doc.paper_size.toUpperCase(); // DIN-Format aus dem Dokument vorbelegen
    }
    prefillWatermark(doc, uuid);
    if (isPdf) renderPdfViewer(uuid);
    else await renderSvg();
    fillCurrentDoc(); // first-steps ausblenden, solange ein Dokument ausgewaehlt ist
    writeHash();
  }

  // Adresse #doc=<uuid>&tab=<tab> (Kai, 2026-12-10): Safari lud die Seite beim Wechsel des
  // Organigramms neu, danach stand man immer im Tab Organigramm. Jetzt (1) Adresse per
  // history.replaceState statt location.hash (keine Fragment-Navigation, kein Verlaufseintrag)
  // und (2) der offene Tab steht mit in der Adresse und wird beim Laden wiederhergestellt.
  function activeTabName() {
    const active = document.querySelector(".tab.active");
    return active ? active.getAttribute("data-tab") : "organigramm";
  }

  function writeHash() {
    let hash = "";
    if (state.current) {
      const tab = activeTabName();
      hash = `#doc=${state.current}` + (tab && tab !== "organigramm" && tab !== "einstellungen" ? `&tab=${tab}` : "");
    }
    const url = window.location.pathname + window.location.search + hash;
    try {
      window.history.replaceState(window.history.state, "", url);
    } catch (e) {
      window.location.hash = hash; // Rueckfall, falls replaceState nicht erlaubt ist
    }
  }

  function tabFromHash() {
    const m = window.location.hash.match(/[#&]tab=([a-z]+)/);
    if (!m || m[1] === "einstellungen") return null;
    const btn = document.querySelector(`.tab[data-tab="${m[1]}"]`);
    return btn && !btn.disabled && !btn.hidden ? m[1] : null;
  }

  // PDF selbst im Viewer einbetten (Kai: "man sieht einfach das hochgeladene PDF")
  function renderPdfViewer(uuid) {
    const wrap = $("#svg-zoom");
    wrap.replaceChildren();
    const emb = document.createElement("embed");
    emb.type = "application/pdf";
    emb.src = `/api/documents/${encodeURIComponent(uuid)}/file`;
    emb.className = "pdf-embed";
    emb.setAttribute("aria-label", $("#viewer-title").textContent || "PDF");
    wrap.appendChild(emb);
    updateExportLinks();
  }

  // Auswahl aufheben: zurueck zum Einstieg (Beispiele/Upload), Karte zu (Kai)
  function clearSelection() {
    state.current = null;
    state.doc = null;
    state.selected = null;
    storage.remove("orgt_last_doc");
    writeHash();
    const sel = $("#current-doc");
    if (sel) sel.value = "";
    hideViewer();
    renderViewerStatus();
    fillCurrentDoc();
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
    if (!state.showRels) params.set("rels", "0");
    const base = `/api/documents/${encodeURIComponent(state.current)}`;
    const resp = hasPending()
      ? await window.fetch(`${base}/darstellung/vorschau`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            changes: state.pending,
            layout: state.layout,
            scheme: state.scheme,
            selected: state.selected || "",
            match: Array.from(state.matches),
            rels: state.showRels,
          }),
        })
      : await window.fetch(`${base}/svg?${params.toString()}`);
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
    // W38: Zellen der Matrix sind klickbar und per Tastatur erreichbar
    svg.querySelectorAll(".ot-cellg").forEach((cell) => {
      const r = cell.getAttribute("data-row");
      const c = cell.getAttribute("data-col");
      cell.addEventListener("click", () => selectCell(r, c));
      cell.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          selectCell(r, c);
        }
      });
    });
    svg.querySelectorAll(".ot-node").forEach((node) => {
      const id = node.getAttribute("data-id");
      node.addEventListener("click", () => {
        if (state.suppressClick) return; // W24: Drag-Ende loest keinen Auswahl-Klick aus
        selectUnit(id);
      });
      node.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          selectUnit(id);
        }
      });
    });
    wireNodeDrag(svg);
  }

  // W24 (D-68), ueberarbeitet W26 (D-70): Knoten in Physik/Radial ziehen. Nachbarn gehen
  // federnd mit (Blaetter staerker als verzweigte Knoten), Kanten folgen, die Anordnung bleibt
  // beim Neuzeichnen erhalten, bis "Anordnung zuruecksetzen". Tastatur: Alt+Pfeile (Umschalt =
  // feiner). Ueberfahren/Fokus/Auswahl hebt die direkten Nachbarn hervor.
  const MOVABLE = ["radial", "force"];

  function moveKey() {
    return `${state.current || ""}|${state.layout}`;
  }

  function graphOf(svg) {
    const adj = new Map();
    const base = new Map();
    svg.querySelectorAll("g.ot-node").forEach((g) => {
      const c = g.querySelector("circle");
      if (!c) return;
      base.set(g.getAttribute("data-id"), [Number(c.getAttribute("cx")), Number(c.getAttribute("cy"))]);
      adj.set(g.getAttribute("data-id"), new Set());
    });
    svg.querySelectorAll("line.ot-edge[data-from]").forEach((ln) => {
      const a = ln.getAttribute("data-from");
      const b = ln.getAttribute("data-to");
      if (adj.has(a) && adj.has(b)) {
        adj.get(a).add(b);
        adj.get(b).add(a);
      }
    });
    return { adj, base };
  }

  function offsetsFor() {
    state.moves = state.moves || {};
    const key = moveKey();
    state.moves[key] = state.moves[key] || {};
    return state.moves[key];
  }

  function applyOffsets(svg, graph, ids) {
    const off = offsetsFor();
    const touched = new Set(ids);
    for (const id of touched) {
      const g = svg.querySelector(`g.ot-node[data-id="${CSS.escape(id)}"]`);
      const o = off[id] || [0, 0];
      if (g) g.setAttribute("transform", `translate(${o[0].toFixed(1)},${o[1].toFixed(1)})`);
    }
    svg.querySelectorAll("line.ot-edge[data-from]").forEach((ln) => {
      const a = ln.getAttribute("data-from");
      const b = ln.getAttribute("data-to");
      if (!touched.has(a) && !touched.has(b)) return;
      const pa = graph.base.get(a);
      const pb = graph.base.get(b);
      if (!pa || !pb) return;
      const oa = off[a] || [0, 0];
      const ob = off[b] || [0, 0];
      ln.setAttribute("x1", (pa[0] + oa[0]).toFixed(1));
      ln.setAttribute("y1", (pa[1] + oa[1]).toFixed(1));
      ln.setAttribute("x2", (pb[0] + ob[0]).toFixed(1));
      ln.setAttribute("y2", (pb[1] + ob[1]).toFixed(1));
    });
    const reset = $("#layout-reset");
    if (reset) reset.hidden = Object.keys(off).length === 0;
  }

  // Mitlauf-Faktoren: gezogener Knoten 1, Blatt-Nachbar 0,85, verzweigter Nachbar 0,4, weiter
  // abnehmend; unter 0,1 bleibt alles stehen.
  function followFactors(graph, id) {
    const f = new Map([[id, 1]]);
    const queue = [id];
    while (queue.length) {
      const cur = queue.shift();
      for (const nb of graph.adj.get(cur) || []) {
        if (f.has(nb)) continue;
        const w = (graph.adj.get(nb) || new Set()).size <= 1 ? 0.85 : 0.4;
        const val = f.get(cur) * w * (cur === id ? 1 : 0.9);
        if (val < 0.1) continue;
        f.set(nb, val);
        queue.push(nb);
      }
    }
    return f;
  }

  function moveNode(svg, graph, id, dx, dy, start) {
    const off = offsetsFor();
    const factors = followFactors(graph, id);
    for (const [nid, k] of factors) {
      const s0 = start.get(nid) || [0, 0];
      off[nid] = [s0[0] + dx * k, s0[1] + dy * k];
    }
    applyOffsets(svg, graph, factors.keys());
  }

  function highlightNeighbours(svg, id) {
    svg.querySelectorAll(".ot-near").forEach((el) => el.classList.remove("ot-near"));
    if (!id) {
      svg.classList.remove("ot-hood");
      return;
    }
    const node = svg.querySelector(`g.ot-node[data-id="${CSS.escape(id)}"]`);
    if (!node) {
      svg.classList.remove("ot-hood");
      return;
    }
    node.classList.add("ot-near");
    svg.querySelectorAll("line.ot-edge[data-from]").forEach((ln) => {
      const a = ln.getAttribute("data-from");
      const b = ln.getAttribute("data-to");
      if (a !== id && b !== id) return;
      ln.classList.add("ot-near");
      const other = svg.querySelector(`g.ot-node[data-id="${CSS.escape(a === id ? b : a)}"]`);
      if (other) other.classList.add("ot-near");
    });
    svg.classList.add("ot-hood");
  }

  function resetMoves() {
    const svg = $("#svg-zoom svg");
    const off = offsetsFor();
    const ids = Object.keys(off);
    for (const k of ids) delete off[k];
    if (svg) applyOffsets(svg, graphOf(svg), ids);
  }

  function wireNodeDrag(svg) {
    const reset = $("#layout-reset");
    if (!MOVABLE.includes(svg.getAttribute("data-kind"))) {
      if (reset) reset.hidden = true;
      return;
    }
    const graph = graphOf(svg);
    applyOffsets(svg, graph, Object.keys(offsetsFor())); // Anordnung nach dem Neuzeichnen
    const snapshot = () => {
      const off = offsetsFor();
      return new Map([...graph.base.keys()].map((k) => [k, (off[k] || [0, 0]).slice()]));
    };
    let drag = null;
    svg.addEventListener("pointerdown", (ev) => {
      const g = ev.target && ev.target.closest ? ev.target.closest("g.ot-node") : null;
      if (!g || ev.button !== 0) return;
      drag = { id: g.getAttribute("data-id"), x0: ev.clientX, y0: ev.clientY, moved: false, start: snapshot() };
    });
    svg.addEventListener("pointermove", (ev) => {
      if (!drag) return;
      const m = (svg.getAttribute("viewBox") || "").trim().split(/\s+/).map(Number);
      const wrap = $("#svg-wrap");
      if (!wrap || !wrap.clientWidth || !m[2]) return;
      const f = m[2] / (wrap.clientWidth * state.scale); // Bildschirm-px -> SVG-Einheiten
      if (!drag.moved && Math.hypot(ev.clientX - drag.x0, ev.clientY - drag.y0) < 4) return;
      drag.moved = true;
      moveNode(svg, graph, drag.id, (ev.clientX - drag.x0) * f, (ev.clientY - drag.y0) * f, drag.start);
    });
    const stop = () => {
      if (drag && drag.moved) {
        state.suppressClick = true;
        setTimeout(() => {
          state.suppressClick = false;
        }, 0);
      }
      drag = null;
    };
    svg.addEventListener("pointerup", stop);
    svg.addEventListener("pointercancel", stop);
    svg.querySelectorAll("g.ot-node").forEach((g) => {
      const id = g.getAttribute("data-id");
      g.setAttribute("aria-keyshortcuts", "Alt+ArrowLeft Alt+ArrowRight Alt+ArrowUp Alt+ArrowDown");
      g.addEventListener("pointerenter", () => highlightNeighbours(svg, id));
      g.addEventListener("pointerleave", () => highlightNeighbours(svg, state.selected));
      g.addEventListener("focus", () => highlightNeighbours(svg, id));
      g.addEventListener("blur", () => highlightNeighbours(svg, state.selected));
      g.addEventListener("keydown", (ev) => {
        const dirs = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
        if (!ev.altKey || !dirs[ev.key]) return;
        ev.preventDefault();
        ev.stopPropagation();
        const step = ev.shiftKey ? 4 : 16;
        moveNode(svg, graph, id, dirs[ev.key][0] * step, dirs[ev.key][1] * step, snapshot());
      });
    });
    highlightNeighbours(svg, state.selected);
  }

  function selectUnit(id) {
    state.selected = id;
    const svg = $("#svg-zoom svg");
    if (svg) {
      svg.querySelectorAll(".ot-node").forEach((n) => n.classList.toggle("ot-sel", n.getAttribute("data-id") === id));
      if (MOVABLE.includes(svg.getAttribute("data-kind"))) highlightNeighbours(svg, id);
    }
    renderDetail(id);
  }

  // W38: Auswahl einer Matrix-Zelle; Schluessel "cell:<Zeile>|<Spalte>" (der Server markiert sie)
  function cellKey(r, c) {
    return `cell:${r}|${c}`;
  }

  function selectCell(r, c) {
    state.selected = cellKey(r, c);
    const svg = $("#svg-zoom svg");
    if (svg) {
      svg.querySelectorAll(".ot-node.ot-sel").forEach((n) => n.classList.remove("ot-sel"));
      svg.querySelectorAll(".ot-cellg").forEach((g) =>
        g.classList.toggle("ot-sel", g.getAttribute("data-row") === r && g.getAttribute("data-col") === c),
      );
    }
    renderCellDetail(r, c);
  }

  // Aktueller Inhalt einer Zelle: ungespeicherte Aenderung vor dem Dokument
  function cellValue(r, c) {
    const pend = ((state.pending && state.pending.cells) || []).find((x) => x.row === r && x.column === c);
    if (pend) return { label: pend.label, responsible: pend.responsible };
    const m = state.doc && state.doc.matrix;
    const cell = m && (m.cells || []).find((x) => x.row === r && x.column === c);
    return { label: (cell && cell.label) || "", responsible: (cell && cell.responsible) || "" };
  }

  async function applyCell(r, c, label, responsible) {
    const p = state.pending || { order: {}, colors: {}, cells: [] };
    p.cells = (p.cells || []).filter((x) => !(x.row === r && x.column === c));
    p.cells.push({ row: r, column: c, label: label.trim(), responsible: responsible.trim() });
    setPending(p);
    await renderSvg();
    const btn = $("#cell-apply");
    if (btn) btn.focus();
    const st = $("#cell-status");
    if (st) st.textContent = t("cell_applied");
  }

  function renderCellDetail(r, c) {
    const aside = $("#detail");
    const row = findUnit(state.doc, r);
    const col = findUnit(state.doc, c);
    if (!aside || !row || !col) return;
    aside.replaceChildren();
    aside.hidden = false;
    const close = mk("button", { type: "button", className: "btn ghost icon detail-close" }, "✕");
    close.setAttribute("aria-label", t("detail_close"));
    close.addEventListener("click", () => {
      closeDetail();
      const wrap = $("#svg-wrap");
      if (wrap) wrap.focus();
    });
    aside.appendChild(close);
    aside.appendChild(mk("h3", {}, `${row.name} × ${col.name}`));
    const val = cellValue(r, c);
    const dl = mk("dl");
    for (const [k, v] of [
      [t("cell_task"), val.label],
      [t("cell_who"), val.responsible],
    ]) {
      dl.append(mk("dt", {}, k), mk("dd", {}, v || t("detail_none")));
    }
    aside.appendChild(dl);
    if (!canEditDarstellung()) return;
    const box = mk("div", { className: "ds-section cell-edit" });
    box.appendChild(mk("h4", {}, t("cell_edit")));
    const lab = mk("label", {}, t("cell_task"));
    const ta = mk("textarea", { id: "cell-label", rows: 3, maxLength: 300 });
    ta.value = val.label;
    lab.appendChild(ta);
    const lw = mk("label", {}, t("cell_who"));
    const who = mk("input", { id: "cell-who", type: "text", maxLength: 300, autocomplete: "off" });
    who.value = val.responsible;
    lw.appendChild(who);
    const btn = mk("button", { type: "button", id: "cell-apply", className: "btn" }, t("cell_apply"));
    btn.addEventListener("click", () => applyCell(r, c, ta.value, who.value).catch((e) => showDsError(e)));
    const status = mk("p", { id: "cell-status", className: "hint" });
    status.setAttribute("role", "status");
    box.append(lab, lw, btn, mk("p", { className: "hint" }, t("cell_hint")), status);
    aside.appendChild(box);
  }

  // Detailansicht nur bei Auswahl (D-62): seitliches Panel ueber der Karte, mit Schliessen-Knopf
  function closeDetail() {
    const aside = $("#detail");
    if (!aside) return;
    aside.hidden = true;
    state.selected = null;
    const svg = $("#svg-zoom svg");
    if (svg) svg.querySelectorAll(".ot-node.ot-sel, .ot-cellg.ot-sel").forEach((n) => n.classList.remove("ot-sel"));
    if (svg && MOVABLE.includes(svg.getAttribute("data-kind"))) highlightNeighbours(svg, null);
  }

  function renderDetail(id) {
    if (id && id.startsWith("cell:")) {
      const [r, c] = id.slice(5).split("|");
      renderCellDetail(r, c);
      return;
    }
    const aside = $("#detail");
    aside.replaceChildren();
    const unit = findUnit(state.doc, id);
    if (!unit) return;
    aside.hidden = false;
    const close = document.createElement("button");
    close.type = "button";
    close.className = "btn ghost icon detail-close";
    close.setAttribute("aria-label", t("detail_close"));
    close.textContent = "✕";
    close.addEventListener("click", () => {
      closeDetail();
      const wrap = $("#svg-wrap");
      if (wrap) wrap.focus();
    });
    aside.appendChild(close);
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
    // D-84: Aufgaben aus dem Geschaeftsverteilungsplan, nur lesend
    const gvplTasks = ((state.doc && state.doc.gvpl && state.doc.gvpl.tasks) || []).filter((x) => x.unit === unit.id);
    if (gvplTasks.length) {
      const h4 = document.createElement("h4");
      h4.textContent = t("detail_tasks");
      aside.appendChild(h4);
      const ol = document.createElement("ol");
      ol.className = "detail-tasks";
      for (const task of gvplTasks) {
        const li = document.createElement("li");
        li.textContent = task.description;
        if (task.subtasks && task.subtasks.length) {
          const sub = document.createElement("ul");
          for (const st of task.subtasks) {
            const sli = document.createElement("li");
            sli.textContent = st.description;
            sub.appendChild(sli);
          }
          li.appendChild(sub);
        }
        ol.appendChild(li);
      }
      aside.appendChild(ol);
    }
    if (state.doc && canEditGvpl(state.doc.source_format)) {
      // D-91: Sprung in Erstellen > Geschaeftsverteilungsplan mit dieser Einheit (Kai)
      const go = mk("button", { type: "button", className: "btn small", id: "detail-edit-tasks" }, t(gvplTasks.length ? "gvpl_edit_unit" : "gvpl_add_unit"));
      go.addEventListener("click", () => goGvpl(unit.id).catch(() => {}));
      aside.appendChild(go);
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
    renderDarstellung(aside, unit);
    renderReachability(id);
  }

  // --- Darstellung anpassen (D-73): Reihenfolge und Farbe je Kaestchen -------------------
  // Aenderungen sammeln sich als Vorschau (Server rendert, speichert nichts) und werden erst mit
  // "Als neue Version speichern" ein neues Dokument im Verlauf. Das Original bleibt unveraendert.
  const INK_DARK = "#14181f";
  const INK_LIGHT = "#ffffff";
  const MIN_CONTRAST = 4.5;

  function hasPending() {
    const p = state.pending;
    return !!p && (Object.keys(p.order).length > 0 || Object.keys(p.colors).length > 0 || (p.cells || []).length > 0);
  }

  function setPending(p) {
    state.pending = p;
    const bar = $("#darstellung-bar");
    if (bar) bar.hidden = !hasPending();
  }

  function canEditDarstellung() {
    const fmt = state.doc && state.doc.source_format;
    if (fmt !== "json" && fmt !== "ttl") return false;
    return !state.role || state.role === "editor" || state.role === "admin";
  }

  function luminance(hex) {
    const ch = (v) => (v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4));
    const r = parseInt(hex.slice(1, 3), 16) / 255;
    const g = parseInt(hex.slice(3, 5), 16) / 255;
    const b = parseInt(hex.slice(5, 7), 16) / 255;
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b);
  }

  function contrastRatio(a, b) {
    const la = luminance(a);
    const lb = luminance(b);
    return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
  }

  // Gleiche Regel wie der Server (darstellung.ink_for): Schrift mit dem hoeheren Kontrast
  function inkFor(hex) {
    const dark = contrastRatio(INK_DARK, hex);
    const light = contrastRatio(INK_LIGHT, hex);
    return dark >= light ? { ink: INK_DARK, ratio: dark } : { ink: INK_LIGHT, ratio: light };
  }

  function formatRatio(r) {
    const v = Math.floor(r * 100) / 100; // abrunden: 4,49 nie als 4,5 zeigen
    return v.toFixed(2).replace(".", currentLang() === "en" ? "." : ",");
  }

  function siblingsOf(id) {
    const parents = parentMap(state.doc);
    const pid = parents[id] || "";
    const list = pid ? findUnit(state.doc, pid).children : state.doc.organisations;
    return { pid, list };
  }

  async function moveUnit(id, delta) {
    const { pid, list } = siblingsOf(id);
    const i = list.findIndex((u) => u.id === id);
    const j = i + delta;
    if (i < 0 || j < 0 || j >= list.length) return;
    [list[i], list[j]] = [list[j], list[i]];
    const p = state.pending || { order: {}, colors: {}, cells: [] };
    p.order[pid] = list.map((u) => u.id);
    setPending(p);
    await renderSvg();
    const btn = $(delta < 0 ? "#ds-earlier" : "#ds-later");
    if (btn && !btn.disabled) btn.focus();
    else if ($("#ds-later")) $(delta < 0 ? "#ds-later" : "#ds-earlier").focus();
  }

  async function setUnitColor(id, color) {
    const unit = findUnit(state.doc, id);
    if (!unit) return;
    unit.bg_color = color;
    const p = state.pending || { order: {}, colors: {}, cells: [] };
    p.colors[id] = color;
    setPending(p);
    if (color && state.scheme !== "aus") {
      // eigene Farben zeigt nur das Schema "Aus (Dokumentfarben)" (D-30: ein Schema gewinnt)
      state.scheme = "aus";
      const sel = $("#scheme-select");
      if (sel) sel.value = "aus";
    }
    await renderSvg();
  }

  function duplicateIds(doc) {
    const seen = new Set();
    const dup = new Set();
    const walk = (u) => {
      if (seen.has(u.id)) dup.add(u.id);
      seen.add(u.id);
      (u.children || []).forEach(walk);
    };
    (doc.organisations || []).forEach(walk);
    return dup;
  }

  function renderDarstellung(aside, unit) {
    if (!canEditDarstellung()) return;
    const h4 = document.createElement("h4");
    h4.textContent = t("ds_title");
    aside.appendChild(h4);
    const { list } = siblingsOf(unit.id);
    const dup = duplicateIds(state.doc);
    if (dup.has(unit.id) || list.some((u) => dup.has(u.id))) {
      // ohne eindeutige ID laesst sich die Einheit in der Quelldatei nicht sicher wiederfinden
      const p = document.createElement("p");
      p.className = "hint";
      p.textContent = t("ds_not_unique");
      aside.appendChild(p);
      return;
    }
    const idx = list.findIndex((u) => u.id === unit.id);
    const order = document.createElement("div");
    order.className = "ds-row";
    order.setAttribute("role", "group");
    order.setAttribute("aria-label", t("ds_order"));
    for (const [bid, key, delta, off] of [
      ["ds-earlier", "ds_earlier", -1, idx <= 0],
      ["ds-later", "ds_later", 1, idx < 0 || idx >= list.length - 1],
    ]) {
      const b = document.createElement("button");
      b.type = "button";
      b.id = bid;
      b.className = "btn ghost";
      b.textContent = t(key);
      b.disabled = off;
      b.addEventListener("click", () => moveUnit(unit.id, delta).catch((e) => showDsError(e)));
      order.appendChild(b);
    }
    aside.appendChild(order);
    const hint = document.createElement("p");
    hint.className = "hint";
    hint.textContent = t("ds_order_hint");
    aside.appendChild(hint);

    const row = document.createElement("div");
    row.className = "ds-row";
    const label = document.createElement("label");
    label.htmlFor = "ds-color";
    label.textContent = t("ds_color");
    const input = document.createElement("input");
    input.type = "color";
    input.id = "ds-color";
    const current = /^#[0-9a-f]{6}$/i.test(unit.bg_color || "") ? unit.bg_color.toLowerCase() : "#ffffff";
    input.value = current;
    const clear = document.createElement("button");
    clear.type = "button";
    clear.id = "ds-color-clear";
    clear.className = "btn ghost";
    clear.textContent = t("ds_color_clear");
    clear.disabled = !unit.bg_color;
    row.append(label, input, clear);
    aside.appendChild(row);
    const check = document.createElement("p");
    check.id = "ds-contrast";
    check.className = "ds-contrast";
    check.setAttribute("aria-live", "polite");
    aside.appendChild(check);
    const showCheck = (hex) => {
      const r = inkFor(hex);
      const ok = r.ratio >= MIN_CONTRAST;
      check.textContent = (ok ? t("ds_contrast_ok") : t("ds_contrast_bad")).replace("{ratio}", formatRatio(r.ratio));
      check.classList.toggle("bad", !ok);
      return ok;
    };
    if (unit.bg_color) showCheck(current);
    input.addEventListener("input", () => showCheck(input.value));
    input.addEventListener("change", () => {
      if (!showCheck(input.value)) return; // zu wenig Kontrast: nicht uebernehmen (WCAG 2.1 AA)
      setUnitColor(unit.id, input.value.toLowerCase()).catch((e) => showDsError(e));
    });
    clear.addEventListener("click", () => setUnitColor(unit.id, "").catch((e) => showDsError(e)));
  }

  function showDsError(e) {
    const txt = $("#darstellung-text");
    const bar = $("#darstellung-bar");
    if (txt) txt.textContent = `${t("ds_error")}: ${e && e.message ? e.message : e}`;
    if (bar) bar.hidden = false;
  }

  async function discardDarstellung() {
    setPending(null);
    const txt = $("#darstellung-text");
    if (txt) txt.textContent = t("ds_pending");
    if (state.current) await viewDoc(state.current);
  }

  async function saveDarstellung() {
    if (!hasPending() || !state.current) return;
    const btn = $("#darstellung-save");
    if (btn) btn.disabled = true;
    try {
      const res = await apiJson(`/api/documents/${encodeURIComponent(state.current)}/darstellung`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ changes: state.pending }),
      });
      const created = res.created && res.created[0];
      setPending(null);
      const txt = $("#darstellung-text");
      if (txt) txt.textContent = t("ds_pending");
      await loadDocs();
      if (created) await viewDoc(created.uuid);
      const more = $("#map-more");
      if (more) more.textContent = t("ds_saved");
    } catch (e) {
      showDsError(e);
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  function wireDarstellung() {
    const save = $("#darstellung-save");
    const discard = $("#darstellung-discard");
    if (save) save.addEventListener("click", () => saveDarstellung());
    if (discard) discard.addEventListener("click", () => discardDarstellung().catch((e) => showDsError(e)));
    const rels = $("#rels-toggle");
    if (rels) {
      state.showRels = storage.get("orgt_rels") !== "0";
      rels.checked = state.showRels;
      rels.addEventListener("change", async () => {
        state.showRels = rels.checked;
        storage.set("orgt_rels", rels.checked ? "1" : "0");
        await renderSvg();
      });
    }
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
    for (const fmt of ["wiki", "md"]) $("#bericht-" + fmt).setAttribute("href", `/api/documents/${encodeURIComponent(uuid)}/report/export?format=${fmt}`);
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
    renderKpis(m, fmtN, fmtQ);
    renderLevels(m);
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

  // Bericht (Design D-63): Kennzahl-Kacheln und Balken je Ebene; die volle Tabelle bleibt
  function renderKpis(m, fmtN, fmtQ) {
    const ul = $("#metrics-kpis");
    if (!ul) return;
    ul.replaceChildren();
    const tiles = [
      [t("kpi_units"), m.unit_count, t("kpi_units_note").replace("{n}", String(m.tiefe))],
      [t("kpi_positions"), m.position_count, t("kpi_positions_note").replace("{n}", String(m.posten_vakant))],
      [t("kpi_ref_abt"), fmtN(m.referate_pro_abteilung), t("kpi_ref_abt_note")],
      [t("m_vakanz_quote"), fmtQ(m.vakanz_quote), t("kpi_vakanz_note")],
      [t("kpi_breite"), m.breite, t("kpi_breite_note")],
    ];
    for (const [label, value, note] of tiles) {
      const li = document.createElement("li");
      li.className = "kpi";
      const l = document.createElement("span");
      l.className = "kpi-label";
      l.textContent = label;
      const v = document.createElement("strong");
      v.className = "kpi-value";
      v.textContent = String(value);
      const n = document.createElement("span");
      n.className = "kpi-note";
      n.textContent = note;
      li.append(l, v, n);
      ul.appendChild(li);
    }
  }

  function renderLevels(m) {
    const ul = $("#metrics-levels");
    if (!ul) return;
    ul.replaceChildren();
    const levels = m.pro_ebene || [];
    const max = Math.max(1, ...levels.map((pe) => pe.einheiten || 0));
    for (const pe of levels) {
      const li = document.createElement("li");
      li.className = "level";
      const row = document.createElement("div");
      row.className = "level-row";
      const name = document.createElement("span");
      name.textContent = pe.name || String(pe.ebene);
      const n = document.createElement("span");
      n.className = "level-n";
      n.textContent = String(pe.einheiten);
      row.append(name, n);
      const bar = document.createElement("div");
      bar.className = "level-bar";
      bar.setAttribute("aria-hidden", "true"); // Zahl steht als Text daneben
      const fill = document.createElement("div");
      fill.style.width = `${Math.round(((pe.einheiten || 0) / max) * 100)}%`;
      bar.appendChild(fill);
      li.append(row, bar);
      ul.appendChild(li);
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
      // Kreis-/Physik-Bilder ganz einpassen (W26): sonst ragte die Physik-Karte nach unten hinaus
      const svgEl = $("#svg-zoom svg");
      const compact = svgEl && ["force", "radial", "sunburst"].includes(svgEl.getAttribute("data-kind"));
      state.scale = compact ? Math.min(1, g.ch / g.baseH) : Math.min(8, Math.max(1, g.ch / g.baseH));
      if (compact) centerSmaller(g);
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
    let hint = state.doc && state.doc.matrix && state.layout !== "matrix" ? t("matrix_hint") + " " : "";
    if (state.doc && !state.doc.matrix && (state.doc.matrix_issues || []).length) hint = t("matrix_invalid") + " ";
    if (!any) {
      note.textContent = hint.trim();
      return;
    }
    const dirs = Object.keys(more)
      .filter((k) => more[k])
      .map((k) => t("dir_" + k));
    note.textContent = hint + t("map_more").replace("{dirs}", dirs.join(", "));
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
    const lr = $("#layout-reset");
    if (lr) lr.addEventListener("click", resetMoves);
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
      if (input.value.trim()) activateTab("organigramm"); // Treffer zeigt die Karte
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
    wireDarstellung();
    $("#layout-select").addEventListener("change", async (ev) => {
      state.layout = ev.target.value;
      await renderSvg();
    });
    $("#scheme-select").addEventListener("change", async (ev) => {
      state.scheme = ev.target.value;
      await renderSvg();
    });
    $("#paper-select").addEventListener("change", updateExportLinks);
    $("#export-wm").addEventListener("input", updateExportLinks);
    $("#export-details").addEventListener("change", updateExportLinks);
  }

  // D-121: Entwuerfe und Staende in Pruefung bekommen "ENTWURF" vorbelegt, freigegebene nichts
  function prefillWatermark(doc, uuid) {
    const wm = $("#export-wm");
    if (!wm) return;
    const row = (state.docs || []).find((d) => d.uuid === uuid) || {};
    const status = doc.status || row.status || "entwurf";
    wm.value = status === "freigegeben" ? "" : t("export_wm_draft");
  }

  // Export-Links sind echte <a href> (statt Button+location): immer mit dem gewaehlten
  // Layout/Schema/Papier, per Rechtsklick kopierbar, screenreader-tauglich als Link.
  function updateExportLinks() {
    const base = state.current ? `/api/documents/${encodeURIComponent(state.current)}` : "";
    // Branding im Export nur auf Wunsch (Einstellung brand_export, D-69)
    let brand = state.brand && state.brand.active && state.brand.brand_export ? "&brand=1" : "";
    if (!state.showRels) brand += "&rels=0"; // D-73: Export wie die Ansicht
    const svg = $("#export-svg");
    const pdf = $("#export-pdf");
    const json = $("#export-json");
    const ttl = $("#export-ttl");
    if (svg) {
      if (base) svg.setAttribute("href", `${base}/svg?layout=${encodeURIComponent(state.layout)}&scheme=${encodeURIComponent(state.scheme)}${brand}`);
      else svg.removeAttribute("href");
    }
    if (json) {
      if (base) json.setAttribute("href", `${base}/export?format=json`);
      else json.removeAttribute("href");
    }
    if (ttl) {
      if (base) ttl.setAttribute("href", `${base}/export?format=ttl`);
      else ttl.removeAttribute("href");
    }
    // D-85/D-94: KIRAS-Export; ohne Aufgaben enthaelt die Datei nur die Einheiten -> Hinweis statt Sperre
    const kiras = $("#export-kiras");
    const kirasHint = $("#export-kiras-hint");
    if (kiras) {
      if (base) kiras.setAttribute("href", `${base}/export?format=kiras`);
      else kiras.removeAttribute("href");
    }
    if (kirasHint) {
      const n = (state.doc && state.doc.gvpl && state.doc.gvpl.tasks && state.doc.gvpl.tasks.length) || 0;
      kirasHint.textContent = t(n ? "export_kiras_hint" : "export_kiras_empty");
    }
    // D-97: Organigramm als Text (Wiki-Text fuer BlueSpice/MediaWiki, Markdown)
    const details = $("#export-details") && $("#export-details").checked ? "&details=1" : "";
    for (const fmt of ["wiki", "md"]) {
      const a = $("#export-" + fmt);
      if (!a) continue;
      if (base) a.setAttribute("href", `${base}/export?format=${fmt}${details}`);
      else a.removeAttribute("href");
    }
    if (pdf) {
      const paper = $("#paper-select") ? $("#paper-select").value : "";
      // D-121: Wasserzeichen immer mitschicken; leer = bewusst keins
      const wm = $("#export-wm") ? $("#export-wm").value.trim() : "";
      if (base) pdf.setAttribute("href", `${base}/pdf?paper=${encodeURIComponent(paper)}&scheme=${encodeURIComponent(state.scheme)}&layout=${encodeURIComponent(state.layout)}${brand}&wasserzeichen=${encodeURIComponent(wm)}`);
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
  // D-75: Ansicht "Matrix" nur fuer Dokumente mit Matrix-Angabe
  function syncMatrixOption(doc) {
    const sel = $("#layout-select");
    const opt = sel && sel.querySelector('option[value="matrix"]');
    if (!opt) return;
    const has = !!(doc && doc.matrix);
    opt.disabled = !has;
    if (!has && state.layout === "matrix") {
      state.layout = "tree";
      sel.value = "tree";
    }
    // W32/D-77 (Kai): Dokument mit Matrix-Organisation automatisch in der Matrix-Ansicht oeffnen
    if (has && state.layout !== "matrix") {
      state.layout = "matrix";
      sel.value = "matrix";
    }
  }

  function setToolbarEnabled(on) {
    for (const id of ["layout-select", "scheme-select", "rels-toggle", "search", "paper-select", "zoom-in", "zoom-out", "zoom-reset", "export-svg", "export-pdf", "export-json", "export-ttl", "export-btn"]) {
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
    if (state.current) writeHash(); // offener Tab steht in der Adresse (Neuladen behaelt ihn)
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
    state.wiz = wizNew();
    $("#create-mode-pdf").addEventListener("click", () => setCreateMode("pdf"));
    $("#create-mode-wiz").addEventListener("click", () => setCreateMode("wiz"));
    wireWizard();
    wireGvpl();
    $("#import-run").addEventListener("click", () => runImport().catch(() => {}));
    $("#import-save").addEventListener("click", () => saveImport(false).catch(() => {}));
    $("#import-save-embedded").addEventListener("click", () => saveImport(true).catch(() => {}));
    $("#import-only-unsure").addEventListener("change", renderImportTable);
    // W60/D-107: Sammelaktion - alle unsicheren (und eingeschalteten) Einheiten auf einmal bestaetigen
    $("#import-confirm-all").addEventListener("click", () => {
      const res = state.importResult;
      if (!res) return;
      for (const u of res.units) {
        if (u.include && u.confidence === "unsicher") u.confirmed = true;
      }
      renderImportTable();
    });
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
    if (state.createMode === "wiz") openWizard().catch(() => {});
    if (state.createMode === "gvpl" && !(state.ge && state.ge.dirty)) {
      const wasNone = state.ge && state.ge.roKey === "gvpl_ro_none";
      const uuid = loadGvplDocs();
      if (wasNone && uuid) {
        // Advisor W46: nach dem ersten Hochladen den Hinweis „kein Organigramm“ durch den Editor ersetzen
        state.ge = null;
        $("#gvpl-readonly").hidden = true;
        openGvpl(uuid).catch(() => {});
      }
    }
  }

  async function openImport(uuid) {
    state.importDoc = uuid;
    state.importResult = null;
    $("#import-result").hidden = true;
    setCreateMode("pdf");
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
    const extras = res.units.filter((u) => u.extra).length;
    $("#import-summary").textContent = embedded
      ? t("import_sum_embedded").replace("{n}", String(n)).replace("{file}", res.embedded_name || "")
      : t("import_sum_layout").replace("{n}", String(n)).replace("{u}", String(unsure)) +
        (extras ? " " + t("import_sum_extra").replace("{n}", String(extras)) : "");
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
    const loose = used.filter((u) => u.attached && !keys.has(u.attached)).length;
    const msgs = [];
    if (!used.length) msgs.push(t("import_need_one"));
    if (open) msgs.push(t("import_open").replace("{n}", String(open)));
    if (orphan) msgs.push(t("import_orphan").replace("{n}", String(orphan)));
    if (loose) msgs.push(t("import_attach_missing").replace("{n}", String(loose)));
    $("#import-check").textContent = msgs.length ? msgs.join(" ") : t("import_ready");
    $("#import-check").classList.toggle("is-open", msgs.length > 0);
    $("#import-save").disabled = msgs.length > 0;
    // Fortschritt (Design D-63): sicher erkannte plus bestaetigte oder ausgeschlossene Einheiten
    const n = units.length;
    const unsure = units.filter((u) => u.confidence === "unsicher");
    const done = n - unsure.filter((u) => u.include && !u.confirmed).length;
    const bar = $("#import-bar");
    if (bar) {
      bar.setAttribute("aria-valuemax", String(n));
      bar.setAttribute("aria-valuenow", String(done));
      $("#import-bar-fill").style.width = `${n ? Math.round((done / n) * 100) : 0}%`;
      $("#import-progress-text").textContent = t("import_progress")
        .replace("{d}", String(done))
        .replace("{n}", String(n))
        .replace("{u}", String(unsure.length));
    }
  }

  function renderImportTable() {
    const res = state.importResult;
    const body = $("#import-body");
    body.replaceChildren();
    if (!res) return;
    const only = $("#import-only-unsure").checked;
    const parentOptions = [["", t("import_top")], ...res.units.map((u) => [u.key, u.name])];
    // Eine Karte je Einheit (Design D-63). Alle Texte per textContent/value, nie innerHTML.
    for (const u of res.units) {
      if (only && u.confidence !== "unsicher") continue;
      const unsure = u.confidence === "unsicher";
      const card = document.createElement("article");
      card.className = "import-card" + (unsure ? " import-unsure" : "");
      card.dataset.key = u.key;
      const head = document.createElement("div");
      head.className = "import-card-head";
      const badge = document.createElement("span");
      badge.className = "badge " + (unsure ? "warn" : "ok");
      badge.textContent = t("conf_" + u.confidence);
      head.appendChild(badge);
      if (u.extra) {
        // Zusatzinformation aus freiem Text (Beauftragte, Personalrat, Gleichstellung)
        const ex = document.createElement("span");
        ex.className = "badge mut";
        ex.textContent = t("import_extra");
        head.appendChild(ex);
      }
      const title = document.createElement("strong");
      title.className = "import-card-title";
      title.textContent = u.name;
      const why = document.createElement("span");
      why.className = "import-reasons";
      why.textContent = (u.reasons || []).join(" · ");
      head.append(title, why);
      card.setAttribute("aria-label", u.name);
      const fields = document.createElement("div");
      fields.className = "import-fields";
      const field = (labelKey, el) => {
        const lab = document.createElement("label");
        const span = document.createElement("span");
        span.textContent = t(labelKey);
        el.setAttribute("aria-label", t(labelKey) + ": " + u.name);
        lab.append(span, el);
        fields.appendChild(lab);
      };
      for (const [key, label, list] of [
        ["name", "import_col_name", null],
        ["type", "import_col_type", "import-types"],
        ["alt_name", "import_col_code", null],
      ]) {
        const inp = document.createElement("input");
        inp.type = "text";
        inp.value = u[key] || "";
        inp.dataset.field = key;
        if (list) inp.setAttribute("list", list);
        inp.addEventListener("change", () => {
          u[key] = inp.value;
          if (key === "name") title.textContent = inp.value;
        });
        field(label, inp);
      }
      const sel = document.createElement("select");
      sel.dataset.field = "parent";
      for (const [k, label] of parentOptions) {
        if (k === u.key) continue;
        const o = document.createElement("option");
        o.value = k;
        o.textContent = label;
        sel.appendChild(o);
      }
      sel.value = u.parent || "";
      // Anbindung (D-61): nur fuer freistehende Einheiten (ohne uebergeordnete Einheit, nicht die
      // Hauptorganisation); seitlich am Ziel gezeichnet, ohne Unterstellung
      const att = document.createElement("select");
      att.dataset.field = "attached";
      for (const [k, label] of [["", t("import_attach_none")], ...res.units.map((x) => [x.key, x.name])]) {
        if (k === u.key) continue;
        const o = document.createElement("option");
        o.value = k;
        o.textContent = label;
        att.appendChild(o);
      }
      const attachable = () => !u.parent && !u.main;
      if (!attachable()) u.attached = "";
      att.value = u.attached || "";
      att.disabled = !attachable();
      att.addEventListener("change", () => {
        u.attached = att.value;
        importCheck();
      });
      sel.addEventListener("change", () => {
        u.parent = sel.value;
        if (!attachable()) {
          u.attached = "";
          att.value = "";
        }
        att.disabled = !attachable();
        importCheck();
      });
      field("import_col_parent", sel);
      field("import_col_attach", att);
      const foot = document.createElement("div");
      foot.className = "import-card-foot";
      // Posten: Rolle, Person, Status, Bemerkung (nur Text, nie HTML)
      const posts = u.positions || [];
      const pos = document.createElement(posts.length ? "ul" : "span");
      pos.className = "import-posts";
      if (!posts.length) pos.textContent = t("import_no_posts");
      for (const p of posts) {
        const li = document.createElement("li");
        let txt = p.role || "";
        if (p.person) txt += ": " + p.person;
        if (p.status) txt += " (" + t("pstatus_" + p.status) + ")";
        if (p.remark) txt += " · " + p.remark;
        li.textContent = txt;
        pos.appendChild(li);
      }
      const actions = document.createElement("div");
      actions.className = "import-actions";
      const exclude = document.createElement("button");
      exclude.type = "button";
      exclude.className = "btn import-exclude";
      const confirm = document.createElement("button");
      confirm.type = "button";
      confirm.className = "btn primary import-confirm";
      // Zustand an Ort und Stelle aktualisieren, damit der Fokus auf dem Knopf bleibt
      const sync = () => {
        exclude.textContent = u.include ? t("import_exclude") : t("import_include");
        exclude.setAttribute("aria-label", `${exclude.textContent}: ${u.name}`);
        confirm.textContent = t("import_confirm");
        confirm.setAttribute("aria-pressed", u.confirmed ? "true" : "false");
        confirm.setAttribute("aria-label", `${t("import_confirm")}: ${u.name}`);
        confirm.disabled = !u.include;
        if (unsure) {
          badge.textContent = !u.include ? t("import_excluded") : u.confirmed ? t("import_confirmed") : t("conf_unsicher");
          badge.className = "badge " + (!u.include ? "mut" : u.confirmed ? "ok" : "warn");
        }
        card.classList.toggle("is-excluded", !u.include);
        card.classList.toggle("is-confirmed", unsure && u.include && !!u.confirmed);
      };
      exclude.addEventListener("click", () => {
        u.include = !u.include;
        sync();
        importCheck();
      });
      confirm.addEventListener("click", () => {
        u.confirmed = !u.confirmed;
        sync();
        importCheck();
      });
      actions.appendChild(exclude);
      if (unsure) actions.appendChild(confirm);
      else {
        const okTxt = document.createElement("span");
        okTxt.className = "import-sure";
        okTxt.textContent = t("import_sure");
        actions.appendChild(okTxt);
      }
      sync();
      foot.append(pos, actions);
      card.append(head, fields, foot);
      body.appendChild(card);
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

  // --- Erstellen: Assistent "Daten -> Orga" (W15 / UC 11) ------------------------------------
  // Ebenen und Bezeichnungen kommen vom Server (Organisationsmodell, /api/create/vorlagen).
  // Alle Texte per textContent/value, nie innerHTML. Kein Speichern im Browser (Personendaten).
  // W33/D-78: mit Matrix-Organisation (Schritt 1 "ja") kommt Schritt 6 "Matrix-Raster" dazu
  function wizSteps() {
    return state.wiz && state.wiz.matrix ? 6 : 5;
  }
  // D-78 Nachtrag: Die Felder liegen in festen Bereichen (data-step 1-6; 6 = Raster, 5 = Pruefen). Mit
  // Matrix kommt das Raster vor "Pruefen und speichern", damit Vorschau und Speichern am Ende stehen.
  function wizPanel(n) {
    return state.wiz && state.wiz.matrix ? [1, 2, 3, 4, 6, 5][n - 1] : n;
  }
  const WIZ_MATRIX_STEP = 5; // Position des Rasters, wenn es eine Matrix gibt
  const WIZ_OTHER = "Sonstige Organisationseinheit";
  // D-117: Organisationsart der Anmeldung (/api/meta; nach dem Speichern in den Einstellungen neu)
  const aktiveOrgArt = () => window.__orgtool_org_art || "verwaltung";
  // D-117: welche Beispiele "Beispiel ansehen" je Organisationsart anbietet
  const WIZ_BEISPIELE = {
    verwaltung: ["bund", "kommune"],
    unternehmen: ["unternehmen"],
    bildung: ["vhs"],
    eigene: ["bund", "kommune", "unternehmen", "vhs"],
  };
  const WIZ_EXTRA_ROLES = ["Ständige:r Vertreter:in", "Persönliche:r Referent:in", "Sekretär:in", "Sachbearbeitung"];

  function wizNew() {
    return {
      step: 1,
      max: 1,
      seq: 0,
      org: { name: "", alt_name: "", carrier: "", vorlage: "", type: "", authority_level: "", federal_state: "", ags: "", legal_form: "", contact: {}, positions: [] },
      title: "",
      titleTouched: false,
      version: new Date().toISOString().slice(0, 10),
      levels: {},
      units: [],
      prefilled: {},
      open: {},
      removed: null,
      resetArmed: false,
      matrix: false,
      matrixTitle: "",
      matrixOwner: "org",
      matrixRows: [], // D-81: Schluessel der angehakten Einheiten
      matrixCols: [],
      matrixCells: {}, // W38: "Zeile|Spalte" -> {label, responsible}
    };
  }

  function mk(tag, attrs, text) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "className") node.className = v;
      else node.setAttribute(k, v === true ? "" : String(v));
    }
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  function labelled(text, control) {
    const lab = mk("label");
    lab.appendChild(mk("span", {}, text));
    lab.appendChild(control);
    return lab;
  }

  function setCreateMode(mode, open = true) {
    state.createMode = mode;
    $("#create-mode-pdf").setAttribute("aria-pressed", String(mode === "pdf"));
    $("#create-mode-wiz").setAttribute("aria-pressed", String(mode === "wiz"));
    $("#create-mode-gvpl").setAttribute("aria-pressed", String(mode === "gvpl"));
    $("#create-pdf").hidden = mode !== "pdf";
    $("#create-wiz").hidden = mode !== "wiz";
    $("#create-gvpl").hidden = mode !== "gvpl";
    if (mode === "wiz") openWizard().catch(() => {});
    if (mode === "gvpl" && open && !(state.ge && state.ge.dirty)) {
      const uuid = loadGvplDocs();
      if (!state.ge || state.ge.uuid !== uuid) openGvpl(uuid).catch((e) => geStatus(String(e.message || e), "err"));
    }
  }

  async function openWizard() {
    const status = $("#wiz-status");
    if (!state.vorlagen) {
      try {
        state.vorlagen = await apiJson("/api/create/vorlagen");
      } catch (err) {
        status.className = "status err";
        status.textContent = String(err.message || err);
        $("#wiz-form").hidden = true;
        return;
      }
    }
    $("#wiz-form").hidden = false;
    wizApplyArt(); // D-117: Vorlage der Organisationsart, bevor Schritt 1 gezeichnet wird
    renderWizard();
  }

  // D-117: ausserhalb der Verwaltung gibt die Organisationsart die Vorlage vor, ein Traeger entfaellt
  function wizArtVorlage(art) {
    return art !== "verwaltung" && state.vorlagen && state.vorlagen.templates[art] ? art : "";
  }

  function wizTpl() {
    const c = state.wiz.org.vorlage || state.wiz.org.carrier;
    const tpl = state.vorlagen && c ? state.vorlagen.templates[c] : null;
    if (!tpl || !tpl.frei) return tpl;
    // D-118 (W71): eigene Organisation - die Ebenen benennt der Nutzer im Schritt "Ebenen"
    const levels = (state.wiz.eigeneEbenen || []).map((name, i) => ({
      id: "e" + i,
      label: name.trim() || t("wiz_eigene_ohne_name").replace("{n}", String(i + 1)),
      types: [name.trim()],
      role: t("wiz_eigene_rolle"),
      optional: false,
      preset: true,
    }));
    return Object.assign({}, tpl, { levels });
  }

  // Organisationsart auf den Assistenten anwenden (Start, Zuruecksetzen, Wechsel in den Einstellungen)
  // D-119 (W72): Vorbelegung mit der Voreinstellung des Mandanten (Start, Neu beginnen, Einstellungen)
  function wizApplyArt() {
    wizSetArt(aktiveOrgArt());
  }

  // D-119 (W72): Art des Organigramms im Assistenten; "verwaltung" = Traeger waehlen, sonst Vorlage der Art
  function wizSetArt(art) {
    if (!state.wiz || !state.vorlagen) return;
    const org = state.wiz.org;
    const neu = wizArtVorlage(art);
    if ((org.vorlage || "") === neu) return;
    if (!state.wiz.eigeneEbenen) state.wiz.eigeneEbenen = [];
    const prev = wizTpl();
    org.vorlage = neu;
    if (neu) {
      org.carrier = "";
      org.authority_level = "";
      org.federal_state = "";
      org.ags = "";
    }
    const roh = neu && state.vorlagen.templates[neu];
    state.wiz.eigeneEbenen = roh && roh.frei ? (roh.beispiel || []).slice() : [];
    const tpl = wizTpl();
    if (!org.type || (prev && prev.root_types.includes(org.type))) org.type = tpl ? tpl.root_types[0] : "";
    wizInitLevels();
    if ($("#wiz-org-name")) renderWizOrg();
  }

  // D-118 (W71): Schritt "Ebenen" der eigenen Organisation - Bezeichnungen frei, Reihenfolge von oben nach unten
  function renderWizEigeneEbenen(box, focusId) {
    const tpl = wizTpl();
    const liste = state.wiz.eigeneEbenen;
    const max = tpl.max_levels || 4;
    box.appendChild(mk("p", { className: "hint", id: "wiz-eigene-hint" }, t("wiz_eigene_hint").replace("{max}", String(max))));
    const ol = mk("ol", { className: "wiz-eigene", "aria-describedby": "wiz-eigene-hint" });
    const neuZeichnen = (fokus) => {
      wizInitLevels();
      renderWizLevels(fokus);
    };
    liste.forEach((name, i) => {
      const n = String(i + 1);
      const li = mk("li", { className: "wiz-level" });
      const id = "wiz-eb-" + i;
      li.appendChild(mk("label", { for: id, className: "visually-hidden" }, t("wiz_eigene_name").replace("{n}", n)));
      const inp = mk("input", { type: "text", id, maxlength: 60, autocomplete: "off" });
      inp.value = name;
      inp.addEventListener("input", () => {
        liste[i] = inp.value;
        wizInitLevels();
      });
      li.appendChild(inp);
      const hoch = mk("button", { type: "button", className: "btn", id: "wiz-eb-hoch-" + i, "aria-label": t("wiz_eigene_hoch").replace("{n}", n) }, "↑");
      hoch.disabled = i === 0;
      hoch.addEventListener("click", () => {
        [liste[i - 1], liste[i]] = [liste[i], liste[i - 1]];
        neuZeichnen("wiz-eb-hoch-" + Math.max(i - 1, 1));
      });
      const weg = mk("button", { type: "button", className: "btn", "aria-label": t("wiz_eigene_weg").replace("{n}", n) }, t("wiz_eigene_weg_kurz"));
      weg.disabled = liste.length === 1;
      weg.addEventListener("click", () => {
        liste.splice(i, 1);
        neuZeichnen("wiz-eb-" + Math.max(i - 1, 0));
      });
      li.appendChild(hoch);
      li.appendChild(weg);
      ol.appendChild(li);
    });
    box.appendChild(ol);
    const dazu = mk("button", { type: "button", className: "btn", id: "wiz-eb-dazu" }, t("wiz_eigene_dazu"));
    dazu.disabled = liste.length >= max;
    dazu.addEventListener("click", () => {
      liste.push("");
      neuZeichnen("wiz-eb-" + (liste.length - 1));
    });
    box.appendChild(dazu);
    if (focusId && document.getElementById(focusId)) document.getElementById(focusId).focus();
  }

  function wizInitLevels() {
    const tpl = wizTpl();
    state.wiz.levels = {};
    if (!tpl) return;
    for (const lv of tpl.levels) state.wiz.levels[lv.id] = { on: !lv.optional || lv.preset !== false, type: lv.types[0] };
  }

  // Index der Ebene, zu der ein Typ gehoert (null = Sondertyp ohne eigene Ebene)
  function wizLevelIndex(type) {
    const tpl = wizTpl();
    if (!tpl) return null;
    const i = tpl.levels.findIndex((lv) => lv.types.includes(type));
    return i < 0 ? null : i;
  }

  function wizUnit(key) {
    return state.wiz.units.find((u) => u.key === key) || null;
  }

  // Stab, Projektgruppe usw. stehen auf der Ebene der Einheit, an der sie haengen
  function wizEffLevel(key) {
    let cur = key;
    for (let guard = 0; guard < 4096 && cur && cur !== "org"; guard++) {
      const u = wizUnit(cur);
      if (!u) return -1;
      const i = wizLevelIndex(u.type);
      if (i !== null) return i;
      cur = u.parent;
    }
    return -1;
  }

  function wizChildTypes(parentKey) {
    const tpl = wizTpl();
    const eff = wizEffLevel(parentKey);
    const lines = [];
    if (tpl) {
      tpl.levels.forEach((lv, i) => {
        const st = state.wiz.levels[lv.id];
        if (i > eff && st && st.on) lines.push(st.type);
      });
    }
    const special = (state.vorlagen ? state.vorlagen.special : []).map((s) => s.type).concat([WIZ_OTHER]);
    return { lines, special };
  }

  function wizLevelLabel(type) {
    const i = wizLevelIndex(type);
    return i === null ? "" : wizTpl().levels[i].label;
  }

  function wizDefaultRole(unit) {
    const tpl = wizTpl();
    if (!tpl) return "";
    if (unit === state.wiz.org) return tpl.root_role;
    const i = wizLevelIndex(unit.type);
    if (i !== null) return tpl.levels[i].role;
    const sp = (state.vorlagen.special || []).find((s) => s.type === unit.type);
    return sp ? sp.role : "";
  }

  // Einheiten in Baumreihenfolge (Wurzel zuerst, dann Tiefensuche)
  function wizOrdered() {
    const out = [];
    const walk = (parent, depth) => {
      for (const u of state.wiz.units) {
        if ((u.parent || "org") === parent) {
          out.push({ unit: u, depth });
          walk(u.key, depth + 1);
        }
      }
    };
    walk("org", 1);
    return out;
  }

  function wizPayload(extra) {
    const w = state.wiz;
    return Object.assign(
      {
        title: w.title,
        version: w.version,
        org: w.org,
        units: w.units.map((u) => ({
          key: u.key,
          name: u.name,
          alt_name: u.alt_name,
          type: u.type,
          level_label: u.level_label,
          parent: u.parent,
          positions: u.positions,
          contact: u.contact,
        })),
        matrix: w.matrix,
        matrix_title: w.matrixTitle,
        matrix_owner: w.matrixOwner,
        matrix_rows: wizMatrixKeys(w.matrixRows),
        matrix_columns: wizMatrixKeys(w.matrixCols),
        matrix_cells: wizMatrixCells(),
        // D-118 (W71): eigene Ebenen nur bei der eigenen Organisation
        ...(w.org.vorlage === "eigene" ? { levels: w.eigeneEbenen.map((n) => n.trim()) } : {}),
      },
      extra || {}
    );
  }

  function wizStepName(n) {
    return t("wiz_step_" + wizPanel(n));
  }

  function renderWizard() {
    const w = state.wiz;
    const list = $("#wiz-steps");
    list.replaceChildren();
    for (let n = 1; n <= wizSteps(); n++) {
      const li = mk("li", { className: n === w.step ? "current" : n <= w.max ? "done" : "" });
      if (n === w.step) {
        li.appendChild(mk("span", { "aria-current": "step" }, wizStepName(n)));
      } else if (n <= w.max) {
        const b = mk("button", { type: "button", className: "linklike" }, wizStepName(n));
        b.addEventListener("click", () => wizGo(n).catch(() => {}));
        li.appendChild(b);
      } else {
        li.appendChild(mk("span", {}, wizStepName(n)));
      }
      list.appendChild(li);
    }
    const panel = wizPanel(w.step);
    document.querySelectorAll("#wiz-form .wiz-step").forEach((fs) => {
      const p = Number(fs.getAttribute("data-step"));
      fs.hidden = p !== panel;
      let n = 0;
      for (let i = 1; i <= wizSteps(); i++) if (wizPanel(i) === p) n = i;
      if (n) $("#wiz-legend-" + p).textContent = t("wiz_step_of").replace("{n}", String(n)).replace("{total}", String(wizSteps())) + ": " + wizStepName(n);
    });
    $("#wiz-back").disabled = w.step === 1;
    $("#wiz-next").hidden = w.step === wizSteps();
    $("#wiz-save").hidden = w.step !== wizSteps();
    if (panel === 1) renderWizOrg();
    if (panel === 2) renderWizLevels();
    if (panel === 3) renderWizTree();
    if (panel === 4) renderWizPosts();
    if (panel === 6) renderWizMatrix();
  }

  // Schritt 1: Organisation
  function renderWizOrg() {
    const o = state.wiz.org;
    $("#wiz-org-art").value = o.vorlage || "verwaltung"; // D-119 (W72)
    $("#wiz-org-name").value = o.name;
    $("#wiz-org-alt").value = o.alt_name;
    $("#wiz-carrier").value = o.carrier;
    $("#wiz-org-type").value = o.type;
    $("#wiz-authority").value = o.authority_level;
    $("#wiz-state").value = o.federal_state;
    $("#wiz-ags").value = o.ags;
    $("#wiz-legal").value = o.legal_form;
    $("#wiz-title").value = state.wiz.title;
    $("#wiz-version").value = state.wiz.version;
    $("#wiz-matrix").checked = state.wiz.matrix;
    renderWizOrgVisibility();
  }

  function renderWizOrgVisibility() {
    const c = state.wiz.org.carrier;
    const tpl = wizTpl();
    const art = !!state.wiz.org.vorlage; // D-117: Unternehmen, Bildung: kein Traeger, keine Behoerdenstufe
    $("#wiz-carrier-wrap").hidden = art;
    $("#wiz-carrier-hint").hidden = art;
    $("#wiz-level-wrap").hidden = !(tpl && tpl.authority_levels);
    $("#wiz-state-wrap").hidden = !(c === "land" || c === "kommune");
    $("#wiz-ags-wrap").hidden = c !== "kommune";
    $("#wiz-legal-wrap").hidden = !(c === "mittelbar" || art);
    const dl = $("#wiz-root-types");
    dl.replaceChildren();
    for (const ty of tpl ? tpl.root_types : []) dl.appendChild(mk("option", { value: ty }));
  }

  // D-81: Anzeigename einer Einheit im Raster-Schritt: Name und Kuerzel, nie der interne Schluessel
  function wizUnitLabel(u) {
    const name = u.name.trim() || t("wiz_unnamed");
    return u.alt_name && u.alt_name.trim() ? `${name} (${u.alt_name.trim()})` : name;
  }

  // Angehakte Schluessel in Baum-Reihenfolge; entfernte Einheiten fallen weg
  function wizMatrixKeys(picked) {
    const set = new Set(picked);
    return wizOrdered()
      .map(({ unit }) => unit.key)
      .filter((k) => set.has(k));
  }

  // W38: Aufgaben der Zellen fuer den Server; nur Zellen im aktuellen Raster mit Inhalt
  function wizMatrixCells() {
    const w = state.wiz;
    const rows = wizMatrixKeys(w.matrixRows);
    const cols = wizMatrixKeys(w.matrixCols);
    const out = [];
    for (const r of rows)
      for (const c of cols) {
        const v = w.matrixCells[`${r}|${c}`];
        if (v && (v.label.trim() || v.responsible.trim()))
          out.push({ row: r, column: c, label: v.label.trim(), responsible: v.responsible.trim() });
      }
    return out;
  }

  // W38: Tabelle Zeilen x Spalten mit je zwei Feldern (Aufgabe, verantwortliche Person)
  function renderWizCells() {
    const w = state.wiz;
    const grid = $("#wiz-matrix-cells-grid");
    if (!grid) return;
    grid.replaceChildren();
    const byKey = new Map(wizOrdered().map(({ unit }) => [unit.key, unit]));
    const rows = wizMatrixKeys(w.matrixRows);
    const cols = wizMatrixKeys(w.matrixCols);
    if (!rows.length || !cols.length) {
      grid.appendChild(mk("p", { className: "hint" }, t("wiz_cells_empty")));
      return;
    }
    const table = mk("table", { className: "wiz-cells-table" });
    const head = mk("tr");
    head.appendChild(mk("th", { scope: "col" }, ""));
    for (const c of cols) head.appendChild(mk("th", { scope: "col" }, wizUnitLabel(byKey.get(c))));
    table.appendChild(mk("thead")).appendChild(head);
    const body = mk("tbody");
    for (const r of rows) {
      const tr = mk("tr");
      tr.appendChild(mk("th", { scope: "row" }, wizUnitLabel(byKey.get(r))));
      for (const c of cols) {
        const key = `${r}|${c}`;
        const v = w.matrixCells[key] || { label: "", responsible: "" };
        const where = `${wizUnitLabel(byKey.get(r))} × ${wizUnitLabel(byKey.get(c))}`;
        const td = mk("td");
        for (const [field, ph, id] of [
          ["label", t("cell_task"), `wiz-mx-${r}-${c}-label`],
          ["responsible", t("cell_who"), `wiz-mx-${r}-${c}-who`],
        ]) {
          const inp = mk("input", { type: "text", id, maxLength: 300, autocomplete: "off", placeholder: ph });
          inp.setAttribute("aria-label", `${ph}: ${where}`);
          inp.value = v[field];
          inp.addEventListener("input", () => {
            const cur = state.wiz.matrixCells[key] || { label: "", responsible: "" };
            cur[field] = inp.value;
            state.wiz.matrixCells[key] = cur;
          });
          td.appendChild(inp);
        }
        tr.appendChild(td);
      }
      body.appendChild(tr);
    }
    table.appendChild(body);
    grid.appendChild(table);
  }

  // W33/D-78: Schritt "Matrix-Raster" (nur bei "Matrix-Organisation" in Schritt 1).
  // D-81: Zeilen und Spalten zum Anhaken statt Schluessel zum Eintippen
  function renderWizMatrix() {
    const w = state.wiz;
    $("#wiz-matrix-title").value = w.matrixTitle;
    const sel = $("#wiz-matrix-owner");
    sel.replaceChildren();
    sel.appendChild(mk("option", { value: "org" }, t("wiz_matrix_owner_org")));
    for (const u of w.units) sel.appendChild(mk("option", { value: u.key }, wizUnitLabel(u)));
    sel.value = w.matrixOwner || "org";
    w.matrixRows = wizMatrixKeys(w.matrixRows);
    w.matrixCols = wizMatrixKeys(w.matrixCols);
    renderWizCells();
    for (const [listId, prefix, field] of [
      ["#wiz-matrix-rows-list", "wiz-mr-", "matrixRows"],
      ["#wiz-matrix-cols-list", "wiz-mc-", "matrixCols"],
    ]) {
      const list = $(listId);
      list.replaceChildren();
      const ordered = wizOrdered();
      if (!ordered.length) {
        list.appendChild(mk("p", { className: "hint" }, t("wiz_matrix_no_units")));
        continue;
      }
      for (const { unit, depth } of ordered) {
        const box = mk("input", { type: "checkbox", id: prefix + unit.key, value: unit.key });
        box.checked = w[field].includes(unit.key);
        box.addEventListener("change", () => {
          const cur = new Set(state.wiz[field]);
          if (box.checked) cur.add(unit.key);
          else cur.delete(unit.key);
          state.wiz[field] = wizMatrixKeys([...cur]);
          list.querySelectorAll("[aria-invalid]").forEach((el) => el.removeAttribute("aria-invalid"));
          renderWizCells();
        });
        const label = mk("label", { className: `check wiz-depth-${Math.min(depth, 4)}` });
        label.append(box, " ", mk("span", {}, wizUnitLabel(unit)));
        list.appendChild(label);
      }
    }
  }

  function wizSyncTitle() {
    if (!state.wiz.titleTouched) {
      state.wiz.title = state.wiz.org.name ? t("wiz_title_default").replace("{name}", state.wiz.org.name) : "";
      $("#wiz-title").value = state.wiz.title;
    }
  }

  function wireWizard() {
    const o = () => state.wiz.org;
    $("#wiz-matrix").addEventListener("change", (ev) => {
      state.wiz.matrix = ev.target.checked;
      // Ab Schritt 5 verschieben sich die Schritte: dorthin nur wieder ueber "Weiter"
      state.wiz.max = Math.min(state.wiz.max, 4);
      if (state.wiz.step > 4) state.wiz.step = 4;
      renderWizard();
    });
    $("#wiz-matrix-title").addEventListener("input", (ev) => {
      state.wiz.matrixTitle = ev.target.value;
    });
    $("#wiz-matrix-owner").addEventListener("change", (ev) => { state.wiz.matrixOwner = ev.target.value; });
    const bind = (sel, fn) => $(sel).addEventListener("input", (ev) => fn(ev.target.value));
    bind("#wiz-org-name", (v) => {
      o().name = v;
      wizSyncTitle();
    });
    bind("#wiz-org-alt", (v) => (o().alt_name = v));
    bind("#wiz-org-type", (v) => (o().type = v));
    bind("#wiz-state", (v) => (o().federal_state = v));
    bind("#wiz-ags", (v) => (o().ags = v.trim()));
    bind("#wiz-legal", (v) => (o().legal_form = v));
    bind("#wiz-title", (v) => {
      state.wiz.title = v;
      state.wiz.titleTouched = v.trim() !== "";
    });
    bind("#wiz-version", (v) => (state.wiz.version = v));
    $("#wiz-authority").addEventListener("change", (ev) => (o().authority_level = ev.target.value));
    $("#wiz-org-art").addEventListener("change", (ev) => wizSetArt(ev.target.value)); // D-119 (W72)
    $("#wiz-carrier").addEventListener("change", (ev) => {
      const prev = wizTpl();
      const org = o();
      org.carrier = ev.target.value;
      const tpl = wizTpl();
      if (!org.type || (prev && prev.root_types.includes(org.type))) org.type = tpl ? tpl.root_types[0] : "";
      if (!(tpl && tpl.authority_levels)) org.authority_level = "";
      if (org.carrier !== "kommune") org.ags = "";
      if (org.carrier !== "mittelbar" && !org.vorlage) org.legal_form = "";
      if (!(org.carrier === "land" || org.carrier === "kommune")) org.federal_state = "";
      wizInitLevels();
      renderWizOrg();
    });
    $("#wiz-next").addEventListener("click", () => wizGo(state.wiz.step + 1).catch(() => {}));
    $("#wiz-back").addEventListener("click", () => wizGo(state.wiz.step - 1).catch(() => {}));
    $("#wiz-save").addEventListener("click", () => wizSave().catch(() => {}));
    $("#wiz-undo").addEventListener("click", wizUndo);
    $("#wiz-reset").addEventListener("click", wizReset);
    $("#wiz-form").addEventListener("submit", (ev) => ev.preventDefault());
  }

  // Schritt 2: Ebenen
  function renderWizLevels(focusId) {
    const box = $("#wiz-levels");
    box.replaceChildren();
    const tpl = wizTpl();
    if (!tpl) return;
    const root = mk("p", { className: "wiz-level" });
    root.appendChild(mk("strong", {}, t("wiz_level_root") + ": "));
    root.appendChild(document.createTextNode(state.wiz.org.type || tpl.root_types[0]));
    box.appendChild(root);
    if (tpl.frei) {
      renderWizEigeneEbenen(box, typeof focusId === "string" ? focusId : "");
      return;
    }
    for (const lv of tpl.levels) {
      const st = state.wiz.levels[lv.id];
      const row = mk("div", { className: "wiz-level" });
      const id = "wiz-lv-" + lv.id;
      const cb = mk("input", { type: "checkbox", id, checked: st.on, disabled: !lv.optional });
      cb.checked = st.on;
      cb.addEventListener("change", () => (st.on = cb.checked));
      const lab = mk("label", { for: id, className: "inline" }, lv.label + (lv.optional ? "" : " " + t("wiz_level_required")));
      row.appendChild(cb);
      row.appendChild(lab);
      if (lv.types.length > 1) {
        const sel = mk("select", { "aria-label": t("wiz_level_name").replace("{level}", lv.label) });
        for (const ty of lv.types) sel.appendChild(mk("option", { value: ty }, ty));
        sel.value = st.type;
        sel.addEventListener("change", () => (st.type = sel.value));
        row.appendChild(sel);
      }
      row.appendChild(mk("span", { className: "hint" }, t("wiz_level_role").replace("{role}", lv.role)));
      box.appendChild(row);
    }
  }

  // Schritt 3: Einheiten als Baum
  function renderWizTree(focusId) {
    const ul = $("#wiz-tree");
    ul.replaceChildren();
    ul.appendChild(wizTreeNode(null));
    $("#wiz-undo").hidden = !state.wiz.removed;
    if (focusId) {
      const el = document.getElementById(focusId);
      if (el) el.focus();
    }
  }

  function wizTypeSelect(unit) {
    const { lines, special } = wizChildTypes(unit.parent);
    // Name per aria-labelledby aus dem Eingabefeld: folgt dem Namen, auch wenn er spaeter getippt wird
    const sel = mk("select", { id: `wiz-u-${unit.key}-type`, "aria-labelledby": `wiz-lbl-type wiz-u-${unit.key}-name` });
    const groups = [
      [t("wiz_group_levels"), lines],
      [t("wiz_group_special"), special],
    ];
    const all = lines.concat(special);
    if (unit.type && !all.includes(unit.type)) groups.unshift([t("wiz_group_current"), [unit.type]]);
    for (const [label, types] of groups) {
      if (!types.length) continue;
      const og = mk("optgroup", { label });
      for (const ty of types) og.appendChild(mk("option", { value: ty }, ty));
      sel.appendChild(og);
    }
    sel.value = unit.type;
    sel.addEventListener("change", () => {
      unit.type = sel.value;
      unit.level_label = wizLevelLabel(unit.type);
      renderWizTree(sel.id); // Kinder bieten danach die passenden Ebenen an
    });
    return sel;
  }

  function wizTreeNode(unit) {
    const key = unit ? unit.key : "org";
    const li = mk("li");
    const row = mk("div", { className: "wiz-row" });
    const label = unit ? unit.name || t("wiz_unnamed") : state.wiz.org.name;
    if (!unit) {
      row.appendChild(mk("strong", {}, state.wiz.org.name));
      row.appendChild(mk("span", { className: "badge mut" }, state.wiz.org.type));
    } else {
      const name = mk("input", { type: "text", id: `wiz-u-${key}-name`, autocomplete: "off", "aria-label": t("wiz_unit_name"), placeholder: t("wiz_unit_name") });
      name.value = unit.name;
      name.addEventListener("input", () => (unit.name = name.value));
      const alt = mk("input", { type: "text", id: `wiz-u-${key}-alt`, autocomplete: "off", className: "wiz-code", "aria-label": t("import_col_code"), placeholder: t("import_col_code") });
      alt.value = unit.alt_name;
      alt.addEventListener("input", () => (unit.alt_name = alt.value));
      row.appendChild(name);
      row.appendChild(alt);
      row.appendChild(wizTypeSelect(unit));
      const del = mk("button", { type: "button", className: "btn", id: `wiz-del-${key}`, "aria-labelledby": `wiz-del-${key} wiz-u-${key}-name wiz-lbl-subtree` }, t("wiz_remove"));
      del.addEventListener("click", () => wizRemove(key));
      row.appendChild(del);
    }
    const add = mk("button", {
      type: "button",
      className: "btn",
      id: `wiz-add-${key}`,
      "aria-labelledby": unit ? `wiz-add-${key} wiz-lbl-below wiz-u-${key}-name` : null,
      "aria-label": unit ? null : t("wiz_add_child_for").replace("{name}", label),
    }, t("wiz_add_child"));
    add.addEventListener("click", () => wizAdd(key));
    row.appendChild(add);
    li.appendChild(row);
    const kids = state.wiz.units.filter((u) => (u.parent || "org") === key);
    if (kids.length) {
      const sub = mk("ul");
      for (const k of kids) sub.appendChild(wizTreeNode(k));
      li.appendChild(sub);
    }
    return li;
  }

  function wizAdd(parentKey) {
    const w = state.wiz;
    const { lines } = wizChildTypes(parentKey);
    const type = lines[0] || WIZ_OTHER;
    const unit = { key: "u" + ++w.seq, name: "", alt_name: "", type, level_label: wizLevelLabel(type), parent: parentKey, positions: [], contact: {} };
    w.units.push(unit);
    renderWizTree(`wiz-u-${unit.key}-name`);
  }

  function wizRemove(key) {
    const w = state.wiz;
    const gone = new Set([key]);
    let grew = true;
    while (grew) {
      grew = false;
      for (const u of w.units) {
        if (!gone.has(u.key) && gone.has(u.parent)) {
          gone.add(u.key);
          grew = true;
        }
      }
    }
    const parent = wizUnit(key) ? wizUnit(key).parent : "org";
    w.removed = w.units.slice();
    w.units = w.units.filter((u) => !gone.has(u.key));
    $("#wiz-status").className = "status";
    $("#wiz-status").textContent = t("wiz_removed").replace("{n}", String(gone.size));
    renderWizTree(`wiz-add-${parent || "org"}`);
  }

  function wizUndo() {
    if (!state.wiz.removed) return;
    state.wiz.units = state.wiz.removed;
    state.wiz.removed = null;
    $("#wiz-status").textContent = t("wiz_restored");
    renderWizTree();
  }

  // Schritt 4: Posten und Kontakt
  function renderWizPosts(focusId) {
    const w = state.wiz;
    const box = $("#wiz-posts");
    box.replaceChildren();
    const roles = new Set(WIZ_EXTRA_ROLES);
    const tpl = wizTpl();
    if (tpl) {
      roles.add(tpl.root_role);
      for (const lv of tpl.levels) roles.add(lv.role);
    }
    for (const sp of state.vorlagen.special) if (sp.role) roles.add(sp.role);
    const dl = $("#wiz-roles");
    dl.replaceChildren();
    for (const r of roles) dl.appendChild(mk("option", { value: r }));
    const entries = [{ unit: w.org, key: "org", depth: 0 }].concat(wizOrdered().map((e) => ({ unit: e.unit, key: e.unit.key, depth: e.depth })));
    const openAll = entries.length <= 8;
    for (const { unit, key, depth } of entries) {
      if (!w.prefilled[key]) {
        w.prefilled[key] = true;
        const role = wizDefaultRole(unit);
        if (!unit.positions.length && role) unit.positions.push({ role, person: "", status: "", deputy: "", remark: "" });
      }
      const det = mk("details", { className: "wiz-unit" });
      det.style.marginLeft = `${Math.min(depth, 6) * 12}px`;
      det.open = key in w.open ? w.open[key] : openAll;
      det.addEventListener("toggle", () => (w.open[key] = det.open));
      const sum = mk("summary");
      sum.appendChild(mk("strong", {}, unit.name || t("wiz_unnamed")));
      sum.appendChild(document.createTextNode(` · ${unit.type} · ` + t("wiz_post_count").replace("{n}", String(unit.positions.length))));
      det.appendChild(sum);
      unit.positions.forEach((p, i) => det.appendChild(wizPostRow(unit, key, p, i)));
      const add = mk("button", { type: "button", className: "btn", id: `wiz-p-${key}-add` }, t("wiz_add_post"));
      add.addEventListener("click", () => {
        unit.positions.push({ role: "", person: "", status: "", deputy: "", remark: "" });
        w.open[key] = true;
        renderWizPosts(`wiz-p-${key}-${unit.positions.length - 1}-role`);
      });
      det.appendChild(mk("div", { className: "btn-row" })).appendChild(add);
      const contact = mk("fieldset", { className: "wiz-contact" });
      contact.appendChild(mk("legend", {}, t("wiz_contact")));
      for (const [field, type, labelKey] of [
        ["email", "email", "wiz_email"],
        ["tel", "tel", "wiz_tel"],
        ["url", "url", "wiz_url"],
        ["adr", "text", "wiz_adr"],
      ]) {
        const inp = mk("input", { type, id: `wiz-c-${key}-${field}`, autocomplete: "off" });
        inp.value = unit.contact[field] || "";
        inp.addEventListener("input", () => {
          if (inp.value.trim()) unit.contact[field] = inp.value.trim();
          else delete unit.contact[field];
        });
        contact.appendChild(labelled(t(labelKey), inp));
      }
      det.appendChild(contact);
      box.appendChild(det);
    }
    if (focusId) {
      const el = document.getElementById(focusId);
      if (el) el.focus();
    }
  }

  function wizPostRow(unit, key, p, i) {
    const row = mk("div", { className: "wiz-post" });
    const id = (f) => `wiz-p-${key}-${i}-${f}`;
    const text = (f, labelKey, extra) => {
      const inp = mk("input", Object.assign({ type: "text", id: id(f), autocomplete: "off" }, extra || {}));
      inp.value = p[f] || "";
      inp.addEventListener("input", () => (p[f] = inp.value));
      row.appendChild(labelled(t(labelKey), inp));
    };
    text("role", "wiz_role", { list: "wiz-roles" });
    text("person", "wiz_person");
    const sel = mk("select", { id: id("status") });
    sel.appendChild(mk("option", { value: "" }, t("wiz_none")));
    for (const s of state.vorlagen.status) sel.appendChild(mk("option", { value: s }, t("pstatus_" + s)));
    sel.value = p.status || "";
    sel.addEventListener("change", () => (p.status = sel.value));
    row.appendChild(labelled(t("wiz_status"), sel));
    text("deputy", "wiz_deputy");
    text("remark", "wiz_remark");
    const del = mk("button", { type: "button", className: "btn", "aria-label": t("wiz_remove_post").replace("{role}", p.role || t("wiz_unnamed")) }, t("wiz_remove"));
    del.addEventListener("click", () => {
      unit.positions.splice(i, 1);
      renderWizPosts(`wiz-p-${key}-add`);
    });
    row.appendChild(del);
    return row;
  }

  // Pruefung je Schritt: erst im Browser (Pflichtfelder), dann auf dem Server
  function wizLocalErrors(step) {
    const w = state.wiz;
    const errs = [];
    if (step === 1) {
      if (!w.org.name.trim()) errs.push([t("wiz_err_name"), "wiz-org-name"]);
      if (!w.org.carrier && !w.org.vorlage) errs.push([t("wiz_err_carrier"), "wiz-carrier"]);
      if (w.org.ags && !/^(\d{8}|\d{12})$/.test(w.org.ags)) errs.push([t("wiz_err_ags"), "wiz-ags"]);
    }
    if (step === 2 && w.org.vorlage === "eigene") {
      const gesehen = new Set();
      w.eigeneEbenen.forEach((n, i) => {
        const k = n.trim().toLowerCase();
        if (!k) errs.push([t("wiz_err_eigene_leer").replace("{n}", String(i + 1)), "wiz-eb-" + i]);
        else if (gesehen.has(k)) errs.push([t("wiz_err_eigene_doppelt").replace("{name}", n.trim()), "wiz-eb-" + i]);
        gesehen.add(k);
      });
    }
    if (step === 3) {
      for (const u of w.units) if (!u.name.trim()) errs.push([t("wiz_err_unit_name"), `wiz-u-${u.key}-name`]);
    }
    if (step === 6) {
      const first = (prefix) => {
        const o = wizOrdered();
        return o.length ? prefix + o[0].unit.key : null;
      };
      if (!wizMatrixKeys(w.matrixRows).length) errs.push([t("wiz_err_matrix_rows"), first("wiz-mr-")]);
      if (!wizMatrixKeys(w.matrixCols).length) errs.push([t("wiz_err_matrix_cols"), first("wiz-mc-")]);
    }
    if (step === 4) {
      const all = [{ unit: w.org, key: "org" }].concat(w.units.map((u) => ({ unit: u, key: u.key })));
      for (const { unit, key } of all) {
        unit.positions.forEach((p, i) => {
          if (!String(p.role || "").trim() && (p.person || p.status || p.deputy || p.remark)) {
            errs.push([t("wiz_err_role").replace("{name}", unit.name || t("wiz_unnamed")), `wiz-p-${key}-${i}-role`]);
            w.open[key] = true;
          }
        });
      }
    }
    return errs;
  }

  function wizShowErrors(errs) {
    const box = $("#wiz-errors");
    document.querySelectorAll("#wiz-form [aria-invalid]").forEach((el) => el.removeAttribute("aria-invalid"));
    box.replaceChildren();
    box.hidden = errs.length === 0;
    if (!errs.length) return;
    box.appendChild(mk("p", {}, t("wiz_errors_h")));
    const ul = mk("ul");
    for (const [msg, field] of errs) {
      ul.appendChild(mk("li", {}, msg));
      const el = field && document.getElementById(field);
      if (el) el.setAttribute("aria-invalid", "true");
    }
    box.appendChild(ul);
    const first = errs[0][1] && document.getElementById(errs[0][1]);
    if (first) first.focus();
    else box.focus();
  }

  async function wizServerCheck(preview) {
    const w = state.wiz;
    // D-78 Nachtrag: das Raster erst pruefen, wenn sein Schritt erreicht ist (vorher fehlen Zeilen/Spalten)
    const extra = { preview: !!preview };
    if (w.matrix && w.step < WIZ_MATRIX_STEP) extra.matrix = false;
    return apiJson("/api/create/check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(wizPayload(extra)),
    });
  }

  async function wizGo(target) {
    const w = state.wiz;
    if (target < 1 || target > wizSteps() || target === w.step) return;
    const status = $("#wiz-status");
    status.className = "status";
    status.textContent = "";
    w.resetArmed = false;
    $("#wiz-reset").textContent = t("wiz_reset");
    if (target > w.step) {
      for (let s = w.step; s < target; s++) {
        const errs = wizLocalErrors(wizPanel(s));
        if (errs.length) {
          if (s !== w.step) {
            w.step = s;
            renderWizard();
          }
          if (wizPanel(s) === 4) renderWizPosts();
          wizShowErrors(errs);
          return;
        }
      }
      try {
        await wizServerCheck(false);
      } catch (err) {
        wizShowErrors([[String(err.message || err), null]]);
        return;
      }
    }
    wizShowErrors([]);
    w.step = target;
    w.max = Math.max(w.max, target);
    renderWizard();
    const fs = document.querySelector(`#wiz-form .wiz-step[data-step="${target}"]`);
    if (fs) {
      fs.setAttribute("tabindex", "-1");
      fs.focus();
    }
    if (target === wizSteps()) await wizReview();
  }

  async function wizReview() {
    const status = $("#wiz-status");
    const prev = $("#wiz-preview");
    prev.replaceChildren();
    $("#wiz-findings").replaceChildren();
    $("#wiz-save").disabled = true;
    status.textContent = t("wiz_checking");
    let res;
    try {
      res = await wizServerCheck(true);
    } catch (err) {
      wizShowErrors([[String(err.message || err), null]]);
      status.textContent = "";
      return;
    }
    status.textContent = "";
    const rep = res.report || {};
    $("#wiz-summary").textContent = t("wiz_summary")
      .replace("{units}", String(rep.unit_count || 0))
      .replace("{posts}", String(rep.position_count || 0));
    const findings = rep.findings || [];
    $("#wiz-findings-none").hidden = findings.length > 0;
    for (const f of findings) {
      const li = mk("li");
      li.appendChild(mk("span", { className: "badge " + (f.severity === "warnung" ? "warn" : "mut") }, t("sev_" + f.severity)));
      li.appendChild(document.createTextNode(" " + (f.unit_name ? f.unit_name + ": " : "") + f.detail));
      $("#wiz-findings").appendChild(li);
    }
    if (res.svg) {
      // DOMParser statt innerHTML (CodeQL js/xss-through-dom): SVG wird inert geparst
      const parsed = new DOMParser().parseFromString(String(res.svg).trim(), "image/svg+xml");
      const svg = document.importNode(parsed.documentElement, true);
      svg.setAttribute("data-theme", document.documentElement.getAttribute("data-theme") || "auto");
      svg.setAttribute("aria-hidden", "true");
      // natuerliche Groesse aus der viewBox; breitere Organigramme verkleinert das CSS (max-width)
      const vb = (svg.getAttribute("viewBox") || "").split(/\s+/).map(Number);
      if (vb.length === 4 && vb[2] > 0 && vb[3] > 0) {
        svg.setAttribute("width", String(vb[2]));
        svg.setAttribute("height", String(vb[3]));
      }
      svg.querySelectorAll("script, foreignObject").forEach((n) => n.remove());
      svg.querySelectorAll("[tabindex]").forEach((n) => n.removeAttribute("tabindex")); // nur Bild, nicht bedienbar
      prev.appendChild(svg);
    }
    $("#wiz-save").disabled = false;
  }

  async function wizSave() {
    const status = $("#wiz-status");
    status.className = "status";
    status.textContent = "…";
    try {
      const data = await apiJson("/api/create/save", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(wizPayload({ format: $("#wiz-format").value })),
      });
      state.wiz = wizNew();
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

  // --- Erstellen: Geschaeftsverteilungsplan bearbeiten (D-91; Server D-90) ---------------
  // Der ganze Plan liegt im Browser (state.ge) und geht beim Pruefen/Speichern komplett an den
  // Server. Alles Dynamische entsteht ueber mk/textContent, nie als HTML.
  let geKeySeq = 0;
  const geKey = () => "k" + ++geKeySeq;

  function canEditGvpl(fmt) {
    if (fmt !== "json" && fmt !== "ttl") return false;
    return !state.role || state.role === "editor" || state.role === "admin";
  }

  function geStatus(text, cls) {
    const st = $("#gvpl-status");
    st.className = "status" + (cls ? " " + cls : "");
    st.textContent = text;
  }

  function loadGvplDocs() {
    const sel = $("#gvpl-doc");
    const docs = state.docs.filter((d) => d.format === "json" || d.format === "ttl");
    sel.replaceChildren();
    for (const d of docs) sel.appendChild(mk("option", { value: d.uuid }, docLabel(d)));
    const want = (state.ge && state.ge.uuid) || state.current;
    if (want && docs.some((d) => d.uuid === want)) sel.value = want;
    if (!docs.length) {
      // Advisor W46: ohne passendes Dokument erklaeren, warum nichts zu sehen ist
      state.ge = { uuid: null, readonly: true, roKey: "gvpl_ro_none" };
      $("#gvpl-readonly").hidden = false;
      $("#gvpl-readonly").textContent = t("gvpl_ro_none");
      $("#gvpl-editor").hidden = true;
    }
    return sel.value || null;
  }

  function flattenUnits(doc) {
    const out = [];
    const walk = (u, path) => {
      const here = [...path, u.name || u.id];
      out.push({ id: u.id, name: u.name || u.id, path: here, depth: path.length });
      for (const c of u.children || []) walk(c, here);
    };
    for (const r of doc.organisations || []) walk(r, []);
    const seen = new Set();
    return out.filter((u) => (seen.has(u.id) ? false : seen.add(u.id))); // erste Fundstelle wie find (D-88)
  }

  async function openGvpl(uuid, unitId) {
    if (!uuid) {
      $("#gvpl-editor").hidden = true;
      return;
    }
    geStatus("…");
    const doc = await apiJson(`/api/documents/${encodeURIComponent(uuid)}`);
    const ro = $("#gvpl-readonly");
    if (!canEditGvpl(doc.source_format)) {
      const roKey = doc.source_format === "json" || doc.source_format === "ttl" ? "gvpl_ro_role" : "gvpl_ro_format";
      ro.hidden = false;
      ro.textContent = t(roKey);
      $("#gvpl-editor").hidden = true;
      state.ge = { uuid, readonly: true, roKey };
      geStatus("");
      return;
    }
    ro.hidden = true;
    const units = flattenUnits(doc);
    const gv = doc.gvpl || { title: "", as_of: "", tasks: [] };
    const tasks = (gv.tasks || []).map((x) => ({
      _k: geKey(),
      id: x.id,
      unit: x.unit,
      description: x.description,
      subtasks: (x.subtasks || []).map((s) => ({ _k: geKey(), id: s.id, description: s.description })),
    }));
    const ids = new Set(units.map((u) => u.id));
    const first = units.find((u) => tasks.some((x) => x.unit === u.id)) || units[0];
    state.ge = {
      uuid,
      units,
      ids,
      title: gv.title || "",
      asOf: gv.as_of || "",
      tasks,
      sel: unitId && ids.has(unitId) ? unitId : first && first.id,
      dirty: false,
      armed: null,
    };
    $("#gvpl-title").value = state.ge.title;
    $("#gvpl-asof").value = state.ge.asOf;
    $("#gvpl-search").value = "";
    $("#gvpl-notes").hidden = true;
    $("#gvpl-editor").hidden = false;
    geStatus("");
    renderGvpl();
  }

  function geDirty() {
    state.ge.dirty = true;
    $("#gvpl-doc").disabled = true; // Wechsel erst nach Speichern oder Verwerfen
  }

  function renderGvplUnits() {
    const ge = state.ge;
    const q = $("#gvpl-search").value.trim().toLowerCase();
    const ul = $("#gvpl-unit-list");
    ul.replaceChildren();
    for (const u of ge.units) {
      if (q && !u.name.toLowerCase().includes(q)) continue;
      const n = ge.tasks.filter((x) => x.unit === u.id).length;
      const li = mk("li");
      const b = mk("button", { type: "button", className: "gvpl-unit", "aria-pressed": String(u.id === ge.sel), "data-unit": u.id });
      b.style.paddingInlineStart = 0.5 + u.depth * 0.9 + "rem";
      b.appendChild(mk("span", {}, u.name));
      if (n) {
        const c = mk("span", { className: "gvpl-count" }, String(n));
        c.appendChild(mk("span", { className: "visually-hidden" }, " " + t("gvpl_count_tail")));
        b.appendChild(c);
      }
      b.addEventListener("click", () => {
        ge.sel = u.id;
        ge.armed = null;
        renderGvpl();
        $("#gvpl-unit-h").focus();
      });
      li.appendChild(b);
      ul.appendChild(li);
    }
  }

  function geMove(list, item, delta, same) {
    // innerhalb derselben Gruppe (same) mit dem Nachbarn tauschen
    const idx = list.indexOf(item);
    let j = idx + delta;
    while (j >= 0 && j < list.length && !same(list[j])) j += delta;
    if (j < 0 || j >= list.length) return false;
    [list[idx], list[j]] = [list[j], list[idx]];
    return true;
  }

  function geButton(label, act, key, onClick, extra) {
    const b = mk("button", { type: "button", className: "btn small", "data-act": act, "data-key": key, ...(extra || {}) }, label);
    b.addEventListener("click", onClick);
    return b;
  }

  function geRerender(focusKey, focusAct) {
    renderGvpl();
    const el = focusKey && document.querySelector(`#create-gvpl [data-key="${focusKey}"][data-act="${focusAct}"]`);
    if (el && !el.disabled) el.focus();
    else if (focusKey) {
      const alt = document.querySelector(`#create-gvpl [data-key="${focusKey}"][data-act="desc"]`);
      if (alt) alt.focus();
    }
  }

  function geDelete(btn, key, onDelete, focusAfter) {
    const ge = state.ge;
    if (ge.armed !== key) {
      ge.armed = key; // nur ein Knopf ist scharf: neu zeichnen setzt die anderen zurueck
      geRerender(key, "del");
      geStatus(t("gvpl_delete_hint"));
      return;
    }
    ge.armed = null;
    onDelete();
    geDirty();
    geStatus(t("gvpl_deleted"));
    renderGvpl();
    const next = focusAfter();
    if (next) next.focus();
  }

  function renderTask(task, n, orphan) {
    const ge = state.ge;
    const li = mk("li", { className: "gvpl-task", "data-task": task._k });
    const name = t("gvpl_task_n").replace("{n}", String(n));
    const lab = mk("label", { className: "gvpl-label" });
    lab.appendChild(mk("span", {}, name));
    const ta = mk("textarea", { rows: "2", maxlength: "2000", "data-key": task._k, "data-act": "desc" });
    ta.value = task.description;
    ta.addEventListener("input", () => {
      task.description = ta.value;
      geDirty();
    });
    lab.appendChild(ta);
    li.appendChild(lab);
    const row = mk("div", { className: "btn-row gvpl-actions" });
    const same = (x) => x.unit === task.unit;
    const group = ge.tasks.filter(same);
    const pos = group.indexOf(task);
    row.appendChild(
      geButton(t("gvpl_up"), "up", task._k, () => {
        if (geMove(ge.tasks, task, -1, same)) geDirty();
        geRerender(task._k, "up");
      }, { "aria-label": t("gvpl_up_label").replace("{name}", name), disabled: orphan || pos === 0 }),
    );
    row.appendChild(
      geButton(t("gvpl_down"), "down", task._k, () => {
        if (geMove(ge.tasks, task, 1, same)) geDirty();
        geRerender(task._k, "down");
      }, { "aria-label": t("gvpl_down_label").replace("{name}", name), disabled: orphan || pos === group.length - 1 }),
    );
    const mv = mk("label", { className: "inline" });
    mv.appendChild(mk("span", {}, t("gvpl_move")));
    const sel = mk("select", { "data-key": task._k, "data-act": "unit" });
    if (orphan) sel.appendChild(mk("option", { value: "" }, t("gvpl_choose")));
    for (const u of ge.units) sel.appendChild(mk("option", { value: u.id }, u.path.join(" › ")));
    sel.value = orphan ? "" : task.unit;
    sel.addEventListener("change", () => {
      if (!sel.value) return;
      ge.tasks.splice(ge.tasks.indexOf(task), 1);
      let at = -1;
      ge.tasks.forEach((x, i) => {
        if (x.unit === sel.value) at = i;
      });
      task.unit = sel.value;
      ge.tasks.splice(at === -1 ? ge.tasks.length : at + 1, 0, task); // ans Ende der Zieleinheit
      geDirty();
      const target = ge.units.find((u) => u.id === sel.value);
      geStatus(t("gvpl_moved").replace("{unit}", target ? target.name : sel.value));
      geRerender(null);
      const fallback = document.querySelector("#create-gvpl #gvpl-tasks [data-act='desc']") || $("#gvpl-add");
      fallback.focus();
    });
    mv.appendChild(sel);
    row.appendChild(mv);
    row.appendChild(
      geButton(t("gvpl_add_sub"), "addsub", task._k, () => {
        const s = { _k: geKey(), id: "", description: "" };
        task.subtasks.push(s);
        geDirty();
        geRerender(s._k, "desc");
      }),
    );
    const del = geButton(ge.armed === task._k ? t("gvpl_delete_confirm") : t("gvpl_delete"), "del", task._k, () =>
      geDelete(del, task._k, () => ge.tasks.splice(ge.tasks.indexOf(task), 1), () => {
        const list = orphan ? "#gvpl-orphan-list" : "#gvpl-tasks";
        const rest = document.querySelectorAll(`#create-gvpl ${list} [data-act='desc']`);
        return rest[Math.min(n - 1, rest.length - 1)] || $(orphan ? "#gvpl-unit-h" : "#gvpl-add");
      }),
      { "aria-label": t(ge.armed === task._k ? "gvpl_delete_confirm_label" : "gvpl_delete_label").replace("{name}", name) },
    );
    row.appendChild(del);
    li.appendChild(row);
    if (task.subtasks.length) {
      const ul = mk("ul", { className: "gvpl-subtasks" });
      task.subtasks.forEach((s, k) => ul.appendChild(renderSubtask(task, s, n, k + 1)));
      li.appendChild(ul);
    }
    return li;
  }

  function renderSubtask(task, s, n, k) {
    const ge = state.ge;
    const name = t("gvpl_sub_n").replace("{n}", `${n}.${k}`);
    const li = mk("li", { className: "gvpl-sub" });
    const lab = mk("label", { className: "gvpl-label" });
    lab.appendChild(mk("span", {}, name));
    const inp = mk("input", { type: "text", maxlength: "2000", "data-key": s._k, "data-act": "desc" });
    inp.value = s.description;
    inp.addEventListener("input", () => {
      s.description = inp.value;
      geDirty();
    });
    lab.appendChild(inp);
    li.appendChild(lab);
    const row = mk("div", { className: "btn-row gvpl-actions" });
    const all = () => true;
    row.appendChild(
      geButton(t("gvpl_up"), "up", s._k, () => {
        if (geMove(task.subtasks, s, -1, all)) geDirty();
        geRerender(s._k, "up");
      }, { "aria-label": t("gvpl_up_label").replace("{name}", name), disabled: k === 1 }),
    );
    row.appendChild(
      geButton(t("gvpl_down"), "down", s._k, () => {
        if (geMove(task.subtasks, s, 1, all)) geDirty();
        geRerender(s._k, "down");
      }, { "aria-label": t("gvpl_down_label").replace("{name}", name), disabled: k === task.subtasks.length }),
    );
    const del = geButton(ge.armed === s._k ? t("gvpl_delete_confirm") : t("gvpl_delete"), "del", s._k, () =>
      geDelete(del, s._k, () => task.subtasks.splice(task.subtasks.indexOf(s), 1), () =>
        document.querySelector(`#create-gvpl [data-key="${task._k}"][data-act="addsub"]`),
      ),
      { "aria-label": t(ge.armed === s._k ? "gvpl_delete_confirm_label" : "gvpl_delete_label").replace("{name}", name) },
    );
    row.appendChild(del);
    li.appendChild(row);
    return li;
  }

  function renderGvpl() {
    const ge = state.ge;
    if (ge && ge.readonly && ge.roKey) $("#gvpl-readonly").textContent = t(ge.roKey); // auch nach Sprachwechsel
    if (!ge || ge.readonly) return;
    renderGvplUnits();
    const unit = ge.units.find((u) => u.id === ge.sel);
    $("#gvpl-unit-h").textContent = unit ? unit.name : t("gvpl_no_unit");
    $("#gvpl-unit-path").textContent = unit && unit.path.length > 1 ? unit.path.slice(0, -1).join(" › ") : "";
    const ol = $("#gvpl-tasks");
    ol.replaceChildren();
    ge.tasks.filter((x) => unit && x.unit === unit.id).forEach((task, i) => ol.appendChild(renderTask(task, i + 1, false)));
    if (unit && !ol.children.length) ol.appendChild(mk("li", { className: "hint gvpl-empty" }, t("gvpl_none")));
    $("#gvpl-add").disabled = !unit;
    const orphans = ge.tasks.filter((x) => !ge.ids.has(x.unit));
    const ool = $("#gvpl-orphan-list");
    ool.replaceChildren();
    orphans.forEach((task, i) => ool.appendChild(renderTask(task, i + 1, true)));
    $("#gvpl-orphans").hidden = !orphans.length;
  }

  function gvplPayload() {
    const ge = state.ge;
    return {
      gvpl: {
        title: $("#gvpl-title").value,
        asOf: $("#gvpl-asof").value,
        tasks: ge.tasks.map((x) => ({
          id: x.id || undefined,
          unit: x.unit,
          description: x.description,
          subtasks: x.subtasks.map((s) => ({ id: s.id || undefined, description: s.description })),
        })),
      },
    };
  }

  function showGvplNotes(notes) {
    const ul = $("#gvpl-notes");
    ul.replaceChildren();
    for (const n of notes || []) ul.appendChild(mk("li", {}, n));
    ul.hidden = !ul.children.length;
  }

  function geLocate(task, sub) {
    // Name, unter dem die Oberflaeche eine Aufgabe zeigt: Einheit und Nummer je Einheit
    const ge = state.ge;
    const orphan = !ge.ids.has(task.unit);
    const group = ge.tasks.filter((x) => (orphan ? !ge.ids.has(x.unit) : x.unit === task.unit));
    const n = group.indexOf(task) + 1;
    const unit = ge.units.find((u) => u.id === task.unit);
    const where = orphan ? t("gvpl_orphans") : unit ? unit.name : task.unit;
    const name = sub ? t("gvpl_sub_n").replace("{n}", `${n}.${task.subtasks.indexOf(sub) + 1}`) : t("gvpl_task_n").replace("{n}", String(n));
    return { where, name, orphan, key: (sub || task)._k };
  }

  function geShowProblem(task, sub, text) {
    // Fehler zuordnen (WCAG 3.3.1): Einheit waehlen, Feld fokussieren, Meldung mit lokalem Namen
    const ge = state.ge;
    const loc = geLocate(task, sub);
    if (!loc.orphan) ge.sel = task.unit;
    renderGvpl();
    geStatus(`${loc.where}, ${loc.name}: ${text}`, "err");
    const el = document.querySelector(`#create-gvpl [data-key="${loc.key}"][data-act="desc"]`);
    if (el) el.focus();
  }

  function geCheckLocal() {
    // leere Texte schon im Browser finden; der Server meldet sonst globale Nummern
    for (const task of state.ge.tasks) {
      if (!task.description.trim()) return geShowProblem(task, null, t("gvpl_err_empty")), false;
      for (const s of task.subtasks) if (!s.description.trim()) return geShowProblem(task, s, t("gvpl_err_empty")), false;
    }
    return true;
  }

  function geServerProblem(msg) {
    // „Aufgabe 3: …“ bzw. „Teilaufgabe 3.2: …“ (globaler Index, D-90) auf die Ansicht abbilden
    const m = /^(Teilaufgabe|Aufgabe) (\d+)(?:\.(\d+))?: (.*)$/.exec(msg);
    const task = m && state.ge.tasks[Number(m[2]) - 1];
    if (!task) return false;
    const sub = m[1] === "Teilaufgabe" ? task.subtasks[Number(m[3]) - 1] : null;
    if (m[1] === "Teilaufgabe" && !sub) return false;
    geShowProblem(task, sub, m[4]);
    return true;
  }

  async function gvplSend(save) {
    const ge = state.ge;
    if (!ge || ge.readonly) return;
    if (!geCheckLocal()) return;
    const url = `/api/documents/${encodeURIComponent(ge.uuid)}/gvpl${save ? "" : "/vorschau"}`;
    geStatus("…");
    try {
      const data = await apiJson(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(gvplPayload()) });
      showGvplNotes(data.notes);
      if (!save) {
        geStatus(t("gvpl_checked").replace("{n}", String(data.task_count)), "ok");
        return;
      }
      const created = data.created && data.created[0];
      ge.dirty = false;
      $("#gvpl-doc").disabled = false;
      await loadDocs();
      if (created) {
        const sel = ge.sel;
        state.ge = null;
        loadGvplDocs();
        $("#gvpl-doc").value = created.uuid;
        await openGvpl(created.uuid, sel);
        showGvplNotes(data.notes);
      }
      geStatus(t("gvpl_saved"), "ok");
    } catch (err) {
      if (!geServerProblem(String(err.message || err))) geStatus(String(err.message || err), "err");
    }
  }

  async function goGvpl(unitId) {
    // Sprung aus der Detailansicht (Kai): Erstellen > Geschaeftsverteilungsplan, Einheit gewaehlt
    state.createMode = "gvpl"; // loadErstellen beim Tabwechsel soll nichts selbst oeffnen (Advisor W46: Race)
    activateTab("erstellen");
    setCreateMode("gvpl", false);
    if (state.ge && state.ge.dirty && state.ge.uuid !== state.current) {
      // ungespeicherte Arbeit an einem anderen Organigramm: nichts verwerfen, erst speichern lassen
      renderGvpl();
      geStatus(t("gvpl_dirty_other"), "err");
      $("#gvpl-save").focus();
      return;
    }
    if (state.ge && state.ge.dirty) {
      state.ge.sel = unitId;
      renderGvpl();
    } else {
      state.ge = null;
      $("#gvpl-doc").disabled = false;
      loadGvplDocs();
      $("#gvpl-doc").value = state.current;
      await openGvpl(state.current, unitId);
    }
    $("#gvpl-unit-h").focus();
  }

  function wireGvpl() {
    $("#create-mode-gvpl").addEventListener("click", () => setCreateMode("gvpl"));
    $("#gvpl-doc").addEventListener("change", () => openGvpl($("#gvpl-doc").value).catch((e) => geStatus(String(e.message || e), "err")));
    $("#gvpl-search").addEventListener("input", () => renderGvplUnits());
    $("#gvpl-title").addEventListener("input", () => geDirty());
    $("#gvpl-asof").addEventListener("input", () => geDirty());
    $("#gvpl-add").addEventListener("click", () => {
      const ge = state.ge;
      const task = { _k: geKey(), id: "", unit: ge.sel, description: "", subtasks: [] };
      let at = -1;
      ge.tasks.forEach((x, i) => {
        if (x.unit === ge.sel) at = i;
      });
      ge.tasks.splice(at === -1 ? ge.tasks.length : at + 1, 0, task);
      geDirty();
      geRerender(task._k, "desc");
    });
    $("#gvpl-preview").addEventListener("click", () => gvplSend(false));
    $("#gvpl-save").addEventListener("click", () => gvplSend(true));
    $("#gvpl-discard").addEventListener("click", () => {
      const ge = state.ge;
      if (!ge) return;
      $("#gvpl-doc").disabled = false;
      openGvpl(ge.uuid, ge.sel).then(() => geStatus(t("gvpl_discarded")));
    });
  }

  function wizReset() {
    const btn = $("#wiz-reset");
    const status = $("#wiz-status");
    if (!state.wiz.resetArmed) {
      state.wiz.resetArmed = true;
      btn.textContent = t("wiz_reset_confirm");
      status.className = "status";
      status.textContent = t("wiz_reset_hint");
      return;
    }
    state.wiz = wizNew();
    wizApplyArt();
    btn.textContent = t("wiz_reset");
    status.textContent = t("wiz_reset_done");
    wizShowErrors([]);
    renderWizard();
    $("#wiz-org-name").focus();
  }

  // --- Bericht (UC2) ---------------------------------------------------------------
  function wireBericht() {
    /* Auswahl ueber das aktuelle Organigramm oben (selectCurrent) */
  }

  // --- Freigabeprozess (UC7 / Welle 8) ----------------------------------------------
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
    ["#st-brand-map", "brand_map"],
    ["#st-brand-export", "brand_export"],
    ["#st-pseudo-vorlage", "pseudonym_vorlage"],
    ["#st-pseudo-klartext", "pseudonym_klartext_bis"],
    ["#st-org-art", "org_art"], // D-116
  ];

  // --- Branding-Profil (W25, D-69) ---
  // Farben kommen als /branding.css vom Server (nur gepruefte Hex-Werte); hier nur Laden,
  // Pruefen, Speichern und Anzeige. Alle Texte per textContent, nie innerHTML.
  function reloadBrandingCss() {
    const link = $("#branding-css");
    if (link) link.setAttribute("href", `/branding.css?v=${Date.now()}`);
  }

  function applyBrandShell() {
    const b = state.brand;
    const name = (b && b.profile && b.profile.app_name) || "fox_orgtool";
    const nameEl = document.querySelector(".brand-name");
    if (nameEl) nameEl.textContent = name;
    const logo = document.querySelector(".brand-logo");
    if (logo) logo.setAttribute("src", b && b.logo ? `/branding/logo?v=${Date.now()}` : "/static/logo.svg");
    const ver = $("#brand-ver") ? $("#brand-ver").textContent : "";
    document.title = ver ? `${name} ${ver}` : name;
  }

  async function loadBranding() {
    try {
      state.brand = await apiJson("/api/branding");
    } catch (e) {
      state.brand = null; // Branding optional: ohne Antwort gilt der Standard
    }
    applyBrandShell();
    renderBrandingSettings();
    updateExportLinks();
  }

  function renderBrandChecks(checks) {
    const body = $("#brand-checks-body");
    if (!body) return;
    body.replaceChildren();
    const list = checks || [];
    for (const c of list) {
      const tr = document.createElement("tr");
      if (!c.ok) tr.className = "brand-fail";
      const roleName = (r) => {
        const m = /^palette\[(\d+)\]$/.exec(r);
        if (m) return `${t("brand_palette")} ${Number(m[1]) + 1}`;
        const lab = state.brand && state.brand.roles && state.brand.roles[r];
        return lab ? lab[currentLang() === "en" ? "en" : "de"] || r : r;
      };
      const cells = [
        c.mode === "dark" ? t("theme_dunkel") : t("theme_hell"),
        `${roleName(c.fg)} / ${roleName(c.bg)}`,
        `${String(c.ratio).replace(".", currentLang() === "en" ? "." : ",")}:1 (${t("brand_need")} ${String(c.need).replace(".", currentLang() === "en" ? "." : ",")}:1)`,
        c.ok ? t("brand_ok") : t("brand_fail"),
      ];
      for (const txt of cells) {
        const td = document.createElement("td");
        td.textContent = txt;
        tr.appendChild(td);
      }
      body.appendChild(tr);
    }
    const passed = list.filter((c) => c.ok).length;
    $("#brand-checks-sum").textContent = t("brand_checks_sum").replace("{p}", String(passed)).replace("{n}", String(list.length));
    if (list.some((c) => !c.ok)) $("#brand-checks-box").open = true;
  }

  function renderBrandErrors(errors) {
    const ul = $("#brand-errors");
    ul.replaceChildren();
    for (const e of errors || []) {
      const li = document.createElement("li");
      li.textContent = e;
      ul.appendChild(li);
    }
    ul.hidden = !(errors && errors.length);
  }

  function renderBrandingSettings() {
    const b = state.brand;
    const status = $("#brand-status");
    if (!status) return;
    if (!b) {
      status.textContent = "";
      return;
    }
    status.textContent = b.active ? t("brand_active").replace("{name}", b.profile.name) : t("brand_standard");
    renderBrandChecks(b.checks);
    $("#brand-reset").hidden = !b.active;
    const dl = $("#brand-download");
    dl.setAttribute("download", b.active ? "branding-profil.json" : "branding-vorlage.json");
    try {
      const blob = new Blob([JSON.stringify(b.profile, null, 2) + "\n"], { type: "application/json" });
      if (state.brandUrl) URL.revokeObjectURL(state.brandUrl);
      state.brandUrl = URL.createObjectURL(blob);
      dl.setAttribute("href", state.brandUrl);
    } catch (e) {
      dl.removeAttribute("href");
    }
    const prev = $("#brand-logo-preview");
    prev.hidden = !b.logo;
    if (b.logo) prev.setAttribute("src", `/branding/logo?v=${Date.now()}`);
    $("#brand-logo-remove").hidden = !b.logo;
  }

  function brandMsg(text, ok) {
    const msg = $("#brand-msg");
    msg.className = "status " + (ok ? "ok" : "err");
    msg.textContent = text;
  }

  async function importBranding(file) {
    renderBrandErrors([]);
    let data;
    try {
      data = JSON.parse(await file.text());
    } catch (e) {
      renderBrandErrors([t("brand_bad_json")]);
      brandMsg(t("brand_not_saved"), false);
      return;
    }
    const json = { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) };
    try {
      const res = await apiJson("/api/branding/check", json);
      renderBrandChecks(res.checks);
      if (!res.ok) {
        renderBrandErrors(res.errors);
        brandMsg(t("brand_not_saved"), false);
        return;
      }
      await apiJson("/api/branding", { ...json, method: "PUT" });
      reloadBrandingCss();
      await loadBranding();
      brandMsg(t("brand_saved").replace("{name}", res.profile.name), true);
    } catch (err) {
      brandMsg(String(err.message || err), false);
    }
  }

  async function resetBranding() {
    try {
      await apiJson("/api/branding", { method: "DELETE" });
      reloadBrandingCss();
      renderBrandErrors([]);
      await loadBranding();
      brandMsg(t("brand_reset_done"), true);
    } catch (err) {
      brandMsg(String(err.message || err), false);
    }
  }

  async function uploadLogo(file) {
    const fd = new FormData();
    fd.append("file", file);
    try {
      await apiJson("/api/branding/logo", { method: "PUT", body: fd });
      await loadBranding();
      brandMsg(t("brand_logo_saved"), true);
    } catch (err) {
      const d = err && err.message ? err.message : String(err);
      brandMsg(d, false);
    }
  }

  async function removeLogo() {
    try {
      await apiJson("/api/branding/logo", { method: "DELETE" });
      await loadBranding();
      brandMsg(t("brand_logo_removed"), true);
    } catch (err) {
      brandMsg(String(err.message || err), false);
    }
  }

  function wireBranding() {
    const file = $("#brand-file");
    $("#brand-import").addEventListener("click", () => file.click());
    file.addEventListener("change", () => {
      if (file.files && file.files[0]) importBranding(file.files[0]);
      file.value = "";
    });
    $("#brand-reset").addEventListener("click", resetBranding);
    const logo = $("#brand-logo-file");
    $("#brand-logo").addEventListener("click", () => logo.click());
    logo.addEventListener("change", () => {
      if (logo.files && logo.files[0]) uploadLogo(logo.files[0]);
      logo.value = "";
    });
    $("#brand-logo-remove").addEventListener("click", removeLogo);
  }

  function wireEinstellungen() {
    wireBranding();
    $("#settings-form").addEventListener("submit", saveSettings);
    $("#user-add").addEventListener("click", addUser);
    $("#dienst-speichern").addEventListener("click", saveDienst);
    $("#dienst-entfernen").addEventListener("click", removeDienst);
    $("#dienst-art").addEventListener("change", dienstArtAnzeigen);
    $("#ldap-speichern").addEventListener("click", saveLdap);
    $("#zf-start").addEventListener("click", zfStart);
    $("#zf-bestaetigen").addEventListener("click", () => zfCode("/api/zwei-faktor/bestaetigen"));
    $("#zf-aus").addEventListener("click", () => zfCode("/api/zwei-faktor/aus"));
    $("#ldap-entfernen").addEventListener("click", removeLdap);
  }

  async function loadSettings() {
    const msg = $("#settings-msg");
    const isAdmin = !state.role || state.role === "admin";
    try {
      const s = await apiJson("/api/settings");
      for (const [id, key] of SETTINGS_FIELDS) {
        const el = $(id);
        if (el && s[key] !== undefined) {
          if (el.type === "checkbox") el.checked = !!s[key];
          else el.value = s[key];
        }
      }
      state.orgArt = s.org_art; // D-116: zum Vergleich beim Speichern
      applyObergrenzen(s.obergrenzen || {});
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

  // Obergrenzen des Betreibers (D-101, nur bei mehreren Behoerden): Eingabefeld begrenzen + Hinweis
  function applyObergrenzen(og) {
    const felder = [
      ["#st-max-upload-mb", "max_upload_mb", "st_og_upload"],
      ["#st-max-documents", "max_documents", "st_og_documents"],
    ];
    const teile = [];
    for (const [id, key, label] of felder) {
      const el = $(id);
      if (!el) continue;
      if (!el.dataset.maxSchema) el.dataset.maxSchema = el.max;
      const grenze = og[key];
      el.max = grenze ? String(Math.min(Number(el.dataset.maxSchema), grenze)) : el.dataset.maxSchema;
      if (grenze) teile.push(t(label).replace("{n}", String(grenze)));
    }
    const hint = $("#st-obergrenzen");
    hint.hidden = teile.length === 0;
    hint.textContent = teile.length ? `${t("st_og_hint")} ${teile.join(", ")}.` : "";
  }

  async function saveSettings(e) {
    e.preventDefault();
    const msg = $("#settings-msg");
    const body = {};
    for (const [id, key] of SETTINGS_FIELDS) {
      const el = $(id);
      body[key] = el.type === "checkbox" ? el.checked : el.type === "number" ? Number(el.value) : el.value;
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
      // D-116: andere Organisationsart = andere Ebenen; Karte des offenen Organigramms neu zeichnen
      if (body.org_art && body.org_art !== state.orgArt) {
        state.orgArt = body.org_art;
        window.__orgtool_org_art = body.org_art; // D-117: Texte, Assistent und Beispiele folgen sofort
        applyI18n();
        fillCurrentDoc();
        wizApplyArt();
        if (state.current) renderSvg().catch(() => {});
      }
      // Branding-Schalter (D-69): Karte neu einfaerben, Export-Links anpassen
      reloadBrandingCss();
      await loadBranding();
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
        renderBrandingSettings();
        labelShortcut();
        updateExportLinks(); // D-85: Hinweis zum KIRAS-Export in der neuen Sprache
        renderGvpl(); // D-91: Beschriftungen im GVPL-Editor in der neuen Sprache
        msg.textContent = t("st_saved");
      }
    } catch (err) {
      msg.className = "status err";
      msg.textContent = String(err.message || err);
    }
  }

  // Zwei-Faktor-Anmeldung fuer das eigene lokale Konto (D-104), fuer alle Rollen
  async function loadZweiFaktor() {
    const group = $("#zf-group");
    try {
      const s = await apiJson("/api/zwei-faktor");
      group.hidden = !s.moeglich;
      if (!s.moeglich) return;
      $("#zf-status").className = s.aktiv ? "status ok" : "status";
      $("#zf-status").textContent = t(s.aktiv ? "zf_an" : "zf_aus_status");
      $("#zf-einrichten").hidden = true;
      $("#zf-code-box").hidden = !s.aktiv;
      $("#zf-code").value = "";
      $("#zf-start").hidden = s.aktiv;
      $("#zf-bestaetigen").hidden = true;
      $("#zf-aus").hidden = !s.aktiv;
    } catch {
      group.hidden = true;
    }
  }

  async function zfStart() {
    try {
      const r = await apiJson("/api/zwei-faktor/start", { method: "POST" });
      $("#zf-geheimnis").textContent = r.geheimnis;
      $("#zf-uri").href = r.uri;
      $("#zf-einrichten").hidden = false;
      $("#zf-code-box").hidden = false;
      $("#zf-start").hidden = true;
      $("#zf-bestaetigen").hidden = false;
      $("#zf-status").className = "status";
      $("#zf-status").textContent = t("zf_schritt2");
      $("#zf-code").focus();
    } catch (err) {
      $("#zf-status").className = "status err";
      $("#zf-status").textContent = String(err.message || err);
    }
  }

  async function zfCode(pfad) {
    try {
      await apiJson(pfad, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code: $("#zf-code").value.replace(/\s/g, "") }),
      });
      await loadZweiFaktor();
      if (state.role === "admin") loadEinstellungen(); // Kennzeichen in der Benutzerliste
    } catch (err) {
      $("#zf-status").className = "status err";
      $("#zf-status").textContent = String(err.message || err);
    }
  }

  async function loadEinstellungen() {
    await loadSettings();
    await loadZweiFaktor();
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
        tdR.textContent = t("role_" + u.role) + (u.zwei_faktor ? ` · ${t("zf_kurz")}` : "");
        const tdA = document.createElement("td");
        if (u.zwei_faktor) {
          const reset = document.createElement("button");
          reset.type = "button";
          reset.className = "btn";
          reset.textContent = t("zf_zuruecksetzen");
          reset.addEventListener("click", async () => {
            if (!confirm(t("zf_zuruecksetzen_frage").replace("{name}", u.name))) return;
            try {
              await apiJson(`/api/users/${encodeURIComponent(u.name)}/zwei-faktor`, { method: "DELETE" });
              status.className = "status ok";
              status.textContent = t("zf_zurueckgesetzt");
              loadEinstellungen();
            } catch (err) {
              status.className = "status err";
              status.textContent = String(err.message || err);
            }
          });
          tdA.appendChild(reset);
        }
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
    await loadDienst();
    await loadLdap();
    await loadProtokoll();
  }

  // Anmeldedienst der Behoerde (D-102), nur fuer Administratoren
  const DIENST_TEXT = [
    ["#dienst-name", "name"],
    ["#dienst-issuer", "issuer"],
    ["#dienst-authorize", "authorize_url"],
    ["#dienst-token", "token_url"],
    ["#dienst-userinfo", "userinfo_url"],
    ["#dienst-client-id", "client_id"],
    ["#dienst-scopes", "scopes"],
    ["#dienst-claim-name", "claim_name"],
    ["#dienst-claim-gruppen", "claim_gruppen"],
    ["#dienst-art", "art"],
    ["#dienst-client-auth", "client_auth"],
    ["#dienst-saml-sso", "saml_sso_url"],
    ["#dienst-saml-idp", "saml_idp_entity_id"],
    ["#dienst-saml-sp", "saml_sp_entity_id"],
    ["#dienst-saml-zert", "saml_zertifikat"],
  ];
  const DIENST_ROLLEN = ["admin", "editor", "view"];

  function dienstArtAnzeigen() {
    const art = $("#dienst-art").value;
    document.querySelectorAll(".dienst-oidc").forEach((el) => { el.hidden = art !== "oidc"; });
    document.querySelectorAll(".dienst-oauth2").forEach((el) => { el.hidden = art !== "oauth2"; });
    document.querySelectorAll(".dienst-saml").forEach((el) => { el.hidden = art !== "saml"; });
    document.querySelectorAll(".dienst-client").forEach((el) => { el.hidden = art === "saml"; });
    // Rueckruf-Adresse: SAML nutzt den Assertion Consumer Service
    const rr = $("#dienst-rueckruf");
    if (rr.dataset.basis) rr.textContent = art === "saml" ? rr.dataset.basis.replace(/\/rueckruf$/, "/saml") : rr.dataset.basis;
  }

  function dienstAnzeigen(d) {
    for (const [id, key] of DIENST_TEXT) $(id).value = d[key] || "";
    $("#dienst-aktiv").checked = !!d.aktiv;
    $("#dienst-lokal-nur-admins").checked = !!d.lokal_nur_admins;
    for (const r of DIENST_ROLLEN) $(`#dienst-g-${r}`).value = ((d.rollen || {})[r] || []).join("\n");
    const secret = $("#dienst-client-secret");
    secret.value = "";
    secret.placeholder = d.client_secret && d.client_secret.configured ? t("dienst_secret_gesetzt") : "";
    $("#dienst-rueckruf").dataset.basis = d.rueckruf_url || "";
    $("#dienst-rueckruf").textContent = d.rueckruf_url || "";
    $("#dienst-abmeldung").textContent = d.abmelde_url || "";
    const hosts = $("#dienst-hosts");
    hosts.hidden = !Array.isArray(d.erlaubte_hosts);
    if (Array.isArray(d.erlaubte_hosts)) {
      hosts.textContent = d.erlaubte_hosts.length
        ? t("dienst_hosts").replace("{hosts}", d.erlaubte_hosts.join(", "))
        : t("dienst_hosts_keine");
    }
    dienstArtAnzeigen();
  }

  async function loadDienst() {
    const group = $("#dienst-group");
    try {
      dienstAnzeigen(await apiJson("/api/anmeldedienst"));
      group.hidden = false;
    } catch {
      group.hidden = true;
    }
  }

  async function saveDienst() {
    const status = $("#dienst-status");
    const body = { aktiv: $("#dienst-aktiv").checked, lokal_nur_admins: $("#dienst-lokal-nur-admins").checked, rollen: {} };
    for (const [id, key] of DIENST_TEXT) body[key] = $(id).value.trim();
    for (const r of DIENST_ROLLEN) {
      body.rollen[r] = $(`#dienst-g-${r}`).value.split("\n").map((g) => g.trim()).filter(Boolean);
    }
    const secret = $("#dienst-client-secret").value;
    if (secret) body.client_secret = secret; // leer: bisheriges Secret bleibt
    try {
      dienstAnzeigen(await apiJson("/api/anmeldedienst", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      }));
      status.className = "status ok";
      status.textContent = t("st_saved");
    } catch (err) {
      status.className = "status err";
      status.textContent = String(err.message || err);
    }
  }

  // Verzeichnisdienst AD/LDAP (D-103), nur fuer Administratoren
  const LDAP_TEXT = [
    ["#ldap-url", "url"],
    ["#ldap-bind-dn", "bind_dn"],
    ["#ldap-basis", "basis_dn"],
    ["#ldap-filter", "filter"],
    ["#ldap-attr-name", "attr_name"],
    ["#ldap-attr-gruppen", "attr_gruppen"],
  ];

  function ldapAnzeigen(d) {
    for (const [id, key] of LDAP_TEXT) $(id).value = d[key] || "";
    $("#ldap-aktiv").checked = !!d.aktiv;
    $("#ldap-starttls").checked = !!d.starttls;
    for (const r of DIENST_ROLLEN) $(`#ldap-g-${r}`).value = ((d.rollen || {})[r] || []).join("\n");
    const pw = $("#ldap-bind-pw");
    pw.value = "";
    pw.placeholder = d.bind_passwort && d.bind_passwort.configured ? t("dienst_secret_gesetzt") : "";
    const hosts = $("#ldap-hosts");
    hosts.hidden = !Array.isArray(d.erlaubte_hosts);
    if (Array.isArray(d.erlaubte_hosts)) {
      hosts.textContent = d.erlaubte_hosts.length
        ? t("dienst_hosts").replace("{hosts}", d.erlaubte_hosts.join(", "))
        : t("dienst_hosts_keine");
    }
  }

  async function loadLdap() {
    const group = $("#ldap-group");
    try {
      ldapAnzeigen(await apiJson("/api/verzeichnis"));
      group.hidden = false;
    } catch {
      group.hidden = true;
    }
  }

  async function saveLdap() {
    const status = $("#ldap-status");
    const body = { aktiv: $("#ldap-aktiv").checked, starttls: $("#ldap-starttls").checked, rollen: {} };
    for (const [id, key] of LDAP_TEXT) body[key] = $(id).value.trim();
    for (const r of DIENST_ROLLEN) {
      body.rollen[r] = $(`#ldap-g-${r}`).value.split("\n").map((g) => g.trim()).filter(Boolean);
    }
    const pw = $("#ldap-bind-pw").value;
    if (pw) body.bind_passwort = pw; // leer: bisheriges Passwort bleibt
    try {
      ldapAnzeigen(await apiJson("/api/verzeichnis", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      }));
      status.className = "status ok";
      status.textContent = t("st_saved");
    } catch (err) {
      status.className = "status err";
      status.textContent = String(err.message || err);
    }
  }

  async function removeLdap() {
    const status = $("#ldap-status");
    if (!confirm(t("ldap_entfernen_frage"))) return;
    try {
      ldapAnzeigen(await apiJson("/api/verzeichnis", { method: "DELETE" }));
      status.className = "status ok";
      status.textContent = t("dienst_entfernt");
    } catch (err) {
      status.className = "status err";
      status.textContent = String(err.message || err);
    }
  }

  async function removeDienst() {
    const status = $("#dienst-status");
    if (!confirm(t("dienst_entfernen_frage"))) return;
    try {
      dienstAnzeigen(await apiJson("/api/anmeldedienst", { method: "DELETE" }));
      status.className = "status ok";
      status.textContent = t("dienst_entfernt");
    } catch (err) {
      status.className = "status err";
      status.textContent = String(err.message || err);
    }
  }

  // Nutzungsprotokoll des eigenen Mandanten (D-100), nur fuer Administratoren
  async function loadProtokoll() {
    const group = $("#protokoll-group");
    const status = $("#protokoll-status");
    const body = $("#protokoll-body");
    body.replaceChildren();
    try {
      const r = await apiJson("/api/protokoll");
      group.hidden = false;
      status.className = r.unversehrt ? "status ok" : "status err";
      status.textContent = t(r.unversehrt ? "protokoll_unversehrt" : "protokoll_gebrochen").replace(
        "{n}",
        String(r.aufbewahrung_tage),
      );
      for (const e of (r.eintraege || []).slice(0, 20)) {
        const tr = document.createElement("tr");
        const tdZ = document.createElement("td");
        tdZ.textContent = String(e.zeit || "").replace("T", " ").replace("Z", "");
        const tdB = document.createElement("td");
        tdB.textContent = e.benutzer || "";
        const tdA = document.createElement("td");
        tdA.textContent = e.aktion === "aenderung" ? `${e.methode} ${e.pfad}` : t("prot_" + e.aktion);
        tr.append(tdZ, tdB, tdA);
        body.appendChild(tr);
      }
    } catch {
      group.hidden = true; // kein Admin oder Anmeldung aus: nichts anzeigen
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

  // D-74: geltende Regel aus den Einstellungen zeigen (Beispiel-Pseudonym + Klartext-Ebene)
  async function renderPseudoRule() {
    const el = $("#pseudo-rule");
    if (!el) return;
    let s;
    try {
      s = await apiJson("/api/settings");
    } catch (e) {
      el.textContent = "";
      return;
    }
    const tpl = String(s.pseudonym_vorlage || "Person {n}");
    const sample = [1, 2].map((n) => `„${tpl.replace("{n}", String(n))}“`).join(", ");
    const level = t("pk_" + (s.pseudonym_klartext_bis || "keine"));
    el.textContent = t("pseudo_rule").replace("{sample}", sample).replace("{level}", level);
  }

  function loadPseudo() {
    const d = state.docs.find((x) => x.uuid === state.current);
    $("#pseudo-current").textContent = d ? docLabel(d) : t("no_doc");
    renderPseudoRule();
    updatePseudoLinks();
  }

  function updatePseudoLinks() {
    const uuid = state.current;
    const base = uuid ? `/api/documents/${encodeURIComponent(uuid)}` : "";
    for (const [id, path] of [
      ["pseudo-file", "/file?"],
      ["pseudo-svg", "/svg?"],
      ["pseudo-pdf", "/pdf?"],
      ["pseudo-wiki", "/export?format=wiki&"],
      ["pseudo-md", "/export?format=md&"],
    ]) {
      const a = $("#" + id);
      if (a) {
        if (base) a.setAttribute("href", `${base}${path}pseudo=1`);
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
    wireEditorPreview();
  }

  // --- D-123: Vorschau im Editor ----------------------------------------------------
  // Automatisch nach einer Sekunde Tipp-Pause; ab PREVIEW_AUTO_MAX nur per Knopf. Bei Fehlern
  // bleibt die letzte gueltige Vorschau ausgegraut stehen. Aenderungen gegenueber dem in den
  // Editor geladenen Stand werden markiert (Versionsvergleich, D-14).
  const PREVIEW_DELAY_MS = 1000;
  const PREVIEW_AUTO_MAX = 500 * 1024;
  const PREVIEW_LAYOUTS = ["tree", "indented", "sunburst", "radial", "treemap"];
  let previewTimer = null;
  let previewSeq = 0;

  function wireEditorPreview() {
    const lay = $("#editor-pv-layout");
    const sch = $("#editor-pv-scheme");
    for (const o of $("#layout-select").options) {
      if (PREVIEW_LAYOUTS.includes(o.value)) lay.appendChild(o.cloneNode(true));
    }
    for (const o of $("#scheme-select").options) sch.appendChild(o.cloneNode(true));
    const run = () => runEditorPreview().catch((e) => setPreviewStatus(String((e && e.message) || e), true));
    $("#editor").addEventListener("input", schedulePreview);
    for (const id of ["#editor-pv-layout", "#editor-pv-scheme", "#editor-pv-diff"]) $(id).addEventListener("change", run);
    $("#editor-pv-refresh").addEventListener("click", run);
  }

  function previewTooBig() {
    return new TextEncoder().encode($("#editor").value).length > PREVIEW_AUTO_MAX;
  }

  function schedulePreview() {
    window.clearTimeout(previewTimer);
    if (previewTooBig()) {
      $("#editor-pv-svg").classList.add("stale");
      setPreviewStatus(t("editor_pv_manual"));
      return;
    }
    previewTimer = window.setTimeout(() => {
      runEditorPreview().catch((e) => setPreviewStatus(String((e && e.message) || e), true));
    }, PREVIEW_DELAY_MS);
  }

  function setPreviewStatus(msg, isErr) {
    const s = $("#editor-pv-status");
    s.className = isErr ? "status err" : "status";
    s.textContent = msg;
  }

  function previewDefaults() {
    const lay = $("#editor-pv-layout");
    lay.value = PREVIEW_LAYOUTS.includes(state.layout) ? state.layout : "tree";
    $("#editor-pv-scheme").value = state.scheme || "aus";
  }

  async function runEditorPreview() {
    window.clearTimeout(previewTimer);
    const seq = ++previewSeq;
    const box = $("#editor-pv-svg");
    if (!$("#editor").value.trim()) {
      box.replaceChildren();
      $("#editor-pv-removed").replaceChildren();
      setPreviewStatus("");
      return;
    }
    setPreviewStatus("…");
    const compare = $("#editor-pv-diff").checked && state.editorDoc ? state.editorDoc : "";
    const res = await apiJson("/api/preview", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...editorPayload(), layout: $("#editor-pv-layout").value, scheme: $("#editor-pv-scheme").value, compare }),
    });
    if (seq !== previewSeq) return; // eine neuere Anfrage ist unterwegs
    if (!res.ok) {
      box.classList.add("stale");
      const e = (res.errors || [])[0] || { line: 0, message: "" };
      setPreviewStatus(e.line ? t("editor_pv_stale_line").replace("{line}", String(e.line)).replace("{msg}", e.message) : t("editor_pv_stale").replace("{msg}", e.message), true);
      return;
    }
    // DOMParser statt innerHTML (CodeQL js/xss-through-dom): SVG wird inert geparst
    const parsed = new DOMParser().parseFromString(String(res.svg).trim(), "image/svg+xml");
    const svg = document.importNode(parsed.documentElement, true);
    svg.setAttribute("data-theme", document.documentElement.getAttribute("data-theme") || "auto");
    svg.setAttribute("aria-hidden", "true"); // Inhalt steht als Text in Status und Liste
    box.replaceChildren(svg);
    box.classList.remove("stale");
    renderPreviewChanges(res);
  }

  function renderPreviewChanges(res) {
    const parts = [t("editor_pv_units").replace("{units}", String(res.unit_count)), t("editor_pv_findings").replace("{count}", String(res.finding_count))];
    const removed = $("#editor-pv-removed");
    removed.replaceChildren();
    if (res.changes) {
      const k = res.changes.by_kind || {};
      const changed = (k.umbenannt || 0) + (k.typ_geaendert || 0) + (k.posten_geaendert || 0);
      parts.push(
        t("editor_pv_changes")
          .replace("{neu}", String(k.neu || 0))
          .replace("{verschoben}", String(k.verschoben || 0))
          .replace("{geaendert}", String(changed))
          .replace("{entfernt}", String(k.entfernt || 0)),
      );
      for (const name of res.changes.entfernt || []) {
        const li = document.createElement("li");
        li.className = "chip mark-entfernt";
        li.textContent = t("editor_pv_removed_item").replace("{name}", name);
        removed.appendChild(li);
      }
    }
    setPreviewStatus(parts.join(" · "));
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
    previewDefaults();
    if (!previewTooBig()) runEditorPreview().catch(() => {});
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

  function renderEditorErrors(errors, warnings) {
    const ul = $("#editor-errors");
    ul.replaceChildren();
    for (const msg of warnings || []) {
      // D-75: Datei gueltig, aber eine Angabe wurde korrigiert (z. B. unbekannte ID in der Matrix)
      const li = document.createElement("li");
      li.className = "warn";
      li.textContent = t("editor_warn").replace("{msg}", msg);
      ul.appendChild(li);
    }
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
    renderEditorErrors(res.errors, res.warnings);
    if (res.ok) {
      const warn = (res.warnings || []).length ? " · " + t("editor_warn_count").replace("{count}", String(res.warnings.length)) : "";
      setEditorStatus(t("editor_ok").replace("{format}", res.format).replace("{units}", String(res.unit_count)).replace("{posts}", String(res.position_count)) + warn);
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
      schedulePreview();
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
    const meta = state.docs.find((d) => d.uuid === uuid);
    const sub = $("#bericht-sub");
    if (sub) sub.textContent = meta ? `${meta.title || meta.filename} · ${t("col_version")} ${meta.version || "—"}` : "";
    renderMetrics(uuid, rep.metrics);
    state.berichtFilter = state.berichtFilter || "alle";
    const findings = rep.findings || [];
    const bySev = { warnung: findings.filter((f) => f.severity === "warnung"), hinweis: findings.filter((f) => f.severity !== "warnung") };
    $("#bericht-count").textContent = String(rep.finding_count);
    const filter = $("#bericht-filter");
    filter.replaceChildren();
    for (const [key, label] of [
      ["alle", t("filter_alle")],
      ["warnung", `${t("sev_group_warnung")} ${bySev.warnung.length}`],
      ["hinweis", `${t("sev_group_hinweis")} ${bySev.hinweis.length}`],
    ]) {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "seg-chip";
      b.dataset.filter = key;
      b.textContent = label;
      b.setAttribute("aria-pressed", state.berichtFilter === key ? "true" : "false");
      b.addEventListener("click", () => {
        state.berichtFilter = key;
        renderBerichtData(uuid, rep);
      });
      filter.appendChild(b);
    }
    const body = $("#bericht-body");
    body.replaceChildren();
    $("#bericht-empty").hidden = rep.finding_count > 0;
    for (const sev of ["warnung", "hinweis"]) {
      const list = bySev[sev];
      if (!list.length || (state.berichtFilter !== "alle" && state.berichtFilter !== sev)) continue;
      const group = document.createElement("div");
      group.className = "finding-group";
      group.dataset.sev = sev;
      const h = document.createElement("h3");
      const dot = document.createElement("span");
      dot.className = "sev-dot " + sev;
      dot.setAttribute("aria-hidden", "true");
      const title = document.createElement("span");
      title.textContent = t("sev_group_" + sev);
      const count = document.createElement("span");
      count.className = "count";
      count.textContent = String(list.length);
      h.append(dot, title, count);
      const ul = document.createElement("ul");
      ul.className = "finding-list";
      for (const f of list) {
        const li = document.createElement("li");
        li.className = "finding";
        if (f.unit_code) {
          const code = document.createElement("span");
          code.className = "code-chip";
          code.textContent = f.unit_code;
          li.appendChild(code);
        }
        const text = document.createElement("div");
        text.className = "finding-text";
        const unit = document.createElement("strong");
        unit.textContent = f.unit_name;
        const detail = document.createElement("span");
        detail.textContent = `${t("kind_" + f.kind) || f.kind}: ${f.detail}`;
        text.append(unit, detail);
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn ghost";
        btn.textContent = t("action_show_map");
        btn.setAttribute("aria-label", `${t("action_show_map_sr")} ${f.unit_name}`);
        btn.addEventListener("click", () => {
          activateTab("organigramm");
          viewDoc(uuid)
            .then(() => selectUnit(f.unit_id))
            .catch(() => {});
        });
        li.append(text);
        if (f.unit_id) li.append(btn); // Meldungen ohne Einheit (z. B. Matrix-Angabe) haben kein Kartenziel
        ul.appendChild(li);
      }
      group.append(h, ul);
      body.appendChild(group);
    }
  }

  // --- Boot ----------------------------------------------------------------------
  let booted = false;

  async function boot() {
    if (booted) return; // idempotent: doppeltes DOMContentLoaded darf Listener nicht doppelt anhaengen
    booted = true;
    // W65/D-112: Seite aus dem Browser-Cache passt nicht zum neuen Skript (Update) -> Hinweis statt Absturz
    if (!document.querySelector('meta[name="orgtool-seite"]')) {
      const status = $("#upload-status");
      if (status) {
        status.className = "status err";
        status.setAttribute("role", "alert");
        status.textContent = t("seite_veraltet");
      }
      return;
    }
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
      window.__orgtool_org_art = meta.org_art || "verwaltung"; // D-117: Texte je Organisationsart (i18n.js)
      $("#brand-ver").textContent = `v${meta.version}`;
      document.title = `fox_orgtool v${meta.version}`; // mit Profil: applyBrandShell setzt den Namen
      state.role = meta.role || null; // UC7: Rolle aus der Auth-Middleware (null = Auth aus)
      state.examples = String(meta.examples || "")
        .split(",")
        .filter(Boolean);
      state.user = meta.user || null;
      // D-113: Mandantenbetrieb - eigenen Mandanten unter "Abmelden" zeigen
      if (meta.mandant) {
        $("#mandant-kennung").textContent = String(meta.mandant);
        $("#mandant-anzeige").hidden = false;
      }
    } catch (e) {
      /* Meta optional */
    }
    initTheme();
    applyI18n();
    loadBranding(); // Profil-Name, Logo, Export-Option (ohne Warten; Standard bis zur Antwort)
    $("#theme-toggle").addEventListener("click", toggleTheme);
    $("#btn-logout").addEventListener("click", async () => {
      let ziel = "/login";
      try {
        const d = await apiJson("/api/logout", { method: "POST" });
        // D-110: ueber den Anmeldedienst angemeldet -> dort ebenfalls abmelden (kehrt zu /login zurueck)
        if (d && typeof d.weiter === "string" && d.weiter.startsWith("https://")) ziel = d.weiter;
      } catch (e) { /* auch ohne Session abmelden */ }
      window.location.href = ziel;
    });
    wireDropzone();
    wireShell();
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
    $("#docbar-clear").addEventListener("click", clearSelection);
    for (const name of ["bund", "kommune", "unternehmen", "vhs"]) {
      const b = $("#example-" + name);
      if (b) b.addEventListener("click", () => loadExample(name));
    }
    fillCurrentDoc();
    const start = startDoc();
    const startTab = tabFromHash();
    if (start) {
      viewDoc(start)
        .then(() => {
          if (startTab) activateTab(startTab);
        })
        .catch(() => {});
    } else if (startTab) activateTab(startTab);
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
