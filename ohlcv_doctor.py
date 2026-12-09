import csv
import math
import sqlite3
import statistics
from typing import List, Dict, Any, Tuple


def _pick_col(cols: List[str], candidates: List[str], fallback: str = "") -> str:
    low_map = {c.lower(): c for c in cols}
    for cand in candidates:
        if cand in low_map:
            return low_map[cand]
    return fallback


def load_from_csv_text(text: str) -> List[Dict[str, Any]]:
    rows = []
    reader = csv.DictReader(text.splitlines())
    cols = reader.fieldnames or []
    c_ts = _pick_col(cols, ["ts_ms", "start_time", "timestamp", "open_time", "ts", "time", "date"], cols[0] if cols else "ts")
    c_o = _pick_col(cols, ["open", "o", "open_price"], "open")
    c_h = _pick_col(cols, ["high", "h", "high_price"], "high")
    c_l = _pick_col(cols, ["low", "l", "low_price"], "low")
    c_c = _pick_col(cols, ["close", "c", "close_price"], "close")
    c_v = _pick_col(cols, ["volume", "vol", "v", "turnover"], "")
    for r in reader:
        ts_val = int(float(r.get(c_ts) or 0))
        if ts_val > 10_000_000_000:
            ts_val //= 1000
        rows.append({
            "ts": ts_val, "open": float(r[c_o]), "high": float(r[c_h]),
            "low": float(r[c_l]), "close": float(r[c_c]),
            "volume": float(r.get(c_v) or 0.0) if c_v else 0.0,
        })
    return rows


def load_from_csv(path: str) -> List[Dict[str, Any]]:
    with open(path, "r", encoding="utf-8-sig") as f:
        return load_from_csv_text(f.read())


def load_from_sqlite_ro(db_path: str, table: str, symbol: str = "", limit: int = 5000) -> List[Dict[str, Any]]:
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]
    c_ts = _pick_col(cols, ["ts_ms", "start_time", "timestamp", "open_time", "ts", "time"], cols[0])
    c_o = _pick_col(cols, ["open", "o", "open_price"], "open")
    c_h = _pick_col(cols, ["high", "h", "high_price"], "high")
    c_l = _pick_col(cols, ["low", "l", "low_price"], "low")
    c_c = _pick_col(cols, ["close", "c", "close_price"], "close")
    c_v = _pick_col(cols, ["volume", "vol", "v", "turnover"], "0")
    where = f"WHERE symbol='{symbol}'" if (symbol and "symbol" in cols) else ""
    q = f"SELECT {c_ts}, {c_o}, {c_h}, {c_l}, {c_c}, {c_v} FROM {table} {where} ORDER BY {c_ts} ASC LIMIT {limit}"
    rows = []
    for r in conn.execute(q):
        ts_val = int(r[0])
        if ts_val > 10_000_000_000:
            ts_val //= 1000
        rows.append({"ts": ts_val, "open": float(r[1]), "high": float(r[2]), "low": float(r[3]), "close": float(r[4]), "volume": float(r[5] or 0)})
    conn.close()
    return rows


def audit_candles(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    if len(rows) < 2:
        return {"score": 0, "total": len(rows), "step_sec": 0, "stats": {}, "issues": [{"type": "EMPTY", "idx": 0, "ts": 0, "detail": "Too few candles"}]}
    issues = []
    diffs = [rows[i]["ts"] - rows[i - 1]["ts"] for i in range(1, min(len(rows), 200)) if rows[i]["ts"] > rows[i - 1]["ts"]]
    step = sorted(diffs)[len(diffs) // 2] if diffs else 300
    seen_ts = set()
    ranges_pct, vols = [], []
    for i, c in enumerate(rows):
        if c["ts"] in seen_ts:
            issues.append({"type": "DUPLICATE_TS", "idx": i, "ts": c["ts"], "detail": f"Duplicate timestamp {c['ts']}"})
        seen_ts.add(c["ts"])
        if min(c["open"], c["high"], c["low"], c["close"]) <= 0:
            issues.append({"type": "NON_POSITIVE_PRICE", "idx": i, "ts": c["ts"], "detail": "Price <= 0"})
        if c["high"] < max(c["open"], c["close"], c["low"]) or c["low"] > min(c["open"], c["close"], c["high"]):
            issues.append({"type": "BROKEN_OHLC_GEOMETRY", "idx": i, "ts": c["ts"], "detail": f"H={c['high']} L={c['low']} O={c['open']} C={c['close']}"})
        if c["volume"] <= 0:
            issues.append({"type": "ZERO_VOLUME", "idx": i, "ts": c["ts"], "detail": "Zero or negative volume"})
        else:
            vols.append(c["volume"])
        if c["low"] > 0:
            ranges_pct.append(((c["high"] - c["low"]) / c["low"]) * 100.0)
        if i > 0:
            dt = c["ts"] - rows[i - 1]["ts"]
            if step > 0 and dt > step * 1.5:
                missing = int(round(dt / step)) - 1
                issues.append({"type": "TIME_GAP", "idx": i, "ts": c["ts"], "detail": f"Missing ~{missing} bars (gap {dt}s)"})
            prev_c = rows[i - 1]["close"]
            if prev_c > 0 and abs(c["close"] - prev_c) / prev_c > 0.25:
                issues.append({"type": "EXTREME_SPIKE", "idx": i, "ts": c["ts"], "detail": f"Jump {(c['close']/prev_c - 1)*100:+.1f}%"})
    penalty = min(100.0, (len(issues) / len(rows)) * 250.0)
    stats = {
        "median_bar_range_pct": round(statistics.median(ranges_pct), 3) if ranges_pct else 0.0,
        "median_volume": round(statistics.median(vols), 2) if vols else 0.0,
        "zero_vol_pct": round((sum(1 for x in issues if x["type"] == "ZERO_VOLUME") / len(rows)) * 100.0, 1),
    }
    return {"score": max(0, round(100 - penalty, 1)), "total": len(rows), "step_sec": step, "stats": stats, "issues": issues}


def heal_candles(rows: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], int]:
    healed, seen, fixes = [], set(), 0
    for c in sorted(rows, key=lambda x: x["ts"]):
        if c["ts"] in seen or min(c["open"], c["high"], c["low"], c["close"]) <= 0:
            fixes += 1
            continue
        seen.add(c["ts"])
        nc = dict(c)
        if healed:
            prev_c = healed[-1]["close"]
            if prev_c > 0 and abs(nc["close"] - prev_c) / prev_c > 0.25:
                nc["close"] = prev_c
                nc["high"] = max(nc["open"], nc["close"])
                nc["low"] = min(nc["open"], nc["close"])
                fixes += 1
        real_hi = max(nc["open"], nc["close"], nc["high"], nc["low"])
        real_lo = min(nc["open"], nc["close"], nc["high"], nc["low"])
        if nc["high"] != real_hi or nc["low"] != real_lo:
            nc["high"], nc["low"] = real_hi, real_lo
            fixes += 1
        healed.append(nc)
    return healed, fixes
