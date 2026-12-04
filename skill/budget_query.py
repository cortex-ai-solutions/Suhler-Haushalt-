#!/usr/bin/env python3
"""
budget_query.py — OpenClaw CLI-Skill: Haushaltsplan Stadt Suhl

Aufruf:
  python budget_query.py "Wie viel hat Suhl 2025 fuer Soziales ausgegeben?"
  python budget_query.py "Top 5 Ausgaben 2025"
  python budget_query.py --json "Soziales 2023 vs 2025"

Umgebungsvariable:
  BUDGET_DB_PATH  Pfad zur SQLite-DB (Standard: /opt/omni-haushalt/suhl_haushalt.db)

Verbesserungen ggü. CLAUDE.md-Plan:
  - Dynamische Jahreserkennung (kein Hardcode)
  - Erweiterte Keyword-Liste (tourismus, gesundheit, famili, feuerwehr, ...)
  - KK5-Ground-Truth-Override (§1 Haushaltssatzung) fuer offizielle Jahressummen
  - Rechtsgrundlagen-Ausgabe bei Produktabfragen
  - IST-Daten 2021/2022/2023 verfuegbar (mehr als im Plan dokumentiert)
  - Steuerungskategorie-Abfragen
  - Beste Werttyp-Auswahl je Jahr automatisch
"""

import sys
import os
import re
import sqlite3
import json

# ── Konfiguration ─────────────────────────────────────────────────────────────

DB_PATH = os.environ.get(
    "BUDGET_DB_PATH",
    "/opt/omni-haushalt/suhl_haushalt.db"
)

# §1 Haushaltssatzung — offizielle Summen des Ergebnishaushalts (Ertraege KK4 /
# Aufwendungen KK5) als Ground Truth. Gilt nur fuer den PLAN_ANSATZ des jeweiligen
# Jahres (identisch mit GT_BY_YEAR in generate_json.py).
# KK5 2025 weicht in der DB um ~4,3% ab (bekanntes ETL-Problem) — deshalb zeigen
# wir fuer Gesamtsummen immer den offiziellen Satzungswert.
# KK6/KK7 bewusst OHNE Override: die Satzungen 2025/2026 weisen den Finanzhaushalt
# unterschiedlich aus (gesamt vs. nur lfd. Verwaltungstaetigkeit); wir zeigen ihn
# getrennt nach lfd. Verwaltungstaetigkeit und Investitionstaetigkeit aus der DB.
GROUND_TRUTH = {
    2023: {4: 129_315_250, 5: 129_724_490},
    2024: {4: 130_353_020, 5: 133_802_080},
    2025: {4: 136_395_290, 5: 138_003_230},
    2026: {4: 141_952_900, 5: 144_971_430},
}

# Produkt '000000' = Gesamtfinanzplan: enthaelt die Ein-/Auszahlungen aus laufender
# Verwaltungstaetigkeit (KK6/7, Konten 60-67/70-77). Auf Produktebene gibt es im
# Finanzhaushalt nur Investitionskonten (68x/78x) und interne Verrechnungen (69x/79x).
GESAMTFINANZPLAN_PRODUKT = "000000"
# Interne Leistungsverrechnung: stehen sich in Ertrag (48x) und Aufwand (58x) bzw.
# Ein-/Auszahlung (69x/79x) gleich hoch gegenueber und zaehlen nicht zur Satzungssumme.
INTERNE_VERRECHNUNG_PREFIXE = ("48", "58", "69", "79")

# Quelle des Planwerts je Jahr, wenn NICHT der PLAN_ANSATZ des eigenen HH-Plans.
# 2025: Die ETL des HH-Plans 2025 (pipeline.py) hat in der Plan-Spalte auf Produkt-
# ebene vertauschte Werte (z.B. Produkt 365500: 12,37 Mio. statt 0,2 Mio.) — das ist
# die Ursache der seit langem bekannten KK5-Abweichung 2025 (+4,3 %). Der Ansatz 2025
# aus dem HH-Plan 2026 (ANSATZ_VORJAHR) trifft die Satzung: Ertraege exakt,
# Aufwendungen -8.970 EUR (gleiche Restabweichung wie 2026). Geprueft 2026-12-01.
# Seit dem Spaltenfix vom 2026-12-03 (etl_spalten.py) sind beide Quellen gleich und
# treffen die Satzung exakt; die Zuordnung bleibt als Absicherung bestehen.
PLAN_QUELLE = {2025: "ANSATZ_VORJAHR"}

# Werttyp-Labels fuer die Ausgabe
WERT_TYP_LABELS = {
    "PLAN_ANSATZ":    "Planansatz",
    "IST_ERGEBNIS":   "Ist-Ergebnis",
    "ANSATZ_VORJAHR": "Planansatz",   # Ansatz des Jahres, ausgewiesen im Folgeplan
    "FINANZPLANUNG":  "Finanzplanung",
}

# Teilplan-Keyword-Mapping (Kleinbuchstaben, Substring-Match)
TEILPLAN_KEYWORDS = {
    "verwaltung":       ["01"],
    "stadtrat":         ["01"],
    "buergermeister":   ["01"],
    "bürgermeister":    ["01"],
    "kultur":           ["02"],
    "tourismus":        ["02"],
    "sport":            ["02"],
    "personal":         ["03"],
    "zentrale dienste": ["03"],
    "finanzverwaltung": ["04"],
    "kaemmerei":        ["04"],
    "kämmer":           ["04"],
    "steueramt":        ["04"],
    "strasse":          ["05"],
    "straße":           ["05"],
    "verkehr":          ["05"],
    "infrastruktur":    ["05"],
    "flaeche":          ["05"],
    "fläche":           ["05"],
    "bauhof":           ["05"],
    "finanzwirtschaft": ["06"],
    "ordnung":          ["07"],
    "sicherheit":       ["07"],
    "feuerwehr":        ["07"],
    "umwelt":           ["08"],
    "natur":            ["08"],
    "abfall":           ["08"],
    "abwasser":         ["08"],
    "sozial":           ["09", "12"],
    "gesundheit":       ["09"],
    "schule":           ["10"],
    "schulen":          ["10"],
    "bildung":          ["10"],
    "kinder":           ["11"],
    "jugend":           ["11"],
    "kita":             ["11"],
    "krippe":           ["11"],
    "famili":           ["11"],
    "jugendhilfe":      ["11"],
    "einrichtung":      ["12"],
    "sozialdezernat":   ["12"],
}

# Kontenklasse-Keyword-Mapping
KONTENKLASSE_KEYWORDS = {
    "ertrag":          4,
    "ertraege":        4,
    "erträge":         4,
    "einnahme":        4,
    "einnahmen":       4,
    "steuereinnahmen": 4,
    "zuweisungen":     4,
    "aufwand":         5,
    "aufwendungen":    5,
    "ausgabe":         5,
    "ausgaben":        5,
    "kosten":          5,
    "einzahlung":      6,
    "einzahlungen":    6,
    "auszahlung":      7,
    "auszahlungen":    7,
    "investition":     7,
    "investitionen":   7,
}

# Steuerungskategorie-Keyword-Mapping
SK_KEYWORDS = {
    "PFLICHT_STRIKT":    ["pflicht", "zwingend", "rechtsanspruch", "einklagbar"],
    "PFLICHT_ERMESSEN":  ["pflicht ermessen", "pflichtaufgabe mit ermessen"],
    "FREIWILLIG":        ["freiwillig", "freiwillige", "kür", "optional", "gestaltungsspielraum"],
    "UEBERTRAGEN":       ["übertragen", "uebertragen", "auftragsangelegenheit", "konnexität"],
}

# Stellenplan-Keywords (Headcount-Abfragen — nicht Personalkosten!)
STELLENPLAN_KEYWORDS = [
    "stellenplan", "planstelle", "planstellen",
    "stelle ", "stellen ", " stelle", " stellen",  # Leerzeichen verhindert Match auf "Aufwandsstelle" etc.
    "besoldungsgruppe", "entgeltgruppe",
    "vbe ", "vollzeitäquivalent", "vollzeitaequivalent",
    "kopfzahl", "köpfe",
    "wie viele mitarbeiter", "wieviele mitarbeiter",
    "wie viele beamte", "wieviele beamte",
    "wie viele beschäftigte", "wieviele beschäftigte",
    "wie viele tarifbeschäftigte", "wieviele tarifbeschäftigte",
    "anzahl stellen", "anzahl mitarbeiter", "anzahl beschäftigte",
]

# HSK-Keywords (Haushaltssicherungskonzept)
HSK_KEYWORDS = [
    "hsk",
    "haushaltssicherung",
    "konsolidierungsmaßnahme",
    "konsolidierungsmassnahme",
    "sparmaßnahme",
    "sparmassnahme",
    "wie viel hat suhl gespart",
    "wieviel hat suhl gespart",
]

# Personalausgaben-Keywords (Personalkosten in €, NICHT Stellenplan/Headcount!)
# Bewusst mehrwortig/spezifisch, damit "Personalausgaben 2025" nicht ueber
# TEILPLAN_KEYWORDS["personal"] -> TP03 in den generischen Teilplan-Fallback laeuft.
PERSONALAUSGABEN_KEYWORDS = [
    "personalausgaben", "personalkosten", "personalaufwand",
    "personalaufwendungen", "dienstbezüge", "dienstbezuege",
    "gehälter", "gehaelter", "löhne", "loehne", "lohnkosten",
    "personalquote",
]

# Beteiligungen-Keywords (staedtische Gesellschaften: Umsatz, Gewinn/Verlust, Kennzahlen)
BETEILIGUNG_KEYWORDS = [
    "beteiligung", "beteiligungen", "beteiligungsunternehmen",
    "tochtergesellschaft", "tochtergesellschaften", "gesellschaft",
    "gesellschaften", "eigenbetrieb",
]

# Bilanz-Keywords: Text-Trigger -> Suchbegriff fuer bezeichnung LIKE in bilanz_positionen
# None-Wert = generischer Trigger ohne Suchbegriff (zeigt Ebene-1-Uebersicht)
BILANZ_KEYWORDS = {
    "rückstellung":         "rückstellung",
    "rueckstellung":        "rückstellung",
    "verbindlichkeit":      "verbindlichkeit",
    "forderung":            "forderung",
    "rücklage":             "rücklage",
    "ruecklage":            "rücklage",
    "eigenkapital":         "eigenkapital",
    "sachanlage":           "sachanlage",
    "finanzanlage":         "finanzanlage",
    "sonderposten":         "sonderposten",
    "rechnungsabgrenzung":  "rechnungsabgrenzung",
    "bilanzsumme":          None,
    "bilanz":               None,
    "vermögen":             None,
    "vermoegen":            None,
}

# Produktbereiche nach kommunalem Produktrahmen (erste 3 Ziffern der Produktnummer).
# Gegen die Kontenbezeichnungen in der DB geprueft (2026-12-01): z.B. 126 = Beamten-
# bezuege Feuerwehr, 312 = KdU § 22 SGB II, 547 = Zuweisung an Beteiligungsunternehmen
# (SNG). Bewusst NICHT die Namen aus generate_json.PRODUKT_NAMEN verwenden — die sind
# teils geraten und falsch (z.B. 547000 dort "Kassen- & Finanzverwaltung").
# Stichwort-Match: Token beginnt mit dem Stichwort (z.B. "kita" -> "kitas").
PRODUKTBEREICHE = [
    # (stichworte, prefixe, bezeichnung)
    (("feuerwehr", "brandschutz"),                          ("126",), "Brandschutz / Feuerwehr"),
    (("rettungsdienst",),                                   ("127",), "Rettungsdienst"),
    (("katastrophenschutz",),                               ("128",), "Katastrophenschutz"),
    (("ordnungsamt",),                                      ("122",), "Ordnungsangelegenheiten"),
    (("kita", "kindertages", "kindergart", "krippe", "tagespflege"),
                                                            ("361", "365"), "Kindertagesbetreuung"),
    (("jugendarbeit", "jugendclub", "jugendzentr", "jugendhaus"),
                                                            ("362", "366"), "Jugendarbeit und Jugendeinrichtungen"),
    (("hilfe zur erziehung", "hilfen zur erziehung", "hze", "erziehungshilfe"),
                                                            ("363",), "Hilfen zur Erziehung und sonstige Jugendhilfeleistungen"),
    (("eingliederungshilfe", "schulbegleitung", "sgb ix", "behindertenhilfe"),
                                                            ("316",), "Eingliederungshilfe (SGB IX)"),
    (("stadtrat", "stadtrats", "ausschüsse", "ausschuesse", "gremien", "fraktion"),
                                                            ("111130", "111160"), "Stadtrat, Ausschüsse und Gremien"),
    (("strassenbeleuchtung", "straßenbeleuchtung", "beleuchtung"),
                                                            ("541030",), "Straßenbeleuchtung"),
    (("unterhaltsvorschuss",),                              ("341",), "Unterhaltsvorschuss"),
    (("sozialhilfe", "sgb xii", "grundsicherung"),          ("311",), "Sozialhilfe / Grundsicherung (SGB XII)"),
    (("unterkunft", "kdu", "buergergeld", "bürgergeld", "sgb ii", "hartz"),
                                                            ("312",), "Grundsicherung für Arbeitsuchende / Kosten der Unterkunft (SGB II)"),
    (("asyl", "fluechtling", "flüchtling", "gefluechtet", "geflüchtet"),
                                                            ("313",), "Leistungen für Asylbewerber"),
    (("grundschul",),                                       ("211",), "Grundschulen"),
    (("gymnasi",),                                          ("217",), "Gymnasien"),
    (("foerderschul", "förderschul"),                       ("221",), "Förderschulen"),
    (("berufsschul", "berufliche schule", "berufsbildende"), ("231",), "Berufliche Schulen"),
    (("schuelerbefoerderung", "schülerbeförderung", "schulbus"), ("241",), "Schülerbeförderung"),
    (("museum", "museen"),                                  ("252",), "Museen"),
    (("musikschul",),                                       ("263",), "Musikschule"),
    (("volkshochschul", "vhs"),                             ("271",), "Volkshochschule"),
    (("bibliothek", "buecherei", "bücherei"),               ("272",), "Bibliothek"),
    (("tierpark", "zoo"),                                   ("253",), "Tierpark"),
    (("schwimmbad", "hallenbad", "freibad", "baeder", "bäder", "sportstaett", "sportstätt", "sporthalle"),
                                                            ("424",), "Sportstätten und Bäder"),
    (("sportfoerderung", "sportförderung", "sportverein"),  ("421",), "Sportförderung"),
    (("tourismus", "touristik"),                            ("575",), "Tourismus"),
    (("oepnv", "öpnv", "nahverkehr", "busverkehr", "stadtbus", "busse"),
                                                            ("547",), "ÖPNV"),
    (("strassenreinigung", "straßenreinigung"),             ("545",), "Straßenreinigung"),
    (("gemeindestrass", "gemeindestraß"),                   ("541",), "Gemeindestraßen"),
    (("gruenanlage", "grünanlage", "gruenflaeche", "grünfläche", "parkanlage"),
                                                            ("551",), "Öffentliches Grün / Landschaftsbau"),
    (("friedhof", "friedhöf", "friedhoef", "bestattung"),    ("553",), "Friedhofs- und Bestattungswesen"),
    (("muell", "müll", "abfallwirtschaft"),                 ("537",), "Abfallwirtschaft"),
    (("klimaschutz",),                                      ("561",), "Umweltschutzmaßnahmen / Klimaschutz"),
]

# Einzelne Konten (Steuern, Zuweisungen, ...): Stichwort -> SQL-LIKE-Muster auf
# konten.bezeichnung. Nur Ergebnishaushalt (KK4/KK5), sonst doppelte Zaehlung mit
# den spiegelbildlichen Finanzkonten (6x/7x).
KONTO_STICHWORTE = {
    "grundsteuer":          "%grundsteuer%",
    "gewerbesteuer":        "%gewerbesteuer%",
    "hundesteuer":          "%hundesteuer%",
    "zweitwohnung":         "%zweitwohnung%",
    "vergnuegungssteuer":   "%vergn%steuer%",
    "vergnügungssteuer":    "%vergn%steuer%",
    "einkommensteuer":      "%einkommensteuer%",
    "umsatzsteuer":         "%anteil an der umsatzsteuer%",
    "schluesselzuweisung":  "%schl%sselzuweisung%",
    "schlüsselzuweisung":   "%schl%sselzuweisung%",
    "steuereinnahmen":      "%steuer%",
    "zinsen":               "%zins%",
    "energiekosten":        "%energie%",
    "energie":              "%energie%",
    "abschreibung":         "%abschreibung%",
}

# Kuerzungs-/Sparfragen ("Wo kann die Stadt sparen?"). Entscheidung Tobias 2026-12-02:
# beantworten, aber nur als Uebersicht der freiwilligen Leistungen mit deutlichem
# Hinweis, dass Abwaegung und Verantwortung beim Stadtrat liegen. Kein Ranking als
# Kuerzungsvorschlag. "gespart" (HSK-Rueckblick) bewusst nicht enthalten.
KUERZUNG_RE = re.compile(
    r"\b(kürz\w*|kuerz\w*|streich\w*|einspar\w*|sparen|sparpotenzi\w*|sparpotenti\w*|"
    r"sparmöglich\w*|sparmoeglich\w*|wegkürz\w*|zusammenstreich\w*)\b")

# Andere Kommunen/Ebenen: Daten liegen nur fuer Suhl vor.
FREMDE_ORTE = (
    "erfurt", "jena", "gera", "weimar", "gotha", "eisenach", "nordhausen", "ilmenau",
    "meiningen", "schmalkalden", "sonneberg", "hildburghausen", "arnstadt", "mühlhausen",
    "muehlhausen", "saalfeld", "berlin", "münchen", "muenchen", "hamburg", "leipzig",
    "dresden", "chemnitz", "thüringen", "thueringen", "landkreis", "bundeshaushalt",
)

# Haeufige Begriffe ohne eigene Buchung, mit erklaerender Antwort statt "nichts gefunden"
ERKLAERUNGEN = {
    "kreisumlage": ("Suhl ist eine kreisfreie Stadt und zahlt daher keine Kreisumlage. Sie nimmt "
                    "Kreisaufgaben selbst wahr und erhält dafür Schlüsselzuweisungen für "
                    "Kreisaufgaben (Frage z. B.: „Schlüsselzuweisungen 2026“)."),
    "winterdienst": ("Der Winterdienst ist im Haushalt nicht als eigener Posten ausgewiesen. Ihn erbringt der "
                     "Eigenbetrieb Kommunale Dienstleistungen Suhl (KDS); die Stadt zahlt dafür eine Zuweisung, "
                     "die im Produkt Gemeindestraßen (541000) zusammen mit dem übrigen Straßenunterhalt steht "
                     "(Frage z. B.: „Gemeindestraßen 2026“)."),
}

# Investitionsplan (Tabellen investitionsmassnahmen*)
INVESTITION_KEYWORDS = (
    "investition", "investiv", "investier", "baumassnahme", "baumaßnahme",
    "bauprojekt", "foerdermittel", "fördermittel", "foerderung", "förderung",
    "foerderquote", "förderquote", "eigenanteil", "zuwendung",
)

# Schuldenstand (Tabelle schulden_entwicklung)
SCHULDEN_KEYWORDS = ("schulden", "verschuldung", "schuldenstand", "kredit", "darlehen")

# Finanzierungstaetigkeit (seit 2026-12-04 in der DB): Kreditaufnahme, Tilgung, Kassenkredite.
# Vor Schulden geprueft ("Wie viel Kredit nimmt Suhl auf?" ist keine Frage nach dem Schuldenstand).
FINANZIERUNG_KEYWORDS = ("kreditaufnahm", "neuverschuld", "tilgung", "tilgen", "getilgt", "kassenkredit",
                         "liquiditätskredit", "liquiditaetskredit", "kipg", "neue kredite", "neuen kredit",
                         "kredite aufnehm", "kredit aufnehm")
KIPG_HINWEIS = ("Die Kreditaufnahmen ab 2026 sind Kredite nach dem Thüringer Kommunalinvestitionsprogramm "
                "(ThürKIpG), Kreditkontingent der Stadt insgesamt 14.998.520 €. Für Zins und Tilgung kommt "
                "das Land auf; sie zählen deshalb nicht zum Schuldenstand der eigenen Investitionskredite "
                "(HH-Plan 2026, Vorbericht S. 93).")

# Zeitreihe ("Entwicklung", "Verlauf", "letzte N Jahre", "seit 2022")
ZEITREIHE_KEYWORDS = (
    "entwicklung", "entwickelt", "entwickeln", "verlauf", "zeitreihe", "trend",
    "über die jahre", "ueber die jahre", "im zeitverlauf", "jahre hinweg",
)

# Woerter, die eine Gesamt-Haushaltsfrage signalisieren (Fallback auf Jahresueberblick
# ist dann richtig). Substring-Match.
GESAMT_SIGNALWOERTER = (
    "haushalt", "gesamt", "insgesamt", "jahresergebnis", "ergebnis", "defizit",
    "fehlbetrag", "ueberschuss", "überschuss", "summe", "überblick", "ueberblick",
    "übersicht", "uebersicht", "ertr", "aufwend", "einnahm", "ausgab", "einzahl",
    "auszahl", "finanz", "kosten", "budget", "etat", "stadt", "suhl",
)

# Fuellwoerter fuer die "unbekannter Begriff"-Erkennung (nur Woerter >= 5 Zeichen
# relevant). Lieber zu viele als zu wenige: ein uebersehenes Fuellwort fuehrt nur zu
# einer ehrlichen Rueckfrage, nicht zu falschen Zahlen.
FUELLWOERTER = {
    "kannst", "könntest", "koenntest", "bitte", "einmal", "zufällig", "zufaellig",
    "suche", "sucht", "summe", "summen", "gesamtsumme", "zusammen", "zusammengerechnet",
    "kumuliert", "kumulierte", "aufsummiert", "addiert", "addiere",
    "entwickelt", "entwickeln", "entwickelte", "verändert", "veraendert",
    "warum", "wieso", "weshalb", "weswegen", "gründe", "gruende", "ursache", "ursachen",
    "begründung", "begruendung", "teurer", "billiger", "günstiger", "guenstiger", "anstieg",
    "gestiegen", "steigen", "steigt", "gesunken", "sinken", "sinkt",
    "deinen", "deinem", "deiner", "meinen", "unsere", "unserer", "unseren",
    "suchen", "heraus", "raussuchen", "heraussuchen", "zeigen", "zeige", "nenne",
    "nennen", "geben", "liste", "listen", "auflisten", "aufstellung", "darstellen",
    "welche", "welcher", "welches", "wieviel", "wieviele", "viele", "hoch", "hoher",
    "höhe", "hoehe", "wurde", "wurden", "werden", "worden", "wird", "haben", "hatte",
    "hatten", "gibt", "gab", "geben", "jahre", "jahren", "jahres", "letzten", "letzen",
    "letzte", "vergangenen", "aktuell", "aktuelle", "aktuellen", "derzeit", "heute",
    "zwischen", "gegenüber", "gegenueber", "vergleich", "vergleiche", "entwicklung",
    "verlauf", "seit", "bisher", "insgesamt", "geplant", "geplante", "geplanten",
    "planung", "plan", "ansatz", "planansatz", "tatsächlich", "tatsaechlich",
    "ergebnis", "rechnungsergebnis", "zahlen", "daten", "informationen", "infos",
    "frage", "fragen", "wissen", "erfahren", "schauen", "nachschauen", "prüfen",
    "pruefen", "berechnen", "rechne", "über", "ueber", "dieser", "diese", "dieses",
    "diesem", "einen", "einem", "einer", "eines", "unter", "durch", "wegen", "damit",
    "dafür", "dafuer", "davon", "darin", "etwa", "ungefähr", "ungefaehr", "genau",
    "ausgegeben", "eingenommen", "gekostet", "kostet", "kosten", "betrag", "beträge",
    "betraege", "euro", "millionen", "prozent", "anteil", "steigen", "gestiegen",
    "sinken", "gesunken", "verändert", "veraendert", "veränderung", "veraenderung",
    "bereich", "bereiche", "posten", "positionen", "stadtrat", "stadträte",
    "buerger", "bürger", "verwaltung", "teilplan", "teilplaene", "teilpläne",
    "produkt", "produkte", "konto", "konten", "ausgaben", "einnahmen", "aufwand",
    "aufwendungen", "erträge", "ertraege", "brauche", "brauchen", "möchte",
    "moechte", "würde", "wuerde", "würdest", "wuerdest", "sollte", "müssen",
    "muessen", "stadt", "suhler", "suhl",
}


# ── DB-Zugriff ────────────────────────────────────────────────────────────────

def get_con():
    if not os.path.exists(DB_PATH):
        _exit_error(f"Datenbank nicht gefunden: {DB_PATH}\n"
                    "Bitte BUDGET_DB_PATH setzen oder DB unter "
                    "/opt/omni-haushalt/suhl_haushalt.db ablegen.")
    # URI-Modus: read-only (kein Journal-File noetig, funktioniert auch auf gemounteten Volumes)
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def _exit_error(msg):
    print(f"FEHLER: {msg}", file=sys.stderr)
    sys.exit(1)


# ── Hilfsfunktionen ───────────────────────────────────────────────────────────

def _de(num_str):
    """Python-Zahlformat (1,234.5) -> deutsch (1.234,5)."""
    return num_str.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def fmt_eur(v, mio_threshold=500_000):
    """Deutsches Betragsformat: '35,281 Mio. €' / '1.900 €' / '650,00 €'.
    (Bis 2026-12 stand hier '35.281 Mio. €' — auf Deutsch als 35 Mrd. lesbar.)"""
    if v is None:
        return "—"
    av = abs(v)
    sign = "-" if v < 0 else ""
    if av >= mio_threshold:
        return f"{sign}{_de(f'{av / 1_000_000:,.3f}')} Mio. €"
    if av >= 1_000:
        return f"{sign}{_de(f'{av:,.0f}')} €"
    return f"{sign}{_de(f'{av:.2f}')} €"


def fmt_teur(v):
    """T€-Werte (Beteiligungen, Schulden): '12.345 T€'."""
    if v is None:
        return "—"
    return f"{_de(f'{v:,.0f}')} T€"


def fmt_pct(p, signed=False):
    if p is None:
        return "—"
    s = f"{p:+.1f}" if signed else f"{p:.1f}"
    return f"{_de(s)} %"


def fmt_stellen(v):
    """Planstellen im deutschen Format: 490,238 / 1,000 / 0,500"""
    if v is None:
        return "—"
    return f"{v:.3f}".replace(".", ",")


def fmt_diff(a, b):
    if a is None or b is None or a == 0:
        return ""
    d = b - a
    # abs(a) damit Vorzeichen des % immer dem Vorzeichen von d entspricht
    pct = d / abs(a) * 100
    sign = "+" if d >= 0 else ""
    return f"{sign}{fmt_eur(d)} ({fmt_pct(pct, signed=True)})"


def get_available_years(con):
    rows = con.execute(
        "SELECT DISTINCT daten_jahr FROM haushaltswerte ORDER BY daten_jahr"
    ).fetchall()
    return [r[0] for r in rows]


def get_best_wert_typ(year, con):
    """Bester PLANwert eines Jahres (Ist waehlt basis_wert_typ ausdruecklich).
    Fuer 2022 gibt es keinen eigenen Planansatz, nur 'Ansatz Vorjahr' im HH-Plan 2023;
    bis 2026-12-03 stand IST_ERGEBNIS davor, sodass 'Planansatz 2022 zum Vergleich'
    das Ist wiederholte."""
    rows = con.execute(
        "SELECT DISTINCT wert_typ FROM haushaltswerte WHERE daten_jahr=?",
        (year,)
    ).fetchall()
    available = [r[0] for r in rows]
    if PLAN_QUELLE.get(year) in available:
        return PLAN_QUELLE[year]
    for preferred in ("PLAN_ANSATZ", "ANSATZ_VORJAHR", "FINANZPLANUNG", "IST_ERGEBNIS"):
        if preferred in available:
            return preferred
    return available[0] if available else "PLAN_ANSATZ"


def get_default_year(con):
    rows = con.execute(
        "SELECT DISTINCT daten_jahr FROM haushaltswerte "
        "WHERE wert_typ='PLAN_ANSATZ' ORDER BY daten_jahr DESC LIMIT 1"
    ).fetchone()
    return rows[0] if rows else 2025


_PLAN_JAHR_CACHE = {}


def get_plan_jahr(con, year, wert_typ):
    """Neuester HH-Plan, der (daten_jahr, wert_typ) enthaelt.

    WICHTIG: FINANZPLANUNG-Werte (z.B. 2027) stehen in mehreren HH-Plaenen
    (2025, 2026, ...). Ohne diesen Filter wurden sie bis 2026-12 aufsummiert
    -> Jahressumme 2027 ca. dreifach. Analog zu kk_sum_y() in generate_json.py."""
    key = (year, wert_typ)
    if key not in _PLAN_JAHR_CACHE:
        r = con.execute(
            "SELECT MAX(haushaltsplan_jahr) FROM haushaltswerte WHERE daten_jahr=? AND wert_typ=?",
            (year, wert_typ),
        ).fetchone()
        _PLAN_JAHR_CACHE[key] = r[0] if r else None
    return _PLAN_JAHR_CACHE[key]


def get_wert_typen(con, year):
    """Alle Werttypen eines Jahres."""
    return {r[0] for r in con.execute(
        "SELECT DISTINCT wert_typ FROM haushaltswerte WHERE daten_jahr=?", (year,))}


def get_plan_typ(con, year):
    """Planwert eines Jahres: PLAN_ANSATZ, sonst ANSATZ_VORJAHR (Plan aus Folgeplan),
    sonst FINANZPLANUNG. None, wenn nichts vorliegt."""
    typen = get_wert_typen(con, year)
    if PLAN_QUELLE.get(year) in typen:
        return PLAN_QUELLE[year]
    for wt in ("PLAN_ANSATZ", "ANSATZ_VORJAHR", "FINANZPLANUNG"):
        if wt in typen:
            return wt
    return None


def wants_ist(text):
    # Bewusst kein nacktes "ist" — kommt in fast jeder Frage vor ("Wie hoch ist ...").
    # Erkannt werden "Ist-Ergebnis", "Istwerte", "2024 Ist", "Ist 2024", "(Ist)", "... Ist?".
    t = text.lower()
    if re.search(r"\bist[- ]?(ergebnis\w*|wert\w*|zahl\w*|stand)\b", t):
        return True
    if re.search(r"\b20\d{2}\s*\(?ist\b|\bist\s+20\d{2}\b|\(ist\)|\bist\s*[?.!]?\s*$", t):
        return True
    return any(w in t for w in ("tatsächlich", "tatsaechlich", "rechnungsergebnis",
                                "jahresabschluss", "wirklich ausgegeben"))


def wants_plan(text):
    """Ausdruecklich Planwerte gewuenscht ("Plan 2024", "geplant", "Ansatz")."""
    return bool(re.search(r"\b(plan|planansatz|planwerte?|ansatz|ansätze|ansaetze|geplant\w*|soll)\b",
                          text.lower()))


def ist_verfuegbar(con, year):
    return "IST_ERGEBNIS" in get_wert_typen(con, year)


def basis_wert_typ(con, year, text):
    """Werttyp fuer eine Einzeljahres-/Vergleichsabfrage: Ist-Ergebnis, wenn das Jahr
    abgeschlossen ist (Ist liegt vor) und nicht ausdruecklich der Plan gefragt ist;
    sonst None (= bester Planwert)."""
    if ist_verfuegbar(con, year) and (wants_ist(text) or not wants_plan(text)):
        return "IST_ERGEBNIS"
    return None


def datenstand_text(con):
    """Kurzbeschreibung der verfuegbaren Jahre je Werttyp."""
    jahre = {}
    for r in con.execute("SELECT DISTINCT daten_jahr, wert_typ FROM haushaltswerte"):
        jahre.setdefault(r[1], []).append(r[0])
    teile = []
    if jahre.get("IST_ERGEBNIS"):
        teile.append(f"Ist-Ergebnisse {min(jahre['IST_ERGEBNIS'])}–{max(jahre['IST_ERGEBNIS'])}")
    plan = jahre.get("PLAN_ANSATZ", [])
    if plan:
        teile.append(f"Planansätze {min(plan)}–{max(plan)}")
    if jahre.get("FINANZPLANUNG"):
        teile.append(f"Finanzplanung bis {max(jahre['FINANZPLANUNG'])}")
    return ", ".join(teile)


def has_stellenplan_tables(con):
    try:
        con.execute("SELECT 1 FROM stellenplan LIMIT 1")
        return True
    except Exception:
        return False


def has_hsk_tables(con):
    try:
        con.execute("SELECT 1 FROM hsk_massnahmen LIMIT 1")
        return True
    except Exception:
        return False


def get_stellenplan_years(con):
    rows = con.execute(
        "SELECT DISTINCT daten_jahr FROM stellenplan ORDER BY daten_jahr"
    ).fetchall()
    return [r[0] for r in rows]


def has_beteiligungen_tables(con):
    try:
        con.execute("SELECT 1 FROM beteiligungen LIMIT 1")
        con.execute("SELECT 1 FROM beteiligungen_kennzahlen LIMIT 1")
        return True
    except Exception:
        return False


def has_bilanz_tables(con):
    try:
        con.execute("SELECT 1 FROM bilanz_positionen LIMIT 1")
        return True
    except Exception:
        return False


def resolve_ground_truth(year, kk_nr, db_summe, wert_typ="PLAN_ANSATZ"):
    plan_typ = PLAN_QUELLE.get(year, "PLAN_ANSATZ")
    if wert_typ == plan_typ and year in GROUND_TRUTH and kk_nr in GROUND_TRUTH[year]:
        return GROUND_TRUTH[year][kk_nr], True
    return db_summe, False


# ── Intent-Erkennung ──────────────────────────────────────────────────────────

def detect_years(text):
    return sorted(set(int(y) for y in re.findall(r"\b(20\d{2})\b", text)))


def detect_teilplaene(text):
    t = text.lower()
    found = set()
    # Explizite Nummer: "TP 07", "TP7", "Teilplan 9"
    for m in re.finditer(r"\b(?:tp|teilplan)\s*0?(\d{1,2})\b", t):
        nr = int(m.group(1))
        if 1 <= nr <= 12:
            found.add(f"{nr:02d}")
    # Laengere Keywords zuerst (Prioritaet: "zentrale dienste" vor "zentrale")
    toks = tokens(t)
    for kw in sorted(TEILPLAN_KEYWORDS, key=len, reverse=True):
        if kw == "verwaltung":
            # Nur "Verwaltung"/"Verwaltungsfuehrung" selbst meint TP 01. "Stadtverwaltung"
            # ist die ganze Stadt, "Finanzverwaltung" TP 04, "Ortsteilverwaltung" ein Produkt
            # (Testlauf 2026-12-02: "Planstellen der Stadtverwaltung" lieferte nur TP 01).
            if any(tok == "verwaltung" or tok.startswith("verwaltungsf") for tok in toks):
                found.update(TEILPLAN_KEYWORDS[kw])
            continue
        if kw in t:
            found.update(TEILPLAN_KEYWORDS[kw])
    return sorted(found)


def detect_kk(text):
    t = text.lower()
    # Laengere Keywords zuerst
    for kw in sorted(KONTENKLASSE_KEYWORDS, key=len, reverse=True):
        if kw in t:
            return KONTENKLASSE_KEYWORDS[kw]
    return None


SK_LABELS = {
    "PFLICHT_STRIKT":   "Strikte Pflichtaufgaben (einklagbarer Rechtsanspruch)",
    "PFLICHT_ERMESSEN": "Pflichtaufgaben mit Ermessensspielraum",
    "FREIWILLIG":       "Freiwillige Selbstverwaltungsaufgaben",
    "UEBERTRAGEN":      "Übertragene Aufgaben (Auftragsangelegenheiten)",
}


def detect_sk(text):
    t = text.lower()
    for code, keywords in SK_KEYWORDS.items():
        for kw in keywords:
            if kw in t:
                return code
    return None


TOPN_STAEMME = r"(größt|grösst|groesst|wichtigst|teuerst|höchst|hoechst)"


def detect_topn(text):
    t = text.lower()
    m = re.search(r"top\s*(\d+)", t) or re.search(r"\b(\d{1,2})\s+" + TOPN_STAEMME, t)
    if m:
        return int(m.group(1))
    if re.search(r"\b" + TOPN_STAEMME + r"\w*", t):
        return 5
    return None


def detect_comparison(text):
    t = text.lower()
    return any(w in t for w in ("vs", "versus", "vergleich", "vergleiche", "entwicklung", "gegenüber", "gegenueber"))


def tokens(text):
    return re.findall(r"[a-zäöüß]+", text.lower())


def _kw_match(kw, text_lower, toks):
    """Mehrwort-Stichwort: Substring. Einzelwort: ein Token beginnt damit, bei langen
    Stichwoertern (>= 8 Zeichen) auch als Wortteil ("Stadtbibliothek" -> "bibliothek")."""
    if " " in kw:
        return kw in text_lower
    return any(tok.startswith(kw) or (len(kw) >= 8 and kw in tok) for tok in toks)


def detect_stellenplan(text):
    t = text.lower()
    toks = tokens(text)
    # "stelle"/"stellen" nur als eigenes Wort — sonst triggern "darstellen",
    # "bereitstellen", "Aufwandsstelle" faelschlich den Stellenplan.
    if any(tok in ("stelle", "stellen") for tok in toks):
        return True
    return any(kw in t for kw in STELLENPLAN_KEYWORDS if kw.strip() not in ("stelle", "stellen"))


def detect_bereich(text):
    """Produktbereich(e) nach Produktrahmen. Rueckgabe: Liste (prefixe, bezeichnung)."""
    t = text.lower()
    toks = tokens(text)
    found = []
    for stichworte, prefixe, bez in PRODUKTBEREICHE:
        if any(_kw_match(kw, t, toks) for kw in stichworte):
            found.append((prefixe, bez))
    return found


def detect_konto(text):
    """Konto-Stichwort (Steuern, Zuweisungen, ...). Rueckgabe: (stichwort, like) oder None."""
    t = text.lower()
    toks = tokens(text)
    for kw in sorted(KONTO_STICHWORTE, key=len, reverse=True):
        if _kw_match(kw, t, toks):
            return kw, KONTO_STICHWORTE[kw]
    return None


def detect_investition(text):
    t = text.lower()
    toks = tokens(text)
    return any(_kw_match(kw, t, toks) for kw in INVESTITION_KEYWORDS)


def detect_schulden(text):
    toks = tokens(text)
    # "schuldnerberatung" soll NICHT triggern -> Token muss mit Stichwort beginnen
    return any(tok.startswith(kw) for kw in SCHULDEN_KEYWORDS for tok in toks
               if not tok.startswith("schuldner"))


def detect_finanzierung(text):
    t = text.lower()
    if any(kw in t for kw in FINANZIERUNG_KEYWORDS):
        return True
    return "kredit" in t and bool(re.search(
        r"\b(nimmt|nehmen|aufnehmen|aufgenommen|aufnahme|leiht|leihen|geliehen)\b", t))


def detect_zeitreihe(text):
    """Zeitreihen-Wunsch. Rueckgabe: dict(n=..., seit=...) oder None."""
    t = text.lower()
    m = re.search(r"letzte[nrm]?\s+(\d{1,2})\s+jahr", t) or re.search(r"letzen\s+(\d{1,2})\s+jahr", t)
    if m:
        return {"n": int(m.group(1))}
    m = re.search(r"(?:seit|ab)\s+(20\d{2})", t)
    if m:
        return {"seit": int(m.group(1))}
    m = re.search(r"\b(20\d{2})\s*(?:bis|-|–)\s*(?:20\d{2}\b|heute|jetzt)", t)
    if m:
        return {"seit": int(m.group(1))}
    if any(kw in t for kw in ZEITREIHE_KEYWORDS):
        return {}
    return None


def unbekannte_begriffe(text):
    """Inhaltswoerter (>= 5 Zeichen), die weder Fuellwort noch Gesamt-Signal sind.
    Grundlage fuer die ehrliche Antwort 'dazu finde ich nichts' statt eines
    kommentarlosen Gesamtueberblicks."""
    out = []
    for tok in tokens(text):
        if len(tok) < 5 or tok in FUELLWOERTER:
            continue
        if any(sig in tok for sig in GESAMT_SIGNALWOERTER):
            continue
        out.append(tok)
    return out


def detect_hsk(text):
    t = text.lower()
    return any(kw in t for kw in HSK_KEYWORDS)


def detect_personalausgaben(text):
    t = text.lower()
    return any(kw in t for kw in PERSONALAUSGABEN_KEYWORDS)


def detect_beteiligungen(text, con):
    """Matcht auf generische Beteiligungs-Keywords ODER auf ein bekanntes
    Firmenkuerzel/-namensfragment aus der beteiligungen-Tabelle."""
    t = text.lower()
    toks = set(tokens(text))
    try:
        rows = con.execute("SELECT kuerzel, name FROM beteiligungen").fetchall()
    except Exception:
        rows = []
    # Erste Namenswoerter, die zu allgemein sind ("Suhler Sozialkosten",
    # "staedtische Investitionen" -> frueher faelschlich SSB bzw. SNG).
    zu_allgemein = {"suhler", "städtische", "staedtische", "stadt", "sport", "sport-",
                    "institut", "eigenbetrieb", "kiv"}
    # Spezifisches Namenswort vor generischem Stichwort: "Nahverkehrsgesellschaft"
    # enthaelt "gesellschaft" und lieferte frueher die Liste aller Beteiligungen.
    generisch = zu_allgemein | {"gesellschaft", "gesellschaften", "gmbh", "mbh", "ggmbh",
                                "beteiligungs", "beteiligungsgesellschaft", "kommunale",
                                "städtischen", "staedtischen", "zella", "mehlis",
                                "informationsverarbeitung", "bestattungsinstitut"}
    for r in rows:
        if (r["kuerzel"] or "").lower() == "stadt":
            continue
        namenswoerter = [w for w in tokens(r["name"] or "") if len(w) >= 6 and w not in generisch]
        if any(tok == w or tok.startswith(w) for tok in toks for w in namenswoerter):
            return True, r["kuerzel"]
    # Kuerzel vor generischem Stichwort: "Kostenentwicklung der SNG (Beteiligung)"
    # lieferte frueher die Jahresuebersicht aller Firmen statt der SNG
    # (Chat-Auswertung 03.12.2026).
    # Laengere Kuerzel zuerst ("SWSZ_NETZ" vor "SWSZ")
    for r in sorted(rows, key=lambda r: -len(r["kuerzel"] or "")):
        kuerzel = (r["kuerzel"] or "").lower()
        name = (r["name"] or "").lower()
        if kuerzel == "stadt":
            continue
        # Kuerzel nur als ganzes Wort ("sw" steckte frueher in "auswirkung")
        if kuerzel and (kuerzel in toks or ("_" in kuerzel and kuerzel.replace("_", " ") in t)):
            return True, r["kuerzel"]
        first_word = name.split()[0] if name else ""
        if len(first_word) >= 4 and first_word not in zu_allgemein and first_word in toks:
            return True, r["kuerzel"]
    if any(kw in t for kw in BETEILIGUNG_KEYWORDS):
        return True, None
    return False, None


def detect_bilanz(text):
    t = text.lower()
    for kw, suchbegriff in BILANZ_KEYWORDS.items():
        if kw in t:
            return True, suchbegriff
    return False, None


# ── Query-Funktionen ──────────────────────────────────────────────────────────

def query_jahressumme(con, year, wert_typ=None):
    """Gesamthaushalt eines Jahres.

    Ergebnishaushalt (KK4/5): Summe ohne interne Leistungsverrechnung (48x/58x),
    beim PLAN_ANSATZ ersetzt durch den Satzungswert (GROUND_TRUTH), falls vorhanden.
    Finanzhaushalt: lfd. Verwaltungstaetigkeit aus Produkt 000000 (Gesamtfinanzplan),
    Investitionstaetigkeit aus Konten 68x/78x aller Produkte."""
    if wert_typ is None:
        wert_typ = get_best_wert_typ(year, con)
    pj = get_plan_jahr(con, year, wert_typ)

    rows = con.execute("""
        SELECT kk.nummer AS kk_nr, SUBSTR(k.konto_nummer,1,2) AS pre,
               (p.produkt_nummer = ?) AS ist_gesamtfp, SUM(h.betrag) AS summe
        FROM haushaltswerte h
        JOIN konten k ON h.konto_id = k.id
        JOIN kontenklassen kk ON k.kontenklasse_id = kk.id
        JOIN produkte p ON h.produkt_id = p.id
        WHERE h.daten_jahr = ? AND h.wert_typ = ? AND h.haushaltsplan_jahr = ?
          AND kk.nummer IN (4,5,6,7)
        GROUP BY 1, 2, 3
    """, (GESAMTFINANZPLAN_PRODUKT, year, wert_typ, pj)).fetchall()

    db = {4: 0.0, 5: 0.0}
    fin = {"lfd_ein": 0.0, "lfd_aus": 0.0, "inv_ein": 0.0, "inv_aus": 0.0}
    for r in rows:
        kk, pre, s = r["kk_nr"], r["pre"], (r["summe"] or 0.0)
        if pre in INTERNE_VERRECHNUNG_PREFIXE:
            continue
        if kk in (4, 5):
            db[kk] += s
        elif pre == "68":
            fin["inv_ein"] += s
        elif pre == "78":
            fin["inv_aus"] += s
        elif r["ist_gesamtfp"]:
            fin["lfd_ein" if kk == 6 else "lfd_aus"] += s

    kontenklassen = {}
    for kk_nr, bez in ((4, "Erträge"), (5, "Aufwendungen")):
        summe, gt = resolve_ground_truth(year, kk_nr, db[kk_nr], wert_typ)
        kontenklassen[kk_nr] = {"bezeichnung": bez, "summe": summe,
                                "db_summe": db[kk_nr], "gt_override": gt}

    # Der HH-Plan 2023 enthaelt in der DB keine Investitionskonten (68x/78x). Der Ansatz
    # desselben Jahres steht aber im Folgeplan (ANSATZ_VORJAHR) -> von dort uebernehmen.
    inv_quelle = None
    if wert_typ == "PLAN_ANSATZ" and not (fin["inv_ein"] or fin["inv_aus"]):
        pj_vj = get_plan_jahr(con, year, "ANSATZ_VORJAHR")
        if pj_vj:
            for r in con.execute("""
                SELECT SUBSTR(k.konto_nummer,1,2) AS pre, SUM(h.betrag) AS summe
                FROM haushaltswerte h JOIN konten k ON h.konto_id = k.id
                WHERE h.daten_jahr = ? AND h.wert_typ = 'ANSATZ_VORJAHR' AND h.haushaltsplan_jahr = ?
                  AND SUBSTR(k.konto_nummer,1,2) IN ('68','78')
                GROUP BY 1""", (year, pj_vj)):
                fin["inv_ein" if r["pre"] == "68" else "inv_aus"] += r["summe"] or 0.0
            if fin["inv_ein"] or fin["inv_aus"]:
                inv_quelle = pj_vj

    return {"year": year, "wert_typ": wert_typ, "haushaltsplan_jahr": pj,
            "kontenklassen": kontenklassen, "finanz": fin, "inv_quelle": inv_quelle}


def _scope_where(scope):
    """SQL-Filter fuer einen Abfrage-Scope (Teilplan, Produktbereich, Konto)."""
    kind = scope["kind"]
    if kind == "tp":
        ph = ",".join("?" * len(scope["tp_nrs"]))
        return f"t.nummer IN ({ph})", list(scope["tp_nrs"])
    if kind in ("bereich", "produkt"):
        parts = " OR ".join("p.produkt_nummer LIKE ?" for _ in scope["prefixe"])
        return (f"({parts}) AND LENGTH(p.produkt_nummer) = 6",
                [f"{pre}%" for pre in scope["prefixe"]])
    if kind == "konto":
        return "LOWER(k.bezeichnung) LIKE ?", [scope["like"]]
    if kind == "sk":
        return ("p.steuerungs_kategorie_id = (SELECT id FROM steuerungs_kategorien WHERE code = ?)",
                [scope["code"]])
    raise ValueError(kind)


def query_scope(con, scope, year, wert_typ=None):
    """Ertraege/Aufwendungen (KK4/5) und Investitionen (68x/78x) fuer einen Scope,
    gruppiert (Teilplan je TP, Produktbereich je Produkt, Konto je Konto).

    Teilplan/Produktbereich: inkl. interner Leistungsverrechnung (wie im Dashboard —
    sie verteilt reale Kosten zwischen Bereichen). Konto: nur KK4/5."""
    if wert_typ is None:
        wert_typ = get_best_wert_typ(year, con)
    pj = get_plan_jahr(con, year, wert_typ)
    where, params = _scope_where(scope)
    kind = scope["kind"]
    group_col = {"tp": "t.nummer", "bereich": "p.produkt_nummer", "produkt": "p.produkt_nummer",
                 "sk": "p.produkt_nummer", "konto": "k.konto_nummer"}[kind]
    name_col = {"tp": "t.bezeichnung", "bereich": "t.nummer || ' ' || t.bezeichnung",
                "produkt": "t.nummer || ' ' || t.bezeichnung", "sk": "t.nummer || ' ' || t.bezeichnung",
                "konto": "k.bezeichnung"}[kind]

    rows = con.execute(f"""
        SELECT {group_col} AS gruppe, MAX({name_col}) AS name, MAX(p.bezeichnung) AS produkt_name,
               SUM(CASE WHEN kk.nummer = 4 THEN h.betrag ELSE 0 END) AS ertraege,
               SUM(CASE WHEN kk.nummer = 5 THEN h.betrag ELSE 0 END) AS aufwendungen,
               SUM(CASE WHEN SUBSTR(k.konto_nummer,1,2) = '68' THEN h.betrag ELSE 0 END) AS inv_ein,
               SUM(CASE WHEN SUBSTR(k.konto_nummer,1,2) = '78' THEN h.betrag ELSE 0 END) AS inv_aus
        FROM haushaltswerte h
        JOIN produkte p ON h.produkt_id = p.id
        JOIN teilplaene t ON p.teilplan_id = t.id
        JOIN konten k ON h.konto_id = k.id
        JOIN kontenklassen kk ON k.kontenklasse_id = kk.id
        WHERE {where}
          AND h.daten_jahr = ? AND h.wert_typ = ? AND h.haushaltsplan_jahr = ?
          AND p.produkt_nummer != '000000'
          {"AND kk.nummer IN (4,5)" if kind == "konto" else ""}
        GROUP BY {group_col}
        ORDER BY {group_col}
    """, (*params, year, wert_typ, pj)).fetchall()

    gruppen = [dict(r) for r in rows]
    if kind == "konto":
        gruppen = [g for g in gruppen if g["ertraege"] or g["aufwendungen"]]
    total = {key: sum(g[key] or 0 for g in gruppen)
             for key in ("ertraege", "aufwendungen", "inv_ein", "inv_aus")}
    return {"year": year, "wert_typ": wert_typ, "haushaltsplan_jahr": pj,
            "scope": scope, "gruppen": gruppen, "total": total}


def query_teilplan(con, tp_nrs, year, wert_typ=None):
    return query_scope(con, {"kind": "tp", "tp_nrs": tp_nrs}, year, wert_typ)


def _norm(s):
    s = (s or "").lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    return s


def _stamm(wort):
    """Grobe Grundform fuer die Namenssuche ("sporthallen" -> "sporthalle")."""
    for suf in ("en", "n", "s", "e"):
        if wort.endswith(suf) and len(wort) - len(suf) >= 5:
            return wort[:-len(suf)]
    return wort


def suche_produkte(con, woerter, max_treffer=15):
    """6-stellige Produkte, deren Bezeichnung Suchwoerter enthaelt (seit 2026-12-02
    tragen die Produkte ihre echten Namen aus dem HH-Plan). Wie bei den Investitionen
    zaehlt die Laenge der getroffenen Woerter; nur die besten Treffer bleiben.
    Rueckgabe: (Liste (produkt_nummer, bezeichnung), Gewicht) — ([], 0) bei keinem
    oder zu vielen Treffern."""
    such = [_stamm(_norm(w)) for w in woerter if len(w) >= 5]
    if not such:
        return [], 0
    treffer = []
    for r in con.execute("SELECT produkt_nummer, bezeichnung FROM produkte "
                         "WHERE LENGTH(produkt_nummer) = 6 AND produkt_nummer != '000000'"):
        name = _norm(r[1])
        if name.startswith("produkt "):
            continue
        gewicht = sum(len(s) for s in such if s in name)
        if gewicht:
            treffer.append((r[0], r[1], gewicht))
    if not treffer:
        return [], 0
    best = max(g for _, _, g in treffer)
    treffer = [(nr, name) for nr, name, g in treffer if g == best]
    return (treffer, best) if len(treffer) <= max_treffer else ([], 0)


def _werte_fuer(con, scope, year, wert_typ):
    """(ertraege, aufwendungen, quelle) fuer Scope/Jahr/Werttyp."""
    if scope["kind"] == "gesamt":
        d = query_jahressumme(con, year, wert_typ)
        k = d["kontenklassen"]
        quelle = "Satzung" if k[5]["gt_override"] else None
        return k[4]["summe"], k[5]["summe"], quelle
    d = query_scope(con, scope, year, wert_typ)
    return d["total"]["ertraege"], d["total"]["aufwendungen"], None


def query_zeitreihe(con, scope, jahre):
    """Je Jahr: Ist-Ergebnis (falls vorhanden) und Planwert. 'basis' = Ist, sonst Plan."""
    punkte = []
    for y in jahre:
        typen = get_wert_typen(con, y)
        plan_typ = get_plan_typ(con, y)
        p = {"jahr": y, "plan_typ": plan_typ}
        if plan_typ:
            e, a, q = _werte_fuer(con, scope, y, plan_typ)
            p.update(plan_ertraege=e, plan_aufwendungen=a, plan_quelle=q)
        if "IST_ERGEBNIS" in typen:
            e, a, _ = _werte_fuer(con, scope, y, "IST_ERGEBNIS")
            p.update(ist_ertraege=e, ist_aufwendungen=a)
        if "ist_aufwendungen" in p:
            p.update(basis="Ist", ertraege=p["ist_ertraege"], aufwendungen=p["ist_aufwendungen"])
        elif plan_typ:
            p.update(basis=_wt_label(plan_typ), ertraege=p["plan_ertraege"],
                     aufwendungen=p["plan_aufwendungen"])
        else:
            continue
        punkte.append(p)
    return {"scope": scope, "punkte": punkte}


def zeitreihe_jahre(con, zr, years, default_year):
    verfuegbar = set(get_available_years(con))
    if len(years) >= 2:
        von, bis = years[0], years[-1]
    elif zr.get("seit"):
        von, bis = zr["seit"], default_year
    elif zr.get("n"):
        von, bis = default_year - zr["n"] + 1, default_year
    elif len(years) == 1:
        von, bis = min(years[0], default_year), max(years[0], default_year)
    else:
        ist_jahre = [y for y in verfuegbar if "IST_ERGEBNIS" in get_wert_typen(con, y)]
        von, bis = (min(ist_jahre) if ist_jahre else default_year - 3), default_year
    return [y for y in range(von, bis + 1) if y in verfuegbar]


def query_investitionen(con, suchtokens=None, tp_nrs=None, limit=15, jahr=None):
    """Investitionsmassnahmen aus dem Investitionsplan (neueste Edition je Massnahme).

    Foerderung = Einzahlungskonten 681x (Investitionszuwendungen), wie im Dashboard.
    Eigenanteil = Auszahlungen - Einzahlungen. Suche: ASCII-normalisiert, da die
    PDF-Extraktion Umlaute teils als 'ue' speichert."""
    try:
        editionen_db = [r[0] for r in con.execute(
            "SELECT DISTINCT hh_plan_jahr FROM investitionsmassnahmen_editionen ORDER BY 1")]
    except Exception:
        return None
    if not editionen_db:
        return None
    # Gefragtes Jahr = Ansatzjahr einer Edition (seit 2026-12-03; vorher immer die neueste)
    hinweis = None
    if jahr in editionen_db:
        aktuell = jahr
    else:
        aktuell = editionen_db[-1]
        if jahr is not None:
            hinweis = (f"Einen Investitionsplan mit Ansätzen für {jahr} gibt es in den Daten nicht "
                       f"(vorhanden: HH-Pläne {editionen_db[0]}–{editionen_db[-1]}); gezeigt wird {aktuell}.")
    produkt_tp = {r[0]: r[1] for r in con.execute(
        "SELECT p.produkt_nummer, t.nummer FROM produkte p JOIN teilplaene t ON p.teilplan_id=t.id")}

    eds = con.execute("""
        SELECT e.*, m.investitionsnummer
        FROM investitionsmassnahmen_editionen e
        JOIN investitionsmassnahmen m ON e.massnahme_id = m.id
        ORDER BY e.massnahme_id, e.hh_plan_jahr
    """).fetchall()
    konten = {}
    for k in con.execute("SELECT * FROM investitionsmassnahmen_konten"):
        konten.setdefault(k["edition_id"], []).append(dict(k))

    by_m = {}
    for e in eds:
        if e["hh_plan_jahr"] <= aktuell:
            by_m.setdefault(e["massnahme_id"], []).append(dict(e))

    def norm(s):
        s = (s or "").lower()
        for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
            s = s.replace(a, b)
        return s

    such = [norm(tk) for tk in (suchtokens or [])]
    out = []
    for mid, editionen in by_m.items():
        letzte = editionen[-1]
        if not such and letzte["hh_plan_jahr"] != aktuell:
            continue  # abgeschlossene Massnahmen nur bei gezielter Suche
        # Gewicht = Laenge der getroffenen Suchwoerter: "Ottilienbad im Betrieb" soll nur
        # das Ottilienbad liefern, nicht zusaetzlich "betriebliches Wiedereingliederungs...".
        treffer = sum(len(s) for s in such if s in norm(letzte["bezeichnung"]))
        if such and not treffer:
            continue
        kl = konten.get(letzte["id"], [])
        foerd_ansatz = sum(k["ansatz"] or 0 for k in kl
                           if k["richtung"] == "EINZAHLUNG" and k["konto_nummer"].startswith("681"))
        foerd_gesamt = sum(k["gesamt"] or 0 for k in kl
                           if k["richtung"] == "EINZAHLUNG" and k["konto_nummer"].startswith("681"))
        aus_k = [k for k in kl if k["richtung"] == "AUSZAHLUNG"]
        tp = produkt_tp.get(max(aus_k, key=lambda k: k["gesamt"] or 0)["produkt_nummer"]) if aus_k else None
        if tp_nrs and tp not in tp_nrs:
            continue
        out.append({
            "investitionsnummer": letzte["investitionsnummer"],
            "bezeichnung": letzte["bezeichnung"],
            "tp_nr": tp,
            "edition": letzte["hh_plan_jahr"],
            "gesperrt": bool(letzte["gesperrt"]),
            "aus_ansatz": letzte["aus_ansatz"] or 0,
            "ein_ansatz": letzte["ein_ansatz"] or 0,
            "foerderung_ansatz": foerd_ansatz,
            "aus_gesamt": letzte["aus_gesamt"] or 0,
            "ein_gesamt": letzte["ein_gesamt"] or 0,
            "foerderung_gesamt": foerd_gesamt,
            "erlaeuterung": letzte["erlaeuterung"] or "",
            "treffer": treffer,
            "verlauf": [{"edition": e["hh_plan_jahr"], "aus_gesamt": e["aus_gesamt"] or 0,
                         "ein_gesamt": e["ein_gesamt"] or 0} for e in editionen],
        })
    if such and out:
        # Bei mehreren Suchwoertern nur die am besten passenden Massnahmen behalten
        # ("Bruecke ueber die Hasel" -> nicht jede Bruecke und nicht jedes Hasel-Projekt)
        best = max(m["treffer"] for m in out)
        out = [m for m in out if m["treffer"] == best]
    out.sort(key=lambda m: m["aus_ansatz"], reverse=True)
    summe = {"aus_ansatz": sum(m["aus_ansatz"] for m in out),
             "ein_ansatz": sum(m["ein_ansatz"] for m in out),
             "foerderung_ansatz": sum(m["foerderung_ansatz"] for m in out)}
    return {"aktuell": aktuell, "suche": suchtokens, "tp_nrs": tp_nrs, "anzahl": len(out),
            "summe": summe, "massnahmen": out[:limit] if not such else out, "hinweis": hinweis}


def query_schulden(con):
    try:
        rows = con.execute(
            "SELECT jahr, schuldenstand_teur, einwohner, prokopf_eur, ist_prognose "
            "FROM schulden_entwicklung ORDER BY jahr").fetchall()
    except Exception:
        return None
    return [dict(r) for r in rows]


def query_finanzierung(con):
    """Kreditaufnahme und Tilgung je Jahr aus dem Gesamtfinanzplan (Produkt 000000, Konten 69/79
    ausser 698/798 = interne Verrechnung). Quelle je Jahr wie make_finanzierung() in generate_json.py:
    Ist (neuester Plan), sonst Planansatz des eigenen Plans, sonst Ansatz im Folgeplan, sonst
    Finanzplanung des neuesten Plans."""
    rows = con.execute("""
        SELECT h.haushaltsplan_jahr, h.daten_jahr, h.wert_typ, SUBSTR(k.konto_nummer,1,3), SUM(h.betrag)
        FROM haushaltswerte h JOIN konten k ON k.id=h.konto_id JOIN produkte p ON p.id=h.produkt_id
        WHERE p.produkt_nummer = ? AND SUBSTR(k.konto_nummer,1,2) IN ('69','79')
          AND SUBSTR(k.konto_nummer,1,3) NOT IN ('698','798')
        GROUP BY 1,2,3,4""", (GESAMTFINANZPLAN_PRODUKT,)).fetchall()
    werte = {}
    for hj, dj, wt, pre, betrag in rows:
        d = werte.setdefault((dj, wt, hj), {})
        d[pre] = d.get(pre, 0.0) + (betrag or 0.0)
    out = []
    for dj in sorted({k[0] for k in werte}):
        quellen = (sorted([k for k in werte if k[0] == dj and k[1] == "IST_ERGEBNIS"], key=lambda k: -k[2])
                   + [k for k in werte if k == (dj, "PLAN_ANSATZ", dj)]
                   + [k for k in werte if k == (dj, "ANSATZ_VORJAHR", dj + 1)]
                   + sorted([k for k in werte if k[0] == dj and k[1] == "FINANZPLANUNG"], key=lambda k: -k[2]))
        if not quellen:
            continue
        q = quellen[0]
        w = werte[q]
        out.append({"jahr": dj, "wert_typ": q[1], "haushaltsplan": q[2],
                    "grundlage": {"IST_ERGEBNIS": "Ist", "PLAN_ANSATZ": "Plan", "ANSATZ_VORJAHR": "Plan",
                                  "FINANZPLANUNG": "Finanzplanung"}[q[1]],
                    "kreditaufnahme": w.get("692", 0.0), "tilgung": w.get("792", 0.0),
                    "kassenkredit_aufnahme": w.get("694", 0.0), "kassenkredit_rueckzahlung": w.get("794", 0.0)})
    return out


def query_topn(con, n, year, kk=5, wert_typ=None):
    if wert_typ is None:
        wert_typ = get_best_wert_typ(year, con)
    pj = get_plan_jahr(con, year, wert_typ)

    rows = con.execute("""
        SELECT p.produkt_nummer, p.bezeichnung AS prod_name,
               t.nummer AS tp_nr, t.bezeichnung AS tp_name,
               SUM(h.betrag) AS summe,
               p.rechtsgrundlage,
               sk.code AS sk_code, sk.bezeichnung AS sk_bez
        FROM haushaltswerte h
        JOIN produkte p ON h.produkt_id = p.id
        JOIN teilplaene t ON p.teilplan_id = t.id
        JOIN konten k ON h.konto_id = k.id
        JOIN kontenklassen kk ON k.kontenklasse_id = kk.id
        LEFT JOIN steuerungs_kategorien sk ON p.steuerungs_kategorie_id = sk.id
        WHERE h.daten_jahr = ? AND h.wert_typ = ? AND h.haushaltsplan_jahr = ? AND kk.nummer = ?
          AND p.produkt_nummer != '000000'
        GROUP BY p.id ORDER BY summe DESC LIMIT ?
    """, (year, wert_typ, pj, kk, n)).fetchall()

    return {
        "year": year, "wert_typ": wert_typ, "kk": kk, "n": n,
        "items": [dict(r) for r in rows],
    }


def query_vergleich_tp(con, tp_nrs, year_a, year_b):
    data_a = query_teilplan(con, tp_nrs, year_a)
    data_b = query_teilplan(con, tp_nrs, year_b)
    return {"year_a": year_a, "year_b": year_b, "a": data_a, "b": data_b}


def query_vergleich_gesamt(con, year_a, year_b):
    data_a = query_jahressumme(con, year_a)
    data_b = query_jahressumme(con, year_b)
    return {"year_a": year_a, "year_b": year_b, "a": data_a, "b": data_b}


def query_steuerung(con, sk_code, year, wert_typ=None):
    if wert_typ is None:
        wert_typ = get_best_wert_typ(year, con)
    pj = get_plan_jahr(con, year, wert_typ)

    rows = con.execute("""
        SELECT p.produkt_nummer, p.bezeichnung AS prod_name,
               t.bezeichnung AS tp_name,
               sk.bezeichnung AS sk_bez,
               p.rechtsgrundlage,
               SUM(h.betrag) AS summe
        FROM haushaltswerte h
        JOIN produkte p ON h.produkt_id = p.id
        JOIN teilplaene t ON p.teilplan_id = t.id
        JOIN konten k ON h.konto_id = k.id
        JOIN kontenklassen kk ON k.kontenklasse_id = kk.id
        JOIN steuerungs_kategorien sk ON p.steuerungs_kategorie_id = sk.id
        WHERE sk.code = ? AND h.daten_jahr = ? AND h.wert_typ = ? AND h.haushaltsplan_jahr = ?
          AND kk.nummer = 5 AND p.produkt_nummer != '000000'
        GROUP BY p.id ORDER BY summe DESC
    """, (sk_code, year, wert_typ, pj)).fetchall()

    total = sum(r["summe"] or 0 for r in rows)
    return {
        "year": year, "wert_typ": wert_typ, "sk_code": sk_code,
        "total": total, "items": [dict(r) for r in rows],
    }


def query_alle_jahre_uebersicht(con):
    rows = con.execute("""
        SELECT daten_jahr, wert_typ, COUNT(*) AS zeilen, SUM(betrag) AS summe
        FROM haushaltswerte
        GROUP BY daten_jahr, wert_typ
        ORDER BY daten_jahr, wert_typ
    """).fetchall()
    return [dict(r) for r in rows]


def query_stellenplan(con, year, wert_typ="PLAN_ANSATZ", tp_nrs=None):
    """Stellenplan-Kennzahlen: gesamt, beamte, tarif, nach_gruppe, nach_tp."""
    where = "WHERE s.daten_jahr = ? AND s.wert_typ = ?"
    params = [year, wert_typ]
    if tp_nrs:
        ph = ",".join("?" * len(tp_nrs))
        where += f" AND tp.nummer IN ({ph})"
        params.extend(tp_nrs)

    totals = con.execute(f"""
        SELECT
          SUM(CASE WHEN bg.typ='BEAMTE' THEN s.planstellen ELSE 0 END) AS beamte,
          SUM(CASE WHEN bg.typ='TARIF'  THEN s.planstellen ELSE 0 END) AS tarif,
          SUM(s.planstellen) AS gesamt
        FROM stellenplan s
        JOIN teilplaene tp ON s.teilplan_id = tp.id
        JOIN besoldungsgruppen bg ON s.besoldungsgruppe_id = bg.id
        {where}
    """, params).fetchone()

    rows_gruppe = con.execute(f"""
        SELECT bg.kuerzel, bg.typ, SUM(s.planstellen) AS planstellen
        FROM stellenplan s
        JOIN teilplaene tp ON s.teilplan_id = tp.id
        JOIN besoldungsgruppen bg ON s.besoldungsgruppe_id = bg.id
        {where}
        GROUP BY bg.kuerzel, bg.typ
        ORDER BY bg.typ, planstellen DESC
    """, params).fetchall()

    rows_tp = con.execute(f"""
        SELECT tp.nummer, tp.bezeichnung,
               SUM(CASE WHEN bg.typ='BEAMTE' THEN s.planstellen ELSE 0 END) AS beamte,
               SUM(CASE WHEN bg.typ='TARIF'  THEN s.planstellen ELSE 0 END) AS tarif,
               SUM(s.planstellen) AS gesamt
        FROM stellenplan s
        JOIN teilplaene tp ON s.teilplan_id = tp.id
        JOIN besoldungsgruppen bg ON s.besoldungsgruppe_id = bg.id
        {where}
        GROUP BY tp.nummer, tp.bezeichnung
        ORDER BY tp.nummer
    """, params).fetchall()

    return {
        "year": year, "wert_typ": wert_typ,
        "gesamt": totals["gesamt"] or 0,
        "beamte": totals["beamte"] or 0,
        "tarif":  totals["tarif"]  or 0,
        "nach_gruppe": [dict(r) for r in rows_gruppe],
        "nach_tp":     [dict(r) for r in rows_tp],
    }


def query_hsk_uebersicht(con):
    """Gesamtstatistik des HSK (Übersicht)."""
    stats = con.execute("""
        SELECT
            COUNT(*)                                                      AS gesamt,
            SUM(CASE WHEN umsetzungsstatus='aktiv'     THEN 1 ELSE 0 END) AS aktiv,
            SUM(CASE WHEN umsetzungsstatus='erledigt'  THEN 1 ELSE 0 END) AS erledigt,
            SUM(CASE WHEN umsetzungsstatus='entfallen' THEN 1 ELSE 0 END) AS entfallen,
            SUM(betrag_kumulativ) AS kumulativ,
            SUM(betrag_2024)      AS plan_2024,
            SUM(betrag_2025)      AS plan_2025,
            SUM(betrag_gesamt)    AS zielgesamt
        FROM hsk_massnahmen
    """).fetchone()

    by_kat = con.execute("""
        SELECT kategorie,
               COUNT(*)              AS n,
               SUM(betrag_kumulativ) AS kumulativ,
               SUM(betrag_2024)      AS plan_2024,
               SUM(betrag_2025)      AS plan_2025
        FROM hsk_massnahmen
        WHERE umsetzungsstatus = 'aktiv'
        GROUP BY kategorie
        ORDER BY kumulativ DESC
    """).fetchall()

    by_tp = con.execute("""
        SELECT t.nummer AS tp_nr, t.bezeichnung AS tp_name,
               COUNT(DISTINCT mp.massnahme_id) AS n,
               SUM(m.betrag_kumulativ) AS kumulativ,
               SUM(m.betrag_2025)      AS plan_2025
        FROM hsk_massnahmen_produkte mp
        JOIN produkte p  ON mp.produkt_nummer = p.produkt_nummer
        JOIN teilplaene t ON p.teilplan_id = t.id
        JOIN hsk_massnahmen m ON mp.massnahme_id = m.id
        WHERE m.umsetzungsstatus = 'aktiv'
        GROUP BY t.nummer
        ORDER BY t.nummer
    """).fetchall()

    return {
        "stats":        dict(stats),
        "by_kategorie": [dict(r) for r in by_kat],
        "by_tp":        [dict(r) for r in by_tp],
    }


def query_hsk_massnahmen(con, suchbegriff=None, tp_nrs=None, kategorie=None, status=None, limit=30):
    """HSK-Maßnahmen suchen und auflisten."""
    where_parts = []
    params = []

    if status:
        where_parts.append("m.umsetzungsstatus = ?")
        params.append(status)

    if kategorie:
        where_parts.append("m.kategorie = ?")
        params.append(kategorie)

    if suchbegriff:
        where_parts.append(
            "(LOWER(m.bezeichnung) LIKE ? OR LOWER(m.beschreibung) LIKE ? OR LOWER(m.produkte) LIKE ?)"
        )
        s = f"%{suchbegriff.lower()}%"
        params.extend([s, s, s])

    if tp_nrs:
        ph = ",".join("?" * len(tp_nrs))
        where_parts.append(f"""m.id IN (
            SELECT DISTINCT mp.massnahme_id FROM hsk_massnahmen_produkte mp
            JOIN produkte p  ON mp.produkt_nummer = p.produkt_nummer
            JOIN teilplaene t ON p.teilplan_id = t.id
            WHERE t.nummer IN ({ph})
        )""")
        params.extend(tp_nrs)

    where = ("WHERE " + " AND ".join(where_parts)) if where_parts else ""

    rows = con.execute(f"""
        SELECT m.nr, m.bezeichnung, m.umsetzungsstatus, m.kategorie,
               m.betrag_kumulativ, m.betrag_2024, m.betrag_2025,
               m.betrag_gesamt, m.beschreibung, m.verantwortlich
        FROM hsk_massnahmen m
        {where}
        ORDER BY m.nr
        LIMIT ?
    """, (*params, limit)).fetchall()

    return [dict(r) for r in rows]


# Personalausgaben-Kontengruppen (portiert aus generate_json.py::make_personal)
PERSONAL_GRUPPEN_LABELS = {
    "bez_beamte":  "Dienstbezüge Beamte",
    "bez_tarif":   "Dienstbezüge Tarifbeschäftigte",
    "vers_beamte": "Versorgungskasse Beamte",
    "vers_tarif":  "Versorgungskasse Tarif",
    "sv":          "Sozialversicherung",
    "beihilfen":   "Beihilfen & Unterstützungen",
    "sonstiges":   "Nebenkosten & Rückstellungen",
}


def _personal_konto_gruppe(konto_nr):
    p = konto_nr[:4]
    if p == "5021":                        return "bez_beamte"
    if p in ("5022", "5023", "5024", "5029"): return "bez_tarif"
    if p == "5031":                        return "vers_beamte"
    if p in ("5032", "5039"):              return "vers_tarif"
    if p in ("5042", "5043", "5049"):      return "sv"
    if p in ("5051", "5052"):              return "beihilfen"
    return "sonstiges"


def query_personalausgaben(con, year, wert_typ=None, tp_nrs=None):
    """Personalaufwand (Konten 501xxxx-507xxxx, KK5) mit Kontengruppen-Aufschlüsselung."""
    if wert_typ is None:
        wert_typ = get_best_wert_typ(year, con)
    pj = get_plan_jahr(con, year, wert_typ)

    where = ("WHERE h.daten_jahr=? AND h.wert_typ=? AND h.haushaltsplan_jahr=? AND ("
             "k.konto_nummer LIKE '501%' OR k.konto_nummer LIKE '502%' OR "
             "k.konto_nummer LIKE '503%' OR k.konto_nummer LIKE '504%' OR "
             "k.konto_nummer LIKE '505%' OR k.konto_nummer LIKE '506%' OR "
             "k.konto_nummer LIKE '507%')")
    params = [year, wert_typ, pj]
    if tp_nrs:
        ph = ",".join("?" * len(tp_nrs))
        where += f" AND t.nummer IN ({ph})"
        params.extend(tp_nrs)

    rows = con.execute(f"""
        SELECT k.konto_nummer, SUM(h.betrag) AS betrag
        FROM haushaltswerte h
        JOIN produkte p    ON h.produkt_id = p.id
        JOIN teilplaene t  ON p.teilplan_id = t.id
        JOIN konten k      ON h.konto_id = k.id
        {where}
        GROUP BY k.konto_nummer
    """, params).fetchall()

    by_gruppe = {g: 0.0 for g in PERSONAL_GRUPPEN_LABELS}
    for r in rows:
        by_gruppe[_personal_konto_gruppe(r["konto_nummer"])] += (r["betrag"] or 0.0)
    gesamt = sum(by_gruppe.values())

    kk5_join = ("FROM haushaltswerte h JOIN konten k ON h.konto_id=k.id "
                "JOIN kontenklassen kk ON k.kontenklasse_id=kk.id")
    kk5_where = "WHERE kk.nummer=5 AND h.daten_jahr=? AND h.wert_typ=? AND h.haushaltsplan_jahr=?"
    kk5_params = [year, wert_typ, pj]
    if tp_nrs:
        kk5_join += " JOIN produkte p2 ON h.produkt_id=p2.id JOIN teilplaene t2 ON p2.teilplan_id=t2.id"
        ph = ",".join("?" * len(tp_nrs))
        kk5_where += f" AND t2.nummer IN ({ph})"
        kk5_params.extend(tp_nrs)
    total_kk5 = con.execute(
        f"SELECT COALESCE(SUM(h.betrag),0) {kk5_join} {kk5_where}", kk5_params
    ).fetchone()[0]
    personalquote_pct = round(gesamt / total_kk5 * 100, 1) if total_kk5 else None

    return {
        "year": year, "wert_typ": wert_typ, "tp_nrs": tp_nrs,
        "gesamt": gesamt, "kk5_gesamt": total_kk5,
        "personalquote_pct": personalquote_pct,
        "by_gruppe": [
            {"code": g, "label": PERSONAL_GRUPPEN_LABELS[g], "betrag": by_gruppe[g]}
            for g in PERSONAL_GRUPPEN_LABELS
        ],
    }


def query_beteiligungen(con, jahr=None, kuerzel_filter=None):
    """Kennzahlen der staedtischen Beteiligungen (Gesellschaften)."""
    if kuerzel_filter:
        b = con.execute(
            "SELECT id, kuerzel, name, typ FROM beteiligungen WHERE kuerzel=?",
            (kuerzel_filter,)
        ).fetchone()
        if not b:
            return {"mode": "einzelfirma", "firma": None, "jahre": []}
        rows = con.execute("""
            SELECT jahr, umsatz_teur, jahresergebnis_teur, jahresergebnis_nach_eav_teur,
                   bilanzsumme_teur, eigenkapital_teur, mitarbeiter
            FROM beteiligungen_kennzahlen
            WHERE beteiligung_id=?
            ORDER BY jahr
        """, (b["id"],)).fetchall()
        return {"mode": "einzelfirma", "firma": dict(b), "jahre": [dict(r) for r in rows]}

    if jahr:
        rows = con.execute("""
            SELECT b.kuerzel, b.name, k.jahr, k.umsatz_teur, k.jahresergebnis_teur,
                   k.jahresergebnis_nach_eav_teur, k.mitarbeiter
            FROM beteiligungen_kennzahlen k
            JOIN beteiligungen b ON k.beteiligung_id = b.id
            WHERE k.jahr = ?
            ORDER BY k.jahresergebnis_teur DESC
        """, (jahr,)).fetchall()
    else:
        # Neuestes verfuegbares Jahr je Firma (nicht alle melden jedes Jahr vollstaendig)
        rows = con.execute("""
            SELECT b.kuerzel, b.name, k.jahr, k.umsatz_teur, k.jahresergebnis_teur,
                   k.jahresergebnis_nach_eav_teur, k.mitarbeiter
            FROM beteiligungen_kennzahlen k
            JOIN beteiligungen b ON k.beteiligung_id = b.id
            JOIN (
                SELECT beteiligung_id, MAX(jahr) AS max_jahr
                FROM beteiligungen_kennzahlen GROUP BY beteiligung_id
            ) m ON k.beteiligung_id = m.beteiligung_id AND k.jahr = m.max_jahr
            ORDER BY k.jahresergebnis_teur DESC
        """).fetchall()

    return {"mode": "uebersicht", "jahr": jahr, "firmen": [dict(r) for r in rows]}


def query_bilanz_position(con, suchbegriff=None, jahr=None):
    """Bilanzpositionen suchen (z.B. Rueckstellungen) oder Ebene-1-Uebersicht anzeigen."""
    if suchbegriff:
        where = "WHERE LOWER(bezeichnung) LIKE ?"
        params = [f"%{suchbegriff.lower()}%"]
        if jahr:
            where += " AND daten_jahr=?"
            params.append(jahr)
        rows = con.execute(f"""
            SELECT daten_jahr, seite, position_code, bezeichnung, ebene, betrag
            FROM bilanz_positionen
            {where}
            ORDER BY daten_jahr, seite, position_code
        """, params).fetchall()
        return {"mode": "suche", "suchbegriff": suchbegriff, "rows": [dict(r) for r in rows]}

    if jahr is None:
        r = con.execute("SELECT MAX(daten_jahr) FROM bilanz_positionen").fetchone()
        jahr = r[0] if r else None

    rows = con.execute("""
        SELECT daten_jahr, seite, position_code, bezeichnung, ebene, betrag
        FROM bilanz_positionen
        WHERE ebene=1 AND daten_jahr=?
        ORDER BY seite, position_code
    """, (jahr,)).fetchall()
    return {"mode": "uebersicht", "jahr": jahr, "rows": [dict(r) for r in rows]}


# ── Output-Formatter ──────────────────────────────────────────────────────────

def _hr(width=55):
    return "─" * width


def _wt_label(wt):
    return WERT_TYP_LABELS.get(wt, wt)


def _jahr_label(year, wt, pj=None):
    s = f"{year} ({_wt_label(wt)}"
    if wt in ("FINANZPLANUNG", "ANSATZ_VORJAHR", "IST_ERGEBNIS") and pj:
        s += f", lt. HH-Plan {pj}"
    return s + ")"


def format_jahressumme(data, query_text):
    year = data["year"]
    wt = data["wert_typ"]
    kks = data["kontenklassen"]
    fin = data["finanz"]
    lines = [f'Anfrage: {query_text}', "",
             f"Stadt Suhl — Gesamthaushalt {_jahr_label(year, wt, data.get('haushaltsplan_jahr'))}",
             _hr()]

    e4 = kks[4]["summe"]
    e5 = kks[5]["summe"]
    gt = kks[4]["gt_override"] or kks[5]["gt_override"]
    stern = "  *" if gt else ""

    lines += [
        "",
        "Ergebnishaushalt:",
        f"  Erträge:              {fmt_eur(e4):>20}{stern}",
        f"  Aufwendungen:         {fmt_eur(e5):>20}{stern}",
        f"  {'─'*42}",
        f"  Jahresergebnis:       {fmt_eur(e4 - e5):>20}",
    ]
    if fin["lfd_ein"] or fin["lfd_aus"] or fin["inv_ein"] or fin["inv_aus"]:
        lines += ["", "Finanzhaushalt:"]
        if fin["lfd_ein"] or fin["lfd_aus"]:
            lines += [
                f"  Einzahlungen lfd. Verwaltung:  {fmt_eur(fin['lfd_ein']):>18}",
                f"  Auszahlungen lfd. Verwaltung:  {fmt_eur(fin['lfd_aus']):>18}",
                f"  Saldo lfd. Verwaltung:         {fmt_eur(fin['lfd_ein'] - fin['lfd_aus']):>18}",
            ]
        if fin["inv_ein"] or fin["inv_aus"]:
            lines += [
                f"  Investitionen – Einzahlungen:  {fmt_eur(fin['inv_ein']):>18}",
                f"  Investitionen – Auszahlungen:  {fmt_eur(fin['inv_aus']):>18}",
                f"  Saldo Investitionstätigkeit:   {fmt_eur(fin['inv_ein'] - fin['inv_aus']):>18}",
            ]
            if data.get("inv_quelle"):
                lines.append(f"  (Investitionsansatz {year} lt. HH-Plan {data['inv_quelle']})")
        else:
            lines.append("  Investitionstätigkeit: für dieses Jahr keine Angaben in den Quelldaten.")

    ist = data.get("ist")
    if ist:
        ik = ist["kontenklassen"]
        lines += [
            "",
            f"Ist-Ergebnis {year} (abgeschlossenes Jahr, lt. HH-Plan {ist.get('haushaltsplan_jahr')}):",
            f"  Erträge:              {fmt_eur(ik[4]['summe']):>20}",
            f"  Aufwendungen:         {fmt_eur(ik[5]['summe']):>20}",
            f"  {'─'*42}",
            f"  Jahresergebnis:       {fmt_eur(ik[4]['summe'] - ik[5]['summe']):>20}",
        ]
    lines.append("")
    if gt:
        lines.append("* Offizieller Wert lt. § 1 Haushaltssatzung.")
        if ist:
            lines.append("Ist-Werte: Summen ohne interne Leistungsverrechnungen (Konten 48/58).")
    else:
        lines.append("Summen ohne interne Leistungsverrechnungen (Konten 48/58).")
    if wt == "FINANZPLANUNG":
        lines.append("Hinweis: Finanzplanung = mittelfristige Vorschau, kein beschlossener Haushalt.")
    return "\n".join(lines)


def format_teilplan(data, query_text):
    year = data["year"]
    wt = data["wert_typ"]
    lines = [f'Anfrage: {query_text}', "", _hr()]

    for g in data["gruppen"]:
        e4, e5 = g["ertraege"] or 0, g["aufwendungen"] or 0
        lines += [
            f"Teilplan {g['gruppe']} — {g['name']}",
            f"Haushaltsjahr {_jahr_label(year, wt, data.get('haushaltsplan_jahr'))}",
            "",
            f"    Erträge:            {fmt_eur(e4):>20}",
            f"    Aufwendungen:       {fmt_eur(e5):>20}",
            f"    {'─'*40}",
            f"    Saldo (Zuschussbedarf, wenn negativ): {fmt_eur(e4 - e5)}",
        ]
        if g["inv_ein"] or g["inv_aus"]:
            lines += [
                f"    Investitionen: Auszahlungen {fmt_eur(g['inv_aus'])}, "
                f"Einzahlungen (v. a. Fördermittel) {fmt_eur(g['inv_ein'])}",
            ]
        lines.append("")
    if len(data["gruppen"]) > 1:
        t = data["total"]
        lines += [f"Zusammen: Erträge {fmt_eur(t['ertraege'])}, Aufwendungen {fmt_eur(t['aufwendungen'])}, "
                  f"Saldo {fmt_eur(t['ertraege'] - t['aufwendungen'])}", ""]
    lines += _plan_vergleich_zeilen(data)
    lines.append("Teilplan-Summen inkl. interner Leistungsverrechnung (wie im Dashboard).")
    return "\n".join(lines)


def _plan_vergleich_zeilen(data):
    """Bei Ist-Abfragen: Planansatz desselben Jahres zum Vergleich."""
    pv = data.get("plan_vergleich")
    if not pv:
        return []
    t = pv["total"]
    return [f"Zum Vergleich – Planansatz {data['year']}: Aufwendungen {fmt_eur(t['aufwendungen'])}, "
            f"Erträge {fmt_eur(t['ertraege'])}, Saldo {fmt_eur(t['ertraege'] - t['aufwendungen'])}.",
            "Ist = tatsächliches Ergebnis des abgeschlossenen Jahres.", ""]


def format_bereich(data, query_text):
    sc = data["scope"]
    year, wt = data["year"], data["wert_typ"]
    t = data["total"]
    if sc["kind"] == "produkt" or all(len(p) == 6 for p in sc["prefixe"]):
        herkunft = f"(Produkt{'e' if len(sc['prefixe']) > 1 else ''} {', '.join(sc['prefixe'])} lt. HH-Plan)"
    else:
        herkunft = (f"(Produktbereich{'e' if len(sc['prefixe']) > 1 else ''} {', '.join(sc['prefixe'])} "
                    f"nach kommunalem Produktrahmen)")
    lines = [
        f'Anfrage: {query_text}', "",
        f"{sc['label']} — Stadt Suhl {_jahr_label(year, wt, data.get('haushaltsplan_jahr'))}",
        herkunft,
        _hr(), "",
        f"  Erträge:       {fmt_eur(t['ertraege']):>20}",
        f"  Aufwendungen:  {fmt_eur(t['aufwendungen']):>20}",
        f"  Saldo:         {fmt_eur(t['ertraege'] - t['aufwendungen']):>20}",
    ]
    if t["inv_aus"] or t["inv_ein"]:
        lines.append(f"  Investitionen: Auszahlungen {fmt_eur(t['inv_aus'])}, Einzahlungen {fmt_eur(t['inv_ein'])}")
    if not data["gruppen"]:
        lines += ["", "  Für dieses Jahr liegen zu diesem Bereich keine Werte vor."]
        return "\n".join(lines)
    lines += ["", f"  {'Produkt':<8} {'Bezeichnung':<44} {'TP':>3} {'Aufwendungen':>16} {'Erträge':>16}",
              f"  {'─'*90}"]
    for g in sorted(data["gruppen"], key=lambda g: -(g["aufwendungen"] or 0)):
        if not (g["aufwendungen"] or g["ertraege"]):
            continue
        pn = g.get("produkt_name") or ""
        pn = pn if len(pn) <= 44 else pn[:43] + "…"
        lines.append(f"  {g['gruppe']:<8} {pn:<44} {g['name'][:2]:>3} "
                     f"{fmt_eur(g['aufwendungen']):>16} {fmt_eur(g['ertraege']):>16}")
    pv = _plan_vergleich_zeilen(data)
    if pv:
        lines += [""] + ["  " + z for z in pv if z]
    return "\n".join(lines)


def format_konto(data, query_text):
    sc = data["scope"]
    year, wt = data["year"], data["wert_typ"]
    t = data["total"]
    lines = [
        f'Anfrage: {query_text}', "",
        f"Konten mit „{sc['label']}“ — Stadt Suhl {_jahr_label(year, wt, data.get('haushaltsplan_jahr'))}",
        _hr(), "",
    ]
    if not data["gruppen"]:
        lines.append("  Keine Buchungen zu diesem Begriff gefunden.")
        return "\n".join(lines)
    lines += [f"  {'Konto':<9} {'Bezeichnung':<50} {'Betrag':>16}  Art", f"  {'─'*86}"]
    for g in sorted(data["gruppen"], key=lambda g: -abs((g["ertraege"] or 0) + (g["aufwendungen"] or 0))):
        if g["ertraege"]:
            lines.append(f"  {g['gruppe']:<9} {g['name'][:50]:<50} {fmt_eur(g['ertraege']):>16}  Ertrag")
        if g["aufwendungen"]:
            lines.append(f"  {g['gruppe']:<9} {g['name'][:50]:<50} {fmt_eur(g['aufwendungen']):>16}  Aufwand")
    lines += ["", f"  Summe Erträge: {fmt_eur(t['ertraege'])}   Summe Aufwendungen: {fmt_eur(t['aufwendungen'])}"]
    pv = _plan_vergleich_zeilen(data)
    if pv:
        lines += [""] + ["  " + z for z in pv if z]
    return "\n".join(lines)


def _scope_titel(scope):
    k = scope["kind"]
    if k == "gesamt":
        return "Stadt Suhl gesamt"
    if k == "tp":
        return "Teilplan " + ", ".join(scope["tp_nrs"]) + (f" ({scope['label']})" if scope.get("label") else "")
    if k == "bereich":
        return f"{scope['label']} (Produkte {', '.join(p + 'x' * (6 - len(p)) for p in scope['prefixe'])})"
    if k == "produkt":
        return f"{scope['label']} (Produkt{'e' if len(scope['prefixe']) > 1 else ''} {', '.join(scope['prefixe'])})"
    if k == "sk":
        return f"{scope['label']} (alle Produkte dieser Steuerungskategorie)"
    return f"Konten „{scope['label']}“"


SUMME_RE = re.compile(r"(?i)summ|insgesamt|zusammen|kumul|aufaddier|addier")


def format_zeitreihe(data, query_text):
    pk = data["punkte"]
    lines = [f'Anfrage: {query_text}', "", f"Entwicklung — {_scope_titel(data['scope'])}", _hr(), ""]
    if not pk:
        lines.append("  Keine Daten für den gewünschten Zeitraum.")
        return "\n".join(lines)
    lines += [f"  {'Jahr':<6} {'Aufwendungen':>16} {'Erträge':>16} {'Saldo':>16}   Grundlage", f"  {'─'*80}"]
    for p in pk:
        lines.append(f"  {p['jahr']:<6} {fmt_eur(p['aufwendungen']):>16} {fmt_eur(p['ertraege']):>16} "
                     f"{fmt_eur(p['ertraege'] - p['aufwendungen']):>16}   {p['basis']}")
    erst, letzt = pk[0], pk[-1]
    # Kennzahl fuer Veraenderung und Plan/Ist-Vergleich: Aufwendungen, bei reinen
    # Ertragsposten (Steuern, Schluesselzuweisungen) die Ertraege.
    feld, feld_label = ("aufwendungen", "Aufwendungen")
    if not any(p["aufwendungen"] for p in pk):
        feld, feld_label = ("ertraege", "Erträge")
    if len(pk) >= 2 and erst[feld]:
        d = letzt[feld] - erst[feld]
        pct = d / abs(erst[feld]) * 100
        jahre = letzt["jahr"] - erst["jahr"]
        cagr = ((letzt[feld] / erst[feld]) ** (1 / jahre) - 1) * 100 \
            if jahre and erst[feld] > 0 and letzt[feld] > 0 else None
        lines += ["", f"  {feld_label} {erst['jahr']} → {letzt['jahr']}: {'+' if d >= 0 else ''}{fmt_eur(d)} "
                      f"({fmt_pct(pct, signed=True)}"
                      + (f", Ø {fmt_pct(cagr, signed=True)} pro Jahr)" if cagr is not None else ")")]
    if len(pk) >= 2 and SUMME_RE.search(query_text):
        summe = sum(p[feld] for p in pk)
        lines += ["", f"  Summe der {feld_label} {erst['jahr']}–{letzt['jahr']}: {fmt_eur(summe)}"]
        ist = [p for p in pk if p["basis"] == "Ist"]
        plan = [p for p in pk if p["basis"] != "Ist"]
        if ist and plan:
            lines.append(f"    davon Ist {ist[0]['jahr']}–{ist[-1]['jahr']}: {fmt_eur(sum(p[feld] for p in ist))}, "
                         f"Plan {plan[0]['jahr']}–{plan[-1]['jahr']}: {fmt_eur(sum(p[feld] for p in plan))}")
    vergleich = [p for p in pk if p["basis"] == "Ist" and p.get("plan_" + feld) is not None]
    if vergleich:
        lines += ["", f"  Zum Vergleich – geplante {feld_label} in den Ist-Jahren:"]
        for p in vergleich:
            diff = p["ist_" + feld] - p["plan_" + feld]
            lines.append(f"    {p['jahr']}: Plan {fmt_eur(p['plan_' + feld])}, Ist {fmt_eur(p['ist_' + feld])} "
                         f"({'+' if diff >= 0 else ''}{fmt_eur(diff)})")
    basen = {p["basis"] for p in pk}
    if len(basen) > 1:
        lines += ["", "  Achtung: Die Reihe mischt Ist-Ergebnisse (abgeschlossene Jahre) und Planwerte "
                      "(laufende/künftige Jahre)."]
    if data["scope"]["kind"] in ("tp", "bereich", "produkt"):
        lines.append("  Werte inkl. interner Leistungsverrechnung.")
    if data["scope"]["kind"] == "sk":
        lines.append("  Zuordnung der Produkte zu den Steuerungskategorien: eigene Einordnung im Dashboard "
                     "(nicht Teil des Haushaltsplans); einige Produkte sind noch nicht eingeordnet.")
    return "\n".join(lines)


def format_vergleich_gesamt(data, query_text):
    ya, yb = data["year_a"], data["year_b"]
    a, b = data["a"], data["b"]
    lines = [
        f'Anfrage: {query_text}', "",
        f"Stadt Suhl — {_jahr_label(ya, a['wert_typ'])} vs. {_jahr_label(yb, b['wert_typ'])}",
        "",
        f"  {'Posten':<30} {str(ya):>16} {str(yb):>16} {'Veränderung':>26}",
        f"  {'─'*90}",
    ]
    zeilen = [
        ("Erträge", a["kontenklassen"][4]["summe"], b["kontenklassen"][4]["summe"]),
        ("Aufwendungen", a["kontenklassen"][5]["summe"], b["kontenklassen"][5]["summe"]),
        ("Jahresergebnis", a["kontenklassen"][4]["summe"] - a["kontenklassen"][5]["summe"],
         b["kontenklassen"][4]["summe"] - b["kontenklassen"][5]["summe"]),
        ("Saldo lfd. Verwaltung", a["finanz"]["lfd_ein"] - a["finanz"]["lfd_aus"],
         b["finanz"]["lfd_ein"] - b["finanz"]["lfd_aus"]),
        ("Investitionsauszahlungen", a["finanz"]["inv_aus"], b["finanz"]["inv_aus"]),
    ]
    for label, va, vb in zeilen:
        lines.append(f"  {label:<30} {fmt_eur(va):>16} {fmt_eur(vb):>16} {fmt_diff(va, vb) or '—':>26}")
    return "\n".join(lines)


def format_vergleich_scope(data, query_text):
    """Vergleich zweier Jahre fuer Teilplan oder Produktbereich."""
    ya, yb = data["year_a"], data["year_b"]
    a, b = data["a"], data["b"]
    lines = [f'Anfrage: {query_text}', "",
             f"{_scope_titel(a['scope'])} — {_jahr_label(ya, a['wert_typ'])} vs. {_jahr_label(yb, b['wert_typ'])}",
             _hr()]
    ga = {g["gruppe"]: g for g in a["gruppen"]}
    gb = {g["gruppe"]: g for g in b["gruppen"]}
    kind = a["scope"]["kind"]
    keys = sorted(set(ga) | set(gb)) if kind == "tp" else ["__total__"]
    for key in keys:
        if key == "__total__":
            ta, tb, titel = a["total"], b["total"], a["scope"]["label"]
        else:
            ta = ga.get(key) or {"ertraege": 0, "aufwendungen": 0}
            tb = gb.get(key) or {"ertraege": 0, "aufwendungen": 0}
            titel = f"Teilplan {key} — {(ga.get(key) or gb.get(key))['name']}"
        sa = (ta["ertraege"] or 0) - (ta["aufwendungen"] or 0)
        sb = (tb["ertraege"] or 0) - (tb["aufwendungen"] or 0)
        lines += [
            "", titel,
            f"  {'Posten':<16} {str(ya):>16} {str(yb):>16} {'Veränderung':>26}",
            f"  {'─'*78}",
            f"  {'Erträge':<16} {fmt_eur(ta['ertraege']):>16} {fmt_eur(tb['ertraege']):>16} {fmt_diff(ta['ertraege'], tb['ertraege']) or '—':>26}",
            f"  {'Aufwendungen':<16} {fmt_eur(ta['aufwendungen']):>16} {fmt_eur(tb['aufwendungen']):>16} {fmt_diff(ta['aufwendungen'], tb['aufwendungen']) or '—':>26}",
            f"  {'Saldo':<16} {fmt_eur(sa):>16} {fmt_eur(sb):>16} {fmt_diff(sa, sb) or '—':>26}",
        ]
    return "\n".join(lines)


def format_investitionen(data, query_text):
    lines = [f'Anfrage: {query_text}', ""]
    if data["suche"]:
        lines.append(f"Investitionsmaßnahmen — Suche: {', '.join(data['suche'])} ({data['anzahl']} Treffer)")
    else:
        tp = f", Teilplan {'/'.join(data['tp_nrs'])}" if data["tp_nrs"] else ""
        lines.append(f"Investitionsmaßnahmen im HH-Plan {data['aktuell']}{tp} — {data['anzahl']} Maßnahmen, "
                     f"größte nach Auszahlung {data['aktuell']}")
    lines += [_hr(), ""]
    if data.get("hinweis"):
        lines += [f"  Hinweis: {data['hinweis']}", ""]
    ms = data["massnahmen"]
    if not ms:
        lines.append("  Keine passende Investitionsmaßnahme gefunden.")
        return "\n".join(lines)

    if data["suche"] and len(ms) <= 3:
        for m in ms:
            eig = m["aus_gesamt"] - m["ein_gesamt"]
            lines += [
                f"{m['bezeichnung']}  (Inv.-Nr. {m['investitionsnummer']}, TP {m['tp_nr'] or '?'}"
                f"{', gesperrt' if m['gesperrt'] else ''})",
                f"  Stand HH-Plan {m['edition']}:",
                f"    Auszahlung {m['edition']} (Ansatz):        {fmt_eur(m['aus_ansatz']):>18}",
                f"    Einzahlung {m['edition']} (Ansatz):        {fmt_eur(m['ein_ansatz']):>18}",
                f"      davon Fördermittel (Konten 681):  {fmt_eur(m['foerderung_ansatz']):>18}",
                f"    Gesamtkosten über die Laufzeit:     {fmt_eur(m['aus_gesamt']):>18}",
                f"    Fördermittel über die Laufzeit:     {fmt_eur(m['foerderung_gesamt']):>18}",
                f"    Eigenanteil über die Laufzeit:      {fmt_eur(eig):>18}"
                + (f"  ({fmt_pct(eig / m['aus_gesamt'] * 100)} der Gesamtkosten)" if m["aus_gesamt"] else ""),
            ]
            if len(m["verlauf"]) > 1:
                lines.append("  Gesamtkosten in den einzelnen HH-Plänen (Kostenentwicklung):")
                for v in m["verlauf"]:
                    lines.append(f"    HH-Plan {v['edition']}: {fmt_eur(v['aus_gesamt'])}")
            if m["erlaeuterung"]:
                erl = " ".join(m["erlaeuterung"].split())
                lines.append(f"  Erläuterung: {erl[:400]}{'…' if len(erl) > 400 else ''}")
            lines.append("")
        lines.append("Gesamtkosten = bisher bereitgestellt + Planungszeitraum (lt. Investitionsplan).")
        return "\n".join(lines)

    s = data["summe"]
    lines += [
        f"  Summe Auszahlungen {data['aktuell']}: {fmt_eur(s['aus_ansatz'])}, "
        f"Einzahlungen {fmt_eur(s['ein_ansatz'])}, davon Fördermittel {fmt_eur(s['foerderung_ansatz'])}",
        "",
        f"  {'Maßnahme':<52} {'TP':>3} {'Auszahlung':>15} {'Förderung':>15} {'Eigenanteil':>15}",
        f"  {'─'*104}",
    ]
    for m in ms:
        name = m["bezeichnung"] if len(m["bezeichnung"]) <= 51 else m["bezeichnung"][:50] + "…"
        lines.append(f"  {name:<52} {m['tp_nr'] or '?':>3} {fmt_eur(m['aus_ansatz']):>15} "
                     f"{fmt_eur(m['foerderung_ansatz']):>15} {fmt_eur(m['aus_ansatz'] - m['ein_ansatz']):>15}")
    if data["anzahl"] > len(ms):
        lines.append(f"  ... und {data['anzahl'] - len(ms)} weitere Maßnahmen")
    lines += ["", f"Werte = Ansatz {data['aktuell']} laut Investitionsplan im HH-Plan {data['aktuell']}. "
                  "Für eine einzelne Maßnahme nach ihrem Namen fragen (z. B. „Fördermittel Ottilienbad“)."]
    return "\n".join(lines)


def format_finanzierung(fin, query_text, years=None, schulden=None):
    zeilen = [r for r in fin if years and min(years) <= r["jahr"] <= max(years)] or fin
    lines = [f"Anfrage: {query_text}", "", "Kreditaufnahme und Tilgung Stadt Suhl (Gesamtfinanzplan)", _hr(), "",
             f"  {'Jahr':<6} {'Kreditaufnahme':>16} {'Tilgung':>15}   Grundlage", f"  {'─'*58}"]
    for r in zeilen:
        ka = fmt_eur(r["kreditaufnahme"]) if r["kreditaufnahme"] else "—"
        ti = fmt_eur(r["tilgung"]) if r["tilgung"] else "—"
        lines.append(f"  {r['jahr']:<6} {ka:>16} {ti:>15}   {r['grundlage']} (HH-Plan {r['haushaltsplan']})")
    kipg = [r for r in fin if r["kreditaufnahme"] and r["jahr"] >= 2026]
    if kipg and any(r["jahr"] >= 2026 for r in zeilen):
        lines += ["", f"  Geplante Kreditaufnahme {kipg[0]['jahr']}–{kipg[-1]['jahr']} zusammen: "
                      f"{fmt_eur(sum(r['kreditaufnahme'] for r in kipg))}.", "  " + KIPG_HINWEIS]
    if not any(r["kreditaufnahme"] for r in zeilen) and any(r["jahr"] < 2026 for r in zeilen):
        lines += ["", "  Bis einschließlich 2025 hat die Stadt keine neuen Investitionskredite aufgenommen "
                      "(zuletzt 2012; 2019 nur Übernahme aus Eingemeindungen)."]
    for r in zeilen:
        if r["kassenkredit_aufnahme"]:
            lines.append(f"  Kassenkredit {r['jahr']}: {fmt_eur(r['kassenkredit_aufnahme'])} aufgenommen, "
                         f"{fmt_eur(r['kassenkredit_rueckzahlung'])} im selben Jahr zurückgezahlt.")
    if schulden:
        letzte = schulden[-1]
        prog = " (voraussichtlich)" if letzte["ist_prognose"] else ""
        lines += ["", f"  Schuldenstand eigene Investitionskredite Ende {letzte['jahr']}{prog}: "
                      f"{fmt_teur(letzte['schuldenstand_teur'])} (ohne ThürKIpG-Kredite)."]
    lines.append("  Quelle: Gesamtfinanzplan der HH-Pläne 2023–2026 (Finanzierungstätigkeit).")
    return "\n".join(lines)


def format_schulden(rows, query_text, fin=None):
    lines = [f'Anfrage: {query_text}', "", "Schuldenstand Stadt Suhl (Kredite, Kernhaushalt)", _hr(), "",
             f"  {'Jahr':<6} {'Schuldenstand':>16} {'pro Einwohner':>15}", f"  {'─'*42}"]
    for r in rows:
        prog = "  (Prognose)" if r["ist_prognose"] else ""
        # (keine verschachtelten gleichen Quotes in f-Strings — Server-Python < 3.12)
        pk = (_de(format(r["prokopf_eur"], ",.0f")) + " €") if r["prokopf_eur"] is not None else "—"
        lines.append(f"  {r['jahr']:<6} {fmt_teur(r['schuldenstand_teur']):>16} {pk:>15}{prog}")
    if len(rows) >= 2:
        a, b = rows[0], rows[-1]
        lines += ["", f"  Abbau {a['jahr']}–{b['jahr']}: {fmt_teur(a['schuldenstand_teur'] - b['schuldenstand_teur'])} "
                      f"({fmt_pct((b['schuldenstand_teur'] - a['schuldenstand_teur']) / a['schuldenstand_teur'] * 100, signed=True)})"]
    lines.append("  Quelle: HH-Plan 2026, Vorbericht S. 93 (eigene Investitionskredite, ohne ThürKIpG).")
    kipg = [r for r in (fin or []) if r["kreditaufnahme"] and r["jahr"] >= 2026]
    if kipg:
        lines.append(f"  Neue Kredite: Ab {kipg[0]['jahr']} plant die Stadt Kredite nach dem ThürKIpG "
                     f"({kipg[0]['jahr']}: {fmt_eur(kipg[0]['kreditaufnahme'])}, bis {kipg[-1]['jahr']} zusammen "
                     f"{fmt_eur(sum(r['kreditaufnahme'] for r in kipg))}); für Zins und Tilgung kommt das Land auf. "
                     "Bis 2025 keine neuen Investitionskredite seit 2012.")
    return "\n".join(lines)


def format_unbekannt(begriffe, query_text):
    b = ", ".join(f"„{x}“" for x in begriffe)
    return (f"Anfrage: {query_text}\n\n"
            f"Zu {b} habe ich in den Haushaltsdaten der Stadt Suhl nichts Passendes gefunden.\n"
            "Ich kann Teilpläne (z. B. Soziales, Kultur, Schulen), Produktbereiche (z. B. Feuerwehr, Kitas, "
            "Bibliothek, ÖPNV), einzelne Konten (z. B. Grundsteuer, Gewerbesteuer), Investitionsmaßnahmen, "
            "Schulden, Kredite, Personal, HSK, Beteiligungen und die Bilanz abfragen.\n"
            "Tipp: 'hilfe' zeigt Beispielfragen.")


def format_topn(data, query_text):
    year = data["year"]
    wt = data["wert_typ"]
    kk = data["kk"]
    n = data["n"]
    items = data["items"]
    kk_labels = {4: "Ertraege (KK4)", 5: "Aufwendungen (KK5)", 6: "Einzahlungen (KK6)", 7: "Auszahlungen (KK7)"}
    lines = [
        f'Anfrage: {query_text}', "",
        f"Top {n} {kk_labels.get(kk, f'KK{kk}')} — Stadt Suhl {year} ({_wt_label(wt)})",
        _hr(), "",
    ]

    for i, item in enumerate(items, 1):
        sk_info = f"  [{item['sk_code']}]" if item.get("sk_code") else ""
        lines.append(f"  {i:>2}. {fmt_eur(item['summe']):>22}  TP {item['tp_nr']} — "
                     f"{_produkt_titel(item['produkt_nummer'], item['prod_name'])}{sk_info}")
        # Rechtsgrundlagen bewusst nicht ausgeben: sie wurden 2026-05 ohne Produktnamen
        # nach Nummernkreis zugeordnet und passen teils nicht (z. B. 363380 Heimerziehung
        # mit "§ 33 Vollzeitpflege"). Erst nach Pruefung wieder anzeigen.

    return "\n".join(lines)


def format_steuerung(data, query_text):
    year = data["year"]
    wt = data["wert_typ"]
    sk_code = data["sk_code"]
    items = data["items"]
    total = data["total"]

    sk_labels = SK_LABELS

    lines = [
        f'Anfrage: {query_text}', "",
        f"{sk_labels.get(sk_code, sk_code)}",
        f"Haushaltsjahr {year} ({_wt_label(wt)}) — Aufwendungen (KK5)",
        _hr(), "",
        f"  Gesamtvolumen: {fmt_eur(total)}",
        f"  Anzahl Produkte: {len(items)}",
        "",
    ]

    for item in items[:20]:
        lines.append(f"  {fmt_eur(item['summe']):>22}  {_produkt_titel(item['produkt_nummer'], item['prod_name'])}"
                     f"  (TP: {item['tp_name']})")
        # Rechtsgrundlage nicht ausgeben, siehe format_topn

    if len(items) > 20:
        lines.append(f"  ... und {len(items)-20} weitere Produkte")
    if sk_code == "FREIWILLIG":
        lines += ["", HINWEIS_FREIWILLIG]
    lines += ["", HINWEIS_EINSTUFUNG]
    return "\n".join(lines)


def _produkt_titel(nr, name):
    if not name or name.startswith("Produkt "):
        return f"Produkt {nr}"
    return f"{name} ({nr})"


HINWEIS_EINSTUFUNG = ("Einstufung Pflicht/freiwillig: Auswertung der Rechtsgrundlagen je Produkt durch "
                      "Cortex AI Solutions, keine amtliche Einstufung der Stadt Suhl.")

HINWEIS_FREIWILLIG = ("Hinweis: Diese Übersicht ist keine Kürzungsempfehlung. Sie zeigt nur, welche Leistungen "
                      "rechtlich freiwillig sind. Ob und wo gekürzt wird, entscheidet allein der Stadtrat, "
                      "der dafür auch die Verantwortung trägt.")


def format_kuerzungsfrage(data, query_text):
    """Antwort auf 'Wo kann die Stadt sparen/kuerzen?' — Uebersicht der freiwilligen
    Leistungen, nach Teilplan gruppiert (keine Rangfolge ueber alle Bereiche)."""
    items = data["items"]
    lines = [
        f'Anfrage: {query_text}', "",
        f"Freiwillige Leistungen der Stadt Suhl {data['year']} ({_wt_label(data['wert_typ'])})",
        _hr(), "",
        "Wichtig vorab: Ob und wo gekürzt oder gespart wird, entscheidet allein der Stadtrat – er trägt",
        "dafür die Verantwortung. Die folgende Liste ist keine Empfehlung und keine Rangfolge von",
        "Kürzungsvorschlägen. Sie zeigt nur, welche Leistungen es überhaupt gibt, die rechtlich als",
        "freiwillige Selbstverwaltungsaufgaben gelten, also wo die Stadt Gestaltungsspielraum hat.",
        "Auch freiwillige Leistungen erfüllen wichtige Aufgaben für die Stadtgesellschaft.",
        "",
        f"  Freiwillige Leistungen insgesamt: {fmt_eur(data['total'])} Aufwendungen in {len(items)} Produkten",
        f"  (zum Vergleich: Aufwendungen des Gesamthaushalts {fmt_eur(data['gesamt_aufwand'])})"
        if data.get("gesamt_aufwand") else "",
    ]
    nach_tp = {}
    for it in items:
        nach_tp.setdefault(it["tp_name"], []).append(it)
    for tp_name in sorted(nach_tp):
        gruppe = nach_tp[tp_name]
        lines += ["", f"  {tp_name} ({fmt_eur(sum(i['summe'] or 0 for i in gruppe))})"]
        for it in sorted(gruppe, key=lambda i: i["produkt_nummer"]):
            lines.append(f"    {_produkt_titel(it['produkt_nummer'], it['prod_name']):<62} {fmt_eur(it['summe']):>16}")
    lines += [
        "",
        "Weitere Stellschrauben, die der Stadtrat abwägt: Pflichtaufgaben mit Ermessensspielraum",
        "(Standards und Umfang), die Einnahmenseite (Hebesätze, Gebühren) und Fördermittel.",
        "Bereits beschlossene Konsolidierungsmaßnahmen: Frage „HSK-Maßnahmen“.",
        "",
        HINWEIS_EINSTUFUNG,
    ]
    return "\n".join(z for z in lines if z is not None)


def format_stellenplan(data, query_text):
    year = data["year"]
    wt   = data["wert_typ"]
    g, b, t = data["gesamt"], data["beamte"], data["tarif"]
    pct_b = fmt_pct(b / g * 100) if g else "—"
    pct_t = fmt_pct(t / g * 100) if g else "—"

    lines = [
        f"Anfrage: {query_text}", "",
        f"Stellenplan Stadt Suhl — {year} ({_wt_label(wt)})",
        _hr(), "",
        f"  Planstellen gesamt:         {fmt_stellen(g):>10}",
        f"  davon Beamte:               {fmt_stellen(b):>10}  ({pct_b})",
        f"  davon Tarifbeschäftigte:    {fmt_stellen(t):>10}  ({pct_t})",
        "",
        f"  Stellen je Teilplan:",
        f"  {'Nr':<4} {'Bezeichnung':<36} {'Beamte':>8} {'Tarif':>9} {'Gesamt':>9}",
        f"  {'─'*70}",
    ]
    for tp in data["nach_tp"]:
        lines.append(
            f"  TP{tp['nummer']:<3} {tp['bezeichnung']:<36} "
            f"{fmt_stellen(tp['beamte']):>8} {fmt_stellen(tp['tarif']):>9} {fmt_stellen(tp['gesamt']):>9}"
        )

    beamte_rows = [r for r in data["nach_gruppe"] if r["typ"] == "BEAMTE" and r["planstellen"]]
    tarif_rows  = [r for r in data["nach_gruppe"] if r["typ"] == "TARIF" and r["planstellen"]]
    lines += ["", "  Besoldungs-/Entgeltgruppen:"]
    if beamte_rows:
        gruppen_str = "  ".join(f"{r['kuerzel']} {fmt_stellen(r['planstellen'])}" for r in beamte_rows)
        lines.append(f"  Beamte  :  {gruppen_str}")
    if tarif_rows:
        gruppen_str = "  ".join(f"{r['kuerzel']} {fmt_stellen(r['planstellen'])}" for r in tarif_rows)
        lines.append(f"  Tarif   :  {gruppen_str}")

    return "\n".join(lines)


def format_stellenplan_vergleich(data_a, data_b, query_text):
    ya, yb = data_a["year"], data_b["year"]

    def d(a, b):
        diff = b - a
        sign = "+" if diff >= 0 else ""
        return f"{sign}{fmt_stellen(diff)}"

    lines = [
        f"Anfrage: {query_text}", "",
        f"Stellenplan Stadt Suhl — {ya} vs. {yb}",
        _hr(), "",
        f"  {'Kennzahl':<28} {str(ya):>10} {str(yb):>10} {'Δ':>12}",
        f"  {'─'*65}",
        f"  {'Planstellen gesamt':<28} {fmt_stellen(data_a['gesamt']):>10} "
        f"{fmt_stellen(data_b['gesamt']):>10} {d(data_a['gesamt'], data_b['gesamt']):>12}",
        f"  {'davon Beamte':<28} {fmt_stellen(data_a['beamte']):>10} "
        f"{fmt_stellen(data_b['beamte']):>10} {d(data_a['beamte'], data_b['beamte']):>12}",
        f"  {'davon Tarif':<28} {fmt_stellen(data_a['tarif']):>10} "
        f"{fmt_stellen(data_b['tarif']):>10} {d(data_a['tarif'], data_b['tarif']):>12}",
        "",
        f"  Stellen je Teilplan:",
        f"  {'Nr':<4} {'Bezeichnung':<32} {str(ya):>8} {str(yb):>8} {'Δ':>10}",
        f"  {'─'*68}",
    ]
    tp_a = {r["nummer"]: r for r in data_a["nach_tp"]}
    tp_b = {r["nummer"]: r for r in data_b["nach_tp"]}
    for nr in sorted(set(list(tp_a) + list(tp_b))):
        name = (tp_a.get(nr) or tp_b.get(nr) or {}).get("bezeichnung", f"TP{nr}")
        ga = (tp_a.get(nr) or {}).get("gesamt", 0)
        gb = (tp_b.get(nr) or {}).get("gesamt", 0)
        lines.append(
            f"  TP{nr:<3} {name:<32} {fmt_stellen(ga):>8} {fmt_stellen(gb):>8} {d(ga, gb):>10}"
        )
    return "\n".join(lines)


def format_hsk_uebersicht(data, query_text):
    s = data["stats"]
    lines = [
        f"Anfrage: {query_text}", "",
        "Haushaltssicherungskonzept (HSK) — Stadt Suhl",
        "9. Fortschreibung, Beschluss 2023-09-07",
        _hr(), "",
        f"  Massnahmen gesamt:  {s['gesamt']:>4}",
        f"    aktiv:            {int(s['aktiv'] or 0):>4}",
        f"    erledigt:         {int(s['erledigt'] or 0):>4}",
        f"    entfallen:        {int(s['entfallen'] or 0):>4}",
        "",
        "  Konsolidierungseffekte:",
        f"    Kumuliert 2013-2022:  {fmt_eur(s['kumulativ']):>22}",
        f"    Plan 2024:           {fmt_eur(s['plan_2024']):>22}",
        f"    Plan 2025:           {fmt_eur(s['plan_2025']):>22}",
        f"    Gesamtziel 2013-25:  {fmt_eur(s['zielgesamt']):>22}",
        "",
        "  Aktive Massnahmen je Kategorie:",
        f"  {'Kategorie':<12} {'Anz.':>5} {'Kumuliert 2013-22':>20} {'Plan 2025':>16}",
        f"  {'─'*57}",
    ]
    for r in data["by_kategorie"]:
        lines.append(
            f"  {r['kategorie']:<12} {r['n']:>5} "
            f"{fmt_eur(r['kumulativ']):>20} {fmt_eur(r['plan_2025']):>16}"
        )
    lines += [
        "",
        "  Einsparungen nach Teilplan (aktive Massnahmen mit Produktzuordnung):",
        f"  {'TP':<5} {'Bezeichnung':<36} {'Anz.':>4} {'Kumuliert':>18} {'Plan 2025':>14}",
        f"  {'─'*81}",
    ]
    for r in data["by_tp"]:
        lines.append(
            f"  {r['tp_nr']:<5} {r['tp_name']:<36} {r['n']:>4} "
            f"{fmt_eur(r['kumulativ']):>18} {fmt_eur(r['plan_2025']):>14}"
        )
    lines += [
        "",
        "  Hinweis: 17 Massnahmen ohne Produktzuordnung (uebergreifend) nicht enthalten.",
        "  Weitere Details: 'HSK Massnahmen [Bereich]' oder 'HSK Massnahmen aktiv'",
    ]
    return "\n".join(lines)


def format_hsk_massnahmen(massnahmen, query_text, tp_nrs=None, status_filter=None, kat_filter=None):
    filter_parts = []
    if tp_nrs:
        filter_parts.append("TP " + "/".join(tp_nrs))
    if status_filter:
        filter_parts.append(status_filter)
    if kat_filter:
        filter_parts.append(kat_filter)
    filter_str = ", ".join(filter_parts) if filter_parts else "alle"

    lines = [
        f"Anfrage: {query_text}", "",
        f"HSK-Massnahmen — {filter_str} ({len(massnahmen)} Treffer)",
        _hr(), "",
    ]

    if not massnahmen:
        lines.append("  Keine Massnahmen gefunden.")
        return "\n".join(lines)

    lines += [
        f"  {'Nr':<6} {'Bezeichnung':<36} {'Status':<10} {'Kum. 13-22':>16} {'Plan 2025':>12}",
        f"  {'─'*84}",
    ]
    for m in massnahmen:
        name = m["bezeichnung"]
        if len(name) > 35:
            name = name[:34] + "…"
        lines.append(
            f"  {m['nr']:<6} {name:<36} {m['umsetzungsstatus']:<10} "
            f"{fmt_eur(m['betrag_kumulativ']):>16} {fmt_eur(m['betrag_2025']):>12}"
        )

    total_kum = sum(m["betrag_kumulativ"] or 0 for m in massnahmen)
    total_25  = sum(m["betrag_2025"] or 0 for m in massnahmen)
    lines += [
        f"  {'─'*84}",
        f"  {'SUMME':<6} {'':<36} {'':<10} {fmt_eur(total_kum):>16} {fmt_eur(total_25):>12}",
    ]

    if len(massnahmen) == 1:
        m = massnahmen[0]
        if m.get("beschreibung"):
            lines += ["", f"  Beschreibung: {m['beschreibung'][:400]}"]
        if m.get("verantwortlich"):
            lines.append(f"  Verantwortlich: {m['verantwortlich']}")

    return "\n".join(lines)


def format_personalausgaben(data, query_text):
    year, wt = data["year"], data["wert_typ"]
    scope = f" — Teilplan {'/'.join(data['tp_nrs'])}" if data.get("tp_nrs") else ""
    pct = data["personalquote_pct"]
    pct_str = f"{pct:.1f}%".replace(".", ",") if pct is not None else "—"

    lines = [
        f"Anfrage: {query_text}", "",
        f"Personalausgaben Stadt Suhl {year} ({_wt_label(wt)}){scope}",
        _hr(), "",
        f"  Gesamt Personalaufwand:      {fmt_eur(data['gesamt']):>16}",
        f"  Personalquote (Anteil KK5):  {pct_str:>16}",
        "",
        f"  {'Kontengruppe':<32} {'Betrag':>18}",
        f"  {'─'*52}",
    ]
    for g in data["by_gruppe"]:
        lines.append(f"  {g['label']:<32} {fmt_eur(g['betrag']):>18}")

    return "\n".join(lines)


def format_personalausgaben_vergleich(data_a, data_b, query_text):
    ya, yb = data_a["year"], data_b["year"]

    lines = [
        f"Anfrage: {query_text}", "",
        f"Personalausgaben Stadt Suhl — {ya} ({_wt_label(data_a['wert_typ'])}) vs. {yb} ({_wt_label(data_b['wert_typ'])})",
        _hr(), "",
        f"  {'Kennzahl':<32} {str(ya):>16} {str(yb):>16} {'Veränderung':>20}",
        f"  {'─'*88}",
        f"  {'Gesamt Personalaufwand':<32} {fmt_eur(data_a['gesamt']):>16} "
        f"{fmt_eur(data_b['gesamt']):>16} {fmt_diff(data_a['gesamt'], data_b['gesamt']):>20}",
    ]
    ga_by = {g["code"]: g for g in data_a["by_gruppe"]}
    gb_by = {g["code"]: g for g in data_b["by_gruppe"]}
    lines += ["", f"  {'Kontengruppe':<32} {str(ya):>16} {str(yb):>16} {'Veränderung':>20}", f"  {'─'*88}"]
    for code, label in PERSONAL_GRUPPEN_LABELS.items():
        va = ga_by.get(code, {}).get("betrag", 0)
        vb = gb_by.get(code, {}).get("betrag", 0)
        lines.append(f"  {label:<32} {fmt_eur(va):>16} {fmt_eur(vb):>16} {fmt_diff(va, vb):>20}")

    return "\n".join(lines)


def format_beteiligungen(data, query_text):
    if data["mode"] == "einzelfirma":
        firma = data["firma"]
        if not firma:
            return f"Anfrage: {query_text}\n\nKeine Beteiligung mit diesem Namen gefunden."

        lines = [
            f"Anfrage: {query_text}", "",
            f"Beteiligung: {firma['name']} ({firma['kuerzel']}, {firma['typ']})",
            _hr(), "",
        ]
        if not data["jahre"]:
            lines.append("  Keine Kennzahlen vorhanden.")
            return "\n".join(lines)

        lines += [
            f"  {'Jahr':<6} {'Umsatz':>14} {'Jahresergebnis':>16} {'n. EAV':>14} {'Mitarbeiter':>12}",
            f"  {'─'*66}",
        ]
        for j in data["jahre"]:
            umsatz = fmt_teur(j['umsatz_teur'])
            erg = fmt_teur(j['jahresergebnis_teur'])
            nach_eav = fmt_teur(j['jahresergebnis_nach_eav_teur'])
            ma = str(j["mitarbeiter"]) if j["mitarbeiter"] is not None else "—"
            lines.append(f"  {j['jahr']:<6} {umsatz:>14} {erg:>16} {nach_eav:>14} {ma:>12}")

        jahre = data["jahre"]
        hinweise = []
        # Entwicklung erstes -> letztes Jahr mit Wert
        for feld, label in (("umsatz_teur", "Umsatz"), ("jahresergebnis_teur", "Jahresergebnis")):
            werte = [(j["jahr"], j[feld]) for j in jahre if j[feld] is not None]
            if len(werte) >= 2:
                (j0, v0), (j1, v1) = werte[0], werte[-1]
                diff = v1 - v0
                pct = f" ({diff / abs(v0) * 100:+.1f} %)".replace(".", ",") if v0 else ""
                hinweise.append(f"{label} {j0} → {j1}: {fmt_teur(v0)} → {fmt_teur(v1)}, "
                                f"Veränderung {'+' if diff > 0 else ''}{fmt_teur(diff)}{pct}")
        # Verlustübernahme per Ergebnisabführungsvertrag (z. B. SNG im Stadtwerke-Verbund)
        if any((j["jahresergebnis_teur"] or 0) < 0 and j["jahresergebnis_nach_eav_teur"] == 0 for j in jahre):
            hinweise.append("Der Verlust wird über einen Ergebnisabführungsvertrag (EAV) von der "
                            "Muttergesellschaft im städtischen Unternehmensverbund übernommen, "
                            "daher „n. EAV“ = 0.")
        vorhanden = [j["jahr"] for j in jahre]
        fehlend = [y for y in data.get("gefragte_jahre", []) if y not in vorhanden]
        if fehlend and vorhanden:
            hinweise.append(f"Für {', '.join(map(str, fehlend))} liegen keine Kennzahlen vor; "
                            f"erfasst sind {vorhanden[0]}–{vorhanden[-1]} (Beteiligungsbericht 2024).")
        if hinweise:
            lines.append("")
            lines += [f"  {h}" for h in hinweise]
        return "\n".join(lines)

    # Uebersicht ueber alle Firmen
    firmen = data["firmen"]
    jahr_label = str(data["jahr"]) if data["jahr"] else "je Firma neuestes verfuegbares Jahr"
    lines = [
        f"Anfrage: {query_text}", "",
        f"Beteiligungen Stadt Suhl — Jahresergebnisse ({jahr_label})",
        _hr(), "",
    ]
    if data.get("jahr_ohne_daten"):
        vj = data.get("verfuegbare_jahre") or []
        lines += [f"  Für {data['jahr_ohne_daten']} liegen keine Kennzahlen vor"
                  + (f" (erfasst: {vj[0]}–{vj[-1]})" if vj else "")
                  + ". Angezeigt wird der neueste Stand je Gesellschaft.", ""]
    if not firmen:
        lines.append("  Keine Daten gefunden.")
        return "\n".join(lines)

    lines += [
        f"  {'Firma':<38} {'Jahr':>6} {'Umsatz':>12} {'Jahresergebnis':>16}",
        f"  {'─'*74}",
    ]
    for f in firmen:
        name = f["name"] if len(f["name"]) <= 37 else f["name"][:36] + "…"
        umsatz = fmt_teur(f['umsatz_teur'])
        erg = fmt_teur(f['jahresergebnis_teur'])
        lines.append(f"  {name:<38} {f['jahr']:>6} {umsatz:>12} {erg:>16}")

    gewinner = [f for f in firmen if (f["jahresergebnis_teur"] or 0) > 0]
    verlierer = [f for f in firmen if (f["jahresergebnis_teur"] or 0) < 0]
    lines += [
        "",
        f"  {len(gewinner)} Gesellschaften mit positivem, {len(verlierer)} mit negativem Jahresergebnis.",
    ]
    return "\n".join(lines)


def format_bilanz_position(data, query_text):
    if data["mode"] == "suche":
        rows = data["rows"]
        lines = [
            f"Anfrage: {query_text}", "",
            f"Bilanzpositionen — Suche: '{data['suchbegriff']}'",
            _hr(), "",
        ]
        if not rows:
            lines.append("  Keine Bilanzpositionen gefunden. Bilanzdaten liegen nur fuer 2020/2021 vor.")
            return "\n".join(lines)

        lines += [
            f"  {'Jahr':<6} {'Seite':<8} {'Code':<7} {'Bezeichnung':<42} {'Betrag':>16}",
            f"  {'─'*82}",
        ]
        for r in rows:
            einzug = "  " * (r["ebene"] - 1)
            name = einzug + r["bezeichnung"]
            if len(name) > 42:
                name = name[:41] + "…"
            lines.append(
                f"  {r['daten_jahr']:<6} {r['seite']:<8} {r['position_code']:<7} "
                f"{name:<42} {fmt_eur(r['betrag']):>16}"
            )
        return "\n".join(lines)

    # Uebersicht (Ebene-1-Hauptkategorien eines Jahres)
    rows = data["rows"]
    jahr = data["jahr"]
    lines = [
        f"Anfrage: {query_text}", "",
        f"Bilanzuebersicht Stadt Suhl — {jahr}" if jahr else "Bilanzuebersicht Stadt Suhl",
        _hr(), "",
    ]
    if not rows:
        lines.append("  Keine Bilanzdaten vorhanden. Bilanzdaten liegen nur fuer 2020/2021 vor.")
        return "\n".join(lines)

    for seite in ("AKTIVA", "PASSIVA"):
        seite_rows = [r for r in rows if r["seite"] == seite]
        if not seite_rows:
            continue
        lines.append(f"  {seite}:")
        for r in seite_rows:
            lines.append(f"    {r['position_code']:<5} {r['bezeichnung']:<40} {fmt_eur(r['betrag']):>18}")
        lines.append("")

    return "\n".join(lines)


def format_verfuegbare_jahre(con, query_text):
    years = get_available_years(con)
    lines = [f'Anfrage: {query_text}', "", "Verfuegbare Haushaltsdaten — Stadt Suhl", _hr(), ""]
    for year in years:
        wt = get_best_wert_typ(year, con)
        lines.append(f"  {year}  ({_wt_label(wt)})")
    lines += ["", "Fuer Details: z.B. 'Haushalt 2025' oder 'Soziales 2023 vs 2025'"]
    return "\n".join(lines)


def format_hilfe(query_text):
    return """Anfrage: {q}

Ich beantworte Fragen zum Haushalt der Stadt Suhl (Daten 2021–2029:
Ist-Ergebnisse 2021–2024, Planansätze 2023–2026, Finanzplanung 2027–2029).

Gesamthaushalt:
  "Gesamthaushalt 2026"  /  "Jahresergebnis 2025"  /  "Haushalt 2024 vs 2026"

Teilpläne (Stichworte: verwaltung, kultur, sport, personal, finanzverwaltung,
strasse, ordnung, umwelt, sozial, gesundheit, schule, kinder, jugend):
  "Was kostet Soziales 2026?"
  "Soziales 2022 vs 2026"

Entwicklung über mehrere Jahre:
  "Entwicklung der Sozialkosten der letzten 4 Jahre"
  "Wie haben sich die Kita-Kosten seit 2022 entwickelt?"
  "Grundsteuer Entwicklung"

Produktbereiche (nach kommunalem Produktrahmen):
  Feuerwehr, Rettungsdienst, Kitas, Jugendarbeit, Hilfen zur Erziehung,
  Sozialhilfe/Grundsicherung, Kosten der Unterkunft, Asyl, Grund-/Förder-/
  Berufsschulen, Gymnasien, Schülerbeförderung, Museum, Musikschule, VHS,
  Bibliothek, Tierpark, Bäder/Sportstätten, Sportförderung, Tourismus, ÖPNV,
  Straßenreinigung, Grünanlagen, Friedhof, Abfall, Klimaschutz
  "Was kostet die Feuerwehr 2026?"  /  "Ausgaben Kitas 2025"

Einzelne Konten:
  "Grundsteuer 2026"  /  "Gewerbesteuer 2024 vs 2026"  /  "Schlüsselzuweisungen"

Investitionen (Investitionsplan, Eigenanteil vs. Fördermittel):
  "Welche Investitionen sind 2026 geplant?"
  "Fördermittel für das Ottilienbad"  /  "Investitionen Schulen"

Schulden:
  "Wie hat sich der Schuldenstand entwickelt?"
  "Wie viel Kredit nimmt Suhl 2026 auf?"  /  "Tilgung 2025"

Dashboard (wo steht was?):
  "Wo finde ich im Dashboard die Schulden?"  /  "Wie ist das Dashboard aufgebaut?"

Weitere: Top-N ("Top 5 Ausgaben 2026"), Pflicht/freiwillig ("Freiwillige
Leistungen 2026"), Stellenplan ("Wie viele Stellen hat TP 09?"), Personal-
ausgaben ("Personalkosten 2023 vs 2025"), HSK ("HSK Übersicht"),
Beteiligungen ("Wie hat sich die GEWO entwickelt?"), Bilanz 2020/2021
("Gibt es Rückstellungen?").
""".format(q=query_text)


# ── Haupt-Dispatcher ──────────────────────────────────────────────────────────

# Bis 2026-12-03 stand hier eine Warnung, die Finanzplanung sei auf Produktebene
# unzuverlaessig. Ursache war der ETL-Spaltenfehler (etl_spalten.py), seitdem sind die Werte
# je Konto gegen das PDF geprueft.
FP_WARNUNG = ("\nHinweis: Finanzplanungswerte (Jahre nach dem aktuellen Haushaltsjahr) sind "
              "Planungsdaten aus dem Haushaltsplan, keine beschlossenen Ansätze; sie ändern sich "
              "mit jedem neuen Haushaltsplan.")


# ── Wegweiser ins Dashboard ─────────────────────────────────────────────────
# Jede Zahlenantwort endet mit "Im Dashboard: ...", damit Stadtraete und Buerger die
# Zahl in der App wiederfinden (Wunsch Tobias 2026-12-02). Das Dashboard zeigt in
# Ueberblick/Details/Jahresvergleich fuer ALLE Jahre die Planansaetze (generate_json.py,
# plan_wt), der Skill fuer abgeschlossene Jahre das Ist -> dann Hinweis anhaengen.
# Details-Tab hat Konten nur fuer 2024-2026 (b24/b25/b26), 2023 -> Jahresvergleich.

DASHBOARD_URL = "https://cortex-ai-solutions.github.io/Suhler-Haushalt-/"
DASHBOARD_IST_HINWEIS = ("Achtung: Das Dashboard zeigt dort die Planansätze; die Ist-Ergebnisse "
                         "aus den Jahresabschlüssen stehen nur hier im Chat.")
SK_FILTER = {"FREIWILLIG": "Freiwillig", "PFLICHT_ERMESSEN": "Pflicht (Ermessen)"}


def _tp_der_produkte(con, prefixe):
    tps = set()
    for pre in prefixe or ():
        for r in con.execute(
                "SELECT DISTINCT t.nummer FROM produkte p JOIN teilplaene t ON p.teilplan_id = t.id "
                "WHERE p.produkt_nummer LIKE ? AND LENGTH(p.produkt_nummer) = 6", (pre + "%",)):
            tps.add(r[0])
    return sorted(tps)


def _tp_der_konten(con, like, jahr):
    """Teilplaene, die zusammen mind. 90 % des Betrags tragen (Grundsteuer: Ertrag in TP06,
    die Stadt zahlt aber auch selbst Grundsteuer fuer eigene Gebaeude in TP02/03/08)."""
    if not like:
        return []
    rows = con.execute(
        "SELECT t.nummer, SUM(ABS(h.betrag)) AS s FROM haushaltswerte h "
        "JOIN konten k ON h.konto_id = k.id JOIN produkte p ON h.produkt_id = p.id "
        "JOIN teilplaene t ON p.teilplan_id = t.id "
        "WHERE LOWER(k.bezeichnung) LIKE ? AND h.daten_jahr = ? AND h.betrag != 0 "
        "GROUP BY t.nummer ORDER BY s DESC", (like, jahr or 2026)).fetchall()
    gesamt = sum(r[1] for r in rows)
    out, kum = [], 0
    for nr, s in rows:
        out.append(nr)
        kum += s
        if kum >= 0.9 * gesamt:
            break
    return sorted(out)


def _tp_knoepfe(con, nrs, sep=" · "):
    """Beschriftung wie im Dashboard: Details-Knopf 'TP06 · Allgemeine Finanzwirtschaft',
    Auswahlliste im Jahresvergleich 'TP06 – Allgemeine Finanzwirtschaft' (sep=" – ")."""
    if not nrs or len(nrs) > 3:
        return None
    namen = dict(con.execute("SELECT nummer, bezeichnung FROM teilplaene").fetchall())
    teile = [f"„TP{n}{sep}{namen.get(n, '')}“".replace(sep + "“", "“") for n in nrs]
    return teile[0] if len(teile) == 1 else ", ".join(teile[:-1]) + " bzw. " + teile[-1]


def _produktnummern(con, scope):
    if scope.get("kind") == "produkt":
        return list(scope.get("prefixe") or ())
    if scope.get("kind") == "bereich":
        return [r[0] for pre in scope.get("prefixe") or () for r in con.execute(
            "SELECT produkt_nummer FROM produkte WHERE produkt_nummer LIKE ? "
            "AND LENGTH(produkt_nummer) = 6 ORDER BY 1", (pre + "%",))]
    return []


def _ort(reiter, unter=None):
    return f"Reiter „{reiter}“" + (f" › „{unter}“" if unter else "")


def dashboard_weg(con, typ, data):
    """Kurze Wegbeschreibung ins Dashboard fuer einen Antworttyp, sonst None.
    Seit 2026-12-04 nach Themen geordnet (patch_navigation_themen.py): fuenf Reiter mit
    Unterreitern, jede Stelle hat einen Direktlink (DASHBOARD_URL + '#reiter/unterreiter')."""
    d = data if isinstance(data, dict) else {}
    sc = d.get("scope") or (d.get("a") or {}).get("scope") or {}
    kind = sc.get("kind")
    jahr = d.get("year")

    def tps():
        if kind == "tp":
            return list(sc.get("tp_nrs") or [])
        if kind in ("bereich", "produkt"):
            return _tp_der_produkte(con, sc.get("prefixe"))
        if kind == "konto":
            return _tp_der_konten(con, sc.get("like"), jahr or d.get("year_b"))
        return []

    weg, ist, pfad = None, False, None
    if kind == "sk" and typ in ("zeitreihe", "vergleich"):
        # Das Dashboard filtert nur im Simulator nach Steuerungskategorie (ein Jahr)
        filt = SK_FILTER.get(sc.get("code"))
        if filt:
            weg = (f"{_ort('Sparen & Konsolidieren', 'Simulator')}, Filter „{filt}“ wählen; dort stehen die "
                   "Produkte dieser Kategorie mit ihrem Planansatz. Eine Entwicklung über mehrere Jahre zeigt "
                   "das Dashboard für diese Kategorie nicht.")
            pfad = "sparen/simulator"
    elif typ in ("teilplan", "bereich", "produkt", "konto"):
        ist = d.get("wert_typ") == "IST_ERGEBNIS"
        knopf = _tp_knoepfe(con, tps())
        if jahr and jahr > 2026:
            weg = (f"Finanzplanungsjahre nach 2026 zeigt nur {_ort('Auf einen Blick')} (Diagramm „Erträge & "
                   "Aufwendungen 2022–2029“), und zwar für den Gesamthaushalt.")
            pfad = "blick"
        elif jahr and jahr < 2024:
            knopf = _tp_knoepfe(con, tps(), " – ")
            weg = f"{_ort('Ausgaben', 'Entwicklung & Vergleich')}, als Basis-Jahr {jahr} wählen" + (
                f", dann unten bei „Teilplan“ {knopf} auswählen." if knopf else ".")
            pfad = "ausgaben/vergleich"
        else:
            weg = (f"{_ort('Ausgaben', 'Im Detail')} (Erträge und Aufwendungen je Produkt), oben das Jahr "
                   f"{jahr or 2026} wählen" + (f" und {knopf} anklicken" if knopf else " und den Teilplan anklicken"))
            nrs = _produktnummern(con, sc)
            if kind == "konto":
                weg += f", dann „{sc.get('label', '')}“ ins Suchfeld „Produkt oder Konto suchen“ eingeben."
            elif len(nrs) == 1:
                weg += f", dann {nrs[0]} ins Suchfeld „Produkt oder Konto suchen“ eingeben."
            elif 1 < len(nrs) <= 4:
                weg += f"; dort stehen die Produkte {', '.join(nrs[:-1])} und {nrs[-1]}."
            else:
                weg += "; dort stehen Produkte und Konten."
            pfad = "ausgaben/details"
    elif typ == "jahressumme":
        ist = d.get("wert_typ") == "IST_ERGEBNIS"
        if jahr:
            weg = (f"oben das Jahr {jahr} wählen; Erträge, Aufwendungen und Jahresergebnis stehen im "
                   f"{_ort('Auf einen Blick')}, woher das Geld kommt unter „Einnahmen“ › „Herkunft“, "
                   "wofür es ausgegeben wird unter „Ausgaben“ › „Nach Bereichen“.")
            pfad = "blick"
    elif typ == "vergleich":
        ya, yb = d.get("year_a"), d.get("year_b")
        ist = "IST_ERGEBNIS" in ((d.get("a") or {}).get("wert_typ"), (d.get("b") or {}).get("wert_typ"))
        knopf = _tp_knoepfe(con, tps(), " – ") if kind and kind != "gesamt" else None
        weg = (f"{_ort('Ausgaben', 'Entwicklung & Vergleich')}, Basis-Jahr {ya} und Vergleichs-Jahr {yb} wählen"
               + (f", dann unten bei „Teilplan“ {knopf} auswählen." if knopf
                  else f"; die Ertragsquellen derselben Jahre stehen unter {_ort('Einnahmen', 'Entwicklung & Vergleich')}."))
        pfad = "ausgaben/vergleich"
    elif typ == "zeitreihe":
        pk = d.get("punkte") or []
        if kind in (None, "gesamt"):
            weg = f"{_ort('Auf einen Blick')} (Haushaltslage sowie Erträge und Aufwendungen über die Jahre)."
            pfad = "blick"
        elif pk:
            ist = any(p.get("basis") == "Ist" for p in pk)
            knopf = _tp_knoepfe(con, tps(), " – ")
            weg = (f"{_ort('Ausgaben', 'Entwicklung & Vergleich')}, Basis-Jahr {pk[0]['jahr']} und Vergleichs-Jahr "
                   f"{min(pk[-1]['jahr'], 2026)} wählen"
                   + (f", dann unten bei „Teilplan“ {knopf} auswählen" if knopf else "")
                   + f". Einzelne Konten lassen sich unter {_ort('Ausgaben', 'Im Detail')} mit ⊕ auf den Merkzettel "
                     "legen, der ihre Jahresentwicklung zeigt.")
            pfad = "ausgaben/vergleich"
    elif typ == "topn":
        weg = (f"oben das Jahr {jahr or 2026} wählen; {_ort('Ausgaben', 'Nach Bereichen')} zeigt die Aufwendungen "
               "je Teilplan, einzelne Produkte stehen unter „Im Detail“.")
        pfad = "ausgaben/bereiche"
    elif typ in ("steuerung", "kuerzungsfrage"):
        filt = SK_FILTER.get(d.get("sk_code"))
        if filt:
            weg = (f"{_ort('Sparen & Konsolidieren', 'Simulator')}, Filter „{filt}“ wählen; die Produkte sind dort "
                   "nach Teilplan gruppiert.")
            pfad = "sparen/simulator"
        else:
            weg = f"{_ort('Ausgaben', 'Nach Bereichen')}, Diagramm „Aufwendungen nach Teilplan & Steuerungstyp“."
            pfad = "ausgaben/bereiche"
    elif typ.startswith("stellenplan") or typ.startswith("personalausgaben"):
        weg = f"{_ort('Ausgaben', 'Personal')} (Personalkosten, Personalquote und Stellenplan)."
        pfad = "ausgaben/personal"
    elif typ == "investitionen":
        ms = d.get("massnahmen") or []
        such = d.get("suche") or []
        if such and 0 < len(ms) <= 3:
            weg = f"{_ort('Ausgaben', 'Investitionen')}, „{such[0].capitalize()}“ ins Suchfeld „Maßnahme suchen“ eingeben."
        else:
            weg = f"{_ort('Ausgaben', 'Investitionen')} (Filter und Suchfeld „Maßnahme suchen“)."
        pfad = "ausgaben/investitionen"
    elif typ == "schulden":
        weg = f"{_ort('Schulden & Vermögen', 'Schulden & Kredite')}."
        pfad = "schulden/schulden"
    elif typ == "finanzierung":
        weg = f"{_ort('Schulden & Vermögen', 'Schulden & Kredite')}, Tabelle „Kreditaufnahme und Tilgung“."
        pfad = "schulden/schulden"
    elif typ == "hsk":
        weg = f"{_ort('Sparen & Konsolidieren', 'HSK-Maßnahmen')} (Maßnahmen-Tabelle mit Status-Filter und Suchfeld)."
        pfad = "sparen/hsk"
    elif typ == "beteiligungen":
        weg = f"{_ort('Schulden & Vermögen', 'Städtische Unternehmen')} (Beteiligungen, Eigenbetrieb KDS, Zweckverbände)."
        pfad = "schulden/unternehmen"
    elif typ == "bilanz":
        weg = f"{_ort('Schulden & Vermögen', 'Bilanz')}."
        pfad = "schulden/bilanz"
    if not weg:
        return None
    weg = "Im Dashboard: " + weg[0].upper() + weg[1:] if weg[0].islower() else "Im Dashboard: " + weg
    if ist:
        weg += " " + DASHBOARD_IST_HINWEIS
    if pfad:
        weg += f" Direktlink: {DASHBOARD_URL}#{pfad}"
    return weg


# ── Fragen zum Dashboard selbst ("Wo finde ich ... im Dashboard?") ──────────
# Seit 2026-12-04. Aufbau wie in index.html (NAV in patch_navigation_themen.py) - bei Aenderungen
# der Navigation beide Stellen anpassen.
DASHBOARD_AUFBAU = [
    ("Auf einen Blick", "blick", "Kennzahlen (Erträge, Aufwendungen, Jahresergebnis, Finanzplan), die wichtigsten "
     "Themen mit Sprung dorthin, Haushaltslage und Entwicklung 2022–2029", []),
    ("Einnahmen", "einnahmen", "Woher kommt das Geld?", [
        ("Herkunft", "herkunft", "Ertragsquellen (Steuern, Schlüsselzuweisungen, Gebühren …) und Mittelfluss in die Teilpläne"),
        ("Entwicklung & Vergleich", "vergleich", "Ertragsquellen zweier Jahre im Vergleich")]),
    ("Ausgaben", "ausgaben", "Wofür wird das Geld ausgegeben?", [
        ("Nach Bereichen", "bereiche", "Aufwendungen je Teilplan und Steuerungstyp (Pflicht/freiwillig)"),
        ("Im Detail", "details", "Produkte und Konten je Teilplan, Suchfeld, Merkzettel mit Jahresentwicklung"),
        ("Personal", "personal", "Personalkosten, Personalquote, Stellenplan"),
        ("Investitionen", "investitionen", "Investitionsplan mit Fördermitteln und Eigenanteil, Substanzerhalt"),
        ("Förderung & Vergabe", "foerderung", "Förderprogramme und Vergaben (Entwurf)"),
        ("Entwicklung & Vergleich", "vergleich", "Aufwendungen je Teilplan und Produkt zweier Jahre")]),
    ("Schulden & Vermögen", "schulden", "Was schuldet die Stadt, was gehört ihr?", [
        ("Schulden & Kredite", "schulden", "Schuldenentwicklung seit 2013, Kreditaufnahme und Tilgung"),
        ("Bilanz", "bilanz", "Vermögen und Verbindlichkeiten laut Jahresabschluss"),
        ("Städtische Unternehmen", "unternehmen", "Beteiligungen (Stadtwerke, GeWo, SNG …), Eigenbetrieb KDS, Zweckverbände")]),
    ("Sparen & Konsolidieren", "sparen", "Wo wurde und wird gespart?", [
        ("HSK-Maßnahmen", "hsk", "Maßnahmen des Haushaltssicherungskonzepts mit Status"),
        ("Simulator", "simulator", "eigene Kürzungsszenarien durchspielen")]),
]
PRUEFBERICHT_WEG = ("Den Prüfbericht zur Datenbasis öffnet der grüne Hinweis „Datenbasis geprüft …“ oben unter "
                    "dem Titel; er ist auch in der Fußzeile verlinkt.")
# Stichwort -> Ort; erste passende Zeile gewinnt (Reihenfolge beachten: "steuerung" vor "steuer")
DASHBOARD_THEMEN = [
    (("prüfbericht", "pruefbericht", "datenqualit", "geprüft", "geprueft", "datenbasis"), "pruefbericht"),
    (("kredit", "schulden", "verschuld", "tilgung"), "schulden/schulden"),
    (("beteiligung", "stadtwerk", "swsz", "gewo", "sng", "ccs", "unternehmen", "gesellschaft", "eigenbetrieb",
      "kds", "zweckverb"), "schulden/unternehmen"),
    (("bilanz", "rückstellung", "rueckstellung", "eigenkapital", "verbindlichkeit", "vermögen", "vermoegen"),
     "schulden/bilanz"),
    (("hsk", "haushaltssicherung"), "sparen/hsk"),
    (("simulator", "sparen", "kürz", "kuerz", "konsolid"), "sparen/simulator"),
    (("vergabe",), "ausgaben/foerderung"),
    (("investition", "förder", "foerder", "zuwendung", "bauprojekt", "baumaßnahme", "baumassnahme", "substanz"),
     "ausgaben/investitionen"),
    (("personal", "stellenplan", "planstellen", "wie viele stellen", "mitarbeiter", "beschäftigt", "beschaeftigt"), "ausgaben/personal"),
    (("pflicht", "freiwillig", "steuerung"), "ausgaben/bereiche"),
    (("vergleich", "veränder", "veraender"), "ausgaben/vergleich"),
    (("steuer", "einnahm", "ertragsquelle", "zuweisung", "gebühr", "gebuehr", "woher"), "einnahmen/herkunft"),
    (("produkt", "konto", "konten", "teilplan", "detail", "merkzettel"), "ausgaben/details"),
    (("ausgab", "aufwend", "kosten", "wofür", "wofuer"), "ausgaben/bereiche"),
    (("jahresergebnis", "defizit", "überblick", "ueberblick", "kennzahl", "haushaltslage", "entwicklung",
      "zeitreihe", "finanzplanung"), "blick"),
]
DASHBOARD_WOERTER = ("dashboard", "reiter", "registerkarte", "menü", "menue", "webseite", "website")
DASHBOARD_FRAGEN = ("wo finde", "wo sehe", "wo steht", "wo stehen", "wo ist", "wo sind", "wie finde", "wo kann ich",
                    "wo gibt es", "wie komme ich", "aufgebaut", "aufbau", "was zeigt", "was gibt es", "was steht",
                    "wie funktioniert", "wie benutze", "bedien", "navig", "zurecht")


def detect_dashboard_frage(text):
    t = text.lower()
    return any(w in t for w in DASHBOARD_WOERTER) and any(w in t for w in DASHBOARD_FRAGEN)


def _dashboard_ort(pfad):
    reiter, _, unter = pfad.partition("/")
    for name, rid, frage, subs in DASHBOARD_AUFBAU:
        if rid == reiter:
            for sname, sid, inhalt in subs:
                if sid == unter:
                    return _ort(name, sname), inhalt
            return _ort(name), frage
    return None, None


def format_dashboard(query_text):
    t = query_text.lower()
    # Stichwoerter nur ausserhalb der Navigationsfrage suchen ("Wie ist das Dashboard aufgebaut?" hat keins)
    ziel = next((z for woerter, z in DASHBOARD_THEMEN if any(w in t for w in woerter)), None)
    lines = [f"Anfrage: {query_text}", ""]
    if ziel == "pruefbericht":
        lines += [PRUEFBERICHT_WEG, f"Direktlink: {DASHBOARD_URL}#pruefbericht", ""]
    elif ziel:
        ort, inhalt = _dashboard_ort(ziel)
        lines += [f"Im Dashboard: {ort}" + (f" – {inhalt}." if inhalt else "."),
                  f"Direktlink: {DASHBOARD_URL}#{ziel}", ""]
    lines += [f"Aufbau des Dashboards ({DASHBOARD_URL}), nach Themen geordnet; oben wird das Haushaltsjahr "
              "(2023–2026) gewählt:"]
    for i, (name, rid, frage, subs) in enumerate(DASHBOARD_AUFBAU, 1):
        if not subs:
            lines.append(f"  {i}. {name}: {frage}. Direktlink: {DASHBOARD_URL}#{rid}")
            continue
        lines.append(f"  {i}. {name} – {frage}")
        for sname, sid, inhalt in subs:
            lines.append(f"     • {sname}: {inhalt}. Direktlink: {DASHBOARD_URL}#{rid}/{sid}")
    lines += ["  " + PRUEFBERICHT_WEG,
              "  Zu jeder Zahlenantwort nenne ich außerdem den Weg zur passenden Stelle im Dashboard."]
    return "\n".join(lines), ziel


# ── Gruende aus den Vorberichten ────────────────────────────────────────────
# Seit 2026-12-02: Tabelle vorbericht_abschnitte (import_vorbericht.py) enthaelt die
# Erlaeuterungen der Stadtverwaltung aus den Vorberichten der HH-Plaene 2023-2026.
# "Warum steigen die Sozialkosten?" -> passende Abschnitte mit Seitenangabe zitieren.
GRUENDE_RE = re.compile(
    r"(?i)\b(warum|wieso|weshalb|weswegen|gr(?:ü|ue)nde?|ursachen?|begr(?:ü|ue)nd\w*|"
    r"woran liegt|wie kommt (?:es|das)|zur(?:ü|ue)ckzuf(?:ü|ue)hren|hintergr(?:ü|ue)nde?)\b")
GRUENDE_STOPP = {"warum", "wieso", "weshalb", "weswegen", "grund", "gruende", "gründe", "ursache",
                 "ursachen", "begruendung", "begründung", "begruendet", "begründet", "liegt", "kommt",
                 "stadt", "suhl", "suhler", "haushalt", "haushalts", "jahren", "jahre", "gestiegen",
                 "steigen", "steigt", "gesunken", "sinken", "sinkt", "hoher", "hoeher", "höher",
                 "niedriger", "stark", "starke", "stärker", "staerker", "deutlich", "hintergrund",
                 "hintergruende", "hintergründe", "kostet", "kosten", "koste", "mehr", "weniger",
                 "ausgaben", "einnahmen", "aufwendungen", "ertraege", "erträge", "plant", "geplant"}
GRUENDE_SYNONYME = {
    "defizit": ("defizit", "fehlbetrag", "jahresergebnis", "haushaltsausgleich"),
    "minus": ("defizit", "fehlbetrag", "jahresergebnis"),
    "schulden": ("schulden", "kredit", "verbindlichkeit"),
    "verschuldung": ("schulden", "kredit", "verbindlichkeit"),
    "kredit": ("kredit", "schulden"),
    "personal": ("personal", "tarif", "besoldung", "stellen"),
    "kita": ("kindertages", "kita"),
    "kitas": ("kindertages", "kita"),
    "kindergarten": ("kindertages",),
}
KOMPOSITUM_ENDEN = ("kosten", "ausgaben", "aufwendungen", "aufwand", "einnahmen", "ertraege",
                    "erträge", "leistungen", "bereich", "bereichs")
ERKLAER_RE = re.compile(
    r"(?i)zur(?:ü|ue)ckzuf|urs(?:ä|ae)chlich|ursache|aufgrund|infolge|wegen|resultier|ergeben sich|"
    r"ergibt sich|ma(?:ß|ss)geblich|im wesentlichen|insbesondere|bedingt|im zusammenhang|"
    r"erh(?:ö|oe)h|gestiegen|steig|anstieg|r(?:ü|ue)ckgang|verringer|reduz|mehr(?:aufw|ertr|einz|ausz)|"
    r"minder(?:aufw|ertr|einz|ausz)|[+-]\s?\d[\d.,]*\s*T€")


def detect_gruende(text):
    return bool(GRUENDE_RE.search(text))


def _gruende_stichworte(query_text, extra=()):
    out = set()
    for w in list(tokens(query_text)) + [x for e in extra for x in tokens(e)]:
        w = _norm(w)
        if w in ("kita", "kitas"):
            out.update(GRUENDE_SYNONYME[w])
            continue
        if len(w) < 5 or w in FUELLWOERTER or w in GRUENDE_STOPP:
            continue
        for ende in KOMPOSITUM_ENDEN:
            e = _norm(ende)
            if w.endswith(e) and len(w) - len(e) >= 4:
                w = w[:-len(e)]
                break
        w = w[:max(5, len(w) - 3)] if len(w) > 7 else w
        out.add(w)
        for k, syn in GRUENDE_SYNONYME.items():
            if w.startswith(k[:5]):
                out.update(syn)
    return out


ABKUERZUNG_RE = re.compile(r"\b(i|H|v|u|a|z|B|d|h|lfd|Nr|Abs|bzw|ggf|ca|Kto|gem|lt|vgl|sog|bspw|inkl|"
                           r"zzgl|abzgl|Vj|Mio|Tsd|bzgl|ff|S|Ziff|max|min|rd|evtl|insg)\.\s")


def _saetze(text):
    """Saetze trennen, ohne an Abkuerzungen ("i. H. v.", "lfd. Nr.") zu schneiden."""
    geschuetzt = ABKUERZUNG_RE.sub(lambda m: m.group(1) + ".\u2060", text)
    geschuetzt = ABKUERZUNG_RE.sub(lambda m: m.group(1) + ".\u2060", geschuetzt)  # "i. H. v." ueberlappt
    return [s.replace("\u2060", " ").strip()
            for s in re.split(r"(?<=[.:;])\s+(?=[A-ZÄÖÜ–▪•])", geschuetzt) if s.strip()]


def _code_passt(code, produkte):
    for p in produkte:
        if p.startswith(code) or code.startswith(p) or (len(code) >= 4 and p[:4] == code[:4]):
            return True
    return False


def _satz_treffer(s, stichworte, produkte):
    n = _norm(s.lower())
    if any(w in n for w in stichworte):
        return True
    return bool(produkte) and any(_code_passt(c, produkte)
                                  for c in re.findall(r"Produkt(?:gruppe)?\s*(\d{3,6})", s))


def _erklaer_auszug(text, stichworte, produkte=(), max_len=900):
    """Kopfsatz (bis 'darunter') + die Saetze zum gefragten Thema (Stichwort oder Produkt)
    samt Folgesatz; ohne solche Treffer die erklaerenden Saetze. Tabellenzeilen fallen weg."""
    teile = _saetze(text)
    kopf = re.split(r",?\s*darunter( für)?:", teile[0])[0].strip()
    rest = []
    for s in teile[1:]:
        tabelle = len(re.findall(r"\b(?:Leistung|Produkt|Produktgruppe)\s+\d{3,6}\s*[-–]?\s*[A-ZÄÖÜ]", s)) >= 2
        if tabelle and not re.search(r"[+-]\s?\d[\d.,]*\s*T€", s):
            continue
        rest.append(s)
    hits = [i for i, s in enumerate(rest) if _satz_treffer(s, stichworte, produkte)]
    if hits:
        # Folgesatz nur, wenn der Treffersatz eine Aufzaehlung einleitet ("...zurueckzufuehren:")
        nimm = sorted({j for i in hits for j in (i, i + 1)
                       if j < len(rest) and (j == i or rest[i].endswith(":"))})
    else:
        nimm = [i for i, s in enumerate(rest) if ERKLAER_RE.search(s)]
    out = [kopf] if len(kopf) <= 220 and (not hits or _satz_treffer(kopf, stichworte, produkte)
                                          or ERKLAER_RE.search(kopf)) else []
    for i in nimm:
        out.append(rest[i])
        if sum(len(x) for x in out) > max_len:
            break
    auszug = " ".join(out)
    if len(auszug) > max_len + 150:
        auszug = auszug[:max_len].rsplit(" ", 1)[0] + " …"
    return auszug


def query_gruende(con, query_text, tp_nrs, bereiche, konto, years):
    try:
        rows = con.execute("SELECT hh_jahr, seite, kapitel, text, produkte, konten "
                           "FROM vorbericht_abschnitte").fetchall()
    except sqlite3.OperationalError:
        return None
    produkte, labels = set(), []
    if bereiche:  # Aufgabenbereich ist genauer als der ganze Teilplan ("Kita" -> nicht ganz TP 11)
        tp_nrs = []
    if tp_nrs:
        produkte |= {r[0] for r in con.execute(
            f"SELECT p.produkt_nummer FROM produkte p JOIN teilplaene t ON p.teilplan_id = t.id "
            f"WHERE t.nummer IN ({','.join('?' * len(tp_nrs))}) AND LENGTH(p.produkt_nummer) = 6", tp_nrs)}
        labels += [r[0] for r in con.execute(
            f"SELECT bezeichnung FROM teilplaene WHERE nummer IN ({','.join('?' * len(tp_nrs))})", tp_nrs)]
    for prefixe, bez in bereiche or []:
        for pre in prefixe:
            produkte |= {r[0] for r in con.execute(
                "SELECT produkt_nummer FROM produkte WHERE produkt_nummer LIKE ? AND LENGTH(produkt_nummer) = 6",
                (pre + "%",))}
        labels.append(bez)
    if konto:
        labels.append(konto[0])
    frage_worte = _gruende_stichworte(query_text)
    stichworte = frage_worte | _gruende_stichworte("", labels)
    produkte.discard("000000")
    ql = query_text.lower()
    will_aufwand = bool(re.search(r"kost|ausgab|aufwend|zahl", ql))
    will_ertrag = bool(re.search(r"einnahm|ertr|steuer|zuweis", ql))
    def satz_wert(s):
        """Treffer eines Satzes: Frage-Woerter 3, Woerter der Bereichsbezeichnung 1,
        passende Produktnummer 3, erklaerender Satz 1."""
        n = _norm(s.lower())
        w = sum(3 if x in frage_worte else 1 for x in stichworte if x in n)
        if produkte:
            codes_s = {c for c in re.findall(r"Produkt(?:gruppe)?\s*(\d{3,6})", s) if _code_passt(c, produkte)}
            w += min(2 * len(codes_s), 6)
        return w + (1 if w and ERKLAER_RE.search(s) else 0)

    treffer = []
    for hh, seite, kapitel, text, prod, kont in rows:
        n = _norm(text.lower())
        if not any(w in n for w in stichworte) and not (
                produkte and any(_code_passt(c, produkte) for c in (prod or "").split(",") if c)):
            continue
        kap = _norm((kapitel or "").lower())
        if will_aufwand and not will_ertrag and "ertr" in kap and "aufwend" not in kap:
            continue  # Frage nach Kosten: Erlaeuterungen zu Ertraegen passen nicht
        # Der treffendste Satz entscheidet (lange Sammelabschnitte gewinnen sonst immer)
        werte = sorted((satz_wert(s) for s in _saetze(text)), reverse=True) + [0, 0]
        score = werte[0] + werte[1] / 2
        if any(w in kap for w in stichworte):
            score += 2
        if will_aufwand and not will_ertrag and "aufwend" in kap:
            score += 2
        if will_ertrag and "ertr" in kap:
            score += 2
        if years:
            score += 2 if min(years) <= hh <= max(years) + 2 else 0
        score += {2026: 2, 2025: 1}.get(hh, 0)
        if not ERKLAER_RE.search(text):
            score -= 3
        treffer.append((score, hh, seite, kapitel, text))
    treffer.sort(key=lambda x: (-x[0], -x[1], x[2]))
    beste, gesehen = [], set()
    schwelle = max(4, 0.7 * treffer[0][0]) if treffer else 4
    for sc, hh, seite, kapitel, text in treffer:
        if sc < schwelle or (hh, seite) in gesehen:
            continue
        auszug = _erklaer_auszug(text, stichworte, produkte)
        if len(auszug) < 80:
            continue
        gesehen.add((hh, seite))
        beste.append({"hh_jahr": hh, "seite": seite, "kapitel": kapitel, "auszug": auszug, "score": sc})
        if len(beste) == 3:
            break
    beste.sort(key=lambda a: (-a["hh_jahr"], a["seite"]))
    return {"stichworte": sorted(stichworte), "abschnitte": beste}


def format_gruende(data, query_text):
    lines = [f"Anfrage: {query_text}", ""]
    if not data or not data["abschnitte"]:
        lines += ["In den Vorberichten der Haushaltspläne 2023–2026 habe ich dazu keine Begründung gefunden.",
                  "Die Stadtverwaltung (Kämmerei) kann die Gründe erläutern."]
        return "\n".join(lines)
    lines += ["Begründungen der Stadtverwaltung aus den Vorberichten der Haushaltspläne",
              "(Wortlaut, gekürzt; T€ = Tausend Euro):", ""]
    for i, a in enumerate(data["abschnitte"], 1):
        kap = f" – Kapitel {a['kapitel']}" if a["kapitel"] else ""
        lines.append(f"  [{i}] Haushaltsplan {a['hh_jahr']}, Vorbericht S. {a['seite']}{kap}")
        lines.append(f"      „{a['auszug']}“")
        lines.append("")
    lines.append("  Das sind die Begründungen der Stadtverwaltung im jeweiligen Haushaltsplan, keine eigene "
                 "Bewertung. Die Haushaltspläne stehen auf suhl.eu (Finanzen).")
    return "\n".join(lines)


def _ergebnis(typ, text, data=None):
    if isinstance(data, dict):
        sc = data.get("scope") or (data.get("a") or {}).get("scope")
        wts = {data.get("wert_typ"), (data.get("a") or {}).get("wert_typ"), (data.get("b") or {}).get("wert_typ")}
        wts |= {p.get("plan_typ") for p in data.get("punkte", []) if p.get("basis") == "Finanzplanung"}
        if sc and sc.get("kind") != "gesamt" and "FINANZPLANUNG" in wts:
            text += "\n" + FP_WARNUNG
    r = {"type": typ, "text": text}
    if data is not None:
        r["data"] = data
    return r, None


def _dispatch(query_text, json_mode, con):
    t = query_text.lower().strip()

    # Hilfe — nur als eigenstaendige Anfrage ("Hilfen zur Erziehung" ist KEINE Hilfe-Anfrage)
    if tokens(t) in (["hilfe"], ["help"]) or any(w in t for w in (
            "was kannst du", "was kann der skill", "was kann ich fragen", "welche fragen")):
        return _ergebnis("hilfe", format_hilfe(query_text))

    # Fragen zum Dashboard selbst ("Wo finde ich die Schulden im Dashboard?", seit 2026-12-04)
    if detect_dashboard_frage(query_text):
        text, ziel = format_dashboard(query_text)
        return _ergebnis("dashboard", text, {"ziel": ziel})

    # Verfuegbare Jahre
    if any(w in t for w in ("verfuegbar", "verfügbar", "welche jahre", "welche daten", "datenstand")):
        return _ergebnis("jahre", format_verfuegbare_jahre(con, query_text))

    # Andere Kommunen / Land / Bund: keine Daten, keine Suhl-Zahlen unterschieben
    toks_q = tokens(t)
    fremd = [o for o in FREMDE_ORTE if o in toks_q]
    if fremd:
        return _ergebnis("fremde_kommune", (
            f"Anfrage: {query_text}\n\n"
            f"Ich habe ausschließlich Haushaltsdaten der Stadt Suhl. Zu {fremd[0].capitalize()} liegen mir "
            "keine Daten vor. Gern beantworte ich die Frage für Suhl, z. B. „Was kostet die Feuerwehr 2026?“."))

    years = detect_years(query_text)
    tp_nrs = detect_teilplaene(query_text)
    topn = detect_topn(query_text)
    zr = detect_zeitreihe(query_text)
    is_comparison = detect_comparison(query_text) and zr is None
    sk_code = detect_sk(query_text)
    kk = detect_kk(query_text)
    default_year = get_default_year(con)

    # Fragen nach Gruenden: Erlaeuterungen aus den Vorberichten (vor allen Zahlen-Zweigen)
    if detect_gruende(query_text):
        data = query_gruende(con, query_text, tp_nrs, detect_bereich(query_text),
                             detect_konto(query_text), years)
        if data is not None and data["abschnitte"]:
            return _ergebnis("gruende", format_gruende(data, query_text), data)

    def keine_daten():
        """Ergebnis fuer explizit genannte Jahre ohne Haushaltsdaten (sonst None)."""
        if zr is not None or not years:
            return None
        verf = set(get_available_years(con))
        fehlend = [y for y in years if y not in verf]
        if not fehlend:
            return None
        return _ergebnis("keine_daten", (
            f"Anfrage: {query_text}\n\n"
            f"Für {', '.join(map(str, fehlend))} liegen keine Haushaltsdaten vor. "
            f"Verfügbar sind: {datenstand_text(con)}. "
            "Spätere Jahre kommen erst mit einem neuen Haushaltsplan hinzu."))

    # HSK — Haushaltssicherungskonzept
    if detect_hsk(query_text) and has_hsk_tables(con):
        t_lower = query_text.lower()

        # Sub-Intent: Massnahmen-Liste vs. Gesamtübersicht
        list_words = ("massnahme", "maßnahme", "zeig", "liste", "welche",
                      "aufzählung", "aufzaehlung")
        is_list = tp_nrs or any(w in t_lower for w in list_words)

        if is_list:
            status_filter = None
            if "aktiv" in t_lower:
                status_filter = "aktiv"
            elif "entfallen" in t_lower:
                status_filter = "entfallen"
            elif "erledigt" in t_lower:
                status_filter = "erledigt"

            kat_filter = None
            if "personal" in t_lower:
                kat_filter = "PERSONAL"
            elif any(w in t_lower for w in ("ertrag", "einnahme", "steuer")):
                kat_filter = "ERTRAG"
            elif any(w in t_lower for w in ("aufwand", "ausgabe", "kosten")):
                kat_filter = "AUFWAND"

            massnahmen = query_hsk_massnahmen(con, None, tp_nrs or None, kat_filter, status_filter)
            text = format_hsk_massnahmen(massnahmen, query_text, tp_nrs or None, status_filter, kat_filter)
        else:
            data = query_hsk_uebersicht(con)
            text = format_hsk_uebersicht(data, query_text)

        return _ergebnis("hsk", text)

    # Kuerzungs-/Sparfragen: Uebersicht der freiwilligen Leistungen mit Hinweis auf die
    # Verantwortung des Stadtrats (Entscheidung Tobias 2026-12-02), kein Ranking.
    if KUERZUNG_RE.search(t) and not detect_stellenplan(query_text):
        nd = keine_daten()
        if nd:
            return nd
        k_year = years[0] if years else default_year
        data = query_steuerung(con, "FREIWILLIG", k_year)
        data["gesamt_aufwand"] = query_jahressumme(con, k_year, data["wert_typ"])["kontenklassen"][5]["summe"]
        return _ergebnis("kuerzungsfrage", format_kuerzungsfrage(data, query_text), data)

    # Stellenplan (Headcount) — VOR Jahresvergleich, damit "Stellenplan 2024 vs 2025"
    # nicht in den allgemeinen Finanz-Vergleich fällt
    if detect_stellenplan(query_text) and has_stellenplan_tables(con):
        if (is_comparison or zr is not None) and len(years) >= 2:
            ya, yb = years[0], years[-1]
            data_a = query_stellenplan(con, ya, "PLAN_ANSATZ", tp_nrs or None)
            data_b = query_stellenplan(con, yb, "PLAN_ANSATZ", tp_nrs or None)
            text = format_stellenplan_vergleich(data_a, data_b, query_text)
            return _ergebnis("stellenplan_vergleich", text, {"a": data_a, "b": data_b})
        sp_year = years[0] if years else 2025
        sp_wt = "IST" if wants_ist(query_text) and sp_year == 2024 else "PLAN_ANSATZ"
        data = query_stellenplan(con, sp_year, sp_wt, tp_nrs or None)
        if data["gesamt"] == 0:
            avail = get_stellenplan_years(con)
            text = (f"Fuer {sp_year} ({sp_wt}) liegen keine Stellenplan-Daten vor.\n"
                    f"Verfuegbare Jahre im Stellenplan: {', '.join(str(y) for y in avail)}")
            return _ergebnis("stellenplan_leer", text)
        return _ergebnis("stellenplan", format_stellenplan(data, query_text), data)

    # Personalausgaben (Personalkosten in €) — eigener Branch VOR dem generischen
    # Teilplan-Fallback. TP-Erkennung auf bereinigtem Text, da "personal" sonst als
    # Teilstring von "personalausgaben" faelschlich TP03 triggert.
    if detect_personalausgaben(query_text):
        t_clean = t
        for kw in PERSONALAUSGABEN_KEYWORDS:
            t_clean = t_clean.replace(kw, " ")
        pa_tp_nrs = detect_teilplaene(t_clean) or None

        if zr is not None:
            jahre = zeitreihe_jahre(con, zr, years, default_year)
            reihe = []
            for y in jahre:
                wt = "IST_ERGEBNIS" if "IST_ERGEBNIS" in get_wert_typen(con, y) else get_plan_typ(con, y)
                d = query_personalausgaben(con, y, wert_typ=wt, tp_nrs=pa_tp_nrs)
                reihe.append({"jahr": y, "wert_typ": wt, "gesamt": d["gesamt"],
                              "quote": d["personalquote_pct"]})
            lines = [f"Anfrage: {query_text}", "",
                     "Personalaufwand Stadt Suhl — Entwicklung"
                     + (f" (Teilplan {'/'.join(pa_tp_nrs)})" if pa_tp_nrs else ""), _hr(), "",
                     f"  {'Jahr':<6} {'Personalaufwand':>18} {'Personalquote':>14}   Grundlage", f"  {'─'*56}"]
            for r in reihe:
                lines.append(f"  {r['jahr']:<6} {fmt_eur(r['gesamt']):>18} {fmt_pct(r['quote']):>14}   {_wt_label(r['wert_typ'])}")
            return _ergebnis("personalausgaben_zeitreihe", "\n".join(lines), reihe)
        nd = keine_daten()
        if nd:
            return nd
        if is_comparison and len(years) >= 2:
            ya, yb = years[0], years[-1]
            wt_a, wt_b = basis_wert_typ(con, ya, query_text), basis_wert_typ(con, yb, query_text)
            data_a = query_personalausgaben(con, ya, wert_typ=wt_a, tp_nrs=pa_tp_nrs)
            data_b = query_personalausgaben(con, yb, wert_typ=wt_b, tp_nrs=pa_tp_nrs)
            text = format_personalausgaben_vergleich(data_a, data_b, query_text) + _ist_plan_hinweis(wt_a, wt_b)
            return _ergebnis("personalausgaben_vergleich", text, {"a": data_a, "b": data_b})
        pa_year = years[0] if years else default_year
        data = query_personalausgaben(con, pa_year, wert_typ=basis_wert_typ(con, pa_year, query_text),
                                      tp_nrs=pa_tp_nrs)
        return _ergebnis("personalausgaben", format_personalausgaben(data, query_text), data)

    # Beteiligungen (staedtische Gesellschaften)
    bet_match, bet_kuerzel = detect_beteiligungen(query_text, con)
    if bet_match and has_beteiligungen_tables(con):
        bet_year = years[0] if (years and not bet_kuerzel) else None
        data = query_beteiligungen(con, bet_year, bet_kuerzel)
        verfuegbar = [r[0] for r in con.execute(
            "SELECT DISTINCT jahr FROM beteiligungen_kennzahlen ORDER BY jahr")]
        data["gefragte_jahre"] = sorted(set(years)) if years else []
        data["verfuegbare_jahre"] = verfuegbar
        # Jahr ohne Kennzahlen (z. B. "2020 bis 2024"): neuesten Stand je Firma zeigen
        # und die vorhandenen Jahre nennen, statt nur "Keine Daten gefunden"
        if data["mode"] == "uebersicht" and bet_year and not data["firmen"]:
            ersatz = query_beteiligungen(con, None, None)
            ersatz.update(gefragte_jahre=data["gefragte_jahre"], verfuegbare_jahre=verfuegbar,
                          jahr_ohne_daten=bet_year)
            data = ersatz
        return _ergebnis("beteiligungen", format_beteiligungen(data, query_text), data)

    # Kreditaufnahme / Tilgung (Finanzierungstaetigkeit, seit 2026-12-04) - vor Schulden
    if detect_finanzierung(query_text):
        fin = query_finanzierung(con)
        if fin:
            return _ergebnis("finanzierung", format_finanzierung(fin, query_text, years, query_schulden(con)),
                             {"zeilen": fin, "gefragte_jahre": years or []})

    # Schulden (vor Bilanz: "Verbindlichkeiten" bleibt Bilanz, "Schulden" hierher)
    if detect_schulden(query_text):
        rows = query_schulden(con)
        if rows:
            fin = query_finanzierung(con)
            if years:
                passend = [r for r in rows if years[0] <= r["jahr"] <= max(years[-1], years[0])]
                # Jahr ausserhalb der Schuldenuebersicht (z. B. 2027), aber im Finanzplan: Kredite/Tilgung zeigen
                if not passend and any(min(years) <= r["jahr"] <= max(years) for r in fin):
                    return _ergebnis("finanzierung", format_finanzierung(fin, query_text, years, rows),
                                     {"zeilen": fin, "gefragte_jahre": years})
                rows = passend or rows
            return _ergebnis("schulden", format_schulden(rows, query_text, fin), rows)

    # Bilanz / Rueckstellungen
    bilanz_match, bilanz_suchbegriff = detect_bilanz(query_text)
    if bilanz_match and has_bilanz_tables(con):
        bil_year = years[0] if years else None
        data = query_bilanz_position(con, bilanz_suchbegriff, bil_year)
        return _ergebnis("bilanz", format_bilanz_position(data, query_text), data)

    # Massnahmen mit Bindestrich-Namen ("Aue-Schule", "Leonhard-Frank-Strasse") direkt im
    # Investitionsplan suchen, bevor ein Teilplan-Stichwort ("schule") greift.
    namen = re.findall(r"[A-Za-zÄÖÜäöüß]+(?:-[A-Za-zÄÖÜäöüß]+)+", query_text)
    if namen:
        inv = query_investitionen(con, [n.lower() for n in namen], None)
        if inv and inv["massnahmen"]:
            return _ergebnis("investitionen", format_investitionen(inv, query_text), inv)

    # Investitionen (Investitionsplan) — per Stichwort oder Massnahmen-Name
    unbekannt = unbekannte_begriffe(query_text)
    such = [w for w in unbekannt if not any(w.startswith(kw) for kw in INVESTITION_KEYWORDS)]
    if detect_investition(query_text):
        inv_jahr = years[0] if len(years) == 1 else None
        data = query_investitionen(con, such or None, tp_nrs or None, jahr=inv_jahr)
        if data is not None:
            if such and not data["massnahmen"]:
                data = query_investitionen(con, None, tp_nrs or None, jahr=inv_jahr)  # Suchwort unpassend -> Liste
            return _ergebnis("investitionen", format_investitionen(data, query_text), data)

    # ── Scope bestimmen: Produktbereich > Konto > Teilplan > Gesamt ──────────
    bereiche = detect_bereich(query_text)
    konto = detect_konto(query_text)
    if bereiche:
        prefixe = tuple(p for pre, _ in bereiche for p in pre)
        scope = {"kind": "bereich", "prefixe": prefixe, "label": " + ".join(b for _, b in bereiche)}
    elif konto:
        scope = {"kind": "konto", "like": konto[1], "label": konto[0]}
    elif tp_nrs:
        names = [r[0] for r in con.execute(
            f"SELECT bezeichnung FROM teilplaene WHERE nummer IN ({','.join('?' * len(tp_nrs))}) ORDER BY nummer",
            tp_nrs)]
        scope = {"kind": "tp", "tp_nrs": tp_nrs, "label": " / ".join(names)}
    else:
        scope = {"kind": "gesamt"}

    nd = keine_daten()
    if nd:
        return nd

    # Produktnamen (seit 2026-12-02 in der DB): "Ortsteilverwaltung", "Weihnachtsmarkt",
    # "Waffenmuseum". Greift auch, wenn nur ein Teilplan-Stichwort erkannt wurde ("verwaltung"
    # in "Ortsteilverwaltung"), aber nicht, wenn das Wort selbst das Teilplan-Stichwort ist
    # ("Schulen" bleibt Teilplan 10).
    explizit_tp = re.search(r"\b(?:tp|teilplan)\s*0?\d", t)
    if not sk_code and not topn and (scope["kind"] == "gesamt" or (scope["kind"] == "tp" and not explizit_tp)):
        tp_namen = [_norm(r[0]) for r in con.execute("SELECT bezeichnung FROM teilplaene")]
        prod_such = [w for w in unbekannt
                     if not any(w.startswith(kw) and len(w) - len(kw) <= 2 for kw in TEILPLAN_KEYWORDS)
                     and not any(_norm(w) in n for n in tp_namen)]  # "Verwaltungsfuehrung" = TP 01
        treffer, gewicht = suche_produkte(con, prod_such) if prod_such else ([], 0)
        if treffer and scope["kind"] == "gesamt":
            # Investitionsmassnahme mit staerkerem Namenstreffer geht vor
            # ("Ottilienbad im Betrieb": Ottilienbad schlaegt Eigen*betrieb*-KDS)
            inv = query_investitionen(con, unbekannt, None)
            if inv and inv["massnahmen"] and inv["massnahmen"][0]["treffer"] > gewicht:
                return _ergebnis("investitionen", format_investitionen(inv, query_text), inv)
        if treffer:
            label = treffer[0][1] if len(treffer) == 1 else "Produkte zu " + ", ".join(f"„{w}“" for w in prod_such)
            scope = {"kind": "produkt", "prefixe": tuple(nr for nr, _ in treffer), "label": label}

    # Kein erkannter Bereich, aber unbekannte Inhaltswoerter -> erst Investitions-
    # Massnahmen und Kontonamen durchsuchen, sonst ehrlich "nicht gefunden".
    if scope["kind"] == "gesamt" and not sk_code and not topn and unbekannt:
        for wort in unbekannt:
            if wort in ERKLAERUNGEN:
                return _ergebnis("erklaerung", f"Anfrage: {query_text}\n\n{ERKLAERUNGEN[wort]}")
        inv = query_investitionen(con, unbekannt, None)
        if inv and inv["massnahmen"]:
            return _ergebnis("investitionen", format_investitionen(inv, query_text), inv)
        for wort in unbekannt:
            if len(wort) < 6:
                continue
            probe = {"kind": "konto", "like": f"%{wort}%", "label": wort}
            d = query_scope(con, probe, default_year)
            if d["gruppen"] and len(d["gruppen"]) <= 40:
                scope = probe
                break
        else:
            return _ergebnis("unbekannt", format_unbekannt(unbekannt, query_text), {"begriffe": unbekannt})

    # Steuerungskategorie ueber mehrere Jahre ("Entwicklung der freiwilligen Leistungen",
    # "freiwillige Leistungen 2023 vs 2026") -> Scope ueber alle Produkte der Kategorie
    if sk_code and scope["kind"] == "gesamt" and (zr is not None or (is_comparison and len(years) >= 2)):
        scope = {"kind": "sk", "code": sk_code, "label": SK_LABELS[sk_code]}

    # Zeitreihe
    if zr is not None:
        jahre = zeitreihe_jahre(con, zr, years, default_year)
        data = query_zeitreihe(con, scope, jahre)
        return _ergebnis("zeitreihe", format_zeitreihe(data, query_text), data)

    # Jahresvergleich — abgeschlossene Jahre mit Ist-Ergebnis, sonst Planwert
    if is_comparison and len(years) >= 2:
        ya, yb = years[0], years[-1]
        wt_a, wt_b = basis_wert_typ(con, ya, query_text), basis_wert_typ(con, yb, query_text)
        if scope["kind"] == "gesamt":
            data = {"year_a": ya, "year_b": yb,
                    "a": query_jahressumme(con, ya, wt_a), "b": query_jahressumme(con, yb, wt_b)}
            return _ergebnis("vergleich", format_vergleich_gesamt(data, query_text)
                             + _ist_plan_hinweis(wt_a, wt_b), data)
        data = {"year_a": ya, "year_b": yb,
                "a": query_scope(con, scope, ya, wt_a), "b": query_scope(con, scope, yb, wt_b)}
        return _ergebnis("vergleich", format_vergleich_scope(data, query_text)
                         + _ist_plan_hinweis(wt_a, wt_b), data)

    year = years[0] if years else default_year
    ist_wt = "IST_ERGEBNIS" if wants_ist(query_text) and ist_verfuegbar(con, year) else None
    # Einzelabfragen fuer Bereiche/Konten/Teilplaene: abgeschlossene Jahre als Ist-Ergebnis
    # (mit Planansatz zum Vergleich), solange nicht ausdruecklich der Plan gefragt ist.
    scope_wt = basis_wert_typ(con, year, query_text)

    def scope_daten():
        d = query_scope(con, scope, year, scope_wt)
        if scope_wt == "IST_ERGEBNIS":
            d["plan_vergleich"] = query_scope(con, scope, year)
        return d

    # Steuerungskategorie
    if sk_code:
        data = query_steuerung(con, sk_code, year, ist_wt)
        return _ergebnis("steuerung", format_steuerung(data, query_text), data)

    # Top-N
    if topn:
        data = query_topn(con, topn, year, kk if kk else 5, ist_wt)
        return _ergebnis("topn", format_topn(data, query_text), data)

    if scope["kind"] in ("bereich", "produkt"):
        data = scope_daten()
        return _ergebnis(scope["kind"], format_bereich(data, query_text), data)
    if scope["kind"] == "konto":
        data = scope_daten()
        return _ergebnis("konto", format_konto(data, query_text), data)
    if scope["kind"] == "tp":
        data = scope_daten()
        return _ergebnis("teilplan", format_teilplan(data, query_text), data)

    # Gesamthaushalt: Satzungswert (Plan) bleibt Hauptangabe; bei abgeschlossenen Jahren
    # zusaetzlich das Ist-Ergebnis. Ausdruecklich "Ist" -> Ist als Hauptangabe.
    data = query_jahressumme(con, year, ist_wt)
    if ist_wt is None and scope_wt == "IST_ERGEBNIS":
        data["ist"] = query_jahressumme(con, year, "IST_ERGEBNIS")
    return _ergebnis("jahressumme", format_jahressumme(data, query_text), data)


def dispatch(query_text, json_mode, con):
    """Antwort plus Wegweiser ins Dashboard (siehe dashboard_weg)."""
    result, err = _dispatch(query_text, json_mode, con)
    if (result and not err and detect_gruende(query_text)
            and result.get("type") not in ("gruende", "unbekannt", "fremde_kommune", "hilfe", "keine_daten",
                                           "dashboard")):
        result["text"] = result["text"].rstrip() + (
            "\n\n  Eine Begründung dazu steht nicht in den Vorberichten der Haushaltspläne 2023–2026"
            + (" (siehe aber die Erläuterung der Maßnahme oben)." if result.get("type") == "investitionen"
               else ". Die Stadtverwaltung (Kämmerei) kann die Gründe erläutern."))
    if result and not err:
        try:
            weg = dashboard_weg(con, result.get("type") or "", result.get("data"))
        except Exception:  # Wegweiser darf die Antwort nie verhindern
            weg = None
        if weg:
            result["text"] = result["text"].rstrip() + "\n\n  " + weg
            result["dashboard_weg"] = weg
    return result, err


def _ist_plan_hinweis(wt_a, wt_b):
    if "IST_ERGEBNIS" in (wt_a, wt_b) and wt_a != wt_b:
        return ("\n\nHinweis: Für abgeschlossene Jahre wird das Ist-Ergebnis verglichen, für laufende "
                "und künftige Jahre der Planansatz.")
    return ""


# ── Einstiegspunkt ────────────────────────────────────────────────────────────

def main():
    args = sys.argv[1:]
    if not args:
        print(format_hilfe("(kein Argument)"))
        sys.exit(0)

    json_mode = "--json" in args
    args = [a for a in args if a != "--json"]

    if not args:
        print(format_hilfe("--json (kein Query)"))
        sys.exit(0)

    query_text = " ".join(args)

    con = get_con()
    try:
        result, err = dispatch(query_text, json_mode, con)
        if err:
            print(f"FEHLER: {err}", file=sys.stderr)
            sys.exit(1)

        if json_mode:
            out = {"query": query_text, "type": result["type"]}
            if "data" in result:
                out["data"] = result["data"]
            print(json.dumps(out, ensure_ascii=False, indent=2))
        else:
            print(result["text"])
    finally:
        con.close()


if __name__ == "__main__":
    main()
