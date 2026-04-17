"""MOEX ISS API client for fetching historical candle data."""

import logging
import time

import pandas as pd
import requests

logger = logging.getLogger(__name__)

ISS_BASE_URL = "https://iss.moex.com/iss"
CANDLES_URL = (
    ISS_BASE_URL + "/engines/stock/markets/shares/boards/TQBR/securities/{secid}/candles.json"
)
SECURITIES_URL = ISS_BASE_URL + "/engines/stock/markets/shares/boards/TQBR/securities.json"
PAGE_SIZE = 500
REQUEST_DELAY = 0.2
MAX_RETRIES = 3


def _parse_iss_response(data: dict[str, object], block: str) -> list[dict[str, object]]:
    """Parse ISS JSON format {block: {columns: [...], data: [[...]]}} into list of dicts."""
    block_data = data[block]
    columns: list[str] = block_data["columns"]  # type: ignore[index]
    rows: list[list[object]] = block_data["data"]  # type: ignore[index]
    return [dict(zip(columns, row)) for row in rows]


def _request_with_retry(url: str, params: dict[str, str | int]) -> dict[str, object]:
    """Make a GET request with exponential backoff on 5xx/connection errors."""
    last_exc: Exception | None = None
    for attempt in range(MAX_RETRIES):
        try:
            resp = requests.get(url, params=params, timeout=30)
        except (requests.ConnectionError, requests.Timeout) as exc:
            last_exc = exc
            wait = 2**attempt
            logger.warning(
                "Connection error on attempt %d/%d, retrying in %ds: %s",
                attempt + 1,
                MAX_RETRIES,
                wait,
                exc,
            )
            time.sleep(wait)
            continue
        if resp.status_code < 500:
            resp.raise_for_status()
            result: dict[str, object] = resp.json()
            return result
        wait = 2**attempt
        logger.warning(
            "ISS returned %d, retry %d/%d in %ds",
            resp.status_code,
            attempt + 1,
            MAX_RETRIES,
            wait,
        )
        time.sleep(wait)
    if last_exc is not None:
        raise last_exc
    resp.raise_for_status()
    result = resp.json()
    return result


def fetch_candles(secid: str, date_from: str, date_till: str) -> pd.DataFrame:
    """Fetch daily candles for a single security with pagination."""
    all_rows: list[dict[str, object]] = []
    start = 0

    while True:
        params: dict[str, str | int] = {
            "from": date_from,
            "till": date_till,
            "interval": 24,
            "start": start,
        }
        logger.info("Fetching %s candles, offset=%d", secid, start)
        data = _request_with_retry(CANDLES_URL.format(secid=secid), params)
        rows = _parse_iss_response(data, "candles")

        if not rows:
            break

        all_rows.extend(rows)
        start += PAGE_SIZE
        time.sleep(REQUEST_DELAY)

    if not all_rows:
        return pd.DataFrame()

    df = pd.DataFrame(all_rows)
    df = df.rename(columns={"begin": "trade_date"})
    df["trade_date"] = pd.to_datetime(df["trade_date"]).dt.date
    df["secid"] = secid
    df = df[["secid", "trade_date", "open", "high", "low", "close", "volume", "value"]]
    return df


def fetch_security_info(secid: str) -> dict[str, object] | None:
    """Fetch security metadata from MOEX ISS."""
    params: dict[str, str | int] = {}
    data = _request_with_retry(SECURITIES_URL, params)
    rows = _parse_iss_response(data, "securities")
    for row in rows:
        if row.get("SECID") == secid:
            return {
                "secid": row["SECID"],
                "shortname": row.get("SHORTNAME", secid),
                "sector": None,
                "lot_size": row.get("LOTSIZE"),
                "first_trade": None,
            }
    return None
