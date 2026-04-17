"""PostgreSQL storage layer with batch upsert."""

import logging
from urllib.parse import urlparse

import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

from src.config import get_database_url

logger = logging.getLogger(__name__)


def get_connection() -> psycopg2.extensions.connection:
    """Create a new database connection from DATABASE_URL."""
    url = urlparse(get_database_url())
    return psycopg2.connect(
        host=url.hostname,
        port=url.port or 5432,
        dbname=url.path.lstrip("/"),
        user=url.username,
        password=url.password,
    )


def ensure_security(conn: psycopg2.extensions.connection, info: dict[str, object]) -> None:
    """Insert security if not exists."""
    sql = """
        INSERT INTO securities (secid, shortname, sector, lot_size, first_trade)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (secid) DO NOTHING
    """
    with conn.cursor() as cur:
        cur.execute(
            sql,
            (
                info["secid"],
                info["shortname"],
                info.get("sector"),
                info.get("lot_size"),
                info.get("first_trade"),
            ),
        )
    conn.commit()


def upsert_candles(conn: psycopg2.extensions.connection, df: pd.DataFrame) -> int:
    """Batch upsert candles using execute_values. Returns number of rows upserted."""
    if df.empty:
        return 0

    sql = """
        INSERT INTO daily_candles (secid, trade_date, open, high, low, close, volume, value)
        VALUES %s
        ON CONFLICT (secid, trade_date) DO UPDATE SET
            open = EXCLUDED.open,
            high = EXCLUDED.high,
            low = EXCLUDED.low,
            close = EXCLUDED.close,
            volume = EXCLUDED.volume,
            value = EXCLUDED.value
    """
    rows = [
        (r.secid, r.trade_date, r.open, r.high, r.low, r.close, r.volume, r.value)
        for r in df.itertuples(index=False)
    ]

    with conn.cursor() as cur:
        execute_values(cur, sql, rows, page_size=1000)
    conn.commit()

    logger.info("Upserted %d candles", len(rows))
    return len(rows)


def read_candles(conn: psycopg2.extensions.connection, secid: str | None = None) -> pd.DataFrame:
    """Read candles from DB into DataFrame."""
    sql = "SELECT secid, trade_date, open, high, low, close, volume, value FROM daily_candles"
    params: list[str] = []
    if secid:
        sql += " WHERE secid = %s"
        params.append(secid)
    sql += " ORDER BY secid, trade_date"
    return pd.read_sql(sql, conn, params=params or None)
