"""CLI screener: filter stocks by volatility and MA position."""

import argparse
import logging

import pandas as pd

from src.storage.db import get_connection

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

SCREENER_SQL = """
WITH log_rets AS (
    SELECT
        secid,
        trade_date,
        close,
        LN(close / LAG(close) OVER (PARTITION BY secid ORDER BY trade_date)) AS log_return
    FROM daily_candles
    WHERE trade_date BETWEEN %(date_from)s AND %(date_till)s
),
vol AS (
    SELECT
        secid,
        STDDEV(log_return) * SQRT(252) AS ann_volatility
    FROM log_rets
    WHERE log_return IS NOT NULL
    GROUP BY secid
),
latest AS (
    SELECT DISTINCT ON (secid)
        secid,
        trade_date,
        close
    FROM daily_candles
    WHERE trade_date <= %(date_till)s
    ORDER BY secid, trade_date DESC
),
ma AS (
    SELECT
        secid,
        AVG(close) OVER (
            PARTITION BY secid
            ORDER BY trade_date
            ROWS BETWEEN %(ma_window_minus1)s PRECEDING AND CURRENT ROW
        ) AS ma_value,
        ROW_NUMBER() OVER (PARTITION BY secid ORDER BY trade_date DESC) AS rn
    FROM daily_candles
    WHERE trade_date BETWEEN %(date_from)s AND %(date_till)s
)
SELECT
    l.secid,
    l.close,
    m.ma_value,
    v.ann_volatility
FROM latest l
JOIN vol v ON v.secid = l.secid
JOIN ma m ON m.secid = l.secid AND m.rn = 1
WHERE v.ann_volatility >= %(min_vol)s
  AND (%(max_vol)s IS NULL OR v.ann_volatility <= %(max_vol)s)
  AND (%(above_ma)s = 0 OR l.close > m.ma_value)
ORDER BY v.ann_volatility DESC
"""


def run_screener(
    date_from: str,
    date_till: str,
    min_volatility: float = 0.0,
    max_volatility: float | None = None,
    above_ma: int | None = None,
) -> pd.DataFrame:
    """Run the screener query and return results as DataFrame."""
    conn = get_connection()
    ma_window = above_ma if above_ma else 50
    params: dict[str, str | float | int | None] = {
        "date_from": date_from,
        "date_till": date_till,
        "min_vol": min_volatility,
        "max_vol": max_volatility,
        "above_ma": 1 if above_ma is not None else 0,
        "ma_window_minus1": ma_window - 1,
    }
    df = pd.read_sql(SCREENER_SQL, conn, params=params)  # type: ignore[arg-type]
    conn.close()
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="MOEX stock screener")
    parser.add_argument(
        "--min-volatility",
        type=float,
        default=0.0,
        help="Minimum annualized volatility",
    )
    parser.add_argument(
        "--max-volatility",
        type=float,
        default=None,
        help="Maximum annualized volatility",
    )
    parser.add_argument("--above-ma", type=int, default=None, help="Filter: close > MA(N)")
    parser.add_argument("--period", type=str, required=True, help="Period as YYYY-MM-DD:YYYY-MM-DD")
    args = parser.parse_args()

    date_from, date_till = args.period.split(":")

    df = run_screener(
        date_from=date_from,
        date_till=date_till,
        min_volatility=args.min_volatility,
        max_volatility=args.max_volatility,
        above_ma=args.above_ma,
    )

    if df.empty:
        print("No stocks match the criteria.")
        return

    df.columns = ["Ticker", "Close", "MA", "Volatility"]
    df["Close"] = df["Close"].map("{:.2f}".format)
    df["MA"] = df["MA"].map("{:.2f}".format)
    df["Volatility"] = df["Volatility"].map("{:.4f}".format)
    print(df.to_string(index=False))


if __name__ == "__main__":
    main()
