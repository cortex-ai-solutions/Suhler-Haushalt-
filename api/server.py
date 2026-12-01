"""
server.py — schreibgeschuetzter Abfragedienst fuer den Haushalt der Stadt Suhl.

Stellt den Orsi-Skill (skill/budget_query.py) als HTTP-Schnittstelle bereit, z. B.
fuer eine Chatbase Custom Action. Nur Python-Standardbibliothek, keine Abhaengigkeiten.

  GET /health                      -> {"status": "ok"}           (ohne Schluessel)
  GET /api/frage?q=<Frage>         -> {"frage", "typ", "antwort", "quelle"}
      Header: X-API-Key: <HAUSHALT_API_KEY>

Umgebungsvariablen:
  HAUSHALT_API_KEY   Pflicht. Schluessel, den der Aufrufer im Header X-API-Key schickt.
  BUDGET_DB_PATH     Pfad zur SQLite-DB (wird read-only geoeffnet).
  SKILL_PATH         Pfad zu budget_query.py (Standard: /skill/budget_query.py).
  PORT               Standard 8000.
  LIMIT_PRO_MINUTE   Globale Obergrenze Anfragen/Minute (Standard 60).

Der Skill wird beim Start einmal geladen. Nach einem Skill-Update den Container neu
starten; DB-Updates wirken sofort (jede Anfrage oeffnet eine neue Verbindung).
"""
import hmac
import importlib.util
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

API_KEY = os.environ.get("HAUSHALT_API_KEY", "")
SKILL_PATH = os.environ.get("SKILL_PATH", "/skill/budget_query.py")
PORT = int(os.environ.get("PORT", "8000"))
LIMIT_PRO_MINUTE = int(os.environ.get("LIMIT_PRO_MINUTE", "60"))
MAX_FRAGE = 300            # Zeichen
MAX_ANTWORT = 15_000       # Zeichen; Chatbase akzeptiert max. 20 KB Antwort

QUELLE = ("Haushaltspläne der Stadt Suhl 2023–2026 (Planansätze, Ist-Ergebnisse, Finanzplanung), "
          "Investitionsplan, Stellenplan, HSK (9. Fortschreibung), Beteiligungsbericht 2024. "
          "Dashboard: https://cortex-ai-solutions.github.io/Suhler-Haushalt-/")

if len(API_KEY) < 24:
    sys.exit("HAUSHALT_API_KEY fehlt oder ist zu kurz (mind. 24 Zeichen).")


def lade_skill(pfad):
    spec = importlib.util.spec_from_file_location("budget_query", pfad)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


bq = lade_skill(SKILL_PATH)

_lock = threading.Lock()
_fenster = []  # Zeitstempel der Anfragen der letzten 60 s


def limit_ok():
    jetzt = time.time()
    with _lock:
        while _fenster and _fenster[0] < jetzt - 60:
            _fenster.pop(0)
        if len(_fenster) >= LIMIT_PRO_MINUTE:
            return False
        _fenster.append(jetzt)
        return True


def beantworte(frage):
    con = bq.get_con()
    try:
        result, err = bq.dispatch(frage, False, con)
    finally:
        con.close()
    if err:
        raise RuntimeError(err)
    text = result["text"]
    # Erste Zeile "Anfrage: ..." wiederholt nur die Frage
    zeilen = text.split("\n")
    if zeilen and zeilen[0].startswith("Anfrage:"):
        text = "\n".join(zeilen[1:]).lstrip("\n")
    if len(text) > MAX_ANTWORT:
        text = text[:MAX_ANTWORT] + "\n… (Ausgabe gekürzt)"
    return result["type"], text


class Handler(BaseHTTPRequestHandler):
    server_version = "haushalt-api"
    sys_version = ""

    def _json(self, status, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):  # Standard-Log (mit IP) abschalten, siehe _log
        pass

    def _log(self, **felder):
        felder["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        print(json.dumps(felder, ensure_ascii=False), flush=True)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/health":
            return self._json(200, {"status": "ok"})
        if url.path != "/api/frage":
            return self._json(404, {"fehler": "Nicht gefunden"})

        key = self.headers.get("X-API-Key", "")
        if not hmac.compare_digest(key.encode(), API_KEY.encode()):
            self._log(status=401)
            return self._json(401, {"fehler": "Nicht autorisiert"})

        qs = parse_qs(url.query)
        frage = (qs.get("q") or qs.get("frage") or [""])[0].strip()
        if not frage:
            return self._json(400, {"fehler": "Parameter q (Frage) fehlt"})
        if len(frage) > MAX_FRAGE:
            return self._json(400, {"fehler": f"Frage zu lang (max. {MAX_FRAGE} Zeichen)"})
        if not limit_ok():
            self._log(status=429)
            return self._json(429, {"fehler": "Zu viele Anfragen, bitte in einer Minute erneut versuchen"})

        t0 = time.time()
        try:
            typ, antwort = beantworte(frage)
        except BaseException as e:  # budget_query nutzt sys.exit() bei DB-Fehlern
            self._log(status=500, frage=frage[:200], fehler=repr(e)[:200])
            return self._json(500, {"fehler": "Interner Fehler bei der Abfrage"})
        self._log(status=200, typ=typ, ms=int((time.time() - t0) * 1000), frage=frage[:200])
        return self._json(200, {"frage": frage, "typ": typ, "antwort": antwort, "quelle": QUELLE})


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"haushalt-api laeuft auf Port {PORT}, Skill {SKILL_PATH}, DB {os.environ.get('BUDGET_DB_PATH')}", flush=True)
    srv.serve_forever()
