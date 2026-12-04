---
name: budget-suhl
description: "Haushalt und Finanzen der Stadt Suhl (2021-2029): Ausgaben, Einnahmen, Jahresergebnis, Teilplaene, Jahresvergleiche, Entwicklung/Zeitreihen ueber mehrere Jahre ('letzte 4 Jahre', 'seit 2022'), einzelne Aufgabenbereiche (Feuerwehr, Kitas, Jugendhilfe, Hilfen zur Erziehung, Sozialhilfe, Kosten der Unterkunft, Asyl, Schulen, Bibliothek, Museum, Musikschule, VHS, Baeder, Sport, Tourismus, OePNV, Friedhof, Strassenreinigung, Gruenanlagen, Abfall), einzelne Steuern und Zuweisungen (Grundsteuer, Gewerbesteuer, Einkommensteuer-Anteil, Schluesselzuweisungen, Hundesteuer), einzelne Produkte nach ihrem Namen im Haushaltsplan (z. B. Stadtrat, Strassenbeleuchtung, Ortsteilverwaltung, Weihnachtsmarkt, Waffenmuseum, Eingliederungshilfe), Investitionsmassnahmen mit Foerdermitteln und Eigenanteil (z. B. Ottilienbad, Aue-Schule, Bruecken), Schuldenstand/Verschuldung pro Kopf, Kreditaufnahme/Neuverschuldung und Tilgung je Jahr (ThuerKIpG-Kredite ab 2026), Top-Ausgaben, Pflicht- vs. freiwillige Leistungen (auch deren Entwicklung ueber mehrere Jahre), Fragen wo die Stadt sparen oder kuerzen koennte (Uebersicht der freiwilligen Leistungen mit Hinweis auf die Verantwortung des Stadtrats), Ist-Ergebnisse abgeschlossener Jahre, Gruende und Begruendungen fuer Veraenderungen ("Warum steigen die Sozialkosten?", aus den Vorberichten der Haushaltsplaene). Ausserdem: Stellenplan/Personalstellen, Personalausgaben/Personalquote, Haushaltssicherungskonzept HSK, Beteiligungen der Stadt (Stadtwerke, GeWo, EBKDS, SNG, CCS ...), Bilanz 2020/2021, Wegweiser durch das Haushalts-Dashboard ('Wo finde ich ... im Dashboard?', Aufbau, Direktlinks). Verwende diesen Skill bei jeder Frage zu Haushalt, Finanzen, Kosten eines Bereichs, Steuern, Investitionen, Foerdermitteln, Schulden, Personal, HSK, Beteiligungen oder Bilanz der Stadt Suhl."
metadata: { "openclaw": { "emoji": "🏛️" } }
---

# budget-suhl — Haushaltsplan Stadt Suhl

Offizielle Haushaltsdaten der Stadt Suhl auf Basis der Haushaltsplaene 2023-2026.
Kommunale Doppik (ThuerKDG): Ergebnishaushalt (Ertraege/Aufwendungen) +
Finanzhaushalt (lfd. Verwaltungstaetigkeit und Investitionstaetigkeit).

Die Ausgabe ist fertig formatiert (deutsche Zahlen, "35,281 Mio. €" = 35,3 Millionen).
Hinweise und Warnungen am Ende der Ausgabe (Ist/Plan gemischt, Finanzplanung
nur Planungsdaten, Satzungswert) bitte sinngemaess an den Nutzer weitergeben.
Die letzte Zeile "Im Dashboard: ..." beschreibt, wo die Zahl im oeffentlichen Dashboard
(https://cortex-ai-solutions.github.io/Suhler-Haushalt-/) zu finden ist, mit Direktlink: mitgeben.
Wenn die Ausgabe "nichts Passendes gefunden" meldet: das ehrlich so sagen,
keine Zahlen aus anderen Quellen ergaenzen.

## Befehle

### Gesamthaushalt
```bash
budget-suhl "Gesamthaushalt 2026"
budget-suhl "Jahresergebnis 2025"
budget-suhl "Haushalt 2024 vs 2026"
budget-suhl "Haushalt 2028"            # Finanzplanung (mittelfristige Vorschau)
```

### Teilplaene
```bash
budget-suhl "Was kostet Soziales 2026?"
budget-suhl "Kultur und Sport 2024"
budget-suhl "Soziales 2022 vs 2026"
```

### Entwicklung ueber mehrere Jahre (Zeitreihe: Ist-Ergebnisse + Planwerte)
```bash
budget-suhl "Entwicklung der Sozialkosten der letzten 4 Jahre"
budget-suhl "Wie haben sich die Kita-Kosten seit 2022 entwickelt?"
budget-suhl "Gewerbesteuer Entwicklung"
budget-suhl "Entwicklung Haushalt seit 2021"
budget-suhl "Entwicklung der Personalkosten"
```

### Aufgabenbereiche (Produktbereiche nach kommunalem Produktrahmen)
```bash
budget-suhl "Was kostet die Feuerwehr 2026?"
budget-suhl "Ausgaben Kitas 2025"
budget-suhl "Hilfen zur Erziehung 2026"
budget-suhl "Kosten der Unterkunft 2024 vs 2026"
budget-suhl "Bibliothek 2026"
budget-suhl "OePNV Entwicklung"
budget-suhl "Was kostet die Feuerwehr 2024?"   # abgeschlossenes Jahr: Ist-Ergebnis + Plan zum Vergleich
budget-suhl "Feuerwehr Plan 2024"             # ausdruecklich der Planansatz
```

### Einzelne Produkte (Namen aus dem Haushaltsplan)
```bash
budget-suhl "Kosten Stadtrat 2026"
budget-suhl "Strassenbeleuchtung 2026"
budget-suhl "Ortsteilverwaltung"
budget-suhl "Was kostet der Weihnachtsmarkt?"
```

### Einzelne Konten (Steuern, Zuweisungen, Zinsen, Energie)
```bash
budget-suhl "Grundsteuer 2026"
budget-suhl "Schluesselzuweisungen 2026"
budget-suhl "Gewerbesteuer 2024 vs 2026"
```

### Investitionen (Investitionsplan: Auszahlung, Foerdermittel, Eigenanteil, Kostenentwicklung)
```bash
budget-suhl "Welche Investitionen sind 2026 geplant?"
budget-suhl "Investitionen 2023"
budget-suhl "Wie hoch sind die Foerdermittel fuer das Ottilienbad?"
budget-suhl "Was kostet die Bruecke ueber die Hasel?"
budget-suhl "Investitionen Schulen"
```

### Schulden
```bash
budget-suhl "Wie hat sich der Schuldenstand entwickelt?"
budget-suhl "Verschuldung pro Kopf 2024"
budget-suhl "Wie viel Kredit nimmt Suhl 2026 auf?"
budget-suhl "Tilgung 2025"
```
Kreditaufnahme/Tilgung kommen aus dem Gesamtfinanzplan (Finanzierungstaetigkeit). Die Kredite ab 2026
(8 Mio. EUR 2026, bis 2029 zusammen rund 15 Mio. EUR) sind ThuerKIpG-Kredite: Zins und Tilgung traegt
das Land, sie zaehlen nicht zum Schuldenstand der eigenen Investitionskredite. Nie "keine
Neuverschuldung" behaupten, ohne diese Kredite zu nennen.
```bash
```

### Top-N / Steuerungskategorien
```bash
budget-suhl "Top 5 Ausgaben 2026"
budget-suhl "Welche Ausgaben sind Pflichtaufgaben 2026"
budget-suhl "Freiwillige Leistungen 2026"
budget-suhl "Entwicklung der freiwilligen Leistungen 2023 bis 2026"
budget-suhl "Freiwillige Leistungen 2023 vs 2026"
```

### Spar-/Kuerzungsfragen
```bash
budget-suhl "Wo kann die Stadt sparen?"
budget-suhl "Welche Massnahmen sollte die Stadt kuerzen?"
```
Antwort = Uebersicht der freiwilligen Leistungen, nach Teilplan gruppiert. Den Hinweis
"Ob und wo gekuerzt wird, entscheidet allein der Stadtrat; keine Empfehlung" IMMER
mit weitergeben, keine eigene Rangfolge oder Kuerzungsempfehlung daraus ableiten.

### Gruende / Begruendungen (Vorberichte der Haushaltsplaene 2023-2026)
```bash
budget-suhl "Warum steigen die Sozialkosten?"
budget-suhl "Was sind die Gruende fuer den Anstieg der Kita-Kosten?"
budget-suhl "Warum ist die Grundsteuer gestiegen?"
```
Antwort = Auszuege aus den Erlaeuterungen der Stadtverwaltung im Vorbericht, mit
Haushaltsplan-Jahr und Seite. Als Begruendung der Stadtverwaltung wiedergeben (nicht als
eigene Bewertung), Quelle (HH-Plan, Seite) nennen. Fragen nach Gruenden immer mit
"Warum ..." an den Skill stellen; ohne Treffer sagt die Ausgabe das ausdruecklich.

### Stellenplan (Personalstellen / Headcount — NICHT Personalkosten)
```bash
budget-suhl "Wie viele Planstellen hat Suhl 2025?"
budget-suhl "Stellenplan 2024 vs 2025"
budget-suhl "Wie viele Stellen hat TP 07?"
```

### Personalausgaben (Personalkosten in Euro — NICHT Stellenanzahl)
```bash
budget-suhl "Personalkosten 2023 vs 2025"
budget-suhl "Wie hoch ist die Personalquote 2026?"
budget-suhl "Entwicklung der Personalkosten"
```

### Haushaltssicherungskonzept (HSK)
```bash
budget-suhl "HSK Uebersicht"
budget-suhl "Welche HSK-Massnahmen gibt es fuer Soziales?"
```

### Beteiligungen (staedtische Gesellschaften)
```bash
budget-suhl "Welche Gewinne erwirtschaften die Beteiligungen?"
budget-suhl "Wie hat sich die GEWO entwickelt?"
budget-suhl "SWSZ Netz Jahresergebnis"
budget-suhl "Kostenentwicklung der SNG 2020 bis 2024"
```

### Bilanz (nur 2020/2021)
```bash
budget-suhl "Gibt es Rueckstellungen?"
budget-suhl "Bilanzuebersicht 2021"
```

### Dashboard-Wegweiser (wo steht was im Dashboard?)
```bash
budget-suhl "Wie ist das Dashboard aufgebaut?"
budget-suhl "Wo finde ich im Dashboard die Schulden?"
budget-suhl "Wo sehe ich im Dashboard die Stadtwerke?"
```
Seit 2026-12-04 ist das Dashboard nach Themen geordnet: Auf einen Blick, Einnahmen, Ausgaben,
Schulden & Vermoegen, Sparen & Konsolidieren (mit Unterreitern). Reiter und Direktlinks immer aus
der Ausgabe uebernehmen, nicht aus dem Gedaechtnis beschreiben.

### Sonstiges
```bash
budget-suhl "hilfe"
budget-suhl "Welche Jahre sind verfuegbar"
budget-suhl --json "Gesamthaushalt 2026"
```

## Haushaltliche Eckwerte (Ground Truth § 1 Haushaltssatzung)
- 2026: Ertraege 141.952.900 EUR, Aufwendungen 144.971.430 EUR, Jahresergebnis -3.018.530 EUR
- 2025: Ertraege 136.395.290 EUR, Aufwendungen 138.003.230 EUR, Jahresergebnis -1.607.940 EUR
- Personalquote 2026 (Plan): 25,4 % der Aufwendungen

## Datenbasis und Grenzen
- Datenbank: /opt/omni-haushalt/suhl_haushalt.db (SQLite)
- Ist-Ergebnisse 2021-2024, Planansaetze 2023-2026, Finanzplanung 2027-2029
- Alle Werte sind gegen die Haushaltssatzungen 2023-2026 geprueft (Ertraege, Aufwendungen,
  ordentliche Ein-/Auszahlungen, Investitionen: exakt) und je Konto mit dem PDF abgeglichen
  (Pruefung 2026-12-03); Finanzplanungsjahre sind auch auf Produktebene belastbar
- Investitionsplan: 115 Massnahmen aus den HH-Plaenen 2023-2026; das Jahr in der Frage waehlt
  den Investitionsplan dieses Jahres ("Investitionen 2023")
- Stellenplan 2024/2025, HSK (9. Fortschreibung), Beteiligungen 2021-2024, Bilanz 2020/2021
- Abgeschlossene Jahre (Ist vorhanden): Bereiche/Teilplaene/Konten/Vergleiche zeigen das
  Ist-Ergebnis, der Gesamthaushalt zeigt Satzungswert (Plan) plus Ist-Ergebnis
- Jahre ohne Daten (z. B. 2030) werden ehrlich gemeldet, nicht mit 0 beantwortet
- Nur Daten der Stadt Suhl (Fragen zu anderen Kommunen werden abgelehnt)

## Pflege-Hinweis
Diese Datei ist im Projekt-Repo unter `skill/SKILL.md` versioniert und wird per
`scp` auf den Server gespiegelt (siehe CLAUDE.md, Server-Update-Prozedur). Das
`description`-Feld im Frontmatter entscheidet, ob Orsi diesen Skill ueberhaupt
fuer eine Nutzerfrage in Betracht zieht — bei jeder Erweiterung von
`budget_query.py` um neue Fragetypen muss diese Datei mit aktualisiert und
neu hochgeladen werden, sonst "kennt" Orsi die neue Faehigkeit nicht.
Zuletzt aktualisiert: 2026-12-04 (Dashboard nach Themen geordnet: neue Wege mit Direktlinks,
Fragetyp "dashboard"; davor 2026-12-04 Kreditaufnahme/Tilgung). 2026-12-02: echte Produktnamen, Spar-/Kuerzungsfragen mit
Stadtrat-Hinweis, Ist-Ergebnisse fuer abgeschlossene Jahre, Jahre ohne Daten,
Routing-Korrekturen; Regressionstest tests/testlauf_abfrage.py).
