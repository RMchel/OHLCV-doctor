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


HTML_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>OHLCV Doctor Studio</title>
<style>
body{background:#0b111e;color:#e2e8f0;font-family:system-ui,sans-serif;margin:0;padding:24px}
.wrap{max-width:1120px;margin:auto}
.top{display:flex;gap:10px;align-items:center;flex-wrap:wrap;background:#131c31;padding:16px;border-radius:12px;border:1px solid #1e293b}
select,button,label.btn{background:#1e293b;color:#f8fafc;border:1px solid #334155;padding:9px 14px;border-radius:8px;font-size:14px;cursor:pointer;display:inline-block}
button.primary{background:#10b981;color:#022c22;font-weight:700;border:none}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:16px 0}
.card{background:#131c31;padding:15px;border-radius:12px;border:1px solid #1e293b}
.lbl{font-size:12px;color:#94a3b8;text-transform:uppercase;letter-spacing:.04em}
.val{font-size:26px;font-weight:800;margin-top:6px}
svg{width:100%;height:260px;background:#090e1a;border-radius:12px;border:1px solid #1e293b}
table{width:100%;border-collapse:collapse;margin-top:14px;font-size:13px}
th,td{padding:8px 10px;border-bottom:1px solid #1e293b;text-align:left}
.badge{padding:3px 8px;border-radius:6px;background:#7f1d1d;color:#fecaca;font-weight:600}
</style></head><body><div class="wrap">
<h2>🩺 OHLCV Doctor Studio — Candlestick Data Audit & Auto-Healing</h2>
<div class="top">
  <select id="sym" onchange="runAudit(false)"></select>
  <label class="btn">📂 Upload CSV <input type="file" id="csvFile" accept=".csv" style="display:none" onchange="uploadCsv(this)"></label>
  <button class="primary" onclick="runAudit(false)">🔍 Audit</button>
  <button onclick="runAudit(true)">💊 Heal Anomalies</button>
  <button onclick="downloadCsv()">⬇️ Export Clean CSV</button>
</div>
<div class="grid">
  <div class="card"><div class="lbl">Health Score</div><div class="val" id="sc">—</div></div>
  <div class="card"><div class="lbl">Candles / Dead Vol</div><div class="val" id="tot">—</div></div>
  <div class="card"><div class="lbl">Median Bar Range</div><div class="val" id="rng">—</div></div>
  <div class="card"><div class="lbl">Defects / Fixed</div><div class="val" id="iss">—</div></div>
</div>
<svg id="chart" viewBox="0 0 1000 260"></svg>
<table><thead><tr><th>Bar #</th><th>Defect Type</th><th>Details</th></tr></thead><tbody id="tb"></tbody></table>
</div>
<script>
async function init(selectFirst){
  const r = await fetch('/api/symbols'); const syms = await r.json();
  const sel = document.getElementById('sym'); sel.innerHTML = '';
  syms.forEach(s => { const o=document.createElement('option'); o.value=s; o.textContent=s; sel.appendChild(o); });
  if(selectFirst && syms.length) sel.value = syms[0];
  runAudit(false);
}
async function uploadCsv(inp){
  if(!inp.files.length) return;
  const txt = await inp.files[0].text();
  await fetch('/api/upload', {method:'POST', body:txt});
  init(true);
}
async function runAudit(heal){
  const sym = document.getElementById('sym').value;
  const r = await fetch('/api/audit?symbol='+encodeURIComponent(sym)+'&heal='+(heal?1:0));
  const d = await r.json();
  const scEl = document.getElementById('sc');
  scEl.textContent = d.score + ' / 100';
  scEl.style.color = d.score >= 95 ? '#34d399' : (d.score >= 70 ? '#fbbf24' : '#f87171');
  const st = d.stats || {};
  document.getElementById('tot').textContent = d.total + ' (' + (st.zero_vol_pct||0) + '%)';
  document.getElementById('rng').textContent = (st.median_bar_range_pct||0) + '%';
  document.getElementById('iss').textContent = d.issues.length + ' / ' + (d.fixes||0);
  drawChart(d.closes, d.bad_idx);
  const tb = document.getElementById('tb'); tb.innerHTML = '';
  d.issues.slice(0, 50).forEach(x => {
    tb.innerHTML += `<tr><td>#${x.idx}</td><td><span class="badge">${x.type}</span></td><td>${x.detail}</td></tr>`;
  });
}
function drawChart(closes, badIdx){
  const svg = document.getElementById('chart'); svg.innerHTML = '';
  if(!closes || closes.length < 2) return;
  const min = Math.min(...closes), max = Math.max(...closes), span = (max - min) || 1;
  const pts = closes.map((v, i) => `${(i/(closes.length-1))*980+10},${240 - ((v-min)/span)*220}`).join(' ');
  svg.innerHTML += `<polyline fill="none" stroke="#38bdf8" stroke-width="2" points="${pts}"/>`;
  const badSet = new Set(badIdx);
  closes.forEach((v, i) => {
    if(badSet.has(i)){
      const x = (i/(closes.length-1))*980+10, y = 240 - ((v-min)/span)*220;
      svg.innerHTML += `<circle cx="${x}" cy="${y}" r="4.5" fill="#ef4444"/>`;
    }
  });
}
function downloadCsv(){
  const sym = document.getElementById('sym').value;
  window.location = '/api/export?symbol=' + encodeURIComponent(sym);
}
init(false);
</script></body></html>"""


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
