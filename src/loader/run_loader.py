"""CLI entry point for loading MOEX candle data into PostgreSQL."""

import argparse
import logging

from src.loader.iss_client import fetch_candles, fetch_security_info
from src.loader.tickers import BASE_TICKERS
from src.storage.db import ensure_security, get_connection, upsert_candles

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(description="Load MOEX candle data into PostgreSQL")
    parser.add_argument(
        "--tickers",
        type=str,
        default=",".join(BASE_TICKERS),
        help="Comma-separated list of tickers (default: BASE_TICKERS)",
    )
    parser.add_argument(
        "--from",
        dest="date_from",
        type=str,
        required=True,
        help="Start date YYYY-MM-DD",
    )
    parser.add_argument("--till", type=str, required=True, help="End date YYYY-MM-DD")
    args = parser.parse_args()

    tickers = [t.strip() for t in args.tickers.split(",")]
    conn = get_connection()

    total = 0
    for ticker in tickers:
        logger.info("Processing %s (%s – %s)", ticker, args.date_from, args.till)
        try:
            info = fetch_security_info(ticker)
            if info is None:
                logger.warning("Security %s not found on MOEX, inserting stub", ticker)
                info = {"secid": ticker, "shortname": ticker}
            ensure_security(conn, info)

            df = fetch_candles(ticker, args.date_from, args.till)
            if df.empty:
                logger.warning("No candles for %s", ticker)
                continue

            count = upsert_candles(conn, df)
            total += count
        except Exception:
            logger.exception("Failed to load %s, skipping", ticker)

    conn.close()
    logger.info("Done. Total candles loaded: %d", total)


if __name__ == "__main__":
    main()
