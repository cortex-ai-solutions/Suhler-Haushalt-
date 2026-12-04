# -*- coding: utf-8 -*-
"""
patch_navigation_themen.py - Dashboard nach Themen statt nach Auswertungsart ordnen (04.12.2026)

Wunsch Tobias 04.12.2026: Die gewachsene Oberfläche (11 Reiter) ist für Nichtbuchhalter schwer zu
durchschauen; die Schuldenentwicklung etwa lag unter "Vermögen › Bilanz". Neu: fünf Reiter mit
Unterreitern, die vorhandenen Blöcke werden nur verschoben, nichts wird neu berechnet.

  Auf einen Blick        Kennzahlen, Themen-Kacheln (Sprung ins Thema), Haushaltslage, Erträge & Aufwendungen
  Einnahmen              Herkunft (Mittelfluss) · Entwicklung & Vergleich (Ertragsquellen)
  Ausgaben               Nach Bereichen · Im Detail · Personal · Investitionen · Förderung & Vergabe · Entwicklung & Vergleich
  Schulden & Vermögen    Schulden & Kredite · Bilanz · Städtische Unternehmen (Beteiligungen, EB KDS, Zweckverbände)
  Sparen & Konsolidieren HSK-Maßnahmen · Simulator

Prüfbericht: kein Reiter mehr, erreichbar über den Hinweis im Kopf und einen Link in der Fußzeile.

Technik: Die alten Reiter (#tabbar .tab[data-tab=...]) bleiben unsichtbar im DOM und schalten wie
bisher die Bereiche um (setupTabs, Querverweise wie Simulator -> HSK, Förderung -> Investitionen).
Die neue Navigation (#hauptnav, #unternav, Mobil-Menü) klickt diese alten Reiter an. Adressen wie
#ausgaben/personal funktionieren als Direktlink (auch für den Chatbot); alte Kennungen
(#vermoegen, #zeitreihe, ...) werden weitergeleitet. Diagramme in zuvor verborgenen Bereichen
werden beim Einblenden per Plotly.Plots.resize an die Breite angepasst.
"""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HTML_PATH = os.path.join(BASE_DIR, "index.html")

with open(HTML_PATH, "rb") as f:
    content = f.read().decode("utf-8")

if 'id="hauptnav"' in content:
    raise SystemExit("[INFO] Themen-Navigation ist schon eingebaut - nichts zu tun.")


def nl(s: str) -> str:
    return s.replace("\r\n", "\n").replace("\n", "\r\n")


def must_replace(old, new, label):
    global content
    old, new = nl(old), nl(new)
    n = content.count(old)
    if n != 1:
        raise SystemExit(f"[FEHLER] Anker '{label}' kommt {n}x vor (erwartet 1x). Abbruch ohne Aenderung.")
    content = content.replace(old, new, 1)


def ausschneiden(start_anker, ende_anker, label, ende_inklusive=False):
    """Schneidet content[start:ende] aus und gibt den Text zurück (Anker müssen eindeutig sein)."""
    global content
    s_anker, e_anker = nl(start_anker), nl(ende_anker)
    if content.count(s_anker) != 1 or content.count(e_anker) != 1:
        raise SystemExit(f"[FEHLER] Anker fuer '{label}' nicht eindeutig. Abbruch ohne Aenderung.")
    a = content.index(s_anker)
    b = content.index(e_anker, a)
    if ende_inklusive:
        b += len(e_anker)
    teil = content[a:b]
    content = content[:a] + content[b:]
    return teil


# ── 1) Kennzahlen aus dem Kopf in "Auf einen Blick" verschieben ──────────────
a = content.rindex("<!--", 0, content.index("KPI CARDS"))
b = content.index("<!-- Mobile Navigation -->")
kpi_block = content[a:b]
content = content[:a] + content[b:]
kpi_block = "\r\n".join(z for z in kpi_block.split("\r\n") if "TABS" not in z)
kpi_block = kpi_block.replace('class="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8" id="kpi-cards"',
                              'class="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6" id="kpi-cards"')
# Finanzplan-Zeile auf dem Handy untereinander (drei Spalten waren bei 390 px zu eng)
if 'class="grid grid-cols-3 gap-4" id="kpi-finanzplan-row"' not in kpi_block:
    raise SystemExit("[FEHLER] Finanzplan-Zeile nicht gefunden.")
kpi_block = kpi_block.replace('class="grid grid-cols-3 gap-4" id="kpi-finanzplan-row"',
                              'class="grid grid-cols-1 sm:grid-cols-3 gap-4" id="kpi-finanzplan-row"')

# ── 2) Navigation ersetzen (Mobil-Menü, neue Hauptleiste, Unterleiste, alte Leiste unsichtbar) ──
NAV_HTML = """<div id="navanker"></div>
<!-- Navigation nach Themen (patch_navigation_themen.py) -->
<div class="md:hidden" id="mobile-nav">
  <button type="button" id="mobile-nav-btn" onclick="_mobileNavToggle()">
    <span id="mobile-nav-label">Auf einen Blick</span>
    <span>&#9660;</span>
  </button>
  <div id="mobile-nav-dropdown" class="hidden">
    <div class="mobile-tab-item active" data-nav="blick">Auf einen Blick</div>
    <div class="mobile-tab-item" data-nav="einnahmen">Einnahmen</div>
    <div class="mobile-tab-item" data-nav="ausgaben">Ausgaben</div>
    <div class="mobile-tab-item" data-nav="schulden">Schulden &amp; Verm&ouml;gen</div>
    <div class="mobile-tab-item" data-nav="sparen">Sparen &amp; Konsolidieren</div>
  </div>
</div>
<div class="tabbar" id="hauptnav">
  <div class="tab active" data-nav="blick">Auf einen Blick</div>
  <div class="tab" data-nav="einnahmen">Einnahmen</div>
  <div class="tab" data-nav="ausgaben">Ausgaben</div>
  <div class="tab" data-nav="schulden">Schulden &amp; Verm&ouml;gen</div>
  <div class="tab" data-nav="sparen">Sparen &amp; Konsolidieren</div>
</div>
<div id="unternav" class="hidden"></div>
<!-- Alte Reiter: unsichtbar, schalten weiterhin die Bereiche um (setupTabs, Querverweise) -->
<div class="tabbar" id="tabbar" style="display:none">
  <div class="tab active" data-tab="overview">&Uuml;berblick</div>
  <div class="tab" data-tab="einnahmen">Einnahmen</div>
  <div class="tab" data-tab="bereiche">Ausgaben nach Bereichen</div>
  <div class="tab" data-tab="details">Details</div>
  <div class="tab" data-tab="personal">Personal</div>
  <div class="tab" data-tab="jahresvergleich">Jahresvergleich</div>
  <div class="tab" data-tab="zeitreihe">Zeitreihe</div>
  <div class="tab" data-tab="hsk">HSK &amp; Konsolidierung</div>
  <div class="tab" data-tab="simulator">Konsolidierungs-Simulator</div>
  <div class="tab" data-tab="schulden">Schulden &amp; Kredite</div>
  <div class="tab" data-tab="vermoegen">Verm&ouml;gen</div>
  <div class="tab" data-tab="investitionen">Investitionen</div>
  <div class="tab" data-tab="foerderung">F&ouml;rderung &amp; Vergabe</div>
  <div class="tab" data-tab="pruefbericht">Datenqualit&auml;t</div>
</div>

"""
c0 = content.index("<!-- Mobile Navigation -->")
c1 = content.index("<!-- ═")  # erster Bereichs-Kommentar "<!-- ══════════ TAB: ÜBERBLICK"
if "id=\"tabbar\"" not in content[c0:c1]:
    raise SystemExit("[FEHLER] Navigation nicht an der erwarteten Stelle.")
content = content[:c0] + nl(NAV_HTML) + content[c1:]

# ── 3) Zeitreihe auflösen: Haushaltslage + Erträge/Aufwendungen -> Auf einen Blick, Substanzerhalt -> Investitionen ──
hl_card = ausschneiden("  <!-- A) Haushaltslage im Zeitverlauf -->\n", "  <!-- bestehend: Ertraege & Aufwendungen -->\n", "Haushaltslage")
ea_card = ausschneiden("  <!-- bestehend: Ertraege & Aufwendungen -->\n", "  <!-- C) Investitionen & Substanzerhalt -->\n", "Ertraege/Aufwendungen")
inv_card = ausschneiden("  <!-- C) Investitionen & Substanzerhalt -->\n", "</div>\n\n<!-- ══════════ TAB: SIMULATOR", "Substanzerhalt")
must_replace('<div id="tab-zeitreihe" class="hidden">\n', '<div id="tab-zeitreihe" class="hidden"><!-- Inhalt verteilt (patch_navigation_themen.py) -->\n', "Zeitreihe-Bereich")
hl_card = hl_card.replace("&bdquo;Saldo laufende Verwaltung&ldquo; im &Uuml;berblick ab",
                          "&bdquo;Saldo laufende Verwaltung&ldquo; oben ab")
if "oben ab" not in hl_card:
    raise SystemExit("[FEHLER] Hinweistext Haushaltslage nicht gefunden.")

# Substanzerhalt ans Ende des Investitionen-Bereichs
must_replace('</div>\n<div id="drilldown-overlay"', inv_card + '</div>\n<div id="drilldown-overlay"', "Ende Investitionen")

# ── 4) Überblick aufteilen: Kennzahlen/Kacheln/Haushaltslage | Einnahmen (Mittelfluss) | Ausgaben nach Bereichen ──
sankey = ausschneiden('  <div class="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">\n\n    <!-- Sankey -->',
                      "  <!-- Treemap (volle Breite) -->\n", "Sankey")
treemap_bar = ausschneiden("  <!-- Treemap (volle Breite) -->\n",
                           "</div>\n\n<!-- ══════════ TAB: DETAILS", "Treemap/Balken")

UEBERBLICK_NEU = ('<div id="tab-overview">\n'
                  + kpi_block.replace("\r\n", "\n")
                  + '  <div class="text-sm font-medium text-slate-400 mb-2">Die wichtigsten Themen &ndash; ein Klick f&uuml;hrt hin</div>\n'
                  + '  <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-8" id="blick-themen"></div>\n'
                  + hl_card.replace("\r\n", "\n")
                  + ea_card.replace("\r\n", "\n")
                  + '</div>\n\n'
                  + '<!-- ══════════ EINNAHMEN: HERKUNFT (patch_navigation_themen.py) ══════════ -->\n'
                  + '<div id="tab-einnahmen" class="hidden">\n'
                  + '  <p class="text-slate-400 text-sm mb-4">Woher kommt das Geld? Die Ertr&auml;ge der Stadt nach Herkunft im oben gew&auml;hlten Jahr.\n'
                  + '    Das Diagramm verteilt jede Quelle rechnerisch anteilig auf die Teilpl&auml;ne; ein Klick auf eine Quelle zeigt die Aufteilung.</p>\n'
                  + sankey.replace("\r\n", "\n")
                  + '  <div class="card p-4 mb-6 text-sm text-slate-400">\n'
                  + '    <strong class="text-slate-300">F&ouml;rdermittel</strong> f&uuml;r Bauprojekte (Zuwendungen von Land und Bund) stehen bei den einzelnen Ma&szlig;nahmen unter\n'
                  + '    <a href="#ausgaben/investitionen" class="text-sky-400 hover:underline">Ausgaben &rsaquo; Investitionen</a>.\n'
                  + '    Wie sich die Einnahmen zwischen zwei Jahren ver&auml;ndert haben, zeigt\n'
                  + '    <a href="#einnahmen/vergleich" class="text-sky-400 hover:underline">Entwicklung &amp; Vergleich</a>.\n'
                  + '  </div>\n'
                  + '</div>\n\n'
                  + '<!-- ══════════ AUSGABEN: NACH BEREICHEN (patch_navigation_themen.py) ══════════ -->\n'
                  + '<div id="tab-bereiche" class="hidden">\n'
                  + '  <p class="text-slate-400 text-sm mb-4">Wof&uuml;r wird das Geld ausgegeben? Aufwendungen nach Teilplan und Steuerungstyp im oben gew&auml;hlten Jahr.\n'
                  + '    Einzelne Produkte und Konten stehen unter <a href="#ausgaben/details" class="text-sky-400 hover:underline">Im Detail</a>.</p>\n'
                  + treemap_bar.replace("\r\n", "\n"))
must_replace('<div id="tab-overview">\n', UEBERBLICK_NEU, "Ueberblick-Bereich")

# ── 5) Schuldenentwicklung aus der Bilanz in einen eigenen Bereich ──────────
schulden_card = ausschneiden('      <div class="card p-5 mt-4">\n        <div class="section-title">Schuldenentwicklung',
                             '        <div id="finanzierung-body" class="text-sm mt-2"></div>\n      </div>\n',
                             "Schulden-Karte", ende_inklusive=True)
schulden_card = schulden_card.replace('      <div class="card p-5 mt-4">', '  <div class="card p-5 mb-6">', 1)
SCHULDEN_BEREICH = ('<!-- ══════════ SCHULDEN & KREDITE (patch_navigation_themen.py) ══════════ -->\n'
                    + '<div id="tab-schulden" class="hidden">\n'
                    + schulden_card.replace("\r\n", "\n")
                    + '  <div class="note mb-6">Alle Verbindlichkeiten laut Jahresabschluss (auch Lieferungen und Leistungen) zeigt\n'
                    + '    <a href="#schulden/bilanz" class="text-sky-400 hover:underline">Bilanz</a>;\n'
                    + '    die Schulden der st&auml;dtischen Gesellschaften stehen in deren Bilanzen\n'
                    + '    (<a href="#schulden/unternehmen" class="text-sky-400 hover:underline">St&auml;dtische Unternehmen</a>).</div>\n'
                    + '</div>\n\n')
must_replace("<!-- ══════════ TAB: VERMÖGEN",
             SCHULDEN_BEREICH + "<!-- ══════════ TAB: VERMÖGEN", "Vermoegen-Bereich")

# Unterleiste im Vermögen-Bereich ansprechbar machen, KDS-Knopf verständlicher
must_replace('    <div style="display:flex;gap:0;margin-bottom:1.5rem;border-bottom:1px solid #334155;">',
             '    <div id="vm-subtabs" style="display:flex;flex-wrap:wrap;gap:0;margin-bottom:1.5rem;border-bottom:1px solid #334155;">',
             "Vermoegen-Unterleiste")
must_replace("        EB KDS\n      </button>", "        Eigenbetrieb KDS\n      </button>", "KDS-Knopf")

# ── 6) Jahresvergleich: Einnahmen- und Ausgabenseite getrennt einblendbar ────
must_replace('  <!-- Ertragsquellen Vergleich -->\n  <div class="card p-5 mb-6">',
             '  <!-- Ertragsquellen Vergleich -->\n  <div class="card p-5 mb-6" data-jv="ein">', "JV Ertragsquellen")
must_replace('  <!-- TP-Aufwendungen Vergleich -->\n  <div class="card p-5 mb-6">',
             '  <!-- TP-Aufwendungen Vergleich -->\n  <div class="card p-5 mb-6" data-jv="aus">', "JV Teilplaene")
must_replace('<div class="card p-5 mb-6" id="jv-drilldown" style="display:none;">',
             '<div class="card p-5 mb-6" id="jv-drilldown" data-jv="aus" style="display:none;">', "JV Drilldown")

# ── 7) Fußzeile: Link zum Prüfbericht ───────────────────────────────────────
must_replace("  Generiert mit Cortex AI Solutions ·\n",
             "  Generiert mit Cortex AI Solutions ·\n"
             "  <a href=\"#pruefbericht\" onclick=\"pbOeffnen(); return false;\" class=\"text-sky-500 hover:underline\">Pr&uuml;fbericht zur Datenbasis</a> ·\n",
             "Fusszeile")

# ── 7b) Handy: Jahresknöpfe umbrechen statt über den Rand zu ragen (Seite war 13 px zu breit) ──
must_replace('<div class="flex items-center gap-3 mb-4">\n  <span class="text-xs text-slate-500 uppercase tracking-wider">Haushaltsjahr:</span>\n  <div class="flex gap-1.5" id="jahr-toggle">',
             '<div class="flex flex-wrap items-center gap-3 mb-4">\n  <span class="text-xs text-slate-500 uppercase tracking-wider">Haushaltsjahr:</span>\n  <div class="flex flex-wrap gap-1.5" id="jahr-toggle">',
             "Jahresauswahl")
must_replace('<div id="jv-basis-picker" class="flex gap-1.5"></div>', '<div id="jv-basis-picker" class="flex flex-wrap gap-1.5"></div>', "JV Basis-Jahr")
must_replace('<div id="jv-vergl-picker" class="flex gap-1.5"></div>', '<div id="jv-vergl-picker" class="flex flex-wrap gap-1.5"></div>', "JV Vergleichs-Jahr")

# ── 8) CSS ──────────────────────────────────────────────────────────────────
must_replace("\n</style>", """
  /* Navigation nach Themen (patch_navigation_themen.py) */
  #unternav { display: flex; flex-wrap: wrap; gap: 0.5rem; margin: -0.5rem 0 1.5rem; }
  #unternav.hidden { display: none; }
  .unav-btn { font-size: 0.8125rem; padding: 0.3rem 0.85rem; border-radius: 9999px; border: 1px solid #475569; color: #94a3b8; background: transparent; cursor: pointer; }
  .unav-btn:hover { border-color: #60a5fa; color: #e2e8f0; }
  .unav-btn.active { border-color: #60a5fa; background: #172554; color: #e2e8f0; font-weight: 500; }
  #tab-jahresvergleich.jv-modus-ein [data-jv="aus"], #tab-jahresvergleich.jv-modus-aus [data-jv="ein"] { display: none !important; }
  .themen-kachel { display: block; border-top-width: 3px; transition: border-color 0.15s, background 0.15s; }
  .themen-kachel:hover { background: #22324a; }
</style>""", "Stylesheet")

# ── 9) setupTabs kennt die neuen Bereiche ────────────────────────────────────
must_replace('  const TABS = ["overview", "details", "personal", "jahresvergleich", "zeitreihe", "hsk", "simulator", "vermoegen", "investitionen", "foerderung", "pruefbericht"];',
             '  const TABS = ["overview", "einnahmen", "bereiche", "details", "personal", "jahresvergleich", "zeitreihe", "hsk", "simulator", "schulden", "vermoegen", "investitionen", "foerderung", "pruefbericht"];',
             "setupTabs")

# ── 10) Steuerung ───────────────────────────────────────────────────────────
JS = r"""
// -- Navigation nach Themen (patch_navigation_themen.py, 04.12.2026) --
// Fuenf Reiter mit Unterreitern; die alten Reiter (#tabbar, unsichtbar) schalten die Bereiche um.
var NAV = [
  { id: "blick", label: "Auf einen Blick", subs: [ { id: "blick", label: "", pane: "overview" } ] },
  { id: "einnahmen", label: "Einnahmen", subs: [
    { id: "herkunft", label: "Herkunft", pane: "einnahmen" },
    { id: "vergleich", label: "Entwicklung &amp; Vergleich", pane: "jahresvergleich", jv: "ein" } ] },
  { id: "ausgaben", label: "Ausgaben", subs: [
    { id: "bereiche", label: "Nach Bereichen", pane: "bereiche" },
    { id: "details", label: "Im Detail", pane: "details" },
    { id: "personal", label: "Personal", pane: "personal" },
    { id: "investitionen", label: "Investitionen", pane: "investitionen" },
    { id: "foerderung", label: "F&ouml;rderung &amp; Vergabe <span class=\"text-amber-400 text-[10px] align-top\">Entwurf</span>", pane: "foerderung" },
    { id: "vergleich", label: "Entwicklung &amp; Vergleich", pane: "jahresvergleich", jv: "aus" } ] },
  { id: "schulden", label: "Schulden &amp; Verm&ouml;gen", subs: [
    { id: "schulden", label: "Schulden &amp; Kredite", pane: "schulden" },
    { id: "bilanz", label: "Bilanz", pane: "vermoegen", vtab: "bilanz" },
    { id: "unternehmen", label: "St&auml;dtische Unternehmen", pane: "vermoegen", vtab: "beteiligungen" } ] },
  { id: "sparen", label: "Sparen &amp; Konsolidieren", subs: [
    { id: "hsk", label: "HSK-Ma&szlig;nahmen", pane: "hsk" },
    { id: "simulator", label: "Simulator", pane: "simulator" } ] }
];
// Alte Reiter-Kennungen und Kurzformen -> neuer Ort
var NAV_ALIAS = {
  overview: "blick", ueberblick: "blick", zeitreihe: "blick", details: "ausgaben/details",
  personal: "ausgaben/personal", stellenplan: "ausgaben/personal", jahresvergleich: "ausgaben/vergleich",
  bereiche: "ausgaben/bereiche", investitionen: "ausgaben/investitionen", foerderung: "ausgaben/foerderung",
  hsk: "sparen/hsk", simulator: "sparen/simulator", vermoegen: "schulden/bilanz", bilanz: "schulden/bilanz",
  beteiligungen: "schulden/unternehmen", unternehmen: "schulden/unternehmen", zweckverbaende: "schulden/unternehmen",
  kredite: "schulden/schulden", herkunft: "einnahmen/herkunft"
};
var _navPfad = "", _navIntern = false, _navVtab = "beteiligungen", _navLetzteSub = {};

function navHaupt(id) {
  for (var i = 0; i < NAV.length; i++) if (NAV[i].id === id) return NAV[i];
  return null;
}

function navAufloesen(pfad, tiefe) {
  pfad = String(pfad || "").replace(/^#/, "").toLowerCase();
  if (pfad === "pruefbericht" || pfad === "datenqualitaet") return { pb: true };
  var teile = pfad.split("/"), m = navHaupt(teile[0]);
  if (!m) {
    if (NAV_ALIAS[teile[0]] && !tiefe) return navAufloesen(NAV_ALIAS[teile[0]], 1);
    return null;
  }
  var s = null;
  for (var i = 0; i < m.subs.length; i++) if (m.subs[i].id === teile[1]) s = m.subs[i];
  if (!s && _navLetzteSub[m.id]) s = _navLetzteSub[m.id];
  return { main: m, sub: s || m.subs[0] };
}

function navMarkieren(mainId, subId) {
  var m = mainId ? navHaupt(mainId) : null;
  document.querySelectorAll("#hauptnav .tab").forEach(function(t) {
    t.classList.toggle("active", t.getAttribute("data-nav") === mainId);
  });
  document.querySelectorAll(".mobile-tab-item[data-nav]").forEach(function(t) {
    t.classList.toggle("active", t.getAttribute("data-nav") === mainId);
  });
  var lab = document.getElementById("mobile-nav-label");
  if (lab) lab.innerHTML = m ? m.label : "Pr&uuml;fbericht zur Datenbasis";
  var un = document.getElementById("unternav");
  if (!un) return;
  if (!m || m.subs.length < 2) { un.innerHTML = ""; un.classList.add("hidden"); return; }
  var h = "";
  for (var i = 0; i < m.subs.length; i++) {
    var s = m.subs[i];
    h += '<button type="button" class="unav-btn' + (s.id === subId ? " active" : "") + '" onclick="navGehe(\'' + m.id + "/" + s.id + '\')">' + s.label + "</button>";
  }
  un.innerHTML = h;
  un.classList.remove("hidden");
}

function navGroesse(pane) {
  setTimeout(function() {
    var el = document.getElementById("tab-" + pane);
    if (!el || typeof Plotly === "undefined") return;
    var ps = el.querySelectorAll(".js-plotly-plot");
    for (var i = 0; i < ps.length; i++) {
      if (ps[i].offsetParent !== null) { try { Plotly.Plots.resize(ps[i]); } catch (e) {} }
    }
  }, 40);
}

function navAdresse(pfad) {
  _navPfad = pfad;
  try { history.replaceState(null, "", "#" + pfad); } catch (e) {}
}

function navGehe(pfad, opt) {
  opt = opt || {};
  var z = navAufloesen(pfad);
  if (!z) z = navAufloesen("blick");
  if (z.pb) { pbOeffnen(); return; }
  if (typeof DATA === "undefined" || !DATA) return;
  var m = z.main, s = z.sub;
  _navIntern = true;
  try {
    var t = document.querySelector('#tabbar .tab[data-tab="' + s.pane + '"]');
    if (t) t.click();
  } finally { _navIntern = false; }
  var jv = document.getElementById("tab-jahresvergleich");
  if (jv) {
    jv.classList.toggle("jv-modus-ein", s.jv === "ein");
    jv.classList.toggle("jv-modus-aus", s.jv === "aus");
  }
  if (s.pane === "vermoegen") {
    var bar = document.getElementById("vm-subtabs");
    if (bar) bar.style.display = s.id === "bilanz" ? "none" : "flex";
    var bb = document.querySelector('.vermoegen-subtab[data-vtab="bilanz"]');
    if (bb) bb.style.display = "none";
    _switchVTab(s.id === "bilanz" ? "bilanz" : (_navVtab || s.vtab));
  }
  if (s.pane === "schulden" && typeof _renderSchulden === "function") _renderSchulden();
  _navLetzteSub[m.id] = s;
  navMarkieren(m.id, s.id);
  navAdresse(m.subs.length > 1 ? m.id + "/" + s.id : m.id);
  navGroesse(s.pane);
  if (opt.scroll !== false) {
    var anker = document.getElementById("navanker");
    if (anker && anker.getBoundingClientRect().top < 0) anker.scrollIntoView({ block: "start" });
  }
}

// Wird ein alter Reiter von anderem Code angeklickt (Querverweise), Navigation nachziehen
function navNachziehen(pane) {
  if (pane === "pruefbericht") { navMarkieren(null, null); navAdresse("pruefbericht"); return; }
  var cur = navAufloesen(_navPfad);
  if (cur && cur.sub && cur.sub.pane === pane) return;
  var ziel = NAV_ALIAS[pane] || pane;
  setTimeout(function() { navGehe(ziel, { scroll: false }); }, 0);
}

function navEsc(s) {
  return String(s == null ? "" : s).replace(/[&<>"]/g, function(c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; });
}

// Themen-Kacheln auf "Auf einen Blick" (nur Werte, die das Dashboard schon an anderer Stelle zeigt)
function _renderBlickThemen() {
  var el = document.getElementById("blick-themen");
  if (!el || !DATA) return;
  var k = [];
  var eq = ((getYD() || {}).ertragsquellen || []).slice().sort(function(a, b) { return b.betrag - a.betrag; });
  if (eq.length) {
    k.push({ ziel: "einnahmen/herkunft", thema: "Einnahmen", farbe: "#10b981",
      label: "Gr&ouml;&szlig;te Einnahmequelle " + activeJahr, wert: navEsc(eq[0].gruppe),
      note: fmtMio(eq[0].betrag) + " &middot; alle Quellen im Mittelfluss" });
  }
  var pq = (DATA.personal && DATA.personal.personalquote_zeitreihe) || [];
  var p = null;
  for (var i = 0; i < pq.length; i++) if (pq[i].jahr === activeJahr) p = pq[i];
  if (p) {
    k.push({ ziel: "ausgaben/personal", thema: "Ausgaben &rsaquo; Personal", farbe: "#f43f5e",
      label: "Personalquote " + navEsc(p.label), wert: fmt(p.quote_pct, 1) + " %",
      note: "Personalaufwand " + fmt(p.personal_teur / 1000, 1) + " Mio. &euro; von " + fmt(p.kk5_teur / 1000, 1) + " Mio. &euro;" });
  }
  var ip = DATA.investitionsprojekte;
  if (ip && ip.kpis) {
    k.push({ ziel: "ausgaben/investitionen", thema: "Ausgaben &rsaquo; Investitionen", farbe: "#3b82f6",
      label: "Investitionen " + ip.aktuelles_jahr + " (Plan)", wert: fmtMio(ip.kpis.ansatz_summe),
      note: "davon F&ouml;rdermittel " + fmtMio(ip.kpis.foerderung_ansatz_summe)
        + (ip.kpis.foerderquote_ansatz_pct != null ? " (" + fmt(ip.kpis.foerderquote_ansatz_pct, 0) + " %)" : "") });
  }
  var S = DATA.schulden || [], st = null;
  for (var j = 0; j < S.length; j++) if (!S[j].ist_prognose) st = S[j];
  if (st) {
    var kr = null, F = DATA.finanzierung || [];
    for (var n = 0; n < F.length; n++) if (!kr && F[n].kreditaufnahme > 0 && F[n].jahr > st.jahr) kr = F[n];
    k.push({ ziel: "schulden/schulden", thema: "Schulden &amp; Verm&ouml;gen", farbe: "#f59e0b",
      label: "Schuldenstand Ende " + st.jahr, wert: fmt(st.schuldenstand_teur / 1000, 1) + " Mio. &euro;",
      note: kr ? "Neue Kredite " + kr.jahr + ": " + fmtMio(kr.kreditaufnahme) + " (Th&uuml;rKIpG, Zins und Tilgung tr&auml;gt das Land)"
               : "eigene Investitionskredite" });
  }
  el.innerHTML = k.map(function(c) {
    return '<a href="#' + c.ziel + '" class="card p-4 themen-kachel" style="border-top-color:' + c.farbe + '">'
      + '<div class="kpi-label">' + c.label + "</div>"
      + '<div class="text-xl font-bold text-slate-100 mt-1 leading-tight">' + c.wert + "</div>"
      + '<div class="note mt-1">' + c.note + "</div>"
      + '<div class="text-xs text-sky-400 mt-2">' + c.thema + " &rarr;</div></a>";
  }).join("");
}

(function() {
  document.querySelectorAll("#tabbar .tab").forEach(function(t) {
    t.addEventListener("click", function() {
      if (!_navIntern) navNachziehen(t.getAttribute("data-tab"));
    });
  });
  document.querySelectorAll("#hauptnav .tab, .mobile-tab-item[data-nav]").forEach(function(t) {
    t.addEventListener("click", function() { navGehe(t.getAttribute("data-nav")); });
  });
  window.addEventListener("hashchange", function() {
    var h = location.hash.replace(/^#/, "");
    if (h && h !== _navPfad) navGehe(h);
  });
  var _oSVT = _switchVTab;
  _switchVTab = function(name) { _oSVT(name); if (name !== "bilanz") _navVtab = name; };
  var _oNHT = navigateToHskTP;
  navigateToHskTP = function(nr, name) { navGehe("sparen/hsk", { scroll: false }); _oNHT(nr, name); };
  var _oSY = switchYear;
  switchYear = function(j) { _oSY(j); _renderBlickThemen(); };
  var _oInit = init;
  init = function() {
    _oInit();
    _renderBlickThemen();
    var h = location.hash.replace(/^#/, "");
    if (h) navGehe(h, { scroll: false }); else navMarkieren("blick", "blick");
  };
})();
"""

i = content.rindex("</script>")
content = content[:i] + nl(JS) + content[i:]

assert content.count("\x60") % 2 == 0, "Backtick-Anzahl ungerade"
assert all(ord(ch) < 128 for ch in JS), "Nicht-ASCII im JS"
for pruef in ('id="kpi-cards"', 'id="blick-themen"', 'id="tab-einnahmen"', 'id="tab-bereiche"', 'id="tab-schulden"',
              'id="chart-hl"', 'id="chart-invest"', 'id="chart-sankey"', 'id="chart-treemap"', 'id="chart-schulden"'):
    assert content.count(pruef) == 1, pruef
with open(HTML_PATH, "wb") as f:
    f.write(content.encode("utf-8"))
print("[OK] Navigation nach Themen eingebaut.")
