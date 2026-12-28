# -*- coding: utf-8 -*-
"""Haushalts-Chat im Dashboard pausieren oder wieder einschalten.

Hintergrund: Der Chatbase-Agent j2SJFFWtc1Y8a8r8uuPRm wird zeitweise fuer andere Projekte
umgewidmet (ab 26.12.2026 fuer reer). Solange er umgewidmet ist, darf der Knopf
"Fragen zum Haushalt" nicht erscheinen, sonst landen Besucher beim falschen Bot.
Sicherung des Haushalts-Stands: chatbase/sicherung_20261226/ (lokal).

Aufruf:
  python patch_chat_pause.py aus   -> Knopf ausblenden, Chatbase wird nie geladen
  python patch_chat_pause.py an    -> Knopf wieder anzeigen (erst, wenn der Agent zurueckgestellt ist)

Der erste Aufruf fuegt den Schalter HC_PAUSE ein, danach wird nur dessen Wert umgestellt.
index.html bleibt CRLF, kein Unicode im JS.
"""
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(HIER, "index.html")

if len(sys.argv) != 2 or sys.argv[1] not in ("an", "aus"):
    raise SystemExit("Aufruf: python patch_chat_pause.py an|aus")
pause = sys.argv[1] == "aus"

b = open(P, "rb").read()
crlf = b"\r\n" in b
s = b.decode("utf-8").replace("\r\n", "\n")

ANKER = "var HC_ZUSTIMMUNG = 'haushalt_chat_zustimmung';\n"
SCHALTER_AN = "var HC_PAUSE = false;"
SCHALTER_AUS = "var HC_PAUSE = true;"

if "var HC_PAUSE = " not in s:
    if s.count(ANKER) != 1:
        raise SystemExit("[FEHLER] Anker HC_ZUSTIMMUNG nicht eindeutig")
    block = (ANKER +
             "// Schalter fuer Zeiten, in denen der Chatbase-Agent anderweitig genutzt wird\n"
             "// (patch_chat_pause.py an|aus). true = Knopf ausgeblendet, Chatbase wird nicht geladen.\n"
             + SCHALTER_AUS + "\n"
             "if (HC_PAUSE) {\n"
             "  document.getElementById('hc-launcher').style.display = 'none';\n"
             "  document.getElementById('hc-panel').classList.add('hidden');\n"
             "}\n")
    s = s.replace(ANKER, block, 1)
    for alt, neu in [
        ("function hcToggle() {\n", "function hcToggle() {\n  if (HC_PAUSE) { return; }\n"),
        ("function hcStart() {\n", "function hcStart() {\n  if (HC_PAUSE) { return; }\n"),
    ]:
        if s.count(alt) != 1:
            raise SystemExit("[FEHLER] " + alt.strip())
        s = s.replace(alt, neu, 1)

alt, neu = (SCHALTER_AN, SCHALTER_AUS) if pause else (SCHALTER_AUS, SCHALTER_AN)
if s.count(alt) == 1:
    s = s.replace(alt, neu, 1)
if s.count(neu) != 1:
    raise SystemExit("[FEHLER] Schalter nicht eindeutig")

if s.count("\x60") % 2 != 0:
    raise SystemExit("[FEHLER] Backtick-Anzahl ungerade")
if crlf:
    s = s.replace("\n", "\r\n")
open(P, "wb").write(s.encode("utf-8"))
print("[OK] Haushalts-Chat", "pausiert (Knopf ausgeblendet)" if pause else "eingeschaltet")
