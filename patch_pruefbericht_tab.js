
// ── Prüfbericht / Datenqualität (seit 03.12.2026) ─────────────────────────────
// Daten: pruefbericht.json (erzeugt von pruefung/pruefbericht.py, läuft am Ende von generate_json.py).
// Nur String-Konkatenation, keine Template-Literals; Sonderzeichen als HTML-Entities.
var PB = null, _pbRendered = false;

function pbEsc(s) { return s == null ? "" : String(s).replace(/[&<>"']/g, function(c) { return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]; }); }
function pbZahl(v) { return v == null ? "&ndash;" : Number(v).toLocaleString("de-DE", {maximumFractionDigits: 0}); }
function pbEuro(v) { return v == null ? "&ndash;" : Number(v).toLocaleString("de-DE", {minimumFractionDigits: 0, maximumFractionDigits: 2}) + " &euro;"; }
function pbDatum(s) { return s ? String(s).slice(0, 10).split("-").reverse().join(".") : ""; }

function pbLaden(cb) {
  if (PB) { cb(PB); return; }
  fetch("pruefbericht.json?v=" + new Date().toISOString().slice(0, 10))
    .then(function(r) { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(function(d) { PB = d; cb(d); })
    .catch(function(e) { cb(null, e); });
}

function pbOeffnen() {
  var t = document.querySelector('#tabbar .tab[data-tab="pruefbericht"]');
  if (t) t.click();
  var m = document.querySelector('.mobile-tab-item[data-tab="pruefbericht"]');
  if (m) {
    document.querySelectorAll(".mobile-tab-item").forEach(function(i) { i.classList.remove("active"); });
    m.classList.add("active");
    var l = document.getElementById("mobile-nav-label");
    if (l) l.textContent = m.textContent;
  }
  var el = document.getElementById("tab-pruefbericht");
  if (el) el.scrollIntoView({behavior: "smooth", block: "start"});
}

// Hinweis im Kopf des Dashboards
(function() {
  pbLaden(function(d) {
    var b = document.getElementById("pb-siegel");
    if (!b || !d) return;
    var ok = d.status === "bestanden";
    b.className = "inline-flex items-center gap-2 mt-2 text-xs px-3 py-1 rounded-full border cursor-pointer transition-colors " +
      (ok ? "border-emerald-600/60 bg-emerald-950/40 text-emerald-300 hover:bg-emerald-900/50"
          : "border-amber-500/60 bg-amber-950/40 text-amber-300 hover:bg-amber-900/50");
    b.innerHTML = (ok ? "&#10003;" : "&#9888;") + "&ensp;Datenbasis gepr&uuml;ft am " + pbDatum(d.stand) +
      " &middot; " + d.bestanden + " von " + d.anzahl_pruefungen + " Pr&uuml;fungen bestanden" +
      " &middot; <span class=\"underline\">Pr&uuml;fbericht</span>";
    b.classList.remove("hidden");
  });
})();

var PB_ART = {
  "automatisch": ["automatisch", "bg-sky-950 text-sky-300"],
  "zweitlesung": ["zweites Leseverfahren", "bg-violet-950 text-violet-300"],
  "manuell": ["von Hand", "bg-slate-700 text-slate-300"]
};

function pbPruefungKarte(p) {
  var art = PB_ART[p.art] || [p.art, "bg-slate-700 text-slate-300"];
  var h = '<div class="card p-4">' +
    '<div class="flex items-start gap-3">' +
      '<div class="text-lg leading-none mt-0.5 ' + (p.bestanden ? "text-emerald-400" : "text-rose-400") + '">' + (p.bestanden ? "&#10003;" : "&#10007;") + "</div>" +
      '<div class="flex-1 min-w-0">' +
        '<div class="flex flex-wrap items-center gap-2"><span class="font-semibold text-slate-100">' + pbEsc(p.titel) + "</span>" +
          '<span class="tag ' + art[1] + '">' + art[0] + "</span>" +
          '<span class="note">Stand ' + pbDatum(p.stand) + "</span></div>" +
        '<div class="text-sm text-slate-400 mt-1">' + pbEsc(p.frage) + "</div>" +
        '<div class="text-sm mt-2 ' + (p.bestanden ? "text-emerald-200" : "text-rose-200") + '">' + pbEsc(p.ergebnis) + "</div>" +
        (p.methode ? '<div class="note mt-1">Methode: ' + pbEsc(p.methode) + "</div>" : "") +
        pbDetails(p) +
      "</div></div></div>";
  return h;
}

function pbDetails(p) {
  var rows = "";
  if (p.id === "satzung") {
    p.details.forEach(function(d) {
      rows += "<tr><td class=\"py-1 pr-3\">" + d.jahr + "</td><td class=\"pr-3\">" + pbEsc(d.eckwert) + "</td>" +
        "<td class=\"pr-3 text-right\">" + pbEuro(d.satzung) + "</td><td class=\"pr-3 text-right\">" + pbEuro(d.daten) + "</td>" +
        "<td class=\"text-right " + (Math.abs(d.differenz) > 0.5 ? "text-rose-300" : "text-emerald-300") + "\">" + pbEuro(d.differenz) + "</td></tr>";
    });
    return pbAufklapp("Alle 24 Eckwerte anzeigen",
      "<table class=\"w-full text-xs\"><thead><tr class=\"text-slate-500 text-left\"><th>Jahr</th><th>Eckwert</th>" +
      "<th class=\"text-right\">Satzung</th><th class=\"text-right\">Daten</th><th class=\"text-right\">Differenz</th></tr></thead><tbody>" + rows + "</tbody></table>");
  }
  if (p.id === "zweitlesung") {
    p.details.forEach(function(d) {
      rows += "<tr><td class=\"py-1 pr-3\">HH " + d.plan + "</td><td class=\"pr-3 text-right\">" + pbZahl(d.werte) + "</td>" +
        "<td class=\"pr-3 text-right\">" + pbZahl(d.bestaetigt) + "</td><td class=\"pr-3 text-right\">" + pbZahl(d.handgeprueft) + "</td>" +
        "<td class=\"text-right\">" + pbZahl(d.abweichungen) + "</td></tr>";
    });
    return pbAufklapp("Je Haushaltsplan anzeigen",
      "<table class=\"w-full text-xs\"><thead><tr class=\"text-slate-500 text-left\"><th>Plan</th><th class=\"text-right\">Werte</th>" +
      "<th class=\"text-right\">best&auml;tigt</th><th class=\"text-right\">von Hand</th><th class=\"text-right\">Abweichungen</th></tr></thead><tbody>" + rows + "</tbody></table>" +
      "<div class=\"note mt-2\">&bdquo;Von Hand&ldquo;: Zeilen, die das zweite Verfahren technisch nicht erkennt (z. B. Kontoname &uuml;ber zwei Zeilen, Tippfehler im PDF); einzeln mit der gedruckten Seite verglichen.</div>");
  }
  if (p.id === "jahrgang") {
    p.details.forEach(function(d) {
      rows += "<tr><td class=\"py-1 pr-3\">Ansatz " + d.jahr + "</td><td class=\"pr-3\">" + d.plan_aus + " &harr; " + d.vergleich_aus + "</td>" +
        "<td class=\"pr-3 text-right\">" + pbZahl(d.positionen) + "</td><td class=\"text-right\">" + pbZahl(d.abweichungen) + "</td></tr>";
    });
    return pbAufklapp("Je Jahr anzeigen",
      "<table class=\"w-full text-xs\"><thead><tr class=\"text-slate-500 text-left\"><th>Wert</th><th>Vergleich</th>" +
      "<th class=\"text-right\">Positionen</th><th class=\"text-right\">Abweichungen</th></tr></thead><tbody>" + rows + "</tbody></table>");
  }
  return "";
}

function pbAufklapp(titel, inhalt) {
  return "<details class=\"mt-2\"><summary class=\"text-xs text-sky-400 cursor-pointer select-none\">" + titel + "</summary>" +
    "<div class=\"mt-2 overflow-x-auto\">" + inhalt + "</div></details>";
}

function renderPruefbericht() {
  var el = document.getElementById("tab-pruefbericht");
  if (!el || _pbRendered) return;
  if (!PB) {
    el.innerHTML = '<div class="card p-6 text-slate-400 text-sm">Lade Pr&uuml;fbericht &hellip;</div>';
    pbLaden(function(d, e) {
      if (d) { renderPruefbericht(); return; }
      el.innerHTML = '<div class="card p-6 text-rose-300 text-sm">pruefbericht.json konnte nicht geladen werden (' + pbEsc(e && e.message) + ").</div>";
    });
    return;
  }
  _pbRendered = true;
  var d = PB, U = d.umfang || {};
  var seiten = (U.je_plan || []).reduce(function(s, j) { return s + (j.seiten || 0); }, 0);
  var kpi = function(wert, label, note, farbe) {
    return '<div class="card p-4"><div class="kpi-label">' + label + '</div><div class="kpi-value ' + farbe + '">' + wert + '</div><div class="note mt-1">' + note + "</div></div>";
  };
  var korr = (d.korrekturen && d.korrekturen.eintraege) || [];
  var offen = korr.filter(function(k) { return k.status !== "behoben"; });

  var h = "";
  // Einleitung
  h += '<div class="card p-5 mb-6">' +
    '<div class="section-title mb-2">Pr&uuml;fbericht zur Datenbasis</div>' +
    '<p class="text-sm text-slate-300 leading-relaxed">Alle Zahlen in diesem Dashboard wurden maschinell aus den ver&ouml;ffentlichten Haushaltspl&auml;nen der Stadt Suhl (PDF) ausgelesen. ' +
    "Damit man ihnen trauen kann, wird jede Zahl gegen eine zweite, unabh&auml;ngige Stelle gepr&uuml;ft: die vom Stadtrat beschlossene Haushaltssatzung, den Folgejahrgang, " +
    "die Summenzeilen im PDF und ein zweites, anders arbeitendes Leseverfahren. Eine fehlende, doppelte oder verrutschte Zahl f&auml;llt dabei auf, auch wenn man den Fehler vorher nicht kannte.</p>" +
    '<p class="text-sm text-slate-400 mt-2">Gefundene Fehler werden unten im Korrekturverlauf dokumentiert, auch kleine. Grenzen der Daten sind ausdr&uuml;cklich benannt. ' +
    "Dies ist eine Eigenpr&uuml;fung (Cortex AI Solutions), keine amtliche Best&auml;tigung der Stadt Suhl; ma&szlig;geblich bleiben die Haushaltspl&auml;ne selbst.</p>" +
    '<div class="note mt-3">Stand: ' + pbDatum(d.stand) + " &middot; automatisch erzeugt bei jeder Daten&auml;nderung</div></div>";

  // KPI
  h += '<div class="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">' +
    kpi(pbZahl(U.haushaltswerte), "Ausgelesene Werte", "aus 4 Haushaltspl&auml;nen 2023&ndash;2026", "text-sky-300") +
    kpi(seiten ? pbZahl(seiten) : "&ndash;", "PDF-Seiten", "Haushaltspl&auml;ne gesamt", "text-sky-300") +
    kpi(d.bestanden + " / " + d.anzahl_pruefungen, "Pr&uuml;fungen bestanden", d.automatisch + " automatisch, Rest von Hand", d.status === "bestanden" ? "text-emerald-400" : "text-amber-400") +
    kpi(String(offen.length), "Offene Befunde", korr.length - offen.length + " Korrekturen dokumentiert", offen.length ? "text-amber-400" : "text-emerald-400") +
    "</div>";

  // Umfang
  var ur = "";
  (U.je_plan || []).forEach(function(j) {
    ur += "<tr class=\"border-t border-slate-700/60\"><td class=\"py-2 pr-4 font-medium text-slate-200\">Haushaltsplan " + j.plan + "</td>" +
      "<td class=\"pr-4 text-right\">" + pbZahl(j.seiten) + "</td><td class=\"pr-4 text-right\">" + pbZahl(j.produkte) + "</td>" +
      "<td class=\"pr-4 text-right\">" + pbZahl(j.kontozeilen) + "</td><td class=\"text-right\">" + pbZahl(j.werte) + "</td></tr>";
  });
  var weitere = (U.weitere || []).map(function(w) {
    return "<li><span class=\"text-slate-200\">" + pbEsc(w.bereich) + ":</span> " + pbZahl(w.anzahl) + " &middot; " + pbEsc(w.zusatz) + "</li>";
  }).join("");
  h += '<div class="card p-5 mb-6"><div class="section-title">Umfang der Auswertung</div>' +
    '<div class="overflow-x-auto"><table class="w-full text-sm text-slate-300"><thead><tr class="text-xs text-slate-500 text-left">' +
    '<th class="pb-2">Quelle</th><th class="pb-2 text-right">Seiten</th><th class="pb-2 text-right">Produkte</th><th class="pb-2 text-right">Kontozeilen</th><th class="pb-2 text-right">Werte</th></tr></thead><tbody>' +
    ur + "</tbody></table></div>" +
    '<div class="note mt-2">Je Kontozeile sechs Werte: Ist-Ergebnis, Ansatz Vorjahr, Planansatz und drei Jahre Finanzplanung.</div>' +
    '<ul class="text-sm text-slate-400 mt-4 space-y-1">' + weitere + "</ul></div>";

  // Pruefungen
  h += '<div class="section-title mt-2">Pr&uuml;fungen</div><div class="grid md:grid-cols-2 gap-4 mb-6">' +
    (d.pruefungen || []).map(pbPruefungKarte).join("") + "</div>";

  // Auffaelligkeiten
  var A = d.auffaelligkeiten || {};
  h += '<div class="card p-5 mb-6"><div class="section-title mb-2">Auff&auml;lligkeitssuche</div>' +
    '<p class="text-sm text-slate-300">' + pbZahl(A.anzahl) + " Werte zur Durchsicht markiert &middot; Durchsicht: " + (A.durchgesehen ? "erledigt" : "offen") + "</p>" +
    '<p class="note mt-1">' + pbEsc(A.erklaerung) + "</p></div>";

  // So wird geprueft
  h += '<div class="card p-5 mb-6"><div class="section-title mb-2">Wann gepr&uuml;ft wird</div>' +
    '<ul class="text-sm text-slate-300 space-y-1 list-disc pl-5">' +
    "<li><b>Bei jeder Daten&auml;nderung:</b> alle automatischen Pr&uuml;fungen (Sekunden). Schl&auml;gt eine fehl, wird nicht ver&ouml;ffentlicht.</li>" +
    "<li><b>Bei jedem neuen Haushaltsplan:</b> zus&auml;tzlich das zweite Leseverfahren &uuml;ber alle Seiten.</li>" +
    "<li><b>Regelm&auml;&szlig;ig:</b> Regressionstest des Chatbots, Durchsicht der Auff&auml;lligkeiten.</li>" +
    "</ul></div>";

  // Korrekturverlauf
  var kr = korr.map(function(k) {
    var badge = k.status === "behoben" ? '<span class="tag bg-emerald-950 text-emerald-300">behoben ' + pbDatum(k.behoben) + "</span>"
                                       : '<span class="tag bg-amber-950 text-amber-300">offen</span>';
    return '<div class="border-t border-slate-700/60 py-3">' +
      '<div class="flex flex-wrap items-center gap-2"><span class="font-medium text-slate-200">' + pbEsc(k.bereich) + "</span>" + badge +
      '<span class="note">gefunden ' + pbDatum(k.gefunden) + "</span></div>" +
      '<div class="text-sm text-slate-300 mt-1">' + pbEsc(k.befund) + "</div>" +
      '<div class="text-sm text-slate-400 mt-1"><span class="text-slate-500">Auswirkung:</span> ' + pbEsc(k.auswirkung) + "</div>" +
      '<div class="note mt-1">Entdeckt durch: ' + pbEsc(k.entdeckt_durch) + " &middot; Behebung: " + pbEsc(k.behebung) + "</div></div>";
  }).join("");
  h += '<div class="card p-5 mb-6"><div class="section-title mb-1">Korrekturverlauf</div>' +
    '<p class="note mb-2">' + pbEsc(d.korrekturen && d.korrekturen.hinweis) + "</p>" + kr + "</div>";

  // Grenzen
  h += '<div class="card p-5 mb-6"><div class="section-title mb-2">Grenzen der Daten</div><ul class="text-sm text-slate-300 space-y-2">' +
    (d.grenzen || []).map(function(g) { return "<li><span class=\"text-slate-100 font-medium\">" + pbEsc(g.titel) + ":</span> " + pbEsc(g.text) + "</li>"; }).join("") +
    "</ul></div>";

  el.innerHTML = h;
}
