"use strict";

// Einmal-Link fuer den ersten Administrator (D-100). Der Schluessel steht im Fragment (#...),
// geht also nie in Server- oder Proxy-Logs; er wird sofort aus der Adresszeile entfernt.
(function () {
  const qp = new URLSearchParams(location.search).get("lang");
  let lang = qp || localStorage.getItem("orgtool-lang") || (navigator.language || "de").slice(0, 2);
  if (!I18N[lang]) lang = "de";
  const tr = (k) => I18N[lang][k] || I18N.de[k] || k;
  document.documentElement.lang = lang;
  document.title = tr("einrichten_title");
  document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = tr(el.dataset.i18n); });
  const token = location.hash.slice(1);
  if (token) history.replaceState(null, "", location.pathname + location.search);
  const form = document.getElementById("einrichten-form");
  const msg = document.getElementById("einrichten-msg");
  const show = (key, ok) => {
    msg.textContent = tr(key);
    msg.className = "status " + (ok ? "ok" : "err");
  };
  if (!token) show("einrichten_kein_link", false);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const p1 = document.getElementById("einrichten-pass").value;
    const p2 = document.getElementById("einrichten-pass2").value;
    if (!token) return show("einrichten_kein_link", false);
    if (p1.length < 12) return show("einrichten_kurz", false);
    if (p1 !== p2) return show("einrichten_ungleich", false);
    const r = await fetch("/api/einrichten", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token: token, password: p1 })
    });
    if (r.ok) {
      form.querySelectorAll("input, button").forEach((el) => { el.disabled = true; });
      show("einrichten_ok", true);
      setTimeout(() => { location.href = "/login"; }, 1500);
    } else {
      show(r.status === 429 ? "login_locked" : r.status === 400 ? "einrichten_kurz" : "einrichten_ungueltig", false);
    }
  });
})();
