"""
testlauf_abfrage.py — Regressionstest fuer den Haushalts-Skill (skill/budget_query.py).

  python tests/testlauf_abfrage.py            # lokal: Skill + lokale DB (vor jedem Deploy)
  python tests/testlauf_abfrage.py --live     # gegen den Abfragedienst (URL + Key aus api/.env:
                                              #   HAUSHALT_API_URL=https://.../api/frage, HAUSHALT_API_KEY=...)
  python tests/testlauf_abfrage.py -k IV      # nur Faelle, deren ID mit IV beginnt
  python tests/testlauf_abfrage.py -v         # Antworten der fehlgeschlagenen Faelle mit ausgeben

Faelle: tests/testfaelle_abfrage.json. Exit-Code 1, wenn ein Fall fehlschlaegt.
"""
import argparse
import importlib.util
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASIS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAELLE = os.path.join(BASIS, "tests", "testfaelle_abfrage.json")


def lokaler_frager():
    os.environ.setdefault("BUDGET_DB_PATH", os.path.join(BASIS, "suhl_haushalt_2025.db"))
    spec = importlib.util.spec_from_file_location("budget_query", os.path.join(BASIS, "skill", "budget_query.py"))
    bq = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bq)

    def frage(text):
        con = bq.get_con()
        try:
            result, err = bq.dispatch(text, False, con)
        finally:
            con.close()
        if err:
            return "fehler", err
        return result["type"], result["text"]
    return frage


def live_frager():
    # Server-Details bewusst nicht im (oeffentlichen) Repo, sondern in der gitignorierten api/.env
    pfad = os.path.join(BASIS, "api", ".env")
    werte = {}
    for zeile in open(pfad, encoding="utf-8"):
        if "=" in zeile and not zeile.startswith("#"):
            k, v = zeile.split("=", 1)
            werte[k.strip()] = v.strip()
    key = werte.get("HAUSHALT_API_KEY", "")
    url = os.environ.get("HAUSHALT_API_URL") or werte.get("HAUSHALT_API_URL", "")
    if not key or not url:
        sys.exit("HAUSHALT_API_KEY und HAUSHALT_API_URL in api/.env eintragen")

    def frage(text):
        req = urllib.request.Request(url + "?q=" + urllib.parse.quote(text), headers={"X-API-Key": key})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return "http_%d" % e.code, e.read().decode("utf-8", "replace")
        time.sleep(1.1)  # Dienst drosselt global auf 60/min
        return d.get("typ"), d.get("antwort") or ""
    return frage


def pruefe(fall, typ, antwort):
    probleme = []
    soll = fall.get("typ")
    if soll and typ not in (soll if isinstance(soll, list) else [soll]):
        probleme.append("Typ %s statt %s" % (typ, soll))
    for muster in fall.get("erwartet", []):
        if not re.search(muster, antwort):
            probleme.append("fehlt: " + muster)
    for muster in fall.get("verboten", []):
        m = re.search(muster, antwort)
        if m:
            probleme.append("verboten: " + muster + "  [" + m.group(0)[:60] + "]")
    return probleme


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    ap.add_argument("-k", default="", help="nur IDs mit diesem Praefix")
    ap.add_argument("-v", action="store_true", help="Antworten fehlgeschlagener Faelle zeigen")
    args = ap.parse_args()

    faelle = [f for f in json.load(open(FAELLE, encoding="utf-8"))["faelle"] if f["id"].startswith(args.k)]
    frage = live_frager() if args.live else lokaler_frager()
    print("Modus: %s, %d Faelle" % ("live" if args.live else "lokal", len(faelle)))

    fehl = 0
    for f in faelle:
        if args.live:
            time.sleep(1.1)  # Dienst erlaubt 60 Anfragen/Minute insgesamt (sonst HTTP 429)
        typ, antwort = frage(f["frage"])
        probleme = pruefe(f, typ, antwort)
        status = "ok  " if not probleme else "FEHL"
        fehl += bool(probleme)
        print("%s %-5s %-24s %s" % (status, f["id"], typ, f["frage"]))
        for p in probleme:
            print("           - " + p)
        if probleme and args.v:
            print("\n".join("           | " + z for z in antwort.split("\n")[:25]))
    print("\n%d von %d bestanden" % (len(faelle) - fehl, len(faelle)))
    sys.exit(1 if fehl else 0)


if __name__ == "__main__":
    main()
