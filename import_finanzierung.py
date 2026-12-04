# -*- coding: utf-8 -*-
"""
import_finanzierung.py - Finanzierungstätigkeit aus dem Gesamtfinanzplan nachtragen (04.12.2026)

Befund Prüfbericht 03.12.2026: Kreditaufnahme, Tilgung, Kassenkredite und durchlaufende Gelder
(Kontengruppen 69/79 außer 698/798) stehen nur im Gesamtfinanzplan und fehlten in der DB.
Die Pipelines übernehmen sie seit patch_pipelines_finanzierung.py selbst; dieses Skript trägt
sie für die bereits eingelesenen Jahrgänge nach, ohne alles neu einzulesen.

Gelesen wird mit dem Koordinaten-Leser der jeweiligen Pipeline (extract_page_gesamt), gespeichert
auf Produkt 000000 wie die übrigen Gesamtfinanzplan-Zeilen. Prüfung danach unabhängig über
pruefung/zweitlesung.py (Textreihenfolge statt Koordinaten).

Diese Konten zählen NICHT zu den ordentlichen Ein-/Auszahlungen der Satzung; alle Summen
(generate_json.py, Skill, Prüfbericht) schließen 69/79 aus.

Aufruf:  python import_finanzierung.py [--db <pfad>] [--apply]   (ohne --apply nur Anzeige)
"""
import argparse
import importlib
import io
import os
import sqlite3
from collections import defaultdict

import pdfplumber

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PIPELINES = {2023: "pipeline_2023", 2024: "pipeline_2024", 2025: "pipeline", 2026: "pipeline_2026"}


def ist_finanzierung(konto7: str) -> bool:
    return konto7[:2] in ("69", "79") and konto7[:3] not in ("698", "798")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=os.environ.get("HAUSHALT_DB") or os.path.join(BASE_DIR, "suhl_haushalt_2025.db"))
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()

    con = sqlite3.connect(a.db)
    con.row_factory = sqlite3.Row
    gesamt_neu = 0
    for ed, modname in PIPELINES.items():
        mod = importlib.import_module(modname)
        assert mod.HAUSHALTSPLAN_JAHR == ed, (modname, mod.HAUSHALTSPLAN_JAHR)
        db = mod.DbContext(con)
        prod_id = db.get_produkt_id("000000", "Gesamtfinanzplan laufende Verwaltung", "00")
        log = io.StringIO()
        records = []
        with pdfplumber.open(mod.GESAMT_FINANZPLAN_CHUNK) as pdf:
            ende = min(mod.GESAMT_FP_END_PAGE + 1, len(pdf.pages))
            for pi in range(mod.GESAMT_FP_START_PAGE, ende):
                for rec in mod.extract_page_gesamt(pdf.pages[pi], log, f"GFP:p{pi + 1}"):
                    if ist_finanzierung(rec["konto7"]):
                        records.append(rec)

        summen = defaultdict(float)
        zeilen = []
        for rec in records:
            kid = db.get_konto_id(rec["konto7"], rec["konto_bez"])
            for (dj, wt), betrag in rec["values"].items():
                zeilen.append((ed, dj, wt, prod_id, kid, betrag))
                if wt == "PLAN_ANSATZ":
                    summen[rec["konto7"][:3]] += betrag
        vorher = con.execute("SELECT COUNT(*) FROM haushaltswerte WHERE haushaltsplan_jahr=?", (ed,)).fetchone()[0]
        con.executemany("INSERT OR IGNORE INTO haushaltswerte "
                        "(haushaltsplan_jahr, daten_jahr, wert_typ, produkt_id, konto_id, betrag) "
                        "VALUES (?, ?, ?, ?, ?, ?)", zeilen)
        nachher = con.execute("SELECT COUNT(*) FROM haushaltswerte WHERE haushaltsplan_jahr=?", (ed,)).fetchone()[0]
        gesamt_neu += nachher - vorher
        kredit = {k: v for k, v in sorted(summen.items()) if k in ("692", "694", "792", "794")}
        print(f"HH {ed}: {len(records)} Finanzierungszeilen, {nachher - vorher} neue Werte; "
              f"Plan {ed} Kredite (692/694/792/794): {kredit}")
        if log.getvalue().strip():
            print("   Leselog:", log.getvalue().strip().replace("\n", " | ")[:300])

    if a.apply:
        con.commit()
        print(f"[OK] {gesamt_neu} Werte gespeichert in {a.db}")
    else:
        con.rollback()
        print(f"[PROBE] {gesamt_neu} Werte würden gespeichert (mit --apply ausführen)")


if __name__ == "__main__":
    main()
