"""
import_vorbericht.py — Erlaeuterungen aus den Vorberichten der Haushaltsplaene in die DB.

Wozu: Fragen nach Gruenden ("Warum steigen die Sozialkosten?") konnte der Skill bisher nur
mit "dazu liefern die Haushaltsdaten keine Angaben" beantworten. Die Begruendungen stehen
aber im Vorbericht jedes Haushaltsplans (Kapitel 2.2 Rueckblick bis 2.4.x, vor 2.5
Haushaltsvermerke), als Text der Stadtverwaltung. Dieses Skript zerlegt diese Kapitel in
Abschnitte (je Aufzaehlungspunkt "•" bzw. Ueberschrift), wirft Tabellenzellen weg und merkt
sich je Abschnitt die genannten Produkt- und Kontonummern. Der Skill (budget_query.py,
query_gruende) sucht darin und zitiert mit Seitenangabe.

  python import_vorbericht.py            # nur auswerten und Statistik zeigen
  python import_vorbericht.py --schreiben

Tabelle: vorbericht_abschnitte (hh_jahr, seite, kapitel, text, produkte, konten)
"""
import re
import sqlite3
import sys

import pymupdf

DB = "suhl_haushalt_2025.db"
QUELLEN = [  # (Haushaltsplan-Jahr, PDF)
    (2023, "haushalt_suhl_2023.pdf"),
    (2024, "pdf_chunks_2024/00_2_Vorbericht_zum_HH-Plan_2024.pdf"),
    (2025, "knowledge/HH-Plan Stadt Suhl 2025.pdf"),
    (2026, "knowledge/HH-Plan Stadt Suhl 2026/HHPlan 2026.pdf"),
]

WORT = re.compile(r"[A-Za-zÄÖÜäöüß]{2,}")
UEBERSCHRIFT = re.compile(r"^(2\.\d{1,2}(?:\.\d{1,2})?)\.?\s+([A-ZÄÖÜ].{3,90})$")
SEITE = re.compile(r"^Seite\s+(\d+)$")
ZAHL = re.compile(r"^[-+]?\s?\d[\d.,]*\s*(?:€|T€|%)?$")
PRODUKT = [
    re.compile(r"Produkt(?:gruppe|bereich|e|en)?\s*(?:Nr\.\s*)?(\d{3,6})"),
    re.compile(r"Leistung\s+(\d{6})"),
]
KONTO = re.compile(r"(?:Konto|Konten|Kontenart|Kontengruppe|Kto\.)\s*(\d{2,7})")


def vorbericht_seiten(doc):
    """Seitenindizes vom Kapitel 2.2 (Rueckblick) bis vor 2.5 (Haushaltsvermerke)."""
    start = ende = None
    for i in range(min(doc.page_count, 200)):
        t = doc[i].get_text()
        if i > 5 and start is None and re.search(r"(?m)^\s*2\.2\.?\s+R.ckblick", t):
            start = i
        if start is not None and i > start and re.search(r"(?m)^\s*2\.5\.?\s+Haushaltsvermerke", t):
            ende = i
            break
    if start is None or ende is None:
        raise SystemExit("Vorbericht nicht gefunden")
    return range(start, ende)


def ist_prosa(zeile):
    s = zeile.strip()
    w = WORT.findall(s)
    if s.startswith(("•", "▪", "–", "- ")) and len(w) >= 2:
        return True
    if len(w) >= 4 and len(s) >= 25:
        return True
    return s.endswith(".") and len(w) >= 2 and not re.search(r"\d{3}\.\d{3}", s)


def codes(text):
    prod = set()
    for rx in PRODUKT:
        for m in rx.finditer(text):
            c = m.group(1)
            if len(c) == 4 and c[:2] in ("19", "20"):  # Jahreszahl, kein Produkt
                continue
            prod.add(c)
    kont = {m.group(1) for m in KONTO.finditer(text)}
    return ",".join(sorted(prod)), ",".join(sorted(kont))


def abschnitte(hh_jahr, pfad):
    doc = pymupdf.open(pfad)
    out, kapitel = [], ""
    aktuell = None  # dict(seite, kapitel, zeilen)

    def abschliessen():
        nonlocal aktuell
        if aktuell:
            text = " ".join(aktuell["zeilen"])
            text = re.sub(r"\s+", " ", text).strip()
            if len(WORT.findall(text)) >= 12:
                p, k = codes(text)
                out.append((hh_jahr, aktuell["seite"], aktuell["kapitel"], text, p, k))
        aktuell = None

    for i in vorbericht_seiten(doc):
        zeilen = [z.rstrip() for z in doc[i].get_text().split("\n")]
        seite = i + 1
        for z in zeilen:
            m = SEITE.match(z.strip())
            if m:
                seite = int(m.group(1))
        # Silbentrennung am Zeilenende zusammenfuehren ("Planan-" + "satz")
        zus = []
        for z in zeilen:
            s = z.strip()
            if not s or SEITE.match(s):
                continue
            # Aufzaehlungszeichen der HH-Plaene 2023-2025 (Symbol-Schrift) vereinheitlichen
            s = s.replace("\uf0b7", "•").replace("\uf05d", "▪")
            if s.startswith("−"):
                s = "–" + s[1:]
            if zus and re.search(r"[a-zäöüß]-$", zus[-1]) and re.match(r"[a-zäöüß]", s):
                zus[-1] = zus[-1][:-1] + s
            elif zus and zus[-1] in ("-", "–"):
                zus[-1] = "– " + s
            else:
                zus.append(s)
        for j, s in enumerate(zus):
            # Tabellenbeschriftung: Zeile ohne Satzende, direkt gefolgt von einer Zahl
            # ("Gemeindeanteil an der Einkommensteuer" / "12.345.678")
            if (j + 1 < len(zus) and ZAHL.match(zus[j + 1]) and not s.endswith((".", ":", ";"))
                    and not s.startswith(("•", "▪", "–"))):
                continue
            m = UEBERSCHRIFT.match(s)
            if m:
                abschliessen()
                kapitel = f"{m.group(1)} {m.group(2).strip()}"
                continue
            if s.startswith("•"):
                abschliessen()
            if not ist_prosa(s):
                continue  # Tabellenzelle
            if aktuell is None:
                aktuell = {"seite": seite, "kapitel": kapitel, "zeilen": []}
            aktuell["zeilen"].append(s.lstrip("•").strip() if s.startswith("•") else s)
            if sum(len(x) for x in aktuell["zeilen"]) > 2500 and s.endswith("."):
                abschliessen()
    abschliessen()
    return out


def main():
    schreiben = "--schreiben" in sys.argv
    alle = []
    for jahr, pfad in QUELLEN:
        a = abschnitte(jahr, pfad)
        print(f"HH-Plan {jahr}: {len(a)} Abschnitte, {sum(len(x[3]) for x in a):,} Zeichen, "
              f"{sum(1 for x in a if x[4])} mit Produktnummer")
        alle += a
    if not schreiben:
        for x in alle[:3] + [x for x in alle if x[0] == 2026 and x[1] == 67]:
            print("\n", x[0], "S.", x[1], x[2], "| Produkte", x[4], "| Konten", x[5], "\n ", x[3][:500])
        return
    con = sqlite3.connect(DB)
    con.execute("""CREATE TABLE IF NOT EXISTS vorbericht_abschnitte (
        id INTEGER PRIMARY KEY, hh_jahr INTEGER, seite INTEGER, kapitel TEXT,
        text TEXT, produkte TEXT, konten TEXT)""")
    con.execute("DELETE FROM vorbericht_abschnitte")
    con.executemany("INSERT INTO vorbericht_abschnitte (hh_jahr, seite, kapitel, text, produkte, konten) "
                    "VALUES (?,?,?,?,?,?)", alle)
    con.commit()
    print(f"{len(alle)} Abschnitte geschrieben.")


if __name__ == "__main__":
    main()
