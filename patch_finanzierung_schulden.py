# -*- coding: utf-8 -*-
"""
patch_finanzierung_schulden.py - Kreditaufnahme und Tilgung im Schulden-Abschnitt (04.12.2026)

Befund Prüfbericht 03.12.2026: Finanzierungstätigkeit fehlte in der DB (jetzt import_finanzierung.py).
Dabei fiel auf: Der Schulden-Abschnitt nannte als Quelle den HH-Plan 2025 und "Keine Neuverschuldung
seit 2013". Der HH-Plan 2026 plant aber Kredite nach dem ThürKIpG (2026: 8,0 Mio. EUR, bis 2029
zusammen 15,0 Mio. EUR; Zins und Tilgung trägt das Land, Vorbericht S. 93).

Neu: Quellentext korrigiert, Kennzahl "Schuldenstand 2025" ohne "(Plan)" (Stand 01.01.2026 laut
Anlage 1), Tabelle Kreditaufnahme/Tilgung je Jahr aus DATA.finanzierung (generate_json.py,
make_finanzierung). Einhängen per Monkey-Patch an _renderSchulden.
"""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HTML_PATH = os.path.join(BASE_DIR, "index.html")

with open(HTML_PATH, "rb") as f:
    content = f.read().decode("utf-8")

if 'id="finanzierung-body"' in content:
    raise SystemExit("[INFO] Finanzierungstabelle ist schon eingebaut - nichts zu tun.")


def nl(s: str) -> str:
    return s.replace("\r\n", "\n").replace("\n", "\r\n")


def must_replace(old, new, label):
    global content
    old, new = nl(old), nl(new)
    n = content.count(old)
    if n != 1:
        raise SystemExit(f"[FEHLER] Anker '{label}' kommt {n}x vor (erwartet 1x). Abbruch ohne Aenderung.")
    content = content.replace(old, new, 1)


must_replace(
    '        <p class="text-slate-400 text-xs mb-3">Investitionskredite per 31.12. in T&#8364;&nbsp;&mdash; Quelle: HH-Plan 2025 S.&nbsp;83. Keine Neuverschuldung seit 2013.</p>\n'
    '        <div class="kpi-row mb-4" id="schulden-kpi-row"></div>\n'
    '        <div id="chart-schulden" style="height:300px"></div>\n',
    '        <p class="text-slate-400 text-xs mb-3">Eigene Investitionskredite per 31.12. in T&#8364;&nbsp;&mdash; Quelle: HH-Plan 2026, Vorbericht S.&nbsp;93.\n'
    '          Ohne die ab 2026 geplanten Kredite nach dem Th&uuml;rKIpG, f&uuml;r deren Zins und Tilgung das Land aufkommt (siehe Tabelle unten).</p>\n'
    '        <div class="kpi-row mb-4" id="schulden-kpi-row"></div>\n'
    '        <div id="chart-schulden" style="height:300px"></div>\n'
    '        <div class="section-title mt-6">Kreditaufnahme und Tilgung</div>\n'
    '        <div id="finanzierung-body" class="text-sm mt-2"></div>\n',
    "Schulden-Karte")

must_replace("    { label: 'Schuldenstand 2025 (Plan)', val: fmtT(s2025), color: '#10b981' },",
             "    { label: 'Schuldenstand Ende 2025', val: fmtT(s2025), color: '#10b981' },",
             "KPI Schuldenstand")

JS = r"""
// -- Kreditaufnahme und Tilgung (Finanzierungstaetigkeit, patch_finanzierung_schulden.py, 04.12.2026) --
function _renderFinanzierung() {
  var el = document.getElementById('finanzierung-body');
  if (!el || !DATA.finanzierung || !DATA.finanzierung.length) return;
  var F = DATA.finanzierung;
  function fT(v) {
    if (!v) return '&ndash;';
    return Math.round(v / 1000).toLocaleString('de-DE') + ' T&euro;';
  }
  var kipg = 0, kasse = [];
  var h = '<div style="overflow-x:auto"><table class="w-full text-sm"><thead><tr class="text-slate-400 text-xs">'
    + '<th class="text-left py-1 pr-2">Jahr</th><th class="text-right py-1 px-2">Kredit&shy;aufnahme</th>'
    + '<th class="text-right py-1 px-2">Tilgung</th><th class="text-left py-1 pl-2">Grundlage</th></tr></thead><tbody>';
  for (var i = 0; i < F.length; i++) {
    var r = F[i];
    kipg += r.kreditaufnahme || 0;
    if (r.kassenkredit_aufnahme) kasse.push(r);
    h += '<tr class="border-t border-slate-700">'
      + '<td class="py-1 pr-2">' + r.jahr + '</td>'
      + '<td class="text-right py-1 px-2 whitespace-nowrap' + (r.kreditaufnahme ? ' text-amber-300 font-medium' : '') + '">' + fT(r.kreditaufnahme) + '</td>'
      + '<td class="text-right py-1 px-2 whitespace-nowrap">' + fT(r.tilgung) + '</td>'
      + '<td class="py-1 pl-2 text-slate-400 whitespace-nowrap">' + r.grundlage + ' &middot; HH ' + r.haushaltsplan + '</td></tr>';
  }
  h += '</tbody></table></div>';
  var note = 'Aus dem Gesamtfinanzplan (Finanzierungst&auml;tigkeit); HH = Haushaltsplan, aus dem der Wert stammt. ';
  if (kipg > 0) {
    note += 'Die geplanten Kreditaufnahmen ab 2026 (zusammen ' + (kipg / 1e6).toLocaleString('de-DE', {maximumFractionDigits: 1})
      + ' Mio. &euro;) sind Kredite nach dem Th&uuml;ringer Kommunalinvestitionsprogramm (Th&uuml;rKIpG): '
      + 'Zins und Tilgung tr&auml;gt das Land, deshalb sind sie im Schuldenstand oben nicht enthalten '
      + 'und die Tilgung dieser Kredite erscheint nicht in der Tabelle. ';
  }
  for (var j = 0; j < kasse.length; j++) {
    note += 'Kassenkredit ' + kasse[j].jahr + ': ' + fT(kasse[j].kassenkredit_aufnahme) + ' aufgenommen, '
      + fT(kasse[j].kassenkredit_rueckzahlung) + ' im selben Jahr zur&uuml;ckgezahlt. ';
  }
  el.innerHTML = h + '<div class="note mt-2">' + note + '</div>';
}
(function() {
  var _origSchulden = _renderSchulden;
  _renderSchulden = function() { _origSchulden(); _renderFinanzierung(); };
})();
"""

i = content.rindex("</script>")
content = content[:i] + nl(JS) + content[i:]

assert content.count("\x60") % 2 == 0, "Backtick-Anzahl ungerade"
assert all(ord(ch) < 128 for ch in JS), "Nicht-ASCII im JS"
with open(HTML_PATH, "wb") as f:
    f.write(content.encode("utf-8"))
print("[OK] Kreditaufnahme/Tilgung im Schulden-Abschnitt eingebaut.")
