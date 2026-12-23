"use strict";

// Ausgelagert aus login.html (CSP ohne 'unsafe-inline' fuer Skripte).
(function () {
  const qp = new URLSearchParams(location.search).get("lang");
  let lang = qp || localStorage.getItem("orgtool-lang") || (navigator.language || "de").slice(0, 2);
  if (!I18N[lang]) lang = "de";
  const tr = (k) => I18N[lang][k] || I18N.de[k] || k;
  document.documentElement.lang = lang;
  document.title = tr("login_title");
  document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = tr(el.dataset.i18n); });
  document.querySelectorAll("[data-i18n-ph]").forEach((el) => { el.placeholder = tr(el.dataset.i18nPh); });
  // W65/D-112: alte Anmeldeseite aus dem Browser-Cache (Update) -> Hinweis statt stiller Absturz beim Anmelden
  if (!document.querySelector('meta[name="orgtool-seite"]')) {
    document.getElementById("login-err").textContent = tr("seite_veraltet");
  }
  // Anmeldedienst der Behoerde (D-102): Knopf nur, wenn eingerichtet; Fehler aus dem Rueckruf anzeigen
  const fehler = new URLSearchParams(location.search).get("fehler");
  if (fehler) {
    const key = "login_dienst_" + fehler;
    document.getElementById("login-err").textContent = I18N.de[key] ? tr(key) : tr("login_dienst_dienst");
  }
  fetch("/api/anmeldedienst/oeffentlich")
    .then((r) => (r.ok ? r.json() : null))
    .then((d) => {
      if (!d || !d.aktiv) return;
      document.getElementById("login-dienst-link").textContent = tr("login_dienst_btn").replace("{name}", d.name);
      document.getElementById("login-dienst").hidden = false;
    })
    .catch(() => {});
  document.getElementById("login-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const err = document.getElementById("login-err");
    err.textContent = "";
    const r = await fetch("/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: document.getElementById("login-user").value,
        password: document.getElementById("login-pass").value,
        code: (document.getElementById("login-code") || { value: "" }).value
      })
    });
    if (r.ok) {
      location.href = "/";
      return;
    }
    // Zwei-Faktor (D-104): Passwort stimmt, jetzt den Code abfragen
    const d = await r.json().catch(() => ({}));
    if (d.code === "zweiter_faktor" || d.code === "zweiter_faktor_falsch") {
      const box = document.getElementById("login-code-box");
      const feld = document.getElementById("login-code");
      if (!box || !feld) {
        err.textContent = tr("seite_veraltet");
        return;
      }
      box.hidden = false;
      feld.required = true;
      feld.value = "";
      feld.focus();
      err.textContent = tr(d.code === "zweiter_faktor" ? "login_code_noetig" : "login_code_falsch");
      return;
    }
    err.textContent = tr(r.status === 429 ? "login_locked" : r.status === 403 ? "login_nur_dienst" : "login_fail");
  });
})();
