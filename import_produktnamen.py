"""
import_produktnamen.py — echte Produktbezeichnungen aus den HH-Plan-PDFs in die DB.

Bis 2026-12-02 hiessen alle 6-stelligen Produkte in `produkte` nur "Produkt 126020" usw.
Die ETL hat die Namen nie uebernommen. Folge: Top-N-Listen zeigten nur Nummern, und
Fragen nach Straßenbeleuchtung, Stadtrat oder Sporthallen fanden keinen Treffer.

Quellen (in dieser Reihenfolge, erster Treffer gewinnt):
  1. Produktuebersicht "Produkt Leistung Bezeichnung" im HH-Plan 2026 (S. 13-19)
  2. dieselbe Uebersicht im HH-Plan 2025
  3. Produktseiten "Produkt: 2163000000 - <Name>" in HH-Plan 2025 und pdf_chunks*
     (fuer Produkte, die es 2025/2026 nicht mehr gibt)

Aendert nur `produkte.bezeichnung` von 6-stelligen Produkten, deren Name noch der
Platzhalter "Produkt <Nr>" ist (mit --alle: auch vorhandene Namen ueberschreiben).
Danach: python generate_json.py

  python import_produktnamen.py            # Vorschau
  python import_produktnamen.py --schreiben
"""
import glob
import os
import re
import sqlite3
import sys

import pymupdf

BASIS = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASIS, "suhl_haushalt_2025.db")
PDF_2026 = os.path.join(BASIS, "knowledge", "HH-Plan Stadt Suhl 2026", "HHPlan 2026.pdf")
PDF_2025 = os.path.join(BASIS, "knowledge", "HH-Plan Stadt Suhl 2025.pdf")


def bereinige(name):
    return re.sub(r"\s+", " ", name).strip()


def aus_produktuebersicht(pfad):
    """Seiten mit 'Produkt Leistung Bezeichnung': Zeile mit 6-stelliger Nummer,
    die naechste nichtleere Zeile ist der Name."""
    doc = pymupdf.open(pfad)
    namen = {}
    for i in range(min(40, doc.page_count)):
        text = doc[i].get_text()
        if not re.search(r"Produkt\s+Leistung", text):
            continue
        zeilen = [z.strip() for z in text.split("\n")]
        for j, z in enumerate(zeilen):
            if not re.fullmatch(r"\d{6}", z):
                continue
            k = j + 1
            while k < len(zeilen) and not zeilen[k]:
                k += 1
            if k < len(zeilen) and not re.fullmatch(r"\d{4,6}", zeilen[k]):
                namen.setdefault(z, bereinige(zeilen[k]))
    return namen


def aus_produktseiten(pfade, gesucht):
    """'Produkt: 2163000000 - Regelschule ...' (10-stellig = 6-stellig + 0000)."""
    namen = {}
    for pfad in pfade:
        try:
            doc = pymupdf.open(pfad)
        except Exception:
            continue
        for seite in doc:
            for m in re.finditer(r"(\d{6})0000\s*-\s*([^\n]+)", seite.get_text()):
                if m.group(1) in gesucht:
                    namen.setdefault(m.group(1), bereinige(m.group(2)))
        if gesucht <= set(namen):
            break
    return namen


def main():
    schreiben = "--schreiben" in sys.argv
    alle = "--alle" in sys.argv
    con = sqlite3.connect(DB)
    produkte = {r[0]: r[1] for r in con.execute(
        "SELECT produkt_nummer, bezeichnung FROM produkte WHERE LENGTH(produkt_nummer) = 6")}

    namen = aus_produktuebersicht(PDF_2026)
    print(f"HH-Plan 2026: {len(namen)} Namen")
    for nr, name in aus_produktuebersicht(PDF_2025).items():
        namen.setdefault(nr, name)
    offen = {nr for nr in produkte if nr not in namen and nr != "000000"}
    if offen:
        chunks = sorted(glob.glob(os.path.join(BASIS, "pdf_chunks*", "*.pdf")))
        namen.update(aus_produktseiten([PDF_2025] + chunks, offen))

    aenderungen = []
    for nr, alt in sorted(produkte.items()):
        neu = namen.get(nr)
        if not neu or neu == alt:
            continue
        if alt and not alt.startswith("Produkt ") and not alle:
            continue
        aenderungen.append((nr, alt, neu))

    for nr, alt, neu in aenderungen:
        print(f"  {nr}  {alt!r:28} -> {neu}")
    ohne = sorted(nr for nr in produkte if nr != "000000" and nr not in namen)
    print(f"\n{len(aenderungen)} Aenderungen; ohne Namensquelle: {ohne}")

    if schreiben:
        con.executemany("UPDATE produkte SET bezeichnung = ? WHERE produkt_nummer = ?",
                        [(neu, nr) for nr, _, neu in aenderungen])
        con.commit()
        print("geschrieben.")
    else:
        print("Vorschau — mit --schreiben uebernehmen.")
    con.close()


if __name__ == "__main__":
    main()
