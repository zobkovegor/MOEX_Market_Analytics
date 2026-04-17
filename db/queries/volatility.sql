WITH log_rets AS (
    SELECT
        secid,
        trade_date,
        close,
        LN(close / LAG(close) OVER (PARTITION BY secid ORDER BY trade_date)) AS log_return
    FROM daily_candles
    WHERE secid = :ticker
)
SELECT
    secid,
    trade_date,
    close,
    log_return,
    STDDEV(log_return) OVER (
        PARTITION BY secid
        ORDER BY trade_date
        ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
    ) * SQRT(252) AS volatility_20d
FROM log_rets
ORDER BY trade_date;
