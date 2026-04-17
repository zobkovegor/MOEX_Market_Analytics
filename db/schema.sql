CREATE TABLE IF NOT EXISTS securities (
    secid       TEXT PRIMARY KEY,
    shortname   TEXT NOT NULL,
    sector      TEXT,
    lot_size    INTEGER,
    first_trade DATE
);

CREATE TABLE IF NOT EXISTS daily_candles (
    secid      TEXT NOT NULL REFERENCES securities(secid),
    trade_date DATE NOT NULL,
    open       NUMERIC(12, 4) NOT NULL,
    high       NUMERIC(12, 4) NOT NULL,
    low        NUMERIC(12, 4) NOT NULL,
    close      NUMERIC(12, 4) NOT NULL,
    volume     BIGINT NOT NULL,
    value      NUMERIC(18, 2),
    PRIMARY KEY (secid, trade_date)
);

CREATE INDEX IF NOT EXISTS idx_candles_date ON daily_candles(trade_date);
