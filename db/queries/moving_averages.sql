SELECT
    secid,
    trade_date,
    close,
    AVG(close) OVER (
        PARTITION BY secid
        ORDER BY trade_date
        ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
    ) AS ma_20,
    AVG(close) OVER (
        PARTITION BY secid
        ORDER BY trade_date
        ROWS BETWEEN 49 PRECEDING AND CURRENT ROW
    ) AS ma_50,
    AVG(close) OVER (
        PARTITION BY secid
        ORDER BY trade_date
        ROWS BETWEEN 199 PRECEDING AND CURRENT ROW
    ) AS ma_200
FROM daily_candles
WHERE secid = :ticker
ORDER BY trade_date;
