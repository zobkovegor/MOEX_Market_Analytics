"""Tests for MOEX ISS API client with mocked requests."""

from unittest.mock import MagicMock, patch

from src.loader.iss_client import _parse_iss_response, fetch_candles


def _make_candles_response(rows: list[list[object]]) -> dict[str, object]:
    """Helper: build ISS-format candles response."""
    return {
        "candles": {
            "columns": ["open", "close", "high", "low", "value", "volume", "begin", "end"],
            "data": rows,
        }
    }


class TestParseIssResponse:
    def test_empty_data(self) -> None:
        data = _make_candles_response([])
        result = _parse_iss_response(data, "candles")
        assert result == []

    def test_single_row(self) -> None:
        data = _make_candles_response(
            [[100.0, 105.0, 110.0, 95.0, 1e9, 50000, "2024-01-10 00:00:00", "2024-01-10 23:59:59"]]
        )
        result = _parse_iss_response(data, "candles")
        assert len(result) == 1
        assert result[0]["open"] == 100.0
        assert result[0]["close"] == 105.0
        assert result[0]["begin"] == "2024-01-10 00:00:00"

    def test_multiple_rows(self) -> None:
        data = _make_candles_response(
            [
                [
                    100.0,
                    105.0,
                    110.0,
                    95.0,
                    1e9,
                    50000,
                    "2024-01-10 00:00:00",
                    "2024-01-10 23:59:59",
                ],
                [
                    105.0,
                    103.0,
                    106.0,
                    101.0,
                    8e8,
                    40000,
                    "2024-01-11 00:00:00",
                    "2024-01-11 23:59:59",
                ],
            ]
        )
        result = _parse_iss_response(data, "candles")
        assert len(result) == 2


class TestFetchCandles:
    @patch("src.loader.iss_client.time.sleep")
    @patch("src.loader.iss_client.requests.get")
    def test_single_page(self, mock_get: MagicMock, mock_sleep: MagicMock) -> None:
        response1 = MagicMock()
        response1.status_code = 200
        response1.json.return_value = _make_candles_response(
            [
                [
                    100.0,
                    105.0,
                    110.0,
                    95.0,
                    1e9,
                    50000,
                    "2024-01-10 00:00:00",
                    "2024-01-10 23:59:59",
                ],
            ]
        )
        response2 = MagicMock()
        response2.status_code = 200
        response2.json.return_value = _make_candles_response([])

        mock_get.side_effect = [response1, response2]

        df = fetch_candles("SBER", "2024-01-01", "2024-12-31")
        assert len(df) == 1
        assert df.iloc[0]["secid"] == "SBER"
        expected_cols = ["secid", "trade_date", "open", "high", "low", "close", "volume", "value"]
        assert list(df.columns) == expected_cols

    @patch("src.loader.iss_client.time.sleep")
    @patch("src.loader.iss_client.requests.get")
    def test_empty_response(self, mock_get: MagicMock, mock_sleep: MagicMock) -> None:
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = _make_candles_response([])
        mock_get.return_value = response

        df = fetch_candles("FAKE", "2024-01-01", "2024-12-31")
        assert df.empty

    @patch("src.loader.iss_client.time.sleep")
    @patch("src.loader.iss_client.requests.get")
    def test_retry_on_500(self, mock_get: MagicMock, mock_sleep: MagicMock) -> None:
        error_response = MagicMock()
        error_response.status_code = 500

        ok_response = MagicMock()
        ok_response.status_code = 200
        ok_response.json.return_value = _make_candles_response(
            [
                [
                    100.0,
                    105.0,
                    110.0,
                    95.0,
                    1e9,
                    50000,
                    "2024-01-10 00:00:00",
                    "2024-01-10 23:59:59",
                ],
            ]
        )
        empty_response = MagicMock()
        empty_response.status_code = 200
        empty_response.json.return_value = _make_candles_response([])

        mock_get.side_effect = [error_response, ok_response, empty_response]

        df = fetch_candles("SBER", "2024-01-01", "2024-12-31")
        assert len(df) == 1

    @patch("src.loader.iss_client.time.sleep")
    @patch("src.loader.iss_client.requests.get")
    def test_pagination(self, mock_get: MagicMock, mock_sleep: MagicMock) -> None:
        page1 = MagicMock()
        page1.status_code = 200
        page1.json.return_value = _make_candles_response(
            [
                [
                    100.0,
                    105.0,
                    110.0,
                    95.0,
                    1e9,
                    50000,
                    f"2024-01-{i:02d} 00:00:00",
                    f"2024-01-{i:02d} 23:59:59",
                ]
                for i in range(10, 15)
            ]
        )
        page2 = MagicMock()
        page2.status_code = 200
        page2.json.return_value = _make_candles_response(
            [
                [
                    100.0,
                    105.0,
                    110.0,
                    95.0,
                    1e9,
                    50000,
                    "2024-01-20 00:00:00",
                    "2024-01-20 23:59:59",
                ],
            ]
        )
        empty = MagicMock()
        empty.status_code = 200
        empty.json.return_value = _make_candles_response([])

        mock_get.side_effect = [page1, page2, empty]

        df = fetch_candles("SBER", "2024-01-01", "2024-12-31")
        assert len(df) == 6
