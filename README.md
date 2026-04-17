# MOEX Market Analytics Pipeline

![Python](https://img.shields.io/badge/Python-3.12+-blue)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15+-336791)
![License](https://img.shields.io/badge/License-MIT-green)

End-to-end pipeline для загрузки исторических котировок российских акций с MOEX ISS API, хранения в PostgreSQL и расчёта технических индикаторов (скользящие средние, волатильность, корреляции). Поддерживает 50+ эмитентов из индекса IMOEX.

### SBER — Close Price & Moving Averages (MA 20, MA 50)

![MA Chart](images/ma_chart.png)

### SBER — 20-Day Annualized Volatility

![Volatility Chart](images/volatility_chart.png)

### Correlation Matrix of Daily Log Returns (Last Year)

![Correlation Heatmap](images/correlation_heatmap.png)

---

## Quick Start

```bash
# 1. Поднять PostgreSQL
docker-compose up -d

# 2. Накатить схему БД
psql postgresql://moex:moex@localhost:5432/moex -f db/schema.sql

# 3. Установить зависимости
pip install -r requirements.txt

# 4. Создать .env
cp .env.example .env

# 5. Загрузить данные (20 тикеров, 5 лет)
python -m src.loader.run_loader --tickers SBER,GAZP,LKOH,GMKN,NVTK,ROSN,TATN,SNGS,SNGSP,YNDX,MGNT,VTBR,ALRS,CHMF,NLMK,PLZL,POLY,MTSS,PHOR,IRAO --from 2020-01-01 --till 2025-12-31

# 6. Запустить скринер
python -m src.analytics.screener --min-volatility 0.2 --period 2024-01-01:2025-12-31
```

---

## Architecture

```
MOEX ISS API  ──►  loader.py (requests)  ──►  PostgreSQL
                                                    │
                                                    ▼
                                       analytics.py (pandas + SQL)
                                                    │
                                                    ▼
                                     отчёты / графики / CLI-скринер
```

**Три слоя:**
1. **Загрузка данных** (`src/loader/`) — ISS клиент с пагинацией, retry, rate limiting.
2. **Хранение** (`db/`) — PostgreSQL-схема, батчевый upsert через `execute_values`.
3. **Аналитика** (`src/analytics/`) — индикаторы (pandas + SQL с оконными функциями), CLI-скринер.

---

## Tech Stack

- **Python 3.12+** — основной язык
- **PostgreSQL 15+** — хранение временных рядов
- **pandas / NumPy** — расчёт индикаторов
- **psycopg2** — работа с БД (батчевая вставка через `execute_values`)
- **requests** — HTTP-клиент для MOEX ISS API
- **matplotlib / seaborn** — визуализация
- **pytest** — тесты
- **mypy** — статическая типизация
- **ruff** — линтер и форматирование

---

## Эмитенты

Базовый список из 20 тикеров индекса IMOEX. Расширение до 50+ эмитентов — см. `src/loader/tickers.py`.

---

## SQL Examples

**Скользящие средние (MA 20, MA 50):**
```sql
SELECT secid, trade_date, close,
    AVG(close) OVER (PARTITION BY secid ORDER BY trade_date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW) AS ma_20,
    AVG(close) OVER (PARTITION BY secid ORDER BY trade_date ROWS BETWEEN 49 PRECEDING AND CURRENT ROW) AS ma_50
FROM daily_candles
WHERE secid = 'SBER'
ORDER BY trade_date;
```

**Историческая волатильность:**
```sql
WITH log_rets AS (
    SELECT secid, trade_date, close,
        LN(close / LAG(close) OVER (PARTITION BY secid ORDER BY trade_date)) AS log_return
    FROM daily_candles WHERE secid = 'SBER'
)
SELECT secid, trade_date, close,
    STDDEV(log_return) OVER (ORDER BY trade_date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW) * SQRT(252) AS volatility_20d
FROM log_rets ORDER BY trade_date;
```

**Корреляция доходностей между парами:**
```sql
WITH rets AS (
    SELECT secid, trade_date,
        LN(close / LAG(close) OVER (PARTITION BY secid ORDER BY trade_date)) AS log_return
    FROM daily_candles WHERE trade_date >= '2024-01-01'
)
SELECT a.secid, b.secid, CORR(a.log_return, b.log_return) AS correlation
FROM rets a JOIN rets b ON a.trade_date = b.trade_date AND a.secid < b.secid
WHERE a.log_return IS NOT NULL AND b.log_return IS NOT NULL
GROUP BY a.secid, b.secid ORDER BY correlation DESC;
```

---

## Tests

```bash
pytest                    # запуск тестов
mypy --strict src/        # статическая типизация
ruff check .              # линтер
ruff format .             # форматирование
```

---

## Запуск по расписанию

Для ежедневного обновления данных можно использовать cron или systemd timer:

```bash
# crontab -e
0 19 * * 1-5 cd /path/to/moex-analytics-pipeline && python -m src.loader.run_loader --tickers SBER,GAZP,LKOH --from $(date -d '-7 days' +%Y-%m-%d) --till $(date +%Y-%m-%d)
```

---

## Project Structure

```
├── README.md
├── requirements.txt
├── pyproject.toml
├── .env.example
├── docker-compose.yml
├── db/
│   ├── schema.sql
│   └── queries/
│       ├── moving_averages.sql
│       ├── volatility.sql
│       └── correlations.sql
├── src/
│   ├── config.py
│   ├── loader/
│   │   ├── iss_client.py
│   │   ├── tickers.py
│   │   └── run_loader.py
│   ├── storage/
│   │   └── db.py
│   └── analytics/
│       ├── indicators.py
│       └── screener.py
├── notebooks/
│   └── exploration.ipynb
└── tests/
    ├── test_iss_client.py
    └── test_indicators.py
```
