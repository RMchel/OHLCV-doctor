import io
import csv
import json
import os
import sqlite3
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import ohlcv_doctor as doc

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB = os.path.abspath(os.path.join(BASE_DIR, "..", "PPA_bot", "backtest_candles.db"))
CUSTOM_ROWS = []


def _get_symbols():
    base = ["DEMO_SYNTHETIC"]
    if CUSTOM_ROWS:
        base.insert(0, "UPLOADED_CSV")
    if not os.path.exists(DEFAULT_DB):
        return base
    conn = sqlite3.connect(f"file:{DEFAULT_DB}?mode=ro", uri=True)
    syms = [r[0] for r in conn.execute("SELECT DISTINCT symbol FROM klines_5m ORDER BY symbol ASC LIMIT 60")]
    conn.close()
    return base + syms


def _demo_rows():
    rows, p = [], 100.0
    for i in range(120):
        ts = 1733700000 + i * 300 + (900 if i == 35 else 0)
        o = round(p, 4)
        c = round(p * (1.003 if i % 2 == 0 else 0.998), 4)
        hi, lo = round(max(o, c) * 1.002, 4), round(min(o, c) * 0.998, 4)
        vol = 0.0 if i == 75 else round(1500.0 + i * 12.5, 2)
        if i == 55:
            hi, lo = lo, hi
        if i == 95:
            c = round(p * 1.38, 4)
        rows.append({"ts": ts, "open": o, "high": hi, "low": lo, "close": c, "volume": vol})
        p = c
    return rows


HTML_PAGE = open(os.path.join(BASE_DIR, "studio_ui.html"), encoding="utf-8").read()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass

    def _rows_for(self, sym):
        if sym == "UPLOADED_CSV" and CUSTOM_ROWS:
            return [dict(r) for r in CUSTOM_ROWS]
        if sym == "DEMO_SYNTHETIC" or not os.path.exists(DEFAULT_DB):
            return _demo_rows()
        return doc.load_from_sqlite_ro(DEFAULT_DB, "klines_5m", symbol=sym, limit=600)

    def do_POST(self):
        if urlparse(self.path).path == "/api/upload":
            ln = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(ln).decode("utf-8-sig", errors="ignore")
            global CUSTOM_ROWS
            CUSTOM_ROWS = doc.load_from_csv_text(raw)
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps({"loaded": len(CUSTOM_ROWS)}).encode("utf-8"))

    def do_GET(self):
        u = urlparse(self.path)
        qs = parse_qs(u.query)
        if u.path == "/":
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers()
            self.wfile.write(HTML_PAGE.encode("utf-8"))
        elif u.path == "/api/symbols":
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps(_get_symbols()).encode("utf-8"))
        elif u.path == "/api/audit":
            sym = qs.get("symbol", ["DEMO_SYNTHETIC"])[0]
            heal = qs.get("heal", ["0"])[0] == "1"
            rows = self._rows_for(sym)
            fixes = 0
            if heal:
                rows, fixes = doc.heal_candles(rows)
            res = doc.audit_candles(rows)
            payload = {
                "score": res["score"], "total": res["total"], "stats": res["stats"],
                "issues": res["issues"], "fixes": fixes,
                "closes": [r["close"] for r in rows], "bad_idx": [x["idx"] for x in res["issues"]],
            }
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps(payload).encode("utf-8"))
        elif u.path == "/api/export":
            sym = qs.get("symbol", ["DEMO_SYNTHETIC"])[0]
            rows, _ = doc.heal_candles(self._rows_for(sym))
            buf = io.StringIO()
            w = csv.DictWriter(buf, fieldnames=["ts", "open", "high", "low", "close", "volume"])
            w.writeheader(); w.writerows(rows)
            self.send_response(200); self.send_header("Content-Type", "text/csv")
            self.send_header("Content-Disposition", f'attachment; filename="{sym}_healed.csv"'); self.end_headers()
            self.wfile.write(buf.getvalue().encode("utf-8"))


if __name__ == "__main__":
    srv = HTTPServer(("127.0.0.1", 8788), Handler)
    print("OHLCV_DOCTOR_STUDIO_READY: http://127.0.0.1:8788")
    webbrowser.open("http://127.0.0.1:8788")
    srv.serve_forever()
