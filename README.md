# 🩺 ohlcv-doctor — Candlestick Data Audit & Auto-Healing Studio

![Python](https://shields.io) ![Dependencies](https://shields.io) ![License](https://shields.io)

**`ohlcv-doctor`** is a zero-dependency Python library and interactive browser studio for auditing, diagnosing, and healing financial candlestick (`OHLCV`) datasets before backtesting or live trading.

> **Русское описание:** Утилита на чистом Python (0 сторонних библиотек) с интерактивным веб-интерфейсом в браузере для проверки биржевых свечей (CSV / SQLite) на дыры во времени, дубли, битую геометрию `high < low`, нулевые объёмы и фантомные спайки + автолечение и экспорт чистого CSV.

---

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

### 1. Launch Interactive Web Studio
```bash
python doctor_studio.py
```
Opens `http://127.0.0.1:8788` in your browser:
- Upload any `.csv` candlestick file (`Upload CSV`) or inspect a read-only SQLite database.
- Inspect the **Health Score (0–100)**, median bar range, dead-volume ratio, and red anomaly markers on the chart.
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

## 📄 License
MIT License — free for personal and commercial quant research.
