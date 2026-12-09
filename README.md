# ohlcv-doctor - Candlestick Data Audit & Auto-Healing Studio

Zero-dependency Python library (stdlib only) and interactive browser studio for auditing, diagnosing, and auto-healing financial OHLCV candlestick datasets before backtesting or live trading.

> **Русское описание:** Лёгкая библиотека на чистом Python (0 сторонних зависимостей, только stdlib) и интерактивная браузерная студия для проверки свечей (CSV / SQLite) на дыры во времени, дубли, битую геометрию, нулевые объёмы и фантомные спайки + автолечение и экспорт чистого CSV.
## Что оно детектирует и исправляет

- DUPLICATE_TS: Дубликаты временных меток -> Хронологическая дедупликация
- BROKEN_OHLC_GEOMETRY: Некорректная геометрия OHLC -> Восстановление валидного конверта
- EXTREME_SPIKE: Аномальные скачки -> Сглаживание выбросов
- TIME_GAP: Пропущенные бары -> Фиксация провалов
- ZERO_VOLUME: Неликвидные бары -> Расчет коэффициента мертвого рынка

## Быстрый старт и локальная веб-студия

### Как открыть дашборд за 10 секунд (Quick Launch)

Скопируйте и вставьте эти 2 команды в терминал (PowerShell / Bash):

```bash
git clone https://github.com OHLCV-doctor/doctor_studio.py
```

**Важно / Important:** Адрес http://127.0.0.1:8788 — это локальный сервер на вашем ПК. Браузер откроется сам после запуска; **не закрывайте окно терминала**, пока работаете со студией.

Перейдите по адресу http://127.0.0.1:8788 для загрузки CSV, проверки оценок здоровья (0-100), устранения аномалий и экспорта чистых данных.
## Использование как Python-библиотеки

import ohlcv_doctor as doc

rows = doc.load_from_csv("BTCUSDT_5m.csv")
report = doc.audit_candles(rows)
print("Score:", report["score"], "| Issues:", len(report["issues"]))

if report["score"] < 95.0:
    clean_rows, fixed = doc.heal_candles(rows)

## Production Use Case: Quality Gate (min_score = 95.0)

В конвейерах квантовых исследований ohlcv-doctor служит автоматическим Quality Gate (min_score = 95.0), открывая SQLite в read-only режиме и отсекая делистинговые монеты и поврежденные бары до бэктестинга.

## Лицензия

MIT License
