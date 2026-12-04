# -*- coding: utf-8 -*-
"""
repair_konten_abgeschnitten.py - abgeschnittene Kontobezeichnungen vervollständigen (04.12.2026)

Befund Prüfbericht 03.12.2026: Rund 160 Kontonamen enden mitten im Satz ("Schluesselzuweisungen
fuer"), weil die Bezeichnung im PDF auf die nächste Zeile umbricht und die Pipelines nur die
erste Zeile übernommen haben. Nur die Anzeige ist betroffen, Beträge und Kontonummern stimmen.

Verfahren: Text der PDFs (pdfplumber extract_text) aller vier Jahrgänge, Teilpläne und
Gesamtfinanzplan. Je Kontozeile wird die Bezeichnung um die folgenden reinen Textzeilen
ergänzt, bis die Zahlenzeile, die nächste Kontozeile oder eine Gliederungszeile kommt.
Übernommen wird ein Name nur, wenn er mit der bisherigen Bezeichnung beginnt (Vergleich ohne
Umlaute, Groß-/Kleinschreibung und Satzzeichen) und länger ist. Schreibweise (Umlaute oder
ae/oe/ue) richtet sich nach der bisherigen Bezeichnung.

Aufruf:  python repair_konten_abgeschnitten.py [--db <pfad>] [--apply]   (ohne --apply nur Anzeige)
"""
import argparse
import json
import os
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from glob import glob

import pdfplumber

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE_DIR, "pruefung"))
import zweitlesung as zw  # noqa: E402  (Seitenbereiche, Zeilenmuster, Zahlenerkennung)

ENDE = re.compile(r"(\s(u\.|und|von|vom|der|des|für|fuer|an|aus|zur|zum|bei|mit|nach|d\.)|[-,/(])\s*$", re.I)
ZAHLREST = re.compile(r"(?:\s+(?:-?\d{1,3}(?:\.\d{3})*(?:,\d{2})?|-)){4,}\s*$")
UML = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss"})


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.translate(UML).lower())


def textteil(zeile):
    """Zeile ohne die Zahlen am Ende."""
    teile = zeile.split()
    n = len(zw.zahlen_am_ende(zeile))
    return " ".join(teile[:len(teile) - n]) if n else zeile.strip()


def namen_aus_pdf(pfad, seiten, konto_re, gruppe_re, konto_von):
    """{konto7: [vollständiger Name, ...]} aus den Kontozeilen der Seiten."""
    res = defaultdict(list)
    with pdfplumber.open(pfad) as pdf:
        for pi in seiten(len(pdf.pages)):
            zeilen = (pdf.pages[pi].extract_text() or "").split("\n")
            for i, z in enumerate(zeilen):
                m = konto_re.match(z.strip())
                if not m:
                    continue
                name = textteil(m.group(m.lastindex)).strip()
                if len(zw.zahlen_am_ende(z)) < 6:
                    for j in range(i + 1, min(i + 4, len(zeilen))):
                        nxt = zeilen[j].strip()
                        if konto_re.match(nxt) or gruppe_re.match(nxt):
                            break
                        t = textteil(nxt)
                        if t:
                            name = (name + " " + t).strip()
                        if len(zw.zahlen_am_ende(nxt)) >= 6:
                            break
                res[konto_von(m)].append(name)
    return res


def sammle(jahre):
    alle = defaultdict(list)
    for ed in jahre:
        print(f"  HH {ed} lesen ...", flush=True)
        f, s0, s1 = zw.GFP[ed]
        for k, v in namen_aus_pdf(os.path.join(BASE_DIR, f), lambda n: range(s0, min(s1 + 1, n)),
                                  zw.GFP_KONTO, zw.GFP_GRUPPE, lambda m: m.group(1)).items():
            alle[k] += v
        for pfad in sorted(glob(os.path.join(BASE_DIR, zw.CHUNKS[ed], "tp_*.pdf"))):
            for k, v in namen_aus_pdf(pfad, lambda n: range(n), zw.TP_KONTO, zw.TP_GRUPPE,
                                      lambda m: m.group(2).zfill(7)).items():
                alle[k] += v
    return alle


# Im PDF ohne Trennstrich umbrochene Wörter, beim Zusammenfügen entstanden
GETRENNT = {"Wohn form": "Wohnform", "Energie verbrauch": "Energieverbrauch",
            "Eingliederungs hilfe": "Eingliederungshilfe", "Einglied.- hilfe": "Einglied.-hilfe",
            "- ,": "-,", ",Kostenersatz": ", Kostenersatz"}


def glaetten(c):
    for a, b in GETRENNT.items():
        c = c.replace(a, b)
    # "bürgerlich- rechtlich" -> "bürgerlich-rechtlich"; Ergänzungsstrich vor und/u./oder/bzw. bleibt
    return re.sub(r"(\w)- (?!(?:und|u\.|oder|bzw\.?)(?:\s|$)|i\.)([a-zäöü])", r"\1-\2", c)


def vorschlag(alt, kandidaten):
    """Vollständige Fassung aus dem PDF oder None. Passt, wenn die bisherige Bezeichnung (ohne
    hängenden Bindestrich) der Anfang der PDF-Fassung ist - oder, wenn ihr der Anfang fehlt
    (beginnt klein oder mit '/'), in ihr vorkommt."""
    kern = re.sub(r"[\s\-–]+$", "", alt)
    na = norm(kern)
    haengt = kern != alt.rstrip()
    ohne_anfang = bool(re.match(r"[a-zäöü/]", alt)) and len(na) >= 8
    passend = []
    for c in kandidaten:
        nc = norm(c)
        if ZAHLREST.search(c) or "(cid:" in c or not na:
            continue
        if not (nc.startswith(na) or (ohne_anfang and na in nc)):
            continue
        if len(nc) > len(na) or (haengt and nc == na):
            passend.append(c)
    if not passend:
        return None
    # vollständig wirkende Fassung zuerst, dann die häufigste, dann die längste
    zaehl = Counter(passend)
    c = sorted(zaehl.items(), key=lambda kv: (bool(ENDE.search(kv[0])), -kv[1], -len(kv[0])))[0][0]
    if not re.search(r"[äöüÄÖÜß]", alt) and re.search(r"(ae|oe|ue|ss)", alt):
        c = c.translate(UML)
    c = glaetten(c)
    return None if c == alt else c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=os.environ.get("HAUSHALT_DB") or os.path.join(BASE_DIR, "suhl_haushalt_2025.db"))
    ap.add_argument("--jahr", type=int, action="append")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--cache", help="JSON-Datei für die gelesenen Kandidaten (spart das erneute Lesen der PDFs)")
    a = ap.parse_args()
    con = sqlite3.connect(a.db)
    kurz = [(k, b) for k, b in con.execute("SELECT konto_nummer, bezeichnung FROM konten")
            if b and ENDE.search(b) and not ZAHLREST.search(b)]
    print(f"{len(kurz)} abgeschnittene Bezeichnungen")
    if a.cache and os.path.exists(a.cache):
        alle = json.load(open(a.cache, encoding="utf-8"))
    else:
        alle = sammle(a.jahr or sorted(zw.CHUNKS))
        if a.cache:
            json.dump(alle, open(a.cache, "w", encoding="utf-8"), ensure_ascii=False)
    neu, offen = [], []
    for k, b in sorted(kurz):
        v = vorschlag(b, alle.get(k, []))
        (neu if v else offen).append((k, b, v))
    for k, b, v in neu:
        print(f"  {k}: {b!r}\n        -> {v!r}")
    print(f"{len(neu)} vervollständigt, {len(offen)} ohne Fortsetzung im PDF:")
    for k, b, _ in offen:
        print(f"  {k}: {b!r}  (Kandidaten: {sorted(set(alle.get(k, [])))[:3]})")
    if a.apply:
        con.executemany("UPDATE konten SET bezeichnung=? WHERE konto_nummer=?", [(v, k) for k, _, v in neu])
        con.commit()
        print(f"[OK] {len(neu)} Bezeichnungen aktualisiert")


if __name__ == "__main__":
    main()
