"""
fix_hsk_abgleich_view.py — legt die VIEW hsk_abgleich neu an (2026-12-01).

Aenderung gegenueber der urspruenglichen (direkt in der DB angelegten) View:
fuer 2025 wird der Planwert aus dem HH-Plan 2026 (wert_typ ANSATZ_VORJAHR)
verwendet statt PLAN_ANSATZ aus dem HH-Plan 2025. Grund: Die ETL des HH-Plans
2025 hat in der Plan-Spalte auf Produktebene vertauschte Werte (siehe
PLAN_QUELLE in generate_json.py und skill/budget_query.py).

Logik sonst unveraendert: IST_ERGEBNIS fuer <= 2023, Planwert fuer >= 2024.
Danach: python generate_json.py
"""
import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "suhl_haushalt_2025.db")

VIEW_SQL = """
CREATE VIEW hsk_abgleich AS
SELECT
    m.id            AS massnahme_id,
    m.nr            AS massnahme_nr,
    m.bezeichnung   AS massnahme_bez,
    m.kategorie,
    m.umsetzungsstatus,
    mp.produkt_nummer,
    p.bezeichnung   AS produkt_bez,
    tp.nummer       AS tp_nr,
    tp.bezeichnung  AS tp_bez,
    j.jahr,
    j.umgesetzter_betrag    AS hsk_ziel,
    COALESCE(SUM(CASE WHEN kk.nummer=4 THEN h.betrag ELSE 0 END),0)    AS haushalt_kk4,
    COALESCE(SUM(CASE WHEN kk.nummer=5 THEN h.betrag ELSE 0 END),0)    AS haushalt_kk5
FROM hsk_massnahmen m
JOIN hsk_massnahmen_produkte mp ON mp.massnahme_id = m.id
JOIN hsk_jahreswerte j          ON j.massnahme_id  = m.id
LEFT JOIN produkte    p  ON p.produkt_nummer = mp.produkt_nummer
LEFT JOIN teilplaene  tp ON p.teilplan_id    = tp.id
LEFT JOIN haushaltswerte h ON h.produkt_id = p.id
    AND h.daten_jahr = j.jahr
    AND h.wert_typ = CASE WHEN j.jahr <= 2023 THEN 'IST_ERGEBNIS'
                          WHEN j.jahr = 2025 THEN 'ANSATZ_VORJAHR'
                          ELSE 'PLAN_ANSATZ' END
LEFT JOIN konten k ON h.konto_id = k.id
LEFT JOIN kontenklassen kk ON k.kontenklasse_id = kk.id AND kk.nummer IN (4,5)
WHERE j.jahr IN (2022, 2023, 2024, 2025)
GROUP BY m.id, mp.produkt_nummer, j.jahr
"""


def main():
    con = sqlite3.connect(DB_PATH)
    with con:
        con.execute("DROP VIEW IF EXISTS hsk_abgleich")
        con.execute(VIEW_SQL)
    n = con.execute("SELECT COUNT(*) FROM hsk_abgleich").fetchone()[0]
    print(f"hsk_abgleich neu angelegt: {n} Zeilen")
    con.close()


if __name__ == "__main__":
    main()
