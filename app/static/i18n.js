/* exported I18N, LANGS, currentLang, t, applyI18n */
/* i18n: de (Default) + en. Umschalten ueber ?lang=en oder localStorage "orgtool-lang". */
const LANGS = ["de", "en"];
const I18N = {
  de: {
    skip: "Zum Inhalt springen",
    tagline: "Organigramme aus JSON/TTL publizieren: SVG, PDF, Berichte",
    tab_organigramm: "Organigramm",
    tab_bericht: "Bericht",
    tab_vergleich: "Versionsvergleich",
    tab_pseudo: "Pseudonymisieren",
    tab_einstellungen: "Einstellungen",
    tip_w2: "kommt in Welle 2 (Datenqualität)",
    tip_w3: "kommt in Welle 3 (Versionsvergleich)",
    tip_w6: "kommt in Welle 6 (PDF/A & Pseudonymisierung)",
    tip_w8: "kommt in Welle 8 (Benutzer & Freigabe)",
    h_organigramm: "Organigramm",
    drop_text: "Dateien hierher ziehen oder klicken zum Auswählen",
    upload: "Hochladen",
    drop_hint: "Akzeptiert werden JSON-Exporte und TTL/RDF-Dateien (auch mehrere auf einmal, Drag & Drop möglich).",
    h_history: "Hochgeladene Organigramme",
    col_titel: "Titel",
    col_version: "Version",
    col_format: "Format",
    col_einheiten: "Einheiten",
    col_posten: "Posten",
    col_hochgeladen: "Hochgeladen",
    col_expiry: "Löschung am",
    history_note: "Die letzten 5 Einträge werden angezeigt, der Rest per Scroll. Älteste Einträge werden automatisch gelöscht.",
    history_note_full: "Letzte 5 Einträge sichtbar, Rest per Scroll · max. {max} Organigramme · Auto-Löschung nach {days} Tagen",
    col_aktionen: "Aktionen",
    history_empty: "Noch keine Organigramme hochgeladen.",
    layout: "Layout",
    layout_tree: "Baum",
    layout_indented: "Indented Tree",
    layout_sunburst: "Sunburst",
    layout_radial: "Radial",
    scheme: "Farbschema",
    scheme_aus: "Aus (Dokumentfarben)",
    scheme_ebenen: "Ebenen",
    scheme_zweige: "Zweige",
    search_label: "Suche in Einheiten, Rollen, Zwecken",
    search_ph: "Suche in Einheiten, Rollen, Zwecken",
    viewer_hint: "Einheit in der Karte anklicken oder mit Tab fokussieren und Eingabe drücken.",
    export_svg: "SVG",
    export_pdf: "PDF",
    detail_empty: "Keine Einheit ausgewählt",
    detail_hint: "Klicken Sie auf eine Einheit in der Karte.",
    footer_note: "Internes Werkzeug · Daten bleiben lokal im Daten-Volume",
    action_view: "Anzeigen",
    action_delete: "Löschen",
    upload_ok: "Hochgeladen: {n} Datei(en).",
    upload_err: "Fehler bei {file}: {err}",
    detail_name: "Name",
    detail_type: "Typ",
    detail_alt: "Kurzname",
    detail_purpose: "Zweck",
    detail_roles: "Posten",
    detail_address: "Adresse",
    detail_contact: "Kontakt",
    detail_parent: "Übergeordnete Einheit",
    detail_children: "Untergeordnete Einheiten",
    detail_none: "—",
    search_hits: "{n} Treffer",
    zoom_label: "Zoom",
    confirm_delete: "Organigramm wirklich löschen?",
    h_bericht: "Bericht (Konsistenz-Report)",
    bericht_hint: "Prüfung pro Organigramm: Referat ohne Leitung, doppelte Leitungsrollen, N.N.-Markierungen, fehlende Elterndaten.",
    bericht_doc: "Organigramm",
    bericht_empty: "Keine Befunde — das Organigramm ist konsistent.",
    bericht_findings: "Befunde",
    col_schwere: "Schwere",
    col_pruefung: "Prüfung",
    col_einheit: "Einheit",
    col_detail: "Detail",
    sev_warnung: "Warnung",
    sev_hinweis: "Hinweis",
    kind_referat_ohne_leitung: "Referat ohne Leitung",
    kind_doppelte_leitung: "Doppelte Leitungsrolle",
    kind_nn_markierung: "N.N.-Markierung",
    kind_fehlende_eltern: "Fehlende Elterndaten",
    kind_einheit_ohne_posten: "Einheit ohne Posten",
    action_show_map: "Im Organigramm anzeigen",
  },
  en: {
    skip: "Skip to content",
    tagline: "Publish org charts from JSON/TTL: SVG, PDF, reports",
    tab_organigramm: "Org chart",
    tab_bericht: "Report",
    tab_vergleich: "Version compare",
    tab_pseudo: "Pseudonymize",
    tab_einstellungen: "Settings",
    tip_w2: "coming in wave 2 (data quality)",
    tip_w3: "coming in wave 3 (version compare)",
    tip_w6: "coming in wave 6 (PDF/A & pseudonymization)",
    tip_w8: "coming in wave 8 (users & approval)",
    h_organigramm: "Org chart",
    drop_text: "Drag files here or click to select",
    upload: "Upload",
    drop_hint: "JSON exports and TTL/RDF files are accepted (multiple at once, drag & drop supported).",
    h_history: "Uploaded org charts",
    col_titel: "Title",
    col_version: "Version",
    col_format: "Format",
    col_einheiten: "Units",
    col_posten: "Positions",
    col_hochgeladen: "Uploaded",
    col_expiry: "Auto-delete on",
    history_note: "The last 5 entries are shown, the rest via scroll. Oldest entries are deleted automatically.",
    history_note_full: "Last 5 entries visible, rest via scroll · max. {max} org charts · auto-delete after {days} days",
    col_aktionen: "Actions",
    history_empty: "No org charts uploaded yet.",
    layout: "Layout",
    layout_tree: "Tree",
    layout_indented: "Indented tree",
    layout_sunburst: "Sunburst",
    layout_radial: "Radial tree",
    scheme: "Color scheme",
    scheme_aus: "Off (document colors)",
    scheme_ebenen: "By level",
    scheme_zweige: "By branch",
    search_label: "Search units, roles, purposes",
    search_ph: "Search units, roles, purposes",
    viewer_hint: "Click a unit in the map or focus it with Tab and press Enter.",
    export_svg: "SVG",
    export_pdf: "PDF",
    detail_empty: "No unit selected",
    detail_hint: "Click a unit in the map.",
    footer_note: "Internal tool · data stays local in the data volume",
    action_view: "View",
    action_delete: "Delete",
    upload_ok: "Uploaded: {n} file(s).",
    upload_err: "Error for {file}: {err}",
    detail_name: "Name",
    detail_type: "Type",
    detail_alt: "Short name",
    detail_purpose: "Purpose",
    detail_roles: "Positions",
    detail_address: "Address",
    detail_contact: "Contact",
    detail_parent: "Parent unit",
    detail_children: "Subordinate units",
    detail_none: "—",
    search_hits: "{n} matches",
    zoom_label: "Zoom",
    confirm_delete: "Really delete this org chart?",
    h_bericht: "Bericht (Konsistenz-Report)",
    bericht_hint: "Checks per org chart: unit of type Referat without a leadership role, duplicate leadership roles, N.N. markers, missing parent data.",
    bericht_doc: "Org chart",
    bericht_empty: "No findings — the org chart is consistent.",
    bericht_findings: "findings",
    col_schwere: "Severity",
    col_pruefung: "Check",
    col_einheit: "Unit",
    col_detail: "Detail",
    sev_warnung: "Warning",
    sev_hinweis: "Note",
    kind_referat_ohne_leitung: "Referat without leadership",
    kind_doppelte_leitung: "Duplicate leadership role",
    kind_nn_markierung: "N.N. marker",
    kind_fehlende_eltern: "Missing parent data",
    kind_einheit_ohne_posten: "Unit without positions",
    action_show_map: "Show in org chart",
  },
};

function currentLang() {
  const q = new URLSearchParams(window.location.search).get("lang");
  let stored = null;
  try {
    stored = window.localStorage.getItem("orgtool-lang");
  } catch (e) {
    /* Storage blockiert - nur Query-Parameter zaehlt */
  }
  const lang = q || stored || "de";
  return LANGS.includes(lang) ? lang : "de";
}

function t(key) {
  const lang = currentLang();
  return (I18N[lang] && I18N[lang][key]) || I18N.de[key] || key;
}

// codeql[js/unused-local-variable]: applyI18n wird von app.js als klassisches Script im globalen Scope aufgerufen
function applyI18n() {
  const lang = currentLang();
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = t(el.getAttribute("data-i18n"));
  });
  document.querySelectorAll("[data-i18n-ph]").forEach((el) => {
    el.setAttribute("placeholder", t(el.getAttribute("data-i18n-ph")));
  });
  document.querySelectorAll("[data-i18n-title]").forEach((el) => {
    el.setAttribute("title", t(el.getAttribute("data-i18n-title")));
  });
}
