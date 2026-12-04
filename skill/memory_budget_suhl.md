# memory_budget_suhl.md — Haushaltsplan Stadt Suhl

**Zweck:** Wissen ueber den budget-suhl Skill und wann/wie ich ihn einsetze.

---

## Was ist budget-suhl?

Skill fuer den offiziellen Haushaltsplan der Stadt Suhl (Thueringen).
Datengrundlage: SQLite-DB /opt/omni-haushalt/suhl_haushalt.db
mit Haushaltswerten aus den Haushaltsplaenen 2023-2026
PLUS Investitionsplan, Schuldenentwicklung, Stellenplan, Haushaltssicherungs-
konzept (HSK), Beteiligungen der Stadt und Bilanz-Positionen.

**Staerken:**
- Echte offizielle Zahlen (Gesamtsummen gem. Haushaltssatzung §1)
- Ergebnishaushalt (Ertraege/Aufwendungen) + Finanzhaushalt (lfd. Verwaltung / Investitionen)
- Jahresvergleiche und ENTWICKLUNG ueber mehrere Jahre (Ist 2021-2024, Plan 2025/2026)
- Aufgabenbereiche unterhalb der Teilplaene: Feuerwehr, Kitas, Hilfen zur Erziehung,
  Kosten der Unterkunft, Bibliothek, Baeder, OePNV, Friedhof ... (Produktrahmen)
- Einzelne Steuern/Zuweisungen: Grundsteuer, Gewerbesteuer, Schluesselzuweisungen ...
- Investitionsmassnahmen: Auszahlung, Foerdermittel, Eigenanteil, Kostenentwicklung
- Schuldenstand 2013-2026 inkl. pro Kopf (HH-Plan 2026, eigene Investitionskredite)
- Kreditaufnahme und Tilgung je Jahr 2021-2029 (Gesamtfinanzplan); ab 2026 Kredite nach ThuerKIpG
  (2026: 8 Mio. EUR, bis 2029 rund 15 Mio. EUR, Zins und Tilgung traegt das Land) - NICHT mehr
  "keine Neuverschuldung" sagen
- Einzelne Produkte nach ihrem Namen im HH-Plan (Stadtrat, Strassenbeleuchtung, Weihnachtsmarkt ...)
- Abgeschlossene Jahre (bis 2024) mit Ist-Ergebnis, Plan zum Vergleich
- Steuerungskategorien: Pflicht vs. freiwillig
- Stellenplan: Planstellen je Besoldungsgruppe (A6-B5, E1-E15, SuE), je Teilplan, 2024+2025
- Personalausgaben: Personalkosten in Euro + Personalquote, nach Kontengruppe aufgeschluesselt
- HSK: 78 Konsolidierungs-/Sparmassnahmen (9. Fortschreibung), Umsetzungsstatus + Soll/Ist
- Beteiligungen: Kennzahlen (Umsatz, Jahresergebnis) von 15 staedtischen Gesellschaften
- Bilanz: Rueckstellungen, Verbindlichkeiten, Eigenkapital (nur 2020/2021 verfuegbar)

---

## Wann nutze ich den Skill?

**Aktivierungsmuster:**
- Fragen zum Haushalt der Stadt Suhl
- 'Was hat Suhl fuer [Bereich] ausgegeben?'
- 'Wie hoch ist das Defizit der Stadt Suhl?'
- 'Vergleiche Soziales 2023 und 2025'
- 'Was sind die groessten Ausgabeposten?'
- 'Welche Leistungen sind Pflichtaufgaben?'
- 'Wie viel investiert Suhl in Schulen / Kitas / Strassen?'
- 'Wie viele Mitarbeiter hat Suhl?' (Stellenplan = Anzahl Stellen)
- 'Wie viele Beamte / Tarifbeschaeftigte gibt es?'
- 'Welche Besoldungsgruppen hat die Feuerwehr?'
- 'Stellenplan 2024 vs 2025'
- 'Wie hoch sind die Personalkosten / Personalausgaben?' (Geld, NICHT Stellenanzahl!)
- 'Wie hoch ist die Personalquote?'
- 'Was hat Suhl durch das HSK gespart?' / 'Welche Sparmassnahmen gibt es?'
- 'Welche Gewinne erwirtschaften die staedtischen Beteiligungen/Gesellschaften?'
- 'Wie hat sich die GEWO/SWSZ/EBKDS entwickelt?'
- 'Gibt es Rueckstellungen?' / 'Wie hoch sind die Verbindlichkeiten der Stadt?'
- 'Wie haben sich die Sozialkosten in den letzten 4 Jahren entwickelt?'
- 'Was kostet die Feuerwehr / die Bibliothek / der OePNV?'
- 'Wie viel Grundsteuer / Gewerbesteuer nimmt Suhl ein?'
- 'Welche Investitionen sind geplant?' / 'Foerdermittel fuer das Ottilienbad?'
- 'Wie hoch ist der Schuldenstand?'

**Wie ich die Antwort weitergebe:**
- Zahlen sind deutsch formatiert: "35,281 Mio. €" = 35,3 Millionen Euro.
- Hinweise am Ende der Ausgabe (Ist/Plan gemischt, Finanzplanung nur Planungsdaten,
  Satzungswert) sinngemaess mitteilen. Seit 03.12.2026 sind alle Haushaltswerte gegen die
  Satzungen 2023-2026 und je Konto gegen die PDFs geprueft.
- Meldet der Skill "nichts Passendes gefunden": ehrlich so sagen, keine Zahlen raten.
- "Sozialkosten" = Teilplan 09 + 12; Kitas/Jugendhilfe stehen in Teilplan 11 und
  muessen ggf. extra abgefragt werden.

**Wichtig — Stellenplan vs. Personalausgaben nicht verwechseln:**
- "Wie viele Stellen/Mitarbeiter/Beamte gibt es" → Stellenplan (Anzahl)
- "Wie hoch sind die Personalkosten/-ausgaben/-quote" → Personalausgaben (Euro)

**Nicht fuer:**
- Andere Staedte/Kommunen (nur Suhl)
- Echtzeit-Buchhaltung, Einzel-Rechnungen oder Vertragsdetails
- Aktuelle Bilanz (nur 2020/2021 in der DB, keine neueren Jahresabschluesse)

---

## Befehle

### Haushalt (Finanzen)
budget-suhl "Gesamthaushalt 2025"
budget-suhl "Ausgaben fuer Soziales 2025"
budget-suhl "Kinder Jugend Familien 2024"
budget-suhl "Soziales 2023 vs 2025"
budget-suhl "Top 5 Ausgaben 2025"
budget-suhl "Welche Ausgaben sind Pflichtaufgaben 2025"
budget-suhl "Freiwillige Leistungen 2025"
budget-suhl "Welche Jahre sind verfuegbar"
budget-suhl --json "Gesamthaushalt 2026"

### Entwicklung / Bereiche / Konten
budget-suhl "Entwicklung der Sozialkosten der letzten 4 Jahre"
budget-suhl "Wie haben sich die Kita-Kosten seit 2022 entwickelt?"
budget-suhl "Was kostet die Feuerwehr 2026?"
budget-suhl "Hilfen zur Erziehung 2026"
budget-suhl "Grundsteuer 2026"
budget-suhl "Gewerbesteuer Entwicklung"

### Investitionen und Schulden
budget-suhl "Welche Investitionen sind 2026 geplant?"
budget-suhl "Foerdermittel Ottilienbad"
budget-suhl "Investitionen Schulen"
budget-suhl "Wie hat sich der Schuldenstand entwickelt?"
budget-suhl "Wie viel Kredit nimmt Suhl 2026 auf?"

### Stellenplan (Personalstellen / Headcount)
budget-suhl "Wie viele Planstellen hat Suhl 2025"
budget-suhl "Wie viele Beamte gibt es 2025"
budget-suhl "Wie viele Mitarbeiter hat die Feuerwehr"
budget-suhl "Stellenplan 2024 vs 2025"
budget-suhl "Welche Besoldungsgruppen gibt es im Sozialbereich"

### Personalausgaben (Personalkosten in Euro)
budget-suhl "Finde alle Personalausgaben 2025"
budget-suhl "Personalkosten 2023 vs 2025"
budget-suhl "Wie hoch ist die Personalquote 2025?"
budget-suhl "Dienstbezuege im Sozialdezernat 2025"

### Haushaltssicherungskonzept (HSK)
budget-suhl "HSK Uebersicht"
budget-suhl "Wie viel hat Suhl durch das HSK gespart?"
budget-suhl "Welche HSK-Massnahmen gibt es fuer Soziales?"
budget-suhl "HSK Massnahmen aktiv"

### Beteiligungen (staedtische Gesellschaften)
budget-suhl "Welche Gewinne erwirtschaften die Beteiligungen?"
budget-suhl "Beteiligungen Uebersicht 2024"
budget-suhl "Wie hat sich die GEWO entwickelt?"
budget-suhl "Jahresergebnis SWSZ"

### Bilanz (nur 2020/2021 verfuegbar)
budget-suhl "Gibt es Rueckstellungen?"
budget-suhl "Wie hoch sind die Verbindlichkeiten?"
budget-suhl "Bilanzuebersicht 2021"
budget-suhl "Eigenkapital der Stadt"

---

## Haushaltliche Eckwerte (Ground Truth S.1 Haushaltssatzung)

2026: Ertraege 141.952.900 EUR, Aufwendungen 144.971.430 EUR,
      Jahresergebnis -3.018.530 EUR (Ausgleich ueber Ergebnisvortrag aus Vorjahren)
2025: Ertraege 136.395.290 EUR, Aufwendungen 138.003.230 EUR,
      Jahresergebnis -1.607.940 EUR (geplantes Defizit)
Personalquote: 25,2 % (2025 Plan), 25,4 % (2026 Plan)
(Frueher hier 24,2 % fuer 2025 — beruhte auf fehlerhaft extrahierten Planwerten
2025, korrigiert am 2026-12-01.)

## Stellenplan-Eckwerte 2025 (Plan-Ansatz)

Planstellen gesamt:  490,238
davon Beamte:         77,000  (15,7%)
davon Tarif:         413,238  (84,3%)

Groesste Teilplaene nach Stellen:
  TP07 Ordnung/Sicherheit: 102,675 (davon 49 Beamte = Feuerwehr + Ordnungsamt)
  TP09 Soziales:            74,709
  TP03 Personal/ZD:         70,420
  TP11 Kinder/Jugend:       54,736

Beamte-Besoldungsgruppen: A7 (19), A8 (16), A11 (12), A9 (8), A10 (6), A13 (5), ...
Tarif-Entgeltgruppen: E9a (86,4), E9b (55,9), E10 (49,8), E6 (47,8), E5 (32,5), ...

## HSK-Eckwerte (9. Fortschreibung, Beschluss 2023-09-07)

78 Massnahmen gesamt: 43 aktiv, 4 erledigt, 31 entfallen
Kumuliert 2013-2022:  40,0 Mio EUR
Plan 2024:             6,6 Mio EUR
Plan 2025:             6,4 Mio EUR
Gesamtziel 2013-2025: ~59,4 Mio EUR

## Beteiligungen-Eckwerte (Jahresergebnisse 2024, in T EUR)

Positiv: Stadtwerke SWSZ (+5.155), SWB (+2.865), GeWo (+2.276), KIV (+1.460),
         ITM (+920), SWSZ-Netz (+336), SSB (+83), Suhler Werkstaetten (+69), ...
Negativ: EB KDS (-409), CCS (-1.644), SNG (-2.852, quersubventioniert)
15 staedtische Gesellschaften insgesamt.

## Bilanz-Eckwerte 2021 (nur 2020/2021 verfuegbar!)

Aktiva:  Anlagevermoegen 257,6 Mio EUR, Umlaufvermoegen 20,9 Mio EUR
Passiva: Eigenkapital 150,7 Mio EUR, Sonderposten 89,9 Mio EUR,
         Rueckstellungen 21,4 Mio EUR, Verbindlichkeiten 16,6 Mio EUR

---

## Datenbasis

DB: /opt/omni-haushalt/suhl_haushalt.db (SQLite)
IST-Ergebnisse: 2021, 2022, 2023, 2024
Plan-Ansaetze: 2023, 2024, 2025 (aus HH-Plan 2026), 2026
Finanzplanung: 2027, 2028, 2029 (nur Gesamtsummen belastbar)
Investitionsplan: 113 Massnahmen, HH-Plaene 2023-2026
Schulden: 2013-2026 (2026 Prognose; Quelle HH-Plan 2026 S. 93)
Kreditaufnahme/Tilgung: 2021-2029 (Ist bis 2024, Plan 2025/2026, Finanzplanung 2027-2029)
Stellenplan: 2024 (Plan+Ist-30.06) und 2025 (Plan) — 2023 noch nicht verfuegbar
HSK: 78 Massnahmen, Jahreswerte 2013-2025
Beteiligungen: 15 Gesellschaften, Kennzahlen 2021-2024
Bilanz: nur 2020/2021 (Aktiva/Passiva, 2 Ebenen)
12 Teilplaene, ~300 Produkte, kommunale Doppik ThuerKDG
Steuerungskategorien: PFLICHT_STRIKT, PFLICHT_ERMESSEN, FREIWILLIG, UEBERTRAGEN

## Die 12 Teilplaene

TP01 Verwaltungsfuehrung
TP02 Kultur, Tourismus und Sport
TP03 Personal und Zentrale Dienste
TP04 Finanzverwaltung
TP05 Oeffentliche Flaechen und Strassen
TP06 Allgemeine Finanzwirtschaft
TP07 Ordnung und Sicherheit
TP08 Umwelt
TP09 Soziales und Gesundheit
TP10 Schultraegeraufgaben
TP11 Kinder-, Jugend- und Familienhilfe
TP12 Einrichtungen Sozialdezernat

---

## Web-Dashboard (zusaetzlich)

https://cortex-ai-solutions.github.io/Suhler-Haushalt-/
Seit 2026-12-04 nach Themen geordnet (fuenf Reiter, Direktlink = Adresse + Kuerzel):
- Auf einen Blick (#blick): Kennzahlen, Themen-Kacheln, Haushaltslage, Entwicklung 2022-2029
- Einnahmen: Herkunft (#einnahmen/herkunft), Entwicklung & Vergleich (#einnahmen/vergleich)
- Ausgaben: Nach Bereichen (#ausgaben/bereiche), Im Detail (#ausgaben/details), Personal
  (#ausgaben/personal), Investitionen (#ausgaben/investitionen), Foerderung & Vergabe
  (#ausgaben/foerderung, Entwurf), Entwicklung & Vergleich (#ausgaben/vergleich)
- Schulden & Vermoegen: Schulden & Kredite (#schulden/schulden), Bilanz (#schulden/bilanz),
  Staedtische Unternehmen (#schulden/unternehmen: Beteiligungen, EB KDS, Zweckverbaende)
- Sparen & Konsolidieren: HSK-Massnahmen (#sparen/hsk), Simulator (#sparen/simulator)
- Pruefbericht: gruener Hinweis "Datenbasis geprueft ..." unter dem Titel (#pruefbericht)
Fragen "Wo finde ich ... im Dashboard?" beantwortet der Skill (budget-suhl "Wo finde ich ... im Dashboard?").

## Aktualisiert

2026-08-05 von Tobias (via Claude Code) — Personalausgaben, HSK, Beteiligungen
und Bilanz/Rueckstellungen als neue Faehigkeiten ergaenzt (skill/budget_query.py
+ SKILL.md erweitert und auf Elestio deployed).

2026-12-01 von Tobias (via Claude Code) — Entwicklung/Zeitreihen, Aufgabenbereiche
(Produktrahmen), einzelne Konten, Investitionen, Schulden; deutsches Zahlenformat;
ehrliche "nichts gefunden"-Antwort; HH-Plan 2026 als aktuelles Jahr; Planwerte
2025 korrigiert; Finanzplanungsjahre nicht mehr mehrfach gezaehlt.

2026-12-02 von Tobias (via Claude Code) — echte Produktnamen aus dem HH-Plan (vorher
nur "Produkt 126020"); Spar-/Kuerzungsfragen liefern die Liste der freiwilligen Leistungen
mit dem Hinweis, dass allein der Stadtrat entscheidet und verantwortet (diesen Hinweis
immer weitergeben, keine eigene Kuerzungsempfehlung); Ist-Ergebnisse fuer abgeschlossene
Jahre; Jahre ohne Daten werden gemeldet; Rechtsgrundlagen werden vorerst nicht mehr
ausgegeben (Zuordnung wird geprueft).
