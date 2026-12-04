"""
repair_konten_zahlenreste.py - Zahlenreste in Kontobezeichnungen entfernen (2026-12-03)

Gefunden beim ersten Pruefbericht (pruefung/pruefbericht.py, Pruefung "kontonamen"):
24 von 1.347 Kontobezeichnungen enthielten am Ende die sechs Betraege der Zeile, z. B.
"Investitionszuwendungen vom Land 0,00 0 310 0 0 0". Ursache: Bei diesen Zeilen stand der
Name im PDF so dicht an den Betraegen, dass die Pipeline sie beim ersten Sehen des Kontos
mit in den Namen uebernommen hat (konten.bezeichnung wird nur einmal gesetzt).
Die Betraege selbst waren richtig zugeordnet; betroffen war nur der angezeigte Name.

Entfernt werden nur Folgen von mindestens 4 Zahlen-Token am Ende des Namens.
Nur die Spalte konten.bezeichnung wird geaendert.

Aufruf:  python repair_konten_zahlenreste.py           (Probelauf, zeigt die Aenderungen)
         python repair_konten_zahlenreste.py --apply   (ausfuehren)
"""
import os
import re
import sqlite3
import sys

DB = os.environ.get("HAUSHALT_DB") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "suhl_haushalt_2025.db")
TOKEN = r"(?:-?\d{1,3}(?:\.\d{3})*(?:,\d{2})?|-)"
REST = re.compile(r"(?:\s+" + TOKEN + r"){4,}\s*$")

con = sqlite3.connect(DB)
aenderungen = []
for kid, nr, bez in con.execute("SELECT id, konto_nummer, bezeichnung FROM konten"):
    if bez and REST.search(bez):
        aenderungen.append((REST.sub("", bez).strip(), kid, nr, bez))
for neu, _, nr, alt in aenderungen:
    print(f"{nr}: {alt!r} -> {neu!r}")
print(len(aenderungen), "Bezeichnungen")
if "--apply" in sys.argv:
    con.executemany("UPDATE konten SET bezeichnung=? WHERE id=?", [(a[0], a[1]) for a in aenderungen])
    con.commit()
    print("ausgefuehrt")
