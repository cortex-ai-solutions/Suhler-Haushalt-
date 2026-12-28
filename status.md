# Projektstatus: Haushaltsplan Stadt Suhl — Dashboard
<!-- Cortex AI Dashboard Scanner v1 — wird automatisch durch den Sync-Button eingelesen -->

## Meta
id: haushalt-suhl
status: dev
lastUpdate: 2026-12-28
monthlyRevenue: 0
monthlyRunningCost: 0

## Nächste Aktionen
- [ ] Haushaltsbot wieder aufschalten, sobald reer den Chatbase-Agenten nicht mehr braucht: Rückweg in sechs Schritten in `chatbase/sicherung_20261226/README.md` (lokal); danach `patch_chat_pause.py an` und pushen
- [ ] Chat-Auswertung: Die reer-Testgespräche ab 26.12. hängen noch am Haushalts-Einsatz. Einsatz umwidmen und die 24 Gespräche umhängen (Rückfrage Tobias)
- [x] **Chat im Dashboard pausiert (2026-12-28):** Der Chatbase-Agent dient seit dem 26.12. vorübergehend reer. Der Knopf „Fragen zum Haushalt“ ist ausgeblendet, Chatbase wird nicht geladen (`patch_chat_pause.py aus`, Schalter `HC_PAUSE`, mit `an` umkehrbar, getestet). Der Stand des Haushaltsbots ist vollständig gesichert (26.12.); Prüfskript `chatbase/haushaltsbot_pruefen.py` zeigt, ob der Agent wieder dem Haushalts-Stand entspricht
- [x] Orsi-Skill `budget_query.py` repariert und erweitert (2026-12-01, deployed am selben Tag): Zeitreihen („Entwicklung der letzten 4 Jahre“), Aufgabenbereiche nach Produktrahmen (Feuerwehr, Kitas, HzE, KdU, Bibliothek, ÖPNV …), einzelne Konten (Grundsteuer, Gewerbesteuer, Schlüsselzuweisungen …), Investitionsmaßnahmen (Förderung/Eigenanteil/Kostenentwicklung), Schuldenstand; deutsches Zahlenformat (vorher „35.281 Mio. €“); ehrliches „nichts gefunden“ statt stillem Gesamtüberblick; HH-Plan 2026 als Ground Truth. Bugfixes: Finanzplanungsjahre wurden über mehrere HH-Pläne aufsummiert (2027 ≈ dreifach); Finanzhaushalt je Teilplan war falsch beschriftet (nur Investitionskonten); Fehlrouting „Suhler …“/„städtische …“ → Beteiligungen, „darstellen“ → Stellenplan, „Hilfen zur Erziehung“ → Hilfe-Seite
- [x] Skill + SKILL.md + Orsi-Memory + aktuelle DB auf Elestio deployed, Orsi neu gestartet (2026-12-01)
- [x] **Root Cause KK5-Abweichung 2025 gefunden und im Dashboard behoben (2026-12-01, Commit 12e770f):** Die ETL des HH-Plans 2025 (`pipeline.py`) hat in der Plan-Spalte auf Produktebene vertauschte Werte (z. B. 365500: 12,37 Mio. € statt 0,2 Mio. €). Der Ansatz 2025 aus dem HH-Plan 2026 (`ANSATZ_VORJAHR`) trifft die Satzung (KK4 exakt, KK5 −8.970 €). Skill und Dashboard (`generate_json.py`, `PLAN_QUELLE`) nutzen ihn (Personalquote 2025 jetzt 25,2 % statt 24,2 %)
- [x] **ETL-Spaltenfehler behoben (2026-12-03, committet, gepusht und auf Elestio deployed):** Die Beträge im PDF stehen rechtsbündig, die Pipelines ordneten sie aber über die linke Kante einer festen Spaltengrenze zu. Lange Zahlen rutschten so ein Jahr nach links und überschrieben den richtigen Wert (365500: Finanzplanung 2026 = 10,3 Mio. € landete als Plan 2025). Betroffen v. a. HH-Pläne 2023 und 2025, dazu Ist-Spalten (Beschreibungstext wie „19 %“ als Betrag) und das jeweils letzte Finanzplanungsjahr (fehlte fast ganz). Neu: `etl_spalten.py` (rechte Kante, Versatz je Seite), eingebaut per `patch_etl_spalten.py` in alle vier Pipelines; TP-Chunks aller Jahrgänge und Gesamtfinanzplan 2023/2025/2026 neu eingelesen. Ergebnis: KK4/KK5-Planansatz trifft die Satzung in allen vier Jahrgängen exakt (HH24 KK5 −90 €); „Ansatz Vorjahr“ im Folgeplan stimmt mit dem Planansatz des Vorjahres überein (Abweichung vorher 7,9/19,4/32,1 Mio. €, jetzt 0–100 €). Sicherung der alten DB: `backups/suhl_haushalt_2025.vor-spaltenfix-20261203.db`
- [x] **Gründliche Datenprüfung (2026-12-03):** Unabhängiger Text-Parser (ohne Koordinaten) gegen die DB: rund 130.000 Werte identisch, 0 Abweichungen. Alle Satzungs-Eckwerte 2023–2026 exakt (Erträge, Aufwendungen, ordentliche Ein-/Auszahlungen, Investitionen), „Ansatz Vorjahr“ = Vorjahresplan auf allen 18.478 Positionen. Dabei behoben: HH23 ohne investive Produktkonten (68/69/78/79, `pipeline_2023.py` verwarf alle KK6/7); Gesamtfinanzplan HH24 mit altem Spaltenfehler und doppelten 79er-Konten (neu eingelesen, KK6/7 jetzt exakt); Tippfehler im HH-Plan 2024 („2221200.5633000“, 90 €); zwei unlesbare Zeilen HH25 als dokumentierter Nachtrag (6310019/6310219); Satzungs-Sollwert KK6/7 2025 war der Gesamtbetrag statt der ordentlichen Ein-/Auszahlungen (die „−1,38 Mio.“ waren kein Lesefehler); Investitionsplan: 5 fehlende Maßnahmen (2023: Kita-Ausstattung, Kita „Arche Noah“, Ausstattung TP 1–12, von-Kleist-Straße; 2025: Erlöserkirche), deren Werte bei der Vorgängermaßnahme landeten — jetzt alle vier Jahrgänge = Satzung; Stellenplan: 2 Beamtenstellen TP 10 → TP 11. Chatbot: „Investitionen 2023“ zeigte 2026; Planvergleich 2022 wiederholte das Ist; überholte Warnung „Finanzplanung unzuverlässig“ ersetzt. Dashboard-Zeitreihe ohne interne Leistungsverrechnung (passt jetzt zur Satzung). 93/93 Tests. Lücken in der Quelle selbst: Investitionsplan 2024 ohne Einzahlungszeile „Ausstattung Hort Schulen“ (2.000 €)
- [x] **Prüfbericht zur Datenbasis (2026-12-03):** Neuer Reiter „Datenqualität“ mit Hinweis im Kopf des Dashboards: Umfang je Haushaltsplan, 13 Prüfungen mit Methode und Ergebnis (Satzung, Jahrgangsabgleich, Vollständigkeit, zweites Leseverfahren, Gesamtfinanzplan = Summe Teilpläne, Kontobezeichnungen, Investitionsplan, Bilanz, HSK, Schulden, Dashboard, Stellenplan/Chatbot von Hand), Auffälligkeitssuche, Korrekturverlauf (jeder Fehler wird dokumentiert, Entscheidung Tobias) und Grenzen der Daten. `pruefung/pruefbericht.py` läuft am Ende von `generate_json.py`, `pruefung/zweitlesung.py` bei jedem neuen Haushaltsplan. Dabei gefunden: 24 Kontobezeichnungen mit Zahlenresten (behoben), rund 160 abgeschnittene Kontonamen und fehlende Finanzierungstätigkeit (offen)
- [x] **Beschriftung Zahlungssalden (2026-12-04):** Überblick „Saldo laufende Verwaltung“ (ordentliche Ein-/Auszahlungen laut Satzung), Zeitreihe „Finanzmittelsaldo inkl. Investitionen“ — vorher hießen beide „Finanzierungssaldo“ bei unterschiedlicher Rechnung (Eintrag im Korrekturverlauf)
- [x] **Dashboard nach Themen geordnet (2026-12-04):** Statt 11 Reitern fünf Themen für Nichtbuchhalter: Auf einen Blick (Kennzahlen, Themen-Kacheln mit Sprung ins Thema, Haushaltslage), Einnahmen, Ausgaben (Bereiche, Detail, Personal, Investitionen, Förderung & Vergabe, Vergleich), Schulden & Vermögen (Schulden & Kredite, Bilanz, Städtische Unternehmen), Sparen & Konsolidieren (HSK, Simulator). Prüfbericht nur noch über den Hinweis im Kopf und die Fußzeile. Nur verschoben, nichts neu berechnet (`patch_navigation_themen.py`); Direktlinks wie `#ausgaben/personal`, alte Kennungen werden weitergeleitet. Chatbot nennt die neuen Wege mit Direktlink und beantwortet „Wo finde ich … im Dashboard?“ (Tests DW01–DW13). Committet, gepusht und deployed, Chatbot live 103/103 (Commits 925f201, 0764628)
- [x] **Chatbase-Wissensquelle aktualisiert (2026-12-04):** Abschnitt „Aufbau des Dashboards“ ergänzt, Datei per Chatbase-API ersetzt und neu trainiert (Wissensbasis nimmt nur PDF/DOC/DOCX/TXT, deshalb die .txt-Fassung). Neue Instruktionen (Wegweiser + Warum-Zeile, 3.271 Zeichen) von Tobias eingefügt, live seit 04.12.2026 (Chat-Auswertung: v4); Chatbase nimmt also mehr als die bisher angenommenen 3.000 Zeichen an
- [x] **Finanzierungstätigkeit übernommen (2026-12-04):** Kreditaufnahme, Tilgung, Kassenkredite und durchlaufende Gelder aus dem Gesamtfinanzplan (69/79 außer 698/798 = interne Verrechnung) auf Produkt 000000, 984 Werte aus vier Plänen (`import_finanzierung.py`, Pipelines per `patch_pipelines_finanzierung.py`). Zweitlesung bestätigt alle Werte, Vorbericht 2026 S. 92 f. stimmt überein. Dashboard: Tabelle „Kreditaufnahme und Tilgung“ im Schulden-Abschnitt; Chatbot beantwortet Kreditfragen (Tests FZ01–FZ04). Dabei korrigiert: „Keine Neuverschuldung seit 2013“ stimmt seit dem HH-Plan 2026 nicht mehr (ThürKIpG-Kredite 8 Mio. € 2026, bis 2029 rund 15 Mio. €, Zins und Tilgung trägt das Land); Schuldenstand jetzt nach HH-Plan 2026 S. 93
- [x] **Abgeschnittene Kontobezeichnungen vervollständigt (2026-12-04):** 150 von 165 Namen aus allen Fundstellen desselben Kontos in den vier HH-Plänen ergänzt (`repair_konten_abgeschnitten.py`); 15 sind schon im PDF unvollständig gedruckt und im Prüfbericht gesondert ausgewiesen. Korrekturverlauf: keine offenen Befunde mehr
- [x] **Echte Produktnamen (2026-12-02):** Alle Produkte hießen in der DB nur „Produkt 126020“; `PRODUKT_NAMEN` in generate_json.py war teils falsch geraten. Neues `import_produktnamen.py` liest die Produktübersicht des HH-Plans 2026 (S. 13–19, Fallback 2025 und Produktseiten) und hat 273 Namen in die DB übernommen (5 Altprodukte ohne Quelle). Dashboard und Skill nutzen jetzt die DB-Namen
- [x] **Abfragedienst/Orsi-Skill getestet und korrigiert (2026-12-02, deployed):** Regressionstest `tests/testlauf_abfrage.py` mit 64 Fällen (lokal und `--live`), vorher 34/56, jetzt 64/64. Neu: Spar-/Kürzungsfragen liefern die Liste der freiwilligen Leistungen mit Hinweis, dass allein der Stadtrat entscheidet (Entscheidung Tobias); Ist-Ergebnisse für abgeschlossene Jahre (Plan zum Vergleich); Jahre ohne Daten werden gemeldet statt 0 €; Suche nach Produktnamen (Stadtrat, Straßenbeleuchtung, Ortsteilverwaltung …); Investitionsansatz 2023 aus HH-Plan 2024; Routing-Fehler (Top-N „größte“, Aue-Schule, Ottilienbad, Nahverkehrsgesellschaft, Eingliederungshilfe, andere Kommunen, Kreisumlage/Winterdienst als Erklärung)
- [ ] Rechtsgrundlagen je Produkt (`produkte.rechtsgrundlage`, 2026-05 ohne Produktnamen nach Nummernkreis zugeordnet) gegen die echten Namen prüfen; passen teils nicht (z. B. 363380 Heimerziehung mit „§ 33 Vollzeitpflege“). Bis dahin gibt der Skill sie nicht mehr aus; Dashboard (Simulator) zeigt sie noch
- [x] Offizielle Fassung HH-Plan 2026 (suhl.eu, Satzung veröffentlicht 30.09.2026) mit unserem PDF verglichen: alle 1.120 Seiten textgleich, kein Neu-Parsing nötig (2026-12-02)
- [x] Entscheidung öffentlicher Chat-Zugang: Chatbase-Agent mit Custom Action (nicht MCP: erst ab Basic-Plan, für ein einziges Werkzeug unnötig aufwendig) auf eigenen, schreibgeschützten Abfragedienst (`api/server.py`, gleicher Code und gleiche DB wie Orsi-Skill); Dienst gebaut und läuft (2026-12-01)
- [x] Chatbase-Bot „Haushalts-Agent“ eingerichtet (2026-12-02): Custom Action aktiv, Instruktionen auf < 3.000 Zeichen gekürzt (Chatbase-Limit), Bot-Testlauf über die Chatbase-API (20 Fragen) bestanden; dabei Fehler „Stadtverwaltung → nur TP 01“ im Skill gefunden und behoben
- [x] Chat-Widget im Dashboard (2026-12-02, `patch_chat_widget.py`): Zwei-Klick-Lösung, Chatbase-Skript lädt erst nach Klick auf „Chat starten“ mit Datenschutzhinweis (Chatbase, USA), Zustimmung in localStorage, widerrufbar
- [x] Chatbase-Einstellungen (2026-12-02): nur Domain `cortex-ai-solutions.github.io` erlaubt, Begrüßung und Fußtext auf Haushalt umgestellt (keine CDU-Reste mehr), live im Widget geprüft
- [x] Antworten mit Wegweiser ins Dashboard (2026-12-02): Zeile „Im Dashboard: …“ mit Tab, Jahr, Teilplan und Suchfeld; bei Ist-Werten der Hinweis, dass das Dashboard Planansätze zeigt. Zeitreihe „2023 bis 2026“ und Summe über die Jahre ergänzt (77/77 Tests lokal und live)
- [x] Warum-Fragen (2026-12-02): `import_vorbericht.py` übernimmt die Erläuterungen aus den Vorberichten der HH-Pläne 2023–2026 (341 Abschnitte, Tabelle `vorbericht_abschnitte`); der Skill zitiert passende Stellen mit Haushaltsplan und Seite („Warum steigen die Sozialkosten?“). 84/84 Tests lokal und live
- [x] Chatbase-Wissensbasis bereinigt (2026-12-02): alte CDU-Quellen des früheren Agenten gelöscht, nur noch die Hintergrunddatei zum Haushalt; Agent neu trainiert. Haushalts-Agent im Business-Dashboard (Agenten) eingetragen
- [x] Chat-Auswertung (2026-12-03): Gespräche des Haushalts-Agenten werden im Business-Dashboard archiviert und ausgewertet (Projektseite → Tab „Chatbot“: Instruktionsversionen, Fragearten, Antworten ohne Treffer, Werkzeug-Typen, Verbesserungsliste). Texte werden nach 12 Monaten gelöscht, Kennzahlen bleiben
- [x] Verbesserungsliste aus der Chat-Auswertung abgearbeitet (2026-12-03, deployed): SNG-Entwicklung (Kürzel schlägt Stichwort „Beteiligung“, Hinweis auf fehlende Jahre, EAV-Erklärung) und Entwicklung/Vergleich der freiwilligen Leistungen (neuer Scope Steuerungskategorie). 89/89 Tests lokal und live
- [ ] Datenschutzerklärung auf cortex-ai.de um Chatbase ergänzen (erwähnt es bisher nicht); dabei die lokale Archivierung der Chatverläufe (12 Monate) nennen
- [x] Chatbase: Temperatur auf 0 gesetzt (Tobias, 2026-12-04)
- [x] Chatbase-Credits (Entscheidung Tobias, 2026-12-04): kein eigenes Limit je Agent; der Haushalts-Agent nutzt den Rest des gemeinsamen Monatskontingents, der nach Union-Wissen übrig bleibt
- [x] Investitionsplan-Drilldown: 9. Tab "Investitionen" — Projekt-Ebene Eigenanteil vs.
      Fördermittel + Kostenentwicklungs-Ranking (Jahres-Prognose-Drift 2023–2026), auf
      Stadtrats-Anfrage. Committet + gepusht (445e070, 23525eb). Umfassender Validitäts-Pruflauf
      (2026-09-29): 2026-Zahlen zweifach kreuzvalidiert und exakt; 2023/2025 zeigen eine durch
      die PDF-Quelle selbst dokumentierte, unvollständige Kleinmaßnahmen-Erfassung (kein Bug) —
      Details in Projekt-Memory `project_investitionsplan_fund.md`.
- [x] Neuer Punkt „Förderung & Vergabe (Entwurf)“ (aus dem Förderlotsen, dort bisher Reiter „Stadt als Bauherr“): Förderstand je Investitionsnummer mit Beleg, Förder-Konfliktbericht B1–B8, TED-Vergaben, Vergabe-Lotse; als ungeprüfter Entwurf gekennzeichnet öffentlich (Freigabe Tobias 11.11.2026), zusammen mit Filter „Förderpotenzial“ im Reiter Investitionen. Daten wöchentlich per export_haushalt.py aus foerderprogramme-suhl (2026-11-11)
- [ ] Stellenplan 2023 ergänzen: HH-Plan 2024 ist auf suhl.eu verfügbar (Seite „Finanzen“, am 2026-12-02 heruntergeladen, noch nicht verarbeitet)
- [ ] HSK Stufe 3: Zielerreichungsquote implementieren (ab_haushaltsjahr als Baseline)
- [ ] 17 HSK-Maßnahmen ohne TP-Zuordnung manuell zuweisen (FALLBACK_TP_MAP)
- [x] ETL-Fix Kontobezeichnungen: 390 von 1.347 Konten korrigiert (dynamische Wortgrenze statt
      fixem x-Schwellwert, mehrzeiliger Umbruch, Umlaut-Normalisierung) — committet + live (2026-09-16)
- [x] HH-Plan 2026 als aktuelles Jahr im Dashboard (Root/Simulator/Zeitreihen) — live (2026-09-15)
- [x] pipeline_2026.py: HH-Plan 2026 ETL, 32.589 Zeilen, Ground Truth exakt (2026-09-15)
- [x] Treemap-Drilldown-Bug (zeigte falsches Jahresbudget) + Hover-Tooltip Kontobezeichnung (2026-09-15)
- [x] Orsi-Skill: Personalausgaben, Beteiligungen, Bilanz-Abfragen (detect_bilanz, query_bilanz) → auf Elestio deployed (2026-08-05)
- [x] skill/SKILL.md erstellt + versioniert (Skill-Discovery war unvollständig) + auf Elestio deployed (2026-08-05)
- [x] Orsi-Gateway auf Elestio neu gestartet, damit neuer Skill-Katalog geladen wird (2026-08-05)
- [x] memory_budget_suhl.md (Orsis eigenes Gedächtnis) um neue Fähigkeiten ergänzt + deployed (2026-08-05)
- [x] D) Personalquote: KPI-Chip + Zeitreihe 2021-2025 im Personal-Tab erledigt
- [x] ETL-Pipeline für 2023, 2024, 2025 abgeschlossen (89.808 Haushaltswerte)
- [x] Dashboard mit 8 Tabs live auf GitHub Pages
- [x] Stellenplan 2024 + 2025 in DB und Personal-Tab
- [x] HSK-Integration Stufe 1+2 (Tab + Soll/Ist-Abgleich)
- [x] Konsolidierungs-Simulator mit Drei-Zonen-Balken (Stufe A+B+C)
- [x] Orsi-Skill: Haushalt + Stellenplan-Abfragen funktionieren auf Elestio
- [x] Orsi-Skill HSK: detect_hsk(), query_hsk_massnahmen(), format_hsk() implementiert + Elestio
- [x] Evidenzbasis-Infothek: 4 Quellen mit pdfminer extrahiert + Detail-Toggle
- [x] FINANZPLANUNG-Bug behoben + Finanzplan-KPIs im Überblick-Tab
- [x] HSK-Tab-Sichtbarkeits-Bug + Personal-TP-Accordion + Mobile-Navigation
- [x] Vermögen-Tab (8. Tab): Bilanz 2020/2021 + EB KDS 2022-2024 mit Charts + Level-3-Detail
- [x] Beteiligungen-Subtab: 15 Gesellschaften, Sankey Finanzströme 2024, Kennzahlen-Tabelle, JÜ-Chart
- [x] A) Haushaltslage + C) Investitionen & Substanzerhalt im Zeitreihe-Tab (3 neue Charts)
- [x] B) Schuldenentwicklung 2013–2026: pipeline_schulden.py + Chart im Vermögen-Tab

## Nächste Feature-Iteration: "Was Stadträte wirklich brauchen"

### A) Haushaltslage im Zeitverlauf — ✅ ERLEDIGT
- Zeitreihe-Tab: KPI-Chips (Jahresergebnis, Finanzierungssaldo) + Gruppenbalken-Chart 2021–2025
- Daten aus DATA.zeitreihe (IST 2021–2023, Plan 2024/2025), kein neuer ETL

### B) Schulden und Eigenkapital — ✅ ERLEDIGT
- pipeline_schulden.py: schulden_entwicklung-Tabelle (14 Einträge 2013–2026, Quelle S.83)
- Vermögen-Tab Bilanz-Subtab: Schuldenentwicklung-Karte mit 3 KPI-Chips + Dual-Achsen-Chart
- Schlüsselbefund: Schuldenstand 2013=54.419 T€ → 2025=2.020 T€ (Plan), 56 €/EW, Keine Neuverschuldung seit 2013

### C) Investitionen und Substanzerhalt — ✅ ERLEDIGT
- Zeitreihe-Tab: Balkendiagramm AfA vs. Investitions-Auszahlungen + Investitionsquoten-Linie
- Schlüsselbefund: 2024 Investitionsquote=42% → Substanzverzehr (in Chart rot markiert)

### D) Personalquote — ERLEDIGT (2026-06-15)
- pers-kpi-quote KPI-Chip + Zeitreihe 2021-2025 im Personal-Tab
- Werte: 26,0 % (2021 IST) -> 24,2 % (2025 Plan); stabil 24-26 %

### Zweckverbände — ERLEDIGT (2026-06-15)
- pipeline_zweckverband.py: 13 Verbände in DB (6 Kategorien)
- patch_zweckverband_tab.py: 4. Subtab im Vermögen-Tab mit KPI-Chips + kategorisierter Tabelle

🟢 [Niedrig] ETL Kontobezeichnungen: 71 von 1.347 Konten bleiben abgeschnitten (kein besserer
   Kandidat in den 4 vorhandenen Jahrgängen/Chunks auffindbar) — akzeptiert, nicht weiter
   verfolgt. Separater, unabhängiger Altbefund (nicht behoben, nur dokumentiert): einzelne
   Fußnoten-/Erläuterungstexte matchen zufällig das Kontocode-Regex und erzeugen einen
   Phantom-Record mit unsinnigem Wert — aktuell folgenlos dank INSERT OR IGNORE + DB bereits
   korrekt befüllt, aber bei künftigem migration_status-Reset theoretisch riskant. Notiz fürs
   Backlog: KONTO_LINE_RE-Treffer zusätzlich plausibilisieren.
🟡 [Mittel] Stellenplan 2023: Benötigt HH-Plan 2024 PDF (Seiten 893–898)
🟡 [Mittel] HSK Zielerreichungsquote: ab_haushaltsjahr in DB ist NULL für alle 78 Maßnahmen
🟢 [Niedrig] 17 Maßnahmen ohne TP: FALLBACK_TP_MAP in pipeline_hsk.py ergänzen
🟢 [Niedrig] Orsi-Skill Bilanz-Abfragen: Datenbasis nur 2020/2021 (neuere Bilanz fehlt)
🟢 [Niedrig] Jahresabschluss 2022+ sobald verfügbar → pipeline_bilanz.py erweitern
🟢 [Niedrig] Orsi/Telegram: Health-Monitor stuft Verbindung nach 30 Min Inaktivität faelschlich als "stuck" ein und startet Kanal neu (kann Nachrichten verschlucken). Ursache identifiziert (gateway.channelHealthCheckMinutes, hartcodierte 30-Min-Schwelle), bewusst nicht geändert (2026-08-05) — einzige Abhilfe wäre Health-Monitor komplett zu deaktivieren (betrifft alle Kanäle)

## KPIs
Haushaltswerte: 123.753 (2023–2026, inkl. Finanzplanung bis 2029)
ETL-Jahrgänge: 2023, 2024, 2025, 2026
Dashboard: 5 Themen-Reiter, 14 Unterreiter (seit 2026-12-04; Direktlinks #reiter/unterreiter)
Chatbot-Regressionstest: 103/103 live (2026-12-04)
Investitionsplan 2026: 91,6 Mio € Gesamtvolumen, 60,2 Mio € Fördermittel akquiriert (65,7 % Förderquote),
   85 Maßnahmen (5 gesperrt, 22 neu), 113 distinkte Investitionsnummern über 4 Editionen 2023–2026
Aktuelles Haushaltsjahr im Dashboard: 2026 (Root/Simulator-Basis)
Jahresergebnis 2026 (Soll, Satzung §1): −3.018.530 € (Haushaltsausgleich dennoch erreicht:
   positiver Ergebnisvortrag 75.558 T€ aus Vorjahren)
Einzahlungen/Auszahlungen 2026 (ordentlich): 135,12 Mio € / 134,29 Mio € (Finanzierungssaldo +0,83 Mio €)
Schulden 2025 (Plan): 2.020 T€ = 56 €/EW; Schuldenabbau 2013→2025: −52.399 T€ (−96 %)
Personalquote 2026 Plan: ca. 25,4 % | IST 2024: siehe Personal-Tab (jetzt mit echten Ist-Werten bis 2024)
Zweckverbände: 13 (4 Wasser, 3 Gewässer, 1 Rettung, 1 Abfall, 2 Energie, 2 Sonstiges)
HSK-Maßnahmen: 78 (43 aktiv, 4 erledigt, 31 entfallen)
HSK-Kumuliert 2013–2022: 40,0 Mio €
Bilanzsumme 2021 (Stadt): 279.459 T€ = 279,5 Mio € (EK-Quote 53,9 %, VB 16,6 Mio €, Entwicklung seit 2013: +38.365 T€)
EB KDS Bilanzsumme 2024: 5,59 Mio € (EK 690 T€, Jahresverlust −409 T€, 110 MA)
Beteiligungen: 15 Gesellschaften (14 direkt/mittelbar + EB KDS); SWSZ-Umsatz 59 Mio € (2024); EAV-Kette → CCS 4.052 T€; SNG-Defizit 2.852 T€ quersubventioniert

## Notizen
Live unter https://cortex-ai-solutions.github.io/Suhler-Haushalt-/ — Dashboard seit 2026-12-04 nach fünf Themen geordnet (Auf einen Blick, Einnahmen, Ausgaben, Schulden & Vermögen, Sparen & Konsolidieren) mit Direktlinks und mobilem Menü; Chatbot nennt zu jeder Antwort den Weg im Dashboard. Seit 2026-09-15 auf HH-Plan 2026 als aktuellem Jahr. Orsi-Skill budget_query.py auf Elestio (Docker-Pfad: /app/skills/budget-skill/budget_query.py) unterstützt Haushalt + Stellenplan + HSK + Personalausgaben + Beteiligungen + Bilanz/Rückstellungen (deployed 2026-08-05, lokal committet 2026-09-15 auf master nachgezogen). Vermögen-Tab: Bilanz mit Level-3-Detail (160 Positionen: Sachanlagen 10 Kategorien, Finanzanlage 8, Forderungen 7, VB 11) + Bilanzentwicklung seit 2013. EB KDS Kennzahlen (2021–2024). Evidenzbasis-Infothek live: 4 Quellen. Kritische Constraints: CRLF in index.html, kein Unicode in JS-Strings, Monkey-Patching für Template-Literal-Sicherheit. Server: <server>, DB: /opt/omni-haushalt/suhl_haushalt.db

**Stand 2026-09-16:** HH-Plan 2026 vollständig ausgerollt und live (3 Commits: pipeline_2026.py,
Dashboard-Rollout, Drilldown/Tooltip-Fix). ETL-Qualitätsfix Kontobezeichnungen abgeschlossen:
`pipeline.py`/`_2023`/`_2024`/`_2026` korrigiert (dynamische Wortgrenze statt fixem
x-Schwellwert, mehrzeiliger Umbruch), neues `repair_konten_bezeichnungen.py` hat in zwei
Durchgängen 390 von 1.347 Kontobezeichnungen in der DB nachgebessert (2. Durchgang war nötig,
weil eine Umlaut-Encoding-Diskrepanz den ursprünglichen Auslöser-Fall Konto 5415100 beim
ersten Mal noch übersprungen hatte — jetzt korrekt). Ground Truth (KK4-7) für alle 4 Jahre
unverändert exakt, `haushaltswerte` nicht berührt. Committet und gepusht.
(wartet auf Freigabe). Unterwegs ein unabhängiger, harmloser Altbefund entdeckt und
dokumentiert (Phantom-Records durch Fußnotentext, s. Offene Punkte) — nicht behoben, da
außerhalb des heutigen Scopes und aktuell folgenlos für die Live-DB.

**Stand 2026-09-29: Investitionsplan-Drilldown (9. Tab "Investitionen") gebaut, getestet,
validiert, live.** Stadtrat wünschte Möglichkeit, in städtische Investitionsleistungen "einzutauchen"
(Eigenanteil vs. akquirierte Fördermittel) sowie Kostenüberziehungs-Monitoring. Fund: HH-Plan-PDFs
enthalten bereits einen vollständigen Investitionsplan nach Investitionsnummern (eigener
Gliederungspunkt "4.", ~30 Seiten je Jahrgang, seit mind. 2023) — bisher nie geparst. Neu gebaut:
`pipeline_investitionsplan.py` (parst alle 4 Editionen 2023–2026 zeilenbasiert per Regex, 113
distinkte Investitionsnummern, validiert exakt gegen die im PDF selbst enthaltenen Kontrollsummen),
3 neue additive DB-Tabellen (`investitionsmassnahmen*`), `make_investitionsprojekte()` in
generate_json.py (implementiert Jahres-Prognose-Drift-Methode: vergleicht denselben Kalenderjahr-
Wert über mehrere Editionen hinweg statt naivem Gesamt-Vergleich, robust gegen den 4-Jahres-
Rollfenster-Effekt der Tabelle), `patch_investitionen_tab.py` (neuer Dashboard-Tab: KPI-Chips,
Kostenentwicklungs-Ranking, filterbare Massnahmen-Tabelle mit Förderquote-Balken, Detail-Accordion).
Lokal mit Playwright getestet (0 Console-Errors, alle Tabs geprüft). Nutzer-Rückfrage
("Stimmen die Zahlen? Was wurde 2026 investiert?") deckte auf, dass die ursprüngliche KPI
"Investitionsvolumen" (91,6 Mio.€) die Lebenszeit-Gesamtkosten aller Maßnahmen zeigte statt der
2026-Auszahlung selbst — gefixt (Commit `23525eb`): neue prominente Kachel "Auszahlung 2026
(Ansatz): 7.798.730 €" plus eigene Tabellenspalte, Default-Sortierung umgestellt.

Anschließend umfassender Validitäts-Pruflauf (Kreuzabgleich Pipeline vs. volle
`haushaltswerte`-Tabelle, Strukturprüfung DB, Plausibilitätschecks JSON): 2026-Zahlen zweifach
unabhängig bestätigt und exakt. 2023/2025 zeigen eine durch die PDF-Quelle selbst dokumentierte
Lücke (Kleinmaßnahmen unter ~60 T€ werden im Investitionsplan-Abschnitt gar nicht einzeln
aufgeführt) — betrifft nicht 2026 und nicht die Validität der Kostendrift-Analyse (vergleicht
immer dieselbe Maßnahme mit sich selbst). Keine Code-Korrektur nötig. Details siehe Projekt-Memory
`project_investitionsplan_fund.md`.

**Committet + gepusht:** `445e070` (Feature) und `23525eb` (Ansatz/Gesamt-Klarstellung), beide auf
master, live auf GitHub Pages.

