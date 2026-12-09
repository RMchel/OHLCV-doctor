@'
import pathlib

readme = """# 🩺 ohlcv-doctor — Candlestick Data Audit & Auto-Healing Studio

![Python](https://shields.io)
![Dependencies](https://shields.io)
![License](https://shields.io)

**`ohlcv-doctor`** is a **zero-dependency** Python library and interactive browser studio for auditing, diagnosing, and auto-healing financial candlestick (`OHLCV`) datasets before backtesting, alpha mining, or live trading.

> **Русское описание:** Лёгкая библиотека на чистом Python (`0 сторонних зависимостей`, только стандартная библиотека `stdlib`) и интерактивная веб-студия в браузере для проверки биржевых свечей (`CSV` / `SQLite`) на дыры во времени, дубли, битую геометрию `high < low`, нулевые объёмы и фантомные спайки + автолечение и экспорт чистого CSV.

---

## 🎯 Why Dirty Candles Ruin Backtests

A single corrupted bar in historical data (e.g., an exchange glitch spike, delisted token flatline, or missing timestamp block) can fabricate **+500% phantom backtest returns** or break indicator math. **`ohlcv-doctor`** acts as an automated **Data Quality Gate** that scores any series from `0` to `100` before a single strategy rule is evaluated.

## 🔍 What It Detects & Heals

| Defect Code | Description | Auto-Healing Action |
|---|---|---|
| `DUPLICATE_TS` | Duplicate candle timestamps | Deduplicates preserving chronological order |
| `BROKEN_OHLC_GEOMETRY` | `high < low` or `open/close` outside `[low, high]` | Reconstructs valid `[low, high]` envelope |
| `EXTREME_SPIKE` | Phantom feed jump `> 25%` in a single bar | Smooths anomalous spike to prevent false backtest signals |
| `TIME_GAP` | Missing bars / exchange downtime gaps | Flags exact missing bar count and gap duration |
| `ZERO_VOLUME` | Dead / illiquid bars (`volume <= 0`) | Computes dead-market ratio (`zero_vol_pct`) |

---

## 🚀 Quick Start (Zero Dependencies)

No `pip install`, no `pandas`, no `numpy`. Clone and run immediately with standard Python 3:

### 1. Launch Interactive Web Studio
```bash
python doctor_studio.py
```
Opens `http://127.0.0.1:8788` in your browser:
- Upload any `.csv` candlestick file (**Upload CSV**) or inspect a read-only SQLite database.
- Inspect the **Health Score (0–100)**, median bar range, dead-volume ratio, and red anomaly markers directly on the interactive canvas chart.
- Click **Heal Anomalies** and **Export Clean CSV**.

### 2. Use as a Python Library in Your Backtester
```python
import ohlcv_doctor as doc

rows = doc.load_from_csv("BTCUSDT_5m.csv")
report = doc.audit_candles(rows)
print(f"Health Score: {report['score']}/100 | Issues: {len(report['issues'])}")

if report["score"] < 95.0:
    clean_rows, fixed_count = doc.heal_candles(rows)
    print(f"Healed {fixed_count} anomalies.")
```

---

## 🏭 Production Use Case: Automated Backtest Quality Gate

In live quantitative research pipelines (scanning 70+ crypto futures pairs, validating external GitHub/TradingView strategies, and running multi-timeframe breakout simulations), **`ohlcv-doctor`** is deployed as a mandatory **Quality Gate (`min_score >= 95.0`)** via a lightweight 10-line adapter (`doctor_gate.py`):

- **Safe Read-Only SQLite Inspection:** Opens historical candle databases strictly in `mode=ro` URI mode so research workers never lock or corrupt live market data collectors.
- **Automatic Trash Filtering:** Automatically rejects delisted coins, illiquid synthetic pairs with zero volume, broken OHLC wicks, and thin-orderbook flash spikes before parameter optimization begins.

### Example 10-Line Quality Gate Wrapper (`doctor_gate.py`)
```python
import sqlite3
import ohlcv_doctor as doc

def is_healthy_series(symbol: str, rows: list[dict], min_score: float = 95.0) -> bool:
    """Rejects corrupted or illiquid candlestick series before backtesting."""
    if not rows:
        return False
    report = doc.audit_candles(rows)
    return float(report.get("score", 0.0)) >= min_score

# Example: reading SQLite strictly in read-only mode
conn = sqlite3.connect("file:market_data.db?mode=ro", uri=True)
cur = conn.execute("SELECT ts, open, high, low, close, volume FROM klines_5m WHERE symbol=?", ("BTCUSDT",))
candles = [{"ts": r[0], "open": r[1], "high": r[2], "low": r[3], "close": r[4], "volume": r[5]} for r in cur]

if is_healthy_series("BTCUSDT", candles, min_score=95.0):
    print("Series passed Quality Gate -> safe to run backtest!")
```

> **Кейс применения в бою:** В реальном исследовательском конвейере `ohlcv-doctor` используется как единый фильтр качества (`score >= 95.0`) перед запуском бэктестов, экзаменатора стратегий и автомайнера паттернов по пулу из 70+ фьючерсных пар. База SQLite открывается строго в режиме `mode=ro`, а битые или неликвидные инструменты отсекаются автоматически до расчёта индикаторов.

---

## 📄 License

MIT License — free for personal and commercial quant research.
"""

p = pathlib.Path.home() / "Desktop" / "OHLCV_Doctor_GitHub" / "README.md"
p.write_text(readme.strip() + "\n", encoding="utf-8")
print("README.md успешно обновлён! Размер:", p.stat().st_size, "байт")
'@ | python -
