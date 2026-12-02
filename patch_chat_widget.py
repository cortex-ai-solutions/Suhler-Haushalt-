"""
patch_chat_widget.py — Haushalts-Chat (Chatbase-Agent) ins Dashboard einbinden.

Zwei-Klick-Loesung: Das Chatbase-Skript (US-Anbieter) wird erst geladen, wenn die
Besucherin nach dem Datenschutzhinweis auf "Chat starten" klickt. Vorher werden keine
Daten an Chatbase uebertragen. Die Zustimmung wird in localStorage gemerkt.

Constraints index.html (siehe CLAUDE.md): CRLF, kein Unicode in JS-Strings, keine
Template-Literals, Backtick-Anzahl gerade. Idempotent ueber den Marker.
"""
import sys

PFAD = "index.html"
MARKER = "<!-- Haushalts-Chat (Chatbase) -->"

BLOCK = r"""<!-- Haushalts-Chat (Chatbase) -->
<!-- Zwei-Klick-Loesung: Chatbase-Skript erst nach Klick auf "Chat starten" laden (patch_chat_widget.py) -->
<div id="hc-launcher" style="position:fixed;right:1.25rem;bottom:1.25rem;z-index:60;">
  <button type="button" onclick="hcToggle()"
          class="flex items-center gap-2 rounded-full bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium px-4 py-3 shadow-xl"
          aria-controls="hc-panel" title="Fragen zum Haushalt stellen">
    <span aria-hidden="true">&#x1F4AC;</span> Fragen zum Haushalt
  </button>
</div>
<div id="hc-panel" class="hidden card shadow-2xl" role="dialog" aria-labelledby="hc-titel"
     style="position:fixed;right:1.25rem;bottom:5rem;z-index:60;width:min(23rem,calc(100vw - 2.5rem));padding:1rem 1.1rem;">
  <div class="flex items-start justify-between gap-3 mb-2">
    <div id="hc-titel" class="font-semibold text-slate-100 text-sm">Haushalts-Assistent <span class="tag tag-ermessen ml-1">Beta</span></div>
    <button type="button" onclick="hcClose()" class="text-slate-400 hover:text-white text-xl leading-none px-1" title="Schlie&szlig;en">&times;</button>
  </div>
  <p class="text-sm text-slate-300 mb-3">
    Stellen Sie Fragen zum Haushalt der Stadt Suhl, z.&nbsp;B. &bdquo;Was kostet die Feuerwehr 2026?&ldquo; oder
    &bdquo;Wie haben sich die Sozialkosten entwickelt?&ldquo;. Die Antworten beruhen auf den ausgewerteten
    Haushaltspl&auml;nen; verbindlich sind allein die beschlossenen Haushaltssatzungen und -pl&auml;ne.
  </p>
  <div class="text-xs text-slate-400 bg-slate-900/60 border border-slate-700 rounded-lg p-3 mb-3 leading-relaxed">
    <span class="font-semibold text-slate-300">Datenschutz:</span>
    Der Chat wird von Chatbase, Inc. (USA) bereitgestellt und erst geladen, wenn Sie auf &bdquo;Chat starten&ldquo;
    klicken. Dann werden Ihre IP-Adresse, technische Angaben zu Ihrem Browser und Ihre Eingaben an Chatbase
    &uuml;bertragen und dort verarbeitet, auch in den USA. Bitte geben Sie keine pers&ouml;nlichen Daten ein.
    <a href="https://www.chatbase.co/legal/privacy" target="_blank" rel="noopener" class="text-sky-400 hover:underline">Datenschutzhinweise von Chatbase</a>
    &middot;
    <a href="https://www.cortex-ai.de/datenschutzerklarung/" target="_blank" rel="noopener" class="text-sky-400 hover:underline">Datenschutz</a>
    &middot;
    <a href="https://www.cortex-ai.de/impressum/" target="_blank" rel="noopener" class="text-sky-400 hover:underline">Impressum</a>
    (Cortex AI Solutions)
  </div>
  <div class="flex items-center justify-between gap-3">
    <button type="button" onclick="hcWiderruf()" class="text-xs text-slate-500 hover:text-slate-300 underline">Zustimmung widerrufen</button>
    <button type="button" onclick="hcStart()"
            class="rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium px-4 py-2">Chat starten</button>
  </div>
</div>
<script>
var HC_AGENT = 'j2SJFFWtc1Y8a8r8uuPRm';
var HC_ZUSTIMMUNG = 'haushalt_chat_zustimmung';
window.hcGeladen = false;

function hcZugestimmt() {
  try { return localStorage.getItem(HC_ZUSTIMMUNG) === 'ja'; } catch (e) { return false; }
}

function hcToggle() {
  if (window.hcGeladen) { hcOeffnen(); return; }
  if (hcZugestimmt()) { hcStart(); return; }
  document.getElementById('hc-panel').classList.toggle('hidden');
}

function hcClose() {
  document.getElementById('hc-panel').classList.add('hidden');
}

function hcWiderruf() {
  try { localStorage.removeItem(HC_ZUSTIMMUNG); } catch (e) {}
  if (window.hcGeladen) { location.reload(); return; }
  hcClose();
}

function hcOeffnen() {
  try {
    if (window.chatbase && typeof window.chatbase.open === 'function') { window.chatbase.open(); }
  } catch (e) {}
}

function hcStart() {
  try { localStorage.setItem(HC_ZUSTIMMUNG, 'ja'); } catch (e) {}
  hcClose();
  if (window.hcGeladen) { hcOeffnen(); return; }
  window.hcGeladen = true;
  // Offizieller Chatbase-Einbettungscode, ohne Arrow-/Spread-Syntax umgeschrieben
  if (!window.chatbase || window.chatbase('getState') !== 'initialized') {
    var hcQueue = function () {
      if (!hcQueue.q) { hcQueue.q = []; }
      hcQueue.q.push(arguments);
    };
    window.chatbase = new Proxy(hcQueue, {
      get: function (target, prop) {
        if (prop === 'q') { return target.q; }
        return function () {
          var args = Array.prototype.slice.call(arguments);
          return target.apply(null, [prop].concat(args));
        };
      }
    });
  }
  var s = document.createElement('script');
  s.src = 'https://www.chatbase.co/embed.min.js';
  s.id = HC_AGENT;
  s.domain = 'www.chatbase.co';
  s.onload = function () {
    // Sobald die Chatbase-Blase da ist, den eigenen Knopf ausblenden und den Chat oeffnen
    var versuche = 0;
    var t = setInterval(function () {
      versuche++;
      if (document.getElementById('chatbase-bubble-button')) {
        document.getElementById('hc-launcher').style.display = 'none';
        hcOeffnen();
        clearInterval(t);
      } else if (versuche > 20) {
        clearInterval(t);
      }
    }, 300);
  };
  document.body.appendChild(s);
}
</script>
<!-- Ende Haushalts-Chat -->
"""


def main():
    raw = open(PFAD, "rb").read()
    text = raw.decode("utf-8")
    if MARKER in text:
        print("Widget bereits eingebaut, nichts zu tun.")
        return
    block = BLOCK.replace("\r\n", "\n").replace("\n", "\r\n")
    anker = "</body>"
    assert text.count(anker) == 1, "genau ein </body> erwartet"
    script = block[block.index("<script>"):block.index("</script>")]
    assert all(ord(c) < 128 for c in script), "Nicht-ASCII-Zeichen im JS"
    assert "`" not in block
    neu = text.replace(anker, block + anker)
    assert neu.count("`") % 2 == 0
    open(PFAD, "wb").write(neu.encode("utf-8"))
    print("Widget eingebaut (%d Zeichen)." % len(block))


if __name__ == "__main__":
    sys.exit(main())
