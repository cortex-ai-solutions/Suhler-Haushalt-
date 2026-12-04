# -*- coding: utf-8 -*-
"""
patch_beschriftung_finanzsaldo.py - eindeutige Beschriftung der Zahlungssalden (04.12.2026)

Befund Prüfbericht-Durchsicht 03.12.2026: Zwei Kacheln hießen "Finanzierungssaldo", rechneten
aber verschieden:
  - Überblick: ordentliche Ein-/Auszahlungen laut Satzung § 1 Nr. 2 (laufende Verwaltung),
    2026: +0,8 Mio. EUR
  - Zeitreihe: laufende Verwaltung + Investitionen (KK6/7 inkl. 68/78), 2026: -2,4 Mio. EUR
Beide Werte stimmen, die gleiche Bezeichnung war irreführend. Entscheidung Tobias 04.12.2026:
Beschriftung anpassen. Kredite (Finanzierungstätigkeit 69/79) sind in keinem der beiden enthalten.
"""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HTML_PATH = os.path.join(BASE_DIR, "index.html")

with open(HTML_PATH, "rb") as f:
    content = f.read().decode("utf-8")

if "Finanzmittelsaldo" in content:
    raise SystemExit("[INFO] Beschriftung ist schon angepasst - nichts zu tun.")


def nl(s: str) -> str:
    return s.replace("\r\n", "\n").replace("\n", "\r\n")


def must_replace(old, new, label):
    global content
    old, new = nl(old), nl(new)
    n = content.count(old)
    if n != 1:
        raise SystemExit(f"[FEHLER] Anker '{label}' kommt {n}x vor (erwartet 1x). Abbruch ohne Aenderung.")
    content = content.replace(old, new, 1)


# Überblick
must_replace('Finanzplan (Zahlungsrechnung &ndash; KK6/KK7)</div>',
             'Finanzplan (Zahlungsrechnung &ndash; laufende Verwaltungst&auml;tigkeit, ohne Investitionen)</div>',
             "Überblick Überschrift")
must_replace('      <div class="kpi-label">Finanzierungssaldo</div>\n',
             '      <div class="kpi-label">Saldo laufende Verwaltung</div>\n',
             "Überblick Kachel")
must_replace('      <div class="note mt-1">Einzahlungen &ndash; Auszahlungen</div>\n',
             '      <div class="note mt-1">Einzahlungen &ndash; Auszahlungen (ohne Investitionen)</div>\n',
             "Überblick Kachel-Notiz")

# Zeitreihe: Text
must_replace('      Jahresergebnis (Ertr&auml;ge &minus; Aufwendungen) und Finanzierungssaldo\n'
             '      (Einzahlungen &minus; Auszahlungen) 2022&ndash;2026.\n',
             '      Jahresergebnis (Ertr&auml;ge &minus; Aufwendungen) und Finanzmittelsaldo\n'
             '      (alle Ein- und Auszahlungen aus laufender Verwaltung <strong>und Investitionen</strong>,\n'
             '      ohne Kredite) 2022&ndash;2026.\n',
             "Zeitreihe Einleitung")
must_replace('      Plan 2025/2026 = Planansatz gem&auml;&szlig; Haushaltsplan.\n',
             '      Plan 2025/2026 = Planansatz gem&auml;&szlig; Haushaltsplan.\n'
             '      Der Finanzmittelsaldo enth&auml;lt auch die Investitionen und weicht deshalb vom\n'
             '      &bdquo;Saldo laufende Verwaltung&ldquo; im &Uuml;berblick ab, der nur die ordentlichen\n'
             '      Ein- und Auszahlungen laut Haushaltssatzung zeigt.\n',
             "Zeitreihe Notiz")

# Zeitreihe: Kachel + Diagramm
must_replace("html += chip('Finanzierungssaldo 2026 (Plan)', finsald[i25], 'KK6 \\u2212 KK7');",
             "html += chip('Finanzmittelsaldo 2026 (Plan)', finsald[i25], 'inkl. Investitionen, ohne Kredite');",
             "Zeitreihe Kachel")
must_replace("type: 'bar', name: 'Finanzierungssaldo (T\\u20ac)',",
             "type: 'bar', name: 'Finanzmittelsaldo inkl. Investitionen (T\\u20ac)',",
             "Zeitreihe Legende")
must_replace("<extra>Finanzierungssaldo</extra>",
             "<extra>Finanzmittelsaldo</extra>",
             "Zeitreihe Tooltip")

assert content.count("\x60") % 2 == 0, "Backtick-Anzahl ungerade"
with open(HTML_PATH, "wb") as f:
    f.write(content.encode("utf-8"))
print("[OK] Beschriftung Saldo laufende Verwaltung / Finanzmittelsaldo angepasst.")
