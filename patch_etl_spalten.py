"""
patch_etl_spalten.py - stellt die vier HH-Plan-Pipelines auf die Spaltenzuordnung
ueber die rechte Kante um (siehe etl_spalten.py, Root Cause vom 2026-12-03).

Aenderungen je Pipeline:
  - import etl_spalten, Konstanten COL_RIGHT / COL_RIGHT_GESAMT (gemessene rechte Kanten)
  - Hilfsfunktion wert_spalte(w, versatz, gesamt)
  - extract_page / extract_page_gesamt: Versatz je Seite, Betraege ueber x1
  - DB_PATH per Umgebungsvariable HAUSHALT_DB ueberschreibbar (Probelauf auf Kopie)
Idempotent: bereits gepatchte Dateien werden uebersprungen.
"""
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))

# Rechte Kanten der sechs Jahresspalten (pdfplumber, Seiten ohne Versatz)
KANTEN = {
    "pipeline_2023.py": ([323, 368, 414, 459, 505, 550], [289, 345, 402, 452, 501, 551]),
    "pipeline_2024.py": ([335, 381, 426, 471, 516, 561], [289, 345, 402, 452, 502, 551]),
    "pipeline.py":      ([335, 381, 426, 471, 516, 561], [282, 339, 393, 441, 489, 538]),
    "pipeline_2026.py": ([335, 381, 426, 471, 516, 561], [281, 337, 392, 440, 488, 536]),
}

HELFER = '''

# Rechte Kanten der Jahresspalten (rechtsbuendige Betraege), gemessen 2026-12-03.
# Zuordnung ueber x1 statt x0, Versatz je Seite - siehe etl_spalten.py.
COL_RIGHT        = {tp}
COL_RIGHT_GESAMT = {gesamt}


def wert_spalte(w, versatz, gesamt=False):
    """(daten_jahr, wert_typ) eines Betrags ueber seine rechte Kante, sonst (None, None)."""
    kanten, defs = (COL_RIGHT_GESAMT, COL_DEFS_GESAMT) if gesamt else (COL_RIGHT, COL_DEFS)
    i = etl_spalten.spalte(w, kanten, versatz)
    return (defs[i][2], defs[i][3]) if i is not None else (None, None)
'''


def patch(name):
    path = os.path.join(BASE, name)
    raw = open(path, "rb").read()
    s = raw.decode("utf-8")
    if "def wert_spalte(" in s:
        print(f"{name}: bereits gepatcht")
        return
    crlf = "\r\n" in s
    s = s.replace("\r\n", "\n")

    def rep(old, new, count):
        nonlocal s
        n = s.count(old)
        if n != count:
            sys.exit(f"{name}: erwartet {count}x, gefunden {n}x:\n{old}")
        s = s.replace(old, new)

    rep("import pdfplumber\n", "import pdfplumber\n\nimport etl_spalten\n", 1)
    rep('DB_PATH    = os.path.join(BASE_DIR, "suhl_haushalt_2025.db")',
        'DB_PATH    = os.environ.get("HAUSHALT_DB") or os.path.join(BASE_DIR, "suhl_haushalt_2025.db")', 1)

    tp, gesamt = KANTEN[name]
    anker = "def assign_column_gesamt(x: float):\n"
    i = s.index(anker)
    j = s.index("\n\n\n", i)
    s = s[:j] + HELFER.format(tp=tp, gesamt=gesamt) + s[j:]

    # Versatz je Seite (nach der Leer-Pruefung der Woerter)
    alt = "    if not words:\n        return []\n"
    k1 = s.index(alt, s.index("def extract_page("))
    s = s[:k1] + alt + "\n    versatz = etl_spalten.seiten_versatz(words, COL_RIGHT)\n" + s[k1 + len(alt):]
    k2 = s.index(alt, s.index("def extract_page_gesamt("))
    s = s[:k2] + alt + "\n    versatz = etl_spalten.seiten_versatz(words, COL_RIGHT_GESAMT, x_min=200)\n" + s[k2 + len(alt):]

    for fn, gs in (("assign_column", ""), ("assign_column_gesamt", ", gesamt=True")):
        # Werte auf der Konto-Zeile
        rep(f"""                x = round(w["x0"])
                year, wert_typ = {fn}(x)
                if year is not None""",
            f"""                year, wert_typ = wert_spalte(w, versatz{gs})
                if year is not None""", 1)
        # Werte auf der Folgezeile; Text im Wertebereich bleibt aus der Bezeichnung
        rep(f"""            x = round(w["x0"])
            year, wert_typ = {fn}(x)
            if year is not None:
                v = parse_german_number(w["text"])
                if v is not None:
                    values[(year, wert_typ)] = v
            elif pending""",
            f"""            x = round(w["x0"])
            year, wert_typ = wert_spalte(w, versatz{gs})
            if year is not None:
                v = parse_german_number(w["text"])
                if v is not None:
                    values[(year, wert_typ)] = v
            elif {fn}(x)[0] is not None:
                pass  # Text oder Zahl im Wertebereich ohne Spalte: nicht Teil der Bezeichnung
            elif pending""", 1)

    if crlf:
        s = s.replace("\n", "\r\n")
    open(path, "wb").write(s.encode("utf-8"))
    print(f"{name}: gepatcht")


if __name__ == "__main__":
    for n in KANTEN:
        patch(n)
