"""
pruefbericht.py - Pruefbericht der Datenbasis (seit 2026-12-03)

Fuehrt die schnellen Pruefungen gegen die Datenbank aus (Sekunden), uebernimmt das Ergebnis
des zweiten Leseverfahrens (zweitlesung_ergebnis.json), den Korrekturverlauf
(korrekturen.json) und schreibt pruefbericht.json fuer das Dashboard (Pruefbericht, geoeffnet ueber den
Hinweis im Kopf bzw. den Link in der Fusszeile; seit 04.12.2026 kein eigener Reiter mehr).

Grundidee: Fehler, die man noch nicht kennt, findet man nur ueber Redundanz. Jede Pruefung
vergleicht eine Zahl mit einer zweiten, unabhaengigen Stelle (Satzung, Folgejahrgang,
Summenzeile, zweites Leseverfahren). Eine fehlende, doppelte oder verschobene Zeile verletzt
mindestens eine dieser Gleichungen, egal wodurch sie entstanden ist.

Laeuft automatisch am Ende von generate_json.py. Exit-Code 1, wenn eine Pruefung fehlschlaegt
(dann nicht veroeffentlichen).

Aufruf:  python pruefung/pruefbericht.py [--db <pfad>]
"""
import argparse
import json
import os
import re
import sqlite3
import sys
from datetime import date, datetime

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HIER = os.path.join(BASE, "pruefung")
AUSGABE = os.path.join(BASE, "pruefbericht.json")
AUFFAELLIG = os.path.join(HIER, "auffaelligkeiten.json")

# Haushaltssatzung § 1 je Jahr: Ertraege, Aufwendungen (Ergebnishaushalt, ohne innere
# Leistungsverrechnung 48/58), ordentliche Einzahlungen, ordentliche Auszahlungen
# (ohne Investitions-/Finanzierungstaetigkeit), Einzahlungen und Auszahlungen fuer Investitionen.
SATZUNG = {
    2023: (129_315_250, 129_724_490, 124_088_080, 120_677_820, 7_846_620, 9_393_360),
    2024: (130_353_020, 133_802_080, 124_398_580, 123_750_200, 5_669_040, 3_506_940),
    2025: (136_395_290, 138_003_230, 130_348_500, 128_830_370, 6_017_330, 5_147_150),
    2026: (141_952_900, 144_971_430, 135_116_810, 134_286_770, 4_583_090, 7_798_730),
}
ECKWERTE = [("Erträge", "4", "('48')"), ("Aufwendungen", "5", "('58')"),
            ("Ordentliche Einzahlungen", "6", "('68','69')"), ("Ordentliche Auszahlungen", "7", "('78','79')"),
            ("Investive Einzahlungen", "68", None), ("Investive Auszahlungen", "78", None)]

PDFS = {2023: "haushalt_suhl_2023.pdf", 2024: "haushalt_suhl_2024.pdf",
        2025: "knowledge/HH-Plan Stadt Suhl 2025.pdf", 2026: "knowledge/HH-Plan Stadt Suhl 2026/HHPlan 2026.pdf"}

# Bekannte Luecken in der Quelle selbst (kein Lesefehler): (HH-Plan, Investitionsnummer, Richtung)
QUELL_LUECKEN_INVEST = {
    (2024, "2010000007", "EINZAHLUNG"): "Investitionsplan 2024, „Ausstattung Hort Schulen“: Die Maßnahmensumme "
                                        "nennt 2.000 € Einzahlungen, die zugehörige Kontozeile fehlt im PDF.",
}

# Kontonamen, die in ALLEN Fundstellen der vier Haushaltspläne abgeschnitten gedruckt sind (Spaltenbreite
# im PDF), geprüft mit repair_konten_abgeschnitten.py am 04.12.2026. Kein Lesefehler, Lücke der Quelle.
NAMEN_WIE_IM_PDF = {"6222002", "6274900", "6421000", "6424330", "6680001", "6970900", "7244310", "7249120",
                    "7292033", "7579012", "7595900", "7751026", "7970900",
                    "6421010", "7249110"}

GRENZEN = [
    {"titel": "Eigene Zuordnungen sind nicht durch Nachrechnen prüfbar",
     "text": "Was nicht im Haushaltsplan steht, sondern für das Dashboard zugeordnet wurde, lässt sich nicht gegen "
             "eine zweite Stelle prüfen: Einstufung Pflicht-/freiwillige Leistung, Aufgabenbereiche, "
             "Rechtsgrundlagen je Produkt (teils bekannt unzutreffend, im Chatbot ausgeblendet) und die Zuordnung "
             "der HSK-Maßnahmen zu Teilplänen. Diese Angaben sind Orientierung, keine amtliche Einstufung; eine "
             "fachliche Durchsicht steht aus."},
    {"titel": "Lücke in der Quelle",
     "text": QUELL_LUECKEN_INVEST[(2024, "2010000007", "EINZAHLUNG")]},
    {"titel": "Nicht abgedeckte Jahre",
     "text": "Stellenplan nur 2024/2025 (2023 noch nicht eingelesen), Bilanz nur 2020/2021, Beteiligungen 2021–2024."},
    {"titel": "Bereich „Ausgaben › Förderung & Vergabe“",
     "text": "Maschinell abgeleitet und ausdrücklich als Entwurf gekennzeichnet; nicht Teil dieser Prüfung."},
]

# Pruefungen, die (noch) von Hand gemacht werden: Datum der letzten Durchfuehrung pflegen.
MANUELL = [
    {"id": "stellenplan_pdf", "gruppe": "Stellenplan",
     "titel": "Stellenplan gegen die Summenzeilen im PDF",
     "frage": "Stimmen die Stellen je Teilplan mit den Summenzeilen im Haushaltsplan überein?",
     "ergebnis": "2025 je Teilplan exakt; 2024 Abweichungen nur durch Rundung im PDF (±0,001 Stellen).",
     "bestanden": True, "stand": "2026-12-03"},
    {"id": "chatbot_regression", "gruppe": "Chatbot",
     "titel": "Regressionstest des Chatbots",
     "frage": "Beantwortet der Chatbot 103 festgelegte Fragen mit den richtigen Zahlen?",
     "ergebnis": "103 von 103 bestanden (live).",
     "bestanden": True, "stand": "2026-12-04"},
]


def de(x, nk=0):
    s = f"{x:,.{nk}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def pruefung(id_, gruppe, titel, frage, methode, ergebnis, bestanden, details=None, art="automatisch", stand=None):
    return {"id": id_, "gruppe": gruppe, "titel": titel, "frage": frage, "methode": methode,
            "ergebnis": ergebnis, "bestanden": bool(bestanden), "art": art,
            "stand": stand or date.today().isoformat(), "details": details or []}


def summe(con, pj, dj, wt, praefix, ohne):
    sql = f"""SELECT COALESCE(SUM(h.betrag),0) FROM haushaltswerte h JOIN konten k ON k.id=h.konto_id
              WHERE h.haushaltsplan_jahr=? AND h.daten_jahr=? AND h.wert_typ=?
                AND substr(k.konto_nummer,1,{len(praefix)})=?
                {f"AND substr(k.konto_nummer,1,2) NOT IN {ohne}" if ohne else ""}"""
    return con.execute(sql, (pj, dj, wt, praefix)).fetchone()[0]


def umfang(con):
    je_plan = []
    for pj, werte, produkte, zeilen, konten in con.execute("""
            SELECT h.haushaltsplan_jahr, COUNT(*), COUNT(DISTINCT CASE WHEN p.produkt_nummer<>'000000' THEN h.produkt_id END),
                   COUNT(DISTINCT h.produkt_id||'-'||h.konto_id), COUNT(DISTINCT h.konto_id)
            FROM haushaltswerte h JOIN produkte p ON p.id=h.produkt_id GROUP BY 1 ORDER BY 1"""):
        seiten = None
        pfad = os.path.join(BASE, PDFS.get(pj, ""))
        if os.path.isfile(pfad):
            try:
                import pymupdf
                seiten = len(pymupdf.open(pfad))
            except Exception:
                seiten = None
        je_plan.append({"plan": pj, "werte": werte, "produkte": produkte, "kontozeilen": zeilen,
                        "kontenarten": konten, "seiten": seiten})
    one = lambda q: con.execute(q).fetchone()[0]
    return {
        "haushaltswerte": one("SELECT COUNT(*) FROM haushaltswerte"),
        "je_plan": je_plan,
        "weitere": [
            {"bereich": "Investitionsmaßnahmen", "anzahl": one("SELECT COUNT(*) FROM investitionsmassnahmen"),
             "zusatz": f"{one('SELECT COUNT(*) FROM investitionsmassnahmen_editionen')} Einträge in 4 Investitionsplänen, "
                       f"{one('SELECT COUNT(*) FROM investitionsmassnahmen_konten')} Kontozeilen"},
            {"bereich": "Stellenplan", "anzahl": one("SELECT COUNT(*) FROM stellenplan"),
             "zusatz": "Zeilen (Teilplan × Besoldungsgruppe × Jahr), 2024/2025"},
            {"bereich": "HSK-Maßnahmen", "anzahl": one("SELECT COUNT(*) FROM hsk_massnahmen"),
             "zusatz": f"{one('SELECT COUNT(*) FROM hsk_jahreswerte')} Jahreswerte 2013–2025"},
            {"bereich": "Beteiligungen", "anzahl": one("SELECT COUNT(*) FROM beteiligungen"),
             "zusatz": f"{one('SELECT COUNT(*) FROM beteiligungen_kennzahlen')} Jahres-Kennzahlensätze"},
            {"bereich": "Bilanzpositionen", "anzahl": one("SELECT COUNT(*) FROM bilanz_positionen"),
             "zusatz": "Jahresabschlüsse 2020/2021"},
        ],
    }


def p_satzung(con):
    details, fehler = [], 0
    for jahr, soll in SATZUNG.items():
        for (name, praefix, ohne), s in zip(ECKWERTE, soll):
            ist = summe(con, jahr, jahr, "PLAN_ANSATZ", praefix, ohne)
            d = round(ist - s, 2)
            fehler += abs(d) > 0.5
            details.append({"jahr": jahr, "eckwert": name, "satzung": s, "daten": round(ist, 2), "differenz": d})
    n = len(details)
    return pruefung("satzung", "Haushaltspläne", "Eckwerte der Haushaltssatzung",
                    "Ergibt die Summe aller eingelesenen Einzelwerte genau die Beträge, die der Stadtrat in der "
                    "Haushaltssatzung (§ 1) beschlossen hat?",
                    "Summe aller Kontozeilen je Eckwert gegen § 1 der Haushaltssatzung 2023–2026, auf den Euro.",
                    f"{n - fehler} von {n} Eckwerten stimmen auf den Euro." if fehler else f"Alle {n} Eckwerte stimmen auf den Euro.",
                    fehler == 0, details)


def p_jahrgang(con):
    q = """SELECT p.produkt_nummer||'.'||k.konto_nummer, h.betrag FROM haushaltswerte h
           JOIN produkte p ON p.id=h.produkt_id JOIN konten k ON k.id=h.konto_id
           WHERE h.haushaltsplan_jahr=? AND h.daten_jahr=? AND h.wert_typ=?"""
    details, pos, abw = [], 0, 0
    jahre = sorted(r[0] for r in con.execute("SELECT DISTINCT haushaltsplan_jahr FROM haushaltswerte"))
    for n in jahre[1:]:
        a = dict(con.execute(q, (n - 1, n - 1, "PLAN_ANSATZ")))
        b = dict(con.execute(q, (n, n - 1, "ANSATZ_VORJAHR")))
        ks = set(a) | set(b)
        d = sorted(k for k in ks if abs((a.get(k) or 0) - (b.get(k) or 0)) > 0.5)
        pos += len(ks)
        abw += len(d)
        details.append({"jahr": n - 1, "plan_aus": f"HH {n - 1}", "vergleich_aus": f"HH {n}",
                        "positionen": len(ks), "abweichungen": len(d), "beispiele": d[:10]})
    return pruefung("jahrgang", "Haushaltspläne", "Abgleich zwischen den Jahrgängen",
                    "Jeder Haushaltsplan wiederholt die Ansätze des Vorjahres. Stimmen sie mit dem Vorjahresplan "
                    "überein, der getrennt eingelesen wurde?",
                    "„Ansatz Vorjahr“ im Plan N gegen „Planansatz“ im Plan N−1, je Produkt und Konto.",
                    f"{de(pos)} Positionen verglichen, {de(abw)} Abweichungen.", abw == 0, details)


def p_vollstaendig(con):
    details, fehler = [], 0
    for pj, in con.execute("SELECT DISTINCT haushaltsplan_jahr FROM haushaltswerte ORDER BY 1"):
        zeilen = con.execute("SELECT COUNT(DISTINCT produkt_id||'-'||konto_id) FROM haushaltswerte "
                             "WHERE haushaltsplan_jahr=?", (pj,)).fetchone()[0]
        spalten = con.execute("SELECT daten_jahr, wert_typ, COUNT(*) FROM haushaltswerte WHERE haushaltsplan_jahr=? "
                              "GROUP BY 1,2 ORDER BY 1", (pj,)).fetchall()
        ok = len(spalten) == 6 and all(c == zeilen for _, _, c in spalten)
        fehler += not ok
        details.append({"plan": pj, "kontozeilen": zeilen, "spalten": [[d, w, c] for d, w, c in spalten], "vollstaendig": ok})
    dup = con.execute("""SELECT COUNT(*) FROM (SELECT 1 FROM haushaltswerte GROUP BY haushaltsplan_jahr, daten_jahr,
                         wert_typ, produkt_id, konto_id HAVING COUNT(*)>1)""").fetchone()[0]
    waisen = con.execute("""SELECT COUNT(*) FROM haushaltswerte h LEFT JOIN produkte p ON p.id=h.produkt_id
                            LEFT JOIN konten k ON k.id=h.konto_id WHERE p.id IS NULL OR k.id IS NULL
                            OR h.betrag IS NULL""").fetchone()[0]
    ok = fehler == 0 and dup == 0 and waisen == 0
    return pruefung("vollstaendig", "Haushaltspläne", "Vollständigkeit und Eindeutigkeit",
                    "Hat jede Kontozeile alle sechs Spalten (Ist, Vorjahr, Plan, drei Jahre Finanzplanung), "
                    "und ist kein Wert doppelt oder ohne Zuordnung?",
                    "Zählung je Plan und Spalte; Suche nach doppelten Schlüsseln und Werten ohne Produkt/Konto.",
                    "Alle Kontozeilen vollständig, keine Dubletten, keine Werte ohne Zuordnung." if ok else
                    f"{fehler} Pläne unvollständig, {dup} Dubletten, {waisen} Werte ohne Zuordnung.", ok,
                    details + [{"dubletten": dup, "ohne_zuordnung": waisen}])


def p_zweitlesung():
    pfad = os.path.join(HIER, "zweitlesung_ergebnis.json")
    if not os.path.exists(pfad):
        return [pruefung("zweitlesung", "Haushaltspläne", "Zweites, unabhängiges Leseverfahren",
                         "Liest ein zweites Verfahren dieselben Zahlen aus den PDFs?", "", "Noch nicht ausgeführt.",
                         False, art="zweitlesung")]
    z = json.load(open(pfad, encoding="utf-8"))
    J = z["jahrgaenge"]
    werte = sum(j["werte_db"] for j in J.values())
    best = sum(j["werte_bestaetigt"] for j in J.values())
    hand = sum(j["werte_handgeprueft"] for j in J.values())
    ung = sum(j["werte_ungeklaert"] for j in J.values())
    abw = sum(j["abweichungen"] for j in J.values())
    det = [{"plan": int(p), "werte": j["werte_db"], "bestaetigt": j["werte_bestaetigt"],
            "handgeprueft": j["werte_handgeprueft"], "ungeklaert": j["werte_ungeklaert"],
            "abweichungen": j["abweichungen"], "stand": j["geprueft_am"]} for p, j in sorted(J.items())]
    erg = (f"{de(best)} von {de(werte)} Werten vom zweiten Verfahren bestätigt, {de(hand)} Werte aus "
           f"{sum(len(j['teilplaene']['nur_db_handgeprueft']) + len(j['gesamtfinanzplan']['nur_db_handgeprueft']) for j in J.values())} "
           f"Zeilen einzeln von Hand mit dem PDF verglichen, {de(abw)} Abweichungen.")
    if ung:
        erg += f" {de(ung)} Werte noch ungeklärt."
    out = [pruefung("zweitlesung", "Haushaltspläne", "Zweites, unabhängiges Leseverfahren",
                    "Liest ein zweites, anders arbeitendes Verfahren aus denselben PDFs dieselben Zahlen?",
                    "Die Pipelines ordnen Zahlen über ihre Position auf der Seite zu; das zweite Verfahren liest den "
                    "Text zeilenweise ohne Positionen. Fehler, die nur eines der Verfahren macht, fallen auf.",
                    erg, abw == 0 and ung == 0, det, art="zweitlesung", stand=z.get("stand"))]
    ig = sum(j["investitionen_gfp_gegen_teilplaene"]["werte_gleich"] for j in J.values())
    ia = sum(len(j["investitionen_gfp_gegen_teilplaene"]["abweichungen"]) for j in J.values())
    # Finanzierungstaetigkeit (69/79 ausser 698/798) steht nur im Gesamtfinanzplan; seit 04.12.2026
    # auf Produkt 000000 uebernommen. Jede Zeile, die nur im PDF steht, ist eine Luecke.
    fn = sum(j["finanzierung_nur_gfp"]["zeilen"] for j in J.values())
    erg_gfp = f"{de(ig)} Werte verglichen, {de(ia)} Abweichungen. "
    erg_gfp += ("Alle Finanzierungszeilen (Kredite, Tilgung, durchlaufende Gelder) sind übernommen." if not fn else
                f"{de(fn)} Finanzierungszeilen stehen nur im PDF, nicht in der Datenbank.")
    out.append(pruefung("gfp_teilplaene", "Haushaltspläne", "Gesamtfinanzplan gegen Teilfinanzpläne",
                        "Ergeben die Investitionszeilen der einzelnen Teilpläne zusammen genau die Zeilen im "
                        "Gesamtfinanzplan, und sind die Zeilen, die nur dort stehen (Finanzierungstätigkeit), "
                        "vollständig übernommen?",
                        "Je Investitionskonto Summe über alle Produkte gegen die Zeile im Gesamtfinanzplan, alle Spalten; "
                        "Kredit- und Durchlaufzeilen müssen in der Datenbank stehen (Werte prüft das zweite Verfahren).",
                        erg_gfp, ia == 0 and fn == 0,
                        [{"plan": int(p), "gleich": j["investitionen_gfp_gegen_teilplaene"]["werte_gleich"],
                          "abweichungen": len(j["investitionen_gfp_gegen_teilplaene"]["abweichungen"]),
                          "finanzierungszeilen_nur_gfp": j["finanzierung_nur_gfp"]["zeilen"]} for p, j in sorted(J.items())],
                        art="zweitlesung", stand=z.get("stand")))
    return out


def p_investitionsplan(con):
    details, fehler = [], 0
    for jahr, soll in SATZUNG.items():
        ein, aus, n = con.execute("SELECT COALESCE(SUM(ein_ansatz),0), COALESCE(SUM(aus_ansatz),0), COUNT(*) "
                                  "FROM investitionsmassnahmen_editionen WHERE hh_plan_jahr=?", (jahr,)).fetchone()
        d1, d2 = round(ein - soll[4], 2), round(aus - soll[5], 2)
        fehler += abs(d1) > 0.5 or abs(d2) > 0.5
        details.append({"jahr": jahr, "massnahmen": n, "einzahlungen": ein, "auszahlungen": aus,
                        "diff_einzahlungen": d1, "diff_auszahlungen": d2})
    abw, bekannt = [], []
    for jahr, nr, richtung, kopf, konten in con.execute("""
            SELECT e.hh_plan_jahr, m.investitionsnummer, r.richtung,
                   CASE r.richtung WHEN 'EINZAHLUNG' THEN e.ein_ansatz ELSE e.aus_ansatz END,
                   (SELECT SUM(k.ansatz) FROM investitionsmassnahmen_konten k WHERE k.edition_id=e.id AND k.richtung=r.richtung)
            FROM investitionsmassnahmen_editionen e JOIN investitionsmassnahmen m ON m.id=e.massnahme_id
            CROSS JOIN (SELECT 'EINZAHLUNG' AS richtung UNION SELECT 'AUSZAHLUNG') r"""):
        if abs((kopf or 0) - (konten or 0)) > 0.5:
            (bekannt if (jahr, nr, richtung) in QUELL_LUECKEN_INVEST else abw).append([jahr, nr, richtung, kopf, konten])
    ok = fehler == 0 and not abw
    return pruefung("investitionsplan", "Investitionen", "Investitionsplan gegen Satzung und Kontozeilen",
                    "Ergeben die Maßnahmen des Investitionsplans die Investitionssummen der Satzung, und passt bei "
                    "jeder Maßnahme die Summe zu ihren Kontozeilen?",
                    "Summe aller Maßnahmen je Jahr gegen § 1 der Satzung; je Maßnahme Summenzeile gegen Kontozeilen.",
                    ("Alle 4 Jahre stimmen mit der Satzung, alle Maßnahmen mit ihren Kontozeilen"
                     + (f" (außer {len(bekannt)} bekannter Lücke in der Quelle)." if bekannt else ".")) if ok else
                    f"{fehler} Jahre weichen von der Satzung ab, {len(abw)} Maßnahmen passen nicht zu ihren Kontozeilen.",
                    ok, details + [{"abweichungen": abw, "quell_luecken": bekannt}])


def p_bilanz(con):
    details, fehler = [], 0
    for jahr, in con.execute("SELECT DISTINCT daten_jahr FROM bilanz_positionen ORDER BY 1"):
        s = dict(((seite, ebene), b) for seite, ebene, b in con.execute(
            "SELECT seite, ebene, SUM(betrag) FROM bilanz_positionen WHERE daten_jahr=? GROUP BY 1,2", (jahr,)))
        a1, p1 = s.get(("AKTIVA", 1), 0), s.get(("PASSIVA", 1), 0)
        ok = abs(a1 - p1) < 0.5 and abs(s.get(("AKTIVA", 2), 0) - a1) < 0.5 and abs(s.get(("PASSIVA", 2), 0) - p1) < 0.5
        fehler += not ok
        details.append({"jahr": jahr, "aktiva": round(a1, 2), "passiva": round(p1, 2), "stimmig": ok})
    return pruefung("bilanz", "Bilanz", "Bilanz: Aktiva = Passiva",
                    "Ist die Bilanz ausgeglichen, und ergeben die Unterpositionen die Hauptpositionen?",
                    "Summe Aktiva gegen Summe Passiva; Summe der Gliederungsebene 2 gegen Ebene 1.",
                    "Beide Jahre ausgeglichen, Untergliederung stimmig." if fehler == 0 else f"{fehler} Jahre nicht stimmig.",
                    fehler == 0, details)


def p_hsk(con):
    f = lambda a, b: abs((a or 0) - (b or 0)) > 0.5
    rows = con.execute("""SELECT m.nr, m.betrag_kumulativ,
          (SELECT SUM(umgesetzter_betrag) FROM hsk_jahreswerte j WHERE j.massnahme_id=m.id AND jahr<=2022),
          m.betrag_2023, (SELECT umgesetzter_betrag FROM hsk_jahreswerte j WHERE j.massnahme_id=m.id AND jahr=2023),
          m.betrag_2024, (SELECT umgesetzter_betrag FROM hsk_jahreswerte j WHERE j.massnahme_id=m.id AND jahr=2024),
          m.betrag_2025, (SELECT umgesetzter_betrag FROM hsk_jahreswerte j WHERE j.massnahme_id=m.id AND jahr=2025),
          m.betrag_gesamt FROM hsk_massnahmen m""").fetchall()
    bad = [r[0] for r in rows if f(r[1], r[2]) or f(r[3], r[4]) or f(r[5], r[6]) or f(r[7], r[8])
           or f(r[9], (r[1] or 0) + (r[3] or 0) + (r[5] or 0) + (r[7] or 0))]
    return pruefung("hsk", "HSK", "HSK: Jahreswerte gegen Maßnahmensummen",
                    "Ergeben die Jahreswerte jeder HSK-Maßnahme ihre ausgewiesenen Summen?",
                    "Je Maßnahme: Summe 2013–2022 gegen „kumuliert“, Einzeljahre 2023–2025, Gesamtsumme.",
                    f"Alle {len(rows)} Maßnahmen stimmig." if not bad else f"{len(bad)} Maßnahmen nicht stimmig.",
                    not bad, [{"nicht_stimmig": bad}])


def p_schulden(con):
    bad = [j for j, s, e, pk in con.execute("SELECT jahr, schuldenstand_teur, einwohner, prokopf_eur FROM schulden_entwicklung")
           if e and pk is not None and abs(s * 1000 / e - pk) > 1]
    n = con.execute("SELECT COUNT(*) FROM schulden_entwicklung").fetchone()[0]
    return pruefung("schulden", "Schulden", "Schulden pro Kopf",
                    "Passt die Verschuldung pro Kopf zu Schuldenstand und Einwohnerzahl?",
                    "Schuldenstand / Einwohner gegen den ausgewiesenen Pro-Kopf-Wert (±1 €).",
                    f"Alle {n} Jahre stimmig." if not bad else f"Abweichend: {bad}", not bad)


def p_veroeffentlicht(con):
    pfad = os.path.join(BASE, "budget_data.json")
    try:
        d = json.load(open(pfad, encoding="utf-8"))
    except Exception as e:  # pragma: no cover
        return pruefung("veroeffentlicht", "Dashboard", "Dashboard-Daten aktuell", "", "", f"nicht lesbar: {e}", False)
    abw = []
    for j, yd in (d.get("by_year") or {}).items():
        m, soll = yd.get("meta", {}), SATZUNG.get(int(j))
        if not soll:
            continue
        erwartet = {"ertraege_soll": soll[0], "aufwendungen_soll": soll[1], "einzahlungen_soll": soll[2],
                    "auszahlungen_soll": soll[3], "ertraege_etl": soll[0], "aufwendungen_etl": soll[1],
                    # Zeitreihe/ETL-Summe der Ein-/Auszahlungen = ordentlich + investiv
                    "einzahlungen_etl": soll[2] + soll[4], "auszahlungen_etl": soll[3] + soll[5]}
        for feld, w in erwartet.items():
            if feld not in m or abs(m[feld] - w) > 0.5:
                abw.append([int(j), feld, m.get(feld), w])
    return pruefung("veroeffentlicht", "Dashboard", "Dashboard zeigt die geprüften Eckwerte",
                    "Stimmen die im Dashboard angezeigten Eckwerte mit der Satzung überein?",
                    "Eckwerte je Jahr in budget_data.json gegen § 1 der Satzung (Ein-/Auszahlungen in der Zeitreihe: ordentlich + investiv).",
                    "Alle angezeigten Eckwerte stimmen." if not abw else f"{len(abw)} Abweichungen.", not abw, abw)


def p_kontonamen(con):
    """Bezeichnungen sind Text aus dem PDF: Zahlenreste (Betraege im Namen) sind ein Lesefehler und
    lassen die Pruefung scheitern; abgeschnittene Namen (Zeilenumbruch im PDF) werden gezaehlt."""
    zahl = re.compile(r"(?:\s+(?:-?\d{1,3}(?:\.\d{3})*(?:,\d{2})?|-)){4,}\s*$")
    ende = re.compile(r"(\s(u\.|und|von|vom|der|des|für|fuer|an|aus|zur|zum|bei|mit|nach|d\.)|[-,/(])\s*$", re.I)
    konten = con.execute("SELECT konto_nummer, bezeichnung FROM konten").fetchall()
    reste = [[k, b] for k, b in konten if b and zahl.search(b)]
    kurz_alle = [[k, b] for k, b in konten if b and ende.search(b) and not zahl.search(b)]
    kurz = [x for x in kurz_alle if x[0] not in NAMEN_WIE_IM_PDF]
    quelle = len(kurz_alle) - len(kurz)
    erg = (f"Keine Zahlenreste in {de(len(konten))} Bezeichnungen. " if not reste else
           f"{len(reste)} Bezeichnungen mit Zahlenresten. ")
    erg += (f"{len(kurz)} Namen wirken abgeschnitten (Beträge nicht betroffen). " if kurz else
            "Keine abgeschnittenen Namen. ")
    if quelle:
        erg += f"{quelle} Namen sind schon im Haushaltsplan unvollständig gedruckt und so übernommen."
    return pruefung("kontonamen", "Haushaltspläne", "Kontobezeichnungen",
                    "Sind die Namen der Konten sauber und vollständig aus dem PDF übernommen?",
                    "Suche nach Beträgen am Ende von Kontobezeichnungen; Suche nach Namen, die mitten im Wort "
                    "oder nach einem Bindewort enden (Zeilenumbruch im PDF), und Abgleich mit allen Fundstellen "
                    "desselben Kontos in den vier Haushaltsplänen.",
                    erg.strip(), not reste and not kurz,
                    [{"zahlenreste": reste, "abgeschnitten_anzahl": len(kurz), "beispiele": kurz[:15],
                      "im_pdf_unvollstaendig": [[k, b] for k, b in kurz_alle if k in NAMEN_WIE_IM_PDF]}])


def auffaelligkeiten(con):
    """Werte, die sich ungewoehnlich verhalten (keine Fehler!), Planansatz gegen Vorjahresansatz im
    selben Plan, beide ungleich 0: (a) genau Faktor 10/100/1000 ab 10.000 EUR - typisches Bild einer
    verrutschten Stelle; (b) Vorzeichenwechsel ab 10.000 EUR; (c) Sprung um Faktor 10 oder mehr ab
    100.000 EUR ausserhalb der Investitionskonten (dort sind Spruenge normal). Liste zur Durchsicht
    durch einen Menschen; in den oeffentlichen Bericht geht nur die Anzahl."""
    rows = con.execute("""
        SELECT a.haushaltsplan_jahr, p.produkt_nummer, k.konto_nummer, k.bezeichnung, v.betrag, a.betrag
        FROM haushaltswerte a
        JOIN haushaltswerte v ON v.haushaltsplan_jahr=a.haushaltsplan_jahr AND v.produkt_id=a.produkt_id
             AND v.konto_id=a.konto_id AND v.wert_typ='ANSATZ_VORJAHR'
        JOIN produkte p ON p.id=a.produkt_id JOIN konten k ON k.id=a.konto_id
        WHERE a.wert_typ='PLAN_ANSATZ' AND a.betrag<>0 AND v.betrag<>0""").fetchall()
    liste = []
    for pj, prod, konto, bez, vj, plan in rows:
        r, g = abs(plan / vj), max(abs(vj), abs(plan))
        art = None
        if g >= 10_000 and any(abs(r - f) / f < 0.005 or abs(1 / r - f) / f < 0.005 for f in (10, 100, 1000)):
            art = "genau Faktor 10/100/1000"
        elif vj * plan < 0 and min(abs(vj), abs(plan)) >= 10_000 and konto[:2] not in ("48", "58"):
            art = "Vorzeichenwechsel"
        elif konto[:2] not in ("68", "69", "78", "79") and g >= 100_000 and (r >= 10 or r <= 0.1):
            art = "Sprung um Faktor 10 oder mehr"
        if art:
            liste.append({"plan": pj, "produkt": prod, "konto": konto, "bezeichnung": bez, "vorjahr": vj,
                          "plan_wert": plan, "art": art, "durchgesehen": None, "bemerkung": None})
    liste.sort(key=lambda x: (x["art"] != "genau Faktor 10/100/1000", -max(abs(x["vorjahr"]), abs(x["plan_wert"]))))
    return liste


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=os.environ.get("HAUSHALT_DB") or os.path.join(BASE, "suhl_haushalt_2025.db"))
    a = ap.parse_args()
    con = sqlite3.connect(a.db)

    pr = [p_satzung(con), p_jahrgang(con), p_vollstaendig(con)] + p_zweitlesung() + \
         [p_kontonamen(con), p_investitionsplan(con), p_bilanz(con), p_hsk(con), p_schulden(con), p_veroeffentlicht(con)]
    pr += [dict(pruefung(m["id"], m["gruppe"], m["titel"], m["frage"], "Von Hand durchgeführt.", m["ergebnis"],
                         m["bestanden"], art="manuell", stand=m["stand"])) for m in MANUELL]

    auff = auffaelligkeiten(con)
    with open(AUFFAELLIG, "w", encoding="utf-8") as fh:
        json.dump({"stand": date.today().isoformat(), "kriterium": auffaelligkeiten.__doc__.strip(),
                   "durchgesehen": False, "eintraege": auff}, fh, ensure_ascii=False, indent=1)

    korr = json.load(open(os.path.join(HIER, "korrekturen.json"), encoding="utf-8"))
    offen = [k for k in korr["eintraege"] if k["status"] != "behoben"]
    automatisch = [p for p in pr if p["art"] != "manuell"]
    bericht = {
        "erzeugt_am": datetime.now().isoformat(timespec="seconds"),
        "stand": date.today().isoformat(),
        "status": "bestanden" if all(p["bestanden"] for p in pr) else "nicht_bestanden",
        "anzahl_pruefungen": len(pr),
        "bestanden": sum(p["bestanden"] for p in pr),
        "automatisch": len(automatisch),
        "offene_befunde": len(offen),
        "umfang": umfang(con),
        "pruefungen": pr,
        "auffaelligkeiten": {"anzahl": len(auff), "durchgesehen": False,
                             "erklaerung": "Eine Suche markiert Werte, die sich gegenüber dem Vorjahresansatz ungewöhnlich "
                                           "verhalten: genau zehn-, hundert- oder tausendfach (wie bei einer "
                                           "verrutschten Stelle), Vorzeichenwechsel oder Sprünge um das Zehnfache "
                                           "außerhalb der Investitionen. Das sind keine Fehler, sondern Hinweise "
                                           "für eine Durchsicht von Hand. Alle markierten Werte stehen so im PDF "
                                           "(vom zweiten Leseverfahren bestätigt)."},
        "grenzen": GRENZEN,
        "korrekturen": korr,
    }
    with open(AUSGABE, "w", encoding="utf-8") as fh:
        json.dump(bericht, fh, ensure_ascii=False, indent=1)

    print(f"Pruefbericht {bericht['stand']}: {bericht['bestanden']}/{bericht['anzahl_pruefungen']} bestanden, "
          f"{len(offen)} offene Befunde, {len(auff)} Auffaelligkeiten zur Durchsicht")
    for p in pr:
        print(f"  [{'OK ' if p['bestanden'] else 'NEIN'}] {p['titel']}: {p['ergebnis']}")
    return 0 if bericht["status"] == "bestanden" else 1


if __name__ == "__main__":
    sys.exit(main())
