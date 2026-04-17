-- Correlation of daily returns between two securities over a given period.
WITH rets AS (
    SELECT
        secid,
        trade_date,
        LN(close / LAG(close) OVER (PARTITION BY secid ORDER BY trade_date)) AS log_return
    FROM daily_candles
    WHERE trade_date >= :date_from
      AND trade_date <= :date_till
)
SELECT
    a.secid AS secid_a,
    b.secid AS secid_b,
    CORR(a.log_return, b.log_return) AS correlation
FROM rets a
JOIN rets b ON a.trade_date = b.trade_date AND a.secid < b.secid
WHERE a.log_return IS NOT NULL AND b.log_return IS NOT NULL
GROUP BY a.secid, b.secid
ORDER BY a.secid, b.secid;
