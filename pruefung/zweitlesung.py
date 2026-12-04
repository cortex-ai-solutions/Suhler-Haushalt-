"""
zweitlesung.py - Zweites, unabhaengiges Leseverfahren fuer die Haushaltsplaene (seit 2026-12-03)

Die Pipelines ordnen Betraege ueber ihre Position auf der Seite (Koordinaten) den Spalten zu.
Dieses Skript liest dieselben PDFs ohne Koordinaten: je Kontozeile die letzten 6 Zahlen in
Textreihenfolge (pdfplumber extract_text). Fehler, die nur eines der beiden Verfahren macht,
fallen im Vergleich auf. Zusaetzlich: Investitionszeilen des Gesamtfinanzplans gegen die
Summe der Teilfinanzplaene.

Laufzeit: einige Minuten je Jahrgang. Laufen lassen bei jedem neuen Haushaltsplan und nach
jeder Aenderung an einer Pipeline. Ergebnis: pruefung/zweitlesung_ergebnis.json, das
pruefbericht.py in den Pruefbericht uebernimmt.

Aufruf:  python pruefung/zweitlesung.py [--db <pfad>] [--jahr 2026] [-v]
"""
import argparse
import json
import os
import re
import sqlite3
from collections import defaultdict
from datetime import date
from glob import glob

import pdfplumber

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HIER = os.path.join(BASE, "pruefung")
ERGEBNIS = os.path.join(HIER, "zweitlesung_ergebnis.json")

CHUNKS = {2023: "pdf_chunks_2023", 2024: "pdf_chunks_2024", 2025: "pdf_chunks", 2026: "pdf_chunks_2026"}
# Gesamtfinanzplan: Datei und Seitenbereich (0-basiert, inklusive) im Chunk
GFP = {2023: ("pdf_chunks_2023/00_Gesamtfinanzplan.pdf", 0, 16),
       2024: ("pdf_chunks_2024/00_3_Gesamtproduktplan.pdf", 26, 51),
       2025: ("pdf_chunks/00_3_Gesamtproduktplan.pdf", 26, 40),
       2026: ("pdf_chunks_2026/00_3_Gesamtproduktplan.pdf", 26, 43)}

TP_KONTO = re.compile(r"^(\d{5,6})\.(\d{6,7})\b(.*)$")
GFP_KONTO = re.compile(r"^(\d{7})\s+(.*)$")
NUM_RE = re.compile(r"^-?\d{1,3}(?:\.\d{3})*(?:,\d+)?-?$")
TP_GRUPPE = re.compile(r"^([a-z]\)|\d+\.(\s|$)|[+–-] )")
GFP_GRUPPE = re.compile(r"^(\d+\.|[a-z]\))\s")


def spalten(ed):
    return [(ed - 2, "IST_ERGEBNIS"), (ed - 1, "ANSATZ_VORJAHR"), (ed, "PLAN_ANSATZ"),
            (ed + 1, "FINANZPLANUNG"), (ed + 2, "FINANZPLANUNG"), (ed + 3, "FINANZPLANUNG")]


def zahlen_am_ende(text):
    out = []
    for t in reversed(text.split()):
        if NUM_RE.match(t) or t in ("-", "–"):
            out.append(t)
        else:
            break
    return list(reversed(out))


def wert(t):
    if t in ("-", "–"):
        return 0.0
    neg = t.startswith("-") or t.endswith("-")
    v = float(t.strip("-").replace(".", "").replace(",", "."))
    return -v if neg else v


def lies_zeilen(pdf_pfad, seiten, konto_re, gruppe_re, schluessel):
    """Liefert {schluessel: [(6 werte, seite, rohtext)]} fuer alle Kontozeilen der Seiten."""
    res = defaultdict(list)
    ohne = []
    with pdfplumber.open(pdf_pfad) as pdf:
        for pi in seiten(len(pdf.pages)):
            zeilen = (pdf.pages[pi].extract_text() or "").split("\n")
            for i, z in enumerate(zeilen):
                m = konto_re.match(z.strip())
                if not m:
                    continue
                nums = zahlen_am_ende(m.group(m.lastindex))
                j = i + 1
                while len(nums) < 6 and j < len(zeilen) and j <= i + 3:
                    nxt = zeilen[j].strip()
                    if konto_re.match(nxt) or gruppe_re.match(nxt):
                        break
                    nums = zahlen_am_ende(nxt)
                    j += 1
                if len(nums) >= 6:
                    res[schluessel(m)].append(([wert(t) for t in nums[-6:]], pi + 1, z.strip()[:120]))
                else:
                    ohne.append((schluessel(m), pi + 1))
    return res, ohne


def db_werte(con, ed, gfp):
    q = """SELECT p.produkt_nummer, k.konto_nummer, h.daten_jahr, h.wert_typ, h.betrag
           FROM haushaltswerte h JOIN produkte p ON p.id=h.produkt_id JOIN konten k ON k.id=h.konto_id
           WHERE h.haushaltsplan_jahr=? AND p.produkt_nummer """ + ("= '000000'" if gfp else "<> '000000'")
    db = defaultdict(dict)
    for p, k, dj, wt, b in con.execute(q, (ed,)):
        db[k if gfp else (p, k)][(dj, wt)] = b
    return db


def vergleiche(txt, db, cols):
    gleich, diffs = 0, []
    for key, lst in txt.items():
        if key not in db:
            continue
        w = lst[0][0]
        for i, c in enumerate(cols):
            b = db[key].get(c)
            if b is not None and abs(b - w[i]) < 0.005:
                gleich += 1
            else:
                diffs.append({"zeile": key, "spalte": list(c), "db": b, "pdf": w[i], "seite_chunk": lst[0][1]})
    dubletten = [k for k, lst in txt.items() if len({tuple(x[0]) for x in lst}) > 1]
    return gleich, diffs, dubletten


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=os.environ.get("HAUSHALT_DB") or os.path.join(BASE, "suhl_haushalt_2025.db"))
    ap.add_argument("--jahr", type=int, action="append")
    ap.add_argument("-v", action="store_true")
    a = ap.parse_args()
    con = sqlite3.connect(a.db)
    hand = json.load(open(os.path.join(HIER, "handpruefung.json"), encoding="utf-8"))["zeilen"]
    handset = {(h["plan"], h["produkt"], h["konto"]) for h in hand}

    alt = json.load(open(ERGEBNIS, encoding="utf-8")) if os.path.exists(ERGEBNIS) else {"jahrgaenge": {}}
    jahre = a.jahr or sorted(CHUNKS)
    for ed in jahre:
        cols = spalten(ed)
        print(f"=== HH {ed}: Teilplaene lesen ...", flush=True)
        txt = defaultdict(list)
        ohne_tp = []
        for pfad in sorted(glob(os.path.join(BASE, CHUNKS[ed], "tp_*.pdf"))):
            r, o = lies_zeilen(pfad, lambda n: range(n), TP_KONTO, TP_GRUPPE,
                               lambda m: (m.group(1).zfill(6), m.group(2)))
            for k, v in r.items():
                txt[k].extend(v)
            ohne_tp += o
        db = db_werte(con, ed, gfp=False)
        g_tp, d_tp, dup_tp = vergleiche(txt, db, cols)
        nur_db_tp = sorted(set(db) - set(txt))
        nur_txt_tp = sorted(set(txt) - set(db))

        print(f"=== HH {ed}: Gesamtfinanzplan lesen ...", flush=True)
        f, s0, s1 = GFP[ed]
        gtxt, ohne_gfp = lies_zeilen(os.path.join(BASE, f), lambda n: range(s0, min(s1 + 1, n)), GFP_KONTO, GFP_GRUPPE,
                                     lambda m: m.group(1))
        gdb = db_werte(con, ed, gfp=True)
        g_gfp, d_gfp, dup_gfp = vergleiche(gtxt, gdb, cols)
        nur_db_gfp = sorted(set(gdb) - set(gtxt))
        nur_txt_gfp = sorted(set(gtxt) - set(gdb))

        # Investive Zeilen (68/78) des Gesamtfinanzplans stehen nicht auf 000000: Summe ueber alle Produkte
        # der Teilfinanzplaene muss gleich sein. Finanzierungszeilen (69/79 ausser 698/798) liegen seit
        # 04.12.2026 auf 000000 und werden oben direkt verglichen; was hier noch landet, fehlt in der DB.
        inv_gleich, inv_diff, finanzierung = 0, [], []
        for k in nur_txt_gfp:
            if k[:2] not in ("68", "69", "78", "79"):
                continue
            w = gtxt[k][0][0]
            summen = [con.execute("""SELECT COALESCE(SUM(h.betrag),0) FROM haushaltswerte h
                        JOIN konten k ON k.id=h.konto_id JOIN produkte p ON p.id=h.produkt_id
                        WHERE h.haushaltsplan_jahr=? AND h.daten_jahr=? AND h.wert_typ=? AND k.konto_nummer=?
                          AND p.produkt_nummer<>'000000'""", (ed, dj, wt, k)).fetchone()[0] for dj, wt in cols]
            if k[:2] in ("69", "79") and not any(summen):
                finanzierung.append({"konto": k, "pdf": w, "text": gtxt[k][0][2]})
                continue
            for i, c in enumerate(cols):
                if abs(summen[i] - w[i]) < 0.5:
                    inv_gleich += 1
                else:
                    inv_diff.append({"konto": k, "spalte": list(c), "summe_tp": summen[i], "gfp": w[i]})
        nur_txt_gfp_rest = [k for k in nur_txt_gfp if k[:2] not in ("68", "69", "78", "79")]

        def hand_oder_offen(keys, gfp):
            h, o = [], []
            for k in keys:
                prod, konto = ("000000", k) if gfp else k
                (h if (ed, prod, konto) in handset else o).append([prod, konto])
            return h, o

        hand_tp, offen_tp = hand_oder_offen(nur_db_tp, False)
        hand_gfp, offen_gfp = hand_oder_offen(nur_db_gfp, True)
        werte_hand = sum(len(db[tuple(k)]) for k in hand_tp) + sum(len(gdb[k[1]]) for k in hand_gfp)
        werte_db = con.execute("SELECT COUNT(*) FROM haushaltswerte WHERE haushaltsplan_jahr=?", (ed,)).fetchone()[0]
        bestaetigt = g_tp + g_gfp
        e = {
            "geprueft_am": date.today().isoformat(),
            "werte_db": werte_db,
            "werte_bestaetigt": bestaetigt,
            "werte_handgeprueft": werte_hand,
            "werte_ungeklaert": werte_db - bestaetigt - werte_hand,
            "abweichungen": len(d_tp) + len(d_gfp),
            "teilplaene": {"kontozeilen_pdf": len(txt), "kontozeilen_db": len(db), "werte_gleich": g_tp,
                           "abweichungen": d_tp[:50], "nur_db_offen": offen_tp, "nur_db_handgeprueft": hand_tp,
                           "nur_pdf": [list(k) for k in nur_txt_tp], "dubletten_widerspruechlich": [list(k) for k in dup_tp],
                           "zeilen_ohne_6_werte": len(ohne_tp)},
            "gesamtfinanzplan": {"kontozeilen_pdf": len(gtxt), "kontozeilen_db": len(gdb), "werte_gleich": g_gfp,
                                 "abweichungen": d_gfp[:50], "nur_db_offen": offen_gfp, "nur_db_handgeprueft": hand_gfp,
                                 "nur_pdf_sonstige": nur_txt_gfp_rest, "dubletten_widerspruechlich": dup_gfp},
            "investitionen_gfp_gegen_teilplaene": {"werte_gleich": inv_gleich, "abweichungen": inv_diff[:50]},
            "finanzierung_nur_gfp": {"zeilen": len(finanzierung), "beispiele": finanzierung[:10]},
        }
        alt["jahrgaenge"][str(ed)] = e
        print(f"  {werte_db} Werte in der DB: {bestaetigt} bestaetigt, {werte_hand} von Hand geprueft, "
              f"{e['werte_ungeklaert']} ungeklaert, {e['abweichungen']} Abweichungen")
        print(f"  Investitionszeilen GFP = Summe Teilplaene: {inv_gleich} gleich, {len(inv_diff)} verschieden; "
              f"Finanzierungszeilen nur im GFP: {len(finanzierung)}")
        if offen_tp or offen_gfp or nur_txt_tp or nur_txt_gfp_rest:
            print("  OFFEN:", offen_tp, offen_gfp, "nur PDF:", nur_txt_tp[:10], nur_txt_gfp_rest[:10])
        if a.v:
            for d in (d_tp + d_gfp + inv_diff)[:40]:
                print("   ", d)

    alt["stand"] = date.today().isoformat()
    alt["verfahren"] = ("pdfplumber extract_text, je Kontozeile die letzten 6 Zahlen in Textreihenfolge; "
                        "unabhaengig von der Koordinaten-Zuordnung der Pipelines")
    with open(ERGEBNIS, "w", encoding="utf-8") as fh:
        json.dump(alt, fh, ensure_ascii=False, indent=1)
    print("geschrieben:", ERGEBNIS)


if __name__ == "__main__":
    main()
