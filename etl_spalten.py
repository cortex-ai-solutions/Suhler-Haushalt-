"""
etl_spalten.py - Zuordnung der Betraege zu den Jahresspalten (alle HH-Plan-Pipelines)

Die Betraege in den HH-Plan-PDFs stehen rechtsbuendig. Bis 2026-12-03 ordneten die
Pipelines sie ueber die LINKE Kante (x0) einer festen Spaltengrenze zu. Lange Zahlen
beginnen aber links dieser Grenze und rutschten so eine Spalte nach links, wo sie den
richtigen Wert ueberschrieben. Beispiel HH-Plan 2025, Konto 365500.5599100:
"0" (Plan 2025) wurde von "10.311.000" (Finanzplanung 2026) ueberschrieben - daher die
KK5-Abweichung 2025 (+5,5 Mio. EUR) und die unzuverlaessige Finanzplanung.

Jetzt: Zuordnung ueber die RECHTE Kante (x1). Die Kanten liegen je Ausgabe fest
(gemessen per pdfplumber); einzelne Seiten sind als Ganzes verschoben (HH-Plan 2023
um +8 bzw. +25 px, HH-Plan 2024 Gesamtfinanzplan um -14 px), deshalb wird der
Versatz je Seite bestimmt.
"""

import re

ZAHL_RE = re.compile(r"^-?[\d.]+(,\d+)?-?$")
WERT_RE = re.compile(r"^(-?[\d.]+(,\d+)?-?|[-–])$")  # wie ZAHL_RE, dazu "-" fuer 0


def seiten_versatz(words, kanten, x_min=250, max_versatz=40):
    """Versatz (px), um den die Wertespalten dieser Seite gegenueber `kanten` verschoben
    sind: der Versatz, bei dem die meisten Zahlen (+-2 px) auf einer Kante enden."""
    x1s = [w["x1"] for w in words if w["x0"] > x_min and ZAHL_RE.match(w["text"])]
    if len(x1s) < 3:
        return 0
    best_n, best_s = -1, 0
    for s in range(-max_versatz, max_versatz + 1):
        n = sum(1 for x in x1s if min(abs(x - k - s) for k in kanten) <= 2)
        if n > best_n or (n == best_n and abs(s) < abs(best_s)):
            best_n, best_s = n, s
    return best_s


def spalte(w, kanten, versatz, toleranz=8):
    """Index der Wertespalte fuer ein Wort (nur Betraege), sonst None."""
    if not WERT_RE.match(w["text"]):
        return None
    d = [abs(w["x1"] - k - versatz) for k in kanten]
    i = min(range(len(kanten)), key=d.__getitem__)
    return i if d[i] <= toleranz else None
