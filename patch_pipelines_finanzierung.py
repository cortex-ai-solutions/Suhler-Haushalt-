# -*- coding: utf-8 -*-
"""
patch_pipelines_finanzierung.py - Gesamtfinanzplan-Pass übernimmt die Finanzierungstätigkeit (04.12.2026)

Befund Prüfbericht 03.12.2026: Kreditaufnahme, Tilgung, Kassenkredite und durchlaufende Gelder
(Kontengruppen 69/79) stehen nur im Gesamtfinanzplan und wurden nie übernommen, weil der
GFP-Pass alle 68/69/78/79-Zeilen übersprang.

In den Teilplänen sind 69/79 ausschließlich 698xxxx/798xxxx (interne Leistungsverrechnung);
der Gesamtfinanzplan führt diese Konten nicht. Geprüft für alle vier Jahrgänge: keine
Überschneidung. Neue Regel im GFP-Pass: 68/78 (Investitionen, kommen aus den Teilplänen) und
698/798 (interne Verrechnung) weiter überspringen, alle anderen 69/79-Zeilen übernehmen.

Die Satzungsprüfungen schließen 69/79 weiterhin aus (ordentliche Ein-/Auszahlungen), ebenso
generate_json.py und der Skill.
"""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATEIEN = ["pipeline_2023.py", "pipeline_2024.py", "pipeline.py", "pipeline_2026.py"]

ALT = 'if m and w["text"][0] in ("6", "7") and w["text"][:2] not in ("68", "69", "78", "79"):'
NEU = ('# 69/79 ausser 698/798 = Finanzierungstaetigkeit (nur im GFP), seit 04.12.2026 uebernommen\n'
       '{ind}if (m and w["text"][0] in ("6", "7") and w["text"][:2] not in ("68", "78")\n'
       '{ind}        and w["text"][:3] not in ("698", "798")):')

for name in DATEIEN:
    pfad = os.path.join(BASE_DIR, name)
    raw = open(pfad, "rb").read()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8")
    if '"698", "798"' in s:
        print(f"[INFO] {name}: schon angepasst")
        continue
    n = s.count(ALT)
    if n != 1:
        raise SystemExit(f"[FEHLER] {name}: Filterzeile {n}x gefunden (erwartet 1x). Abbruch.")
    i = s.index(ALT)
    zeilenanfang = s.rindex("\n", 0, i) + 1
    ind = s[zeilenanfang:i]
    neu = NEU.format(ind=ind)
    if crlf:
        neu = neu.replace("\n", "\r\n")
    s = s[:i] + neu + s[i + len(ALT):]
    compile(s, name, "exec")
    open(pfad, "wb").write(s.encode("utf-8"))
    print(f"[OK] {name}")
