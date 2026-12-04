# -*- coding: utf-8 -*-
"""
patch_pruefbericht_tab.py - Reiter "Datenqualität" + Hinweis im Kopf (03.12.2026)

Entscheidung Tobias 03.12.2026: Ab heute gibt es einen Prüfbericht zur Datenbasis; gefundene
Fehler werden dokumentiert (Korrekturverlauf), auch kleine. Bewusst "Prüfbericht" statt
"Qualitätssiegel": Methode, Ergebnis und Grenzen offen zeigen statt nur ein Häkchen.

Daten: pruefbericht.json (pruefung/pruefbericht.py, läuft am Ende von generate_json.py), wird
für den Kopf-Hinweis beim Laden und für den Reiter beim Öffnen geholt.
"""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HTML_PATH = os.path.join(BASE_DIR, "index.html")
JS_PATH = os.path.join(BASE_DIR, "patch_pruefbericht_tab.js")

with open(HTML_PATH, "rb") as f:
    content = f.read().decode("utf-8")

if 'data-tab="pruefbericht"' in content:
    raise SystemExit("[INFO] Tab 'pruefbericht' ist schon eingebaut - nichts zu tun.")


def nl(s: str) -> str:
    return s.replace("\r\n", "\n").replace("\n", "\r\n")


def must_replace(old, new, label):
    global content
    old, new = nl(old), nl(new)
    n = content.count(old)
    if n != 1:
        raise SystemExit(f"[FEHLER] Anker '{label}' kommt {n}x vor (erwartet 1x). Abbruch ohne Aenderung.")
    content = content.replace(old, new, 1)


# 1) Hinweis im Kopf
must_replace('    <p class="text-slate-400 text-sm mt-1">Interaktives Analyse-Dashboard · kommunale Doppik (ThürKDG)</p>\n',
             '    <p class="text-slate-400 text-sm mt-1">Interaktives Analyse-Dashboard · kommunale Doppik (ThürKDG)</p>\n'
             '    <button type="button" id="pb-siegel" class="hidden" onclick="pbOeffnen()" title="Prüfbericht zur Datenbasis öffnen"></button>\n',
             "Kopf")

# 2) Reiter (mobil + Desktop)
must_replace('  <div class="mobile-tab-item" data-tab="foerderung">F&ouml;rderung &amp; Vergabe <span class="text-amber-400 text-[10px]">Entwurf</span></div>\n',
             '  <div class="mobile-tab-item" data-tab="foerderung">F&ouml;rderung &amp; Vergabe <span class="text-amber-400 text-[10px]">Entwurf</span></div>\n'
             '  <div class="mobile-tab-item" data-tab="pruefbericht">Datenqualit&auml;t</div>\n',
             "mobile tab")
must_replace('  <div class="tab" data-tab="foerderung">F&ouml;rderung &amp; Vergabe <span class="text-amber-400 text-[10px] align-top">Entwurf</span></div>\n',
             '  <div class="tab" data-tab="foerderung">F&ouml;rderung &amp; Vergabe <span class="text-amber-400 text-[10px] align-top">Entwurf</span></div>\n'
             '  <div class="tab" data-tab="pruefbericht">Datenqualit&auml;t</div>\n',
             "desktop tab")

# 3) Container
must_replace('<div id="tab-foerderung" class="hidden"></div>\n',
             '<div id="tab-foerderung" class="hidden"></div>\n<div id="tab-pruefbericht" class="hidden"></div>\n',
             "tab container")

# 4) Umschalten
must_replace('"vermoegen", "investitionen", "foerderung"];',
             '"vermoegen", "investitionen", "foerderung", "pruefbericht"];',
             "TABS")
must_replace('      if (name === "foerderung") renderFoerderung();\n',
             '      if (name === "foerderung") renderFoerderung();\n'
             '      if (name === "pruefbericht") renderPruefbericht();\n',
             "render switch")

# 5) Programmcode vor das letzte </script>
with open(JS_PATH, encoding="utf-8") as f:
    js = f.read()
i = content.rindex("</script>")
content = content[:i] + nl(js) + content[i:]

assert content.count("\x60") % 2 == 0, "Backtick-Anzahl ungerade"
with open(HTML_PATH, "wb") as f:
    f.write(content.encode("utf-8"))
print("[OK] Reiter 'Datenqualität' + Kopf-Hinweis eingebaut.")
