"""Tests for technical indicators."""

import numpy as np
import pandas as pd

from src.analytics.indicators import (
    annualized_volatility,
    correlation_matrix,
    log_returns,
    moving_averages,
)


def _make_df(secid: str, prices: list[float]) -> pd.DataFrame:
    """Create a simple test DataFrame."""
    dates = pd.date_range("2024-01-01", periods=len(prices), freq="B")
    return pd.DataFrame(
        {
            "secid": secid,
            "trade_date": dates,
            "close": prices,
        }
    )


class TestMovingAverages:
    def test_constant_series_ma_equals_constant(self) -> None:
        df = _make_df("TEST", [100.0] * 30)
        result = moving_averages(df, windows=[20])
        ma_values = result["ma_20"].dropna()
        assert all(abs(v - 100.0) < 1e-10 for v in ma_values)

    def test_ma_window_larger_than_series(self) -> None:
        df = _make_df("TEST", [100.0, 200.0, 300.0])
        result = moving_averages(df, windows=[5])
        assert result["ma_5"].isna().all()  # all NaN when window > series length

    def test_multiple_windows(self) -> None:
        df = _make_df("TEST", list(range(1, 201)))
        result = moving_averages(df, windows=[20, 50])
        assert "ma_20" in result.columns
        assert "ma_50" in result.columns

    def test_groupby_secid(self) -> None:
        df1 = _make_df("A", [10.0] * 25)
        df2 = _make_df("B", [20.0] * 25)
        df = pd.concat([df1, df2], ignore_index=True)
        result = moving_averages(df, windows=[20])
        a_ma = result[result["secid"] == "A"]["ma_20"].dropna()
        b_ma = result[result["secid"] == "B"]["ma_20"].dropna()
        assert all(abs(v - 10.0) < 1e-10 for v in a_ma)
        assert all(abs(v - 20.0) < 1e-10 for v in b_ma)


class TestLogReturns:
    def test_constant_returns_zero(self) -> None:
        df = _make_df("TEST", [100.0] * 10)
        result = log_returns(df)
        non_null = result["log_return"].dropna()
        assert all(abs(v) < 1e-10 for v in non_null)

    def test_doubling_gives_ln2(self) -> None:
        df = _make_df("TEST", [100.0, 200.0])
        result = log_returns(df)
        assert abs(result["log_return"].iloc[1] - np.log(2)) < 1e-10


class TestAnnualizedVolatility:
    def test_zero_volatility_for_constant_series(self) -> None:
        df = _make_df("TEST", [100.0] * 30)
        result = annualized_volatility(df, window=20)
        vol_values = result["volatility"].dropna()
        assert all(abs(v) < 1e-10 for v in vol_values)

    def test_positive_volatility_for_varying_series(self) -> None:
        prices = [100.0 + (i % 2) * 10 for i in range(30)]
        df = _make_df("TEST", prices)
        result = annualized_volatility(df, window=20)
        vol_values = result["volatility"].dropna()
        assert all(v > 0 for v in vol_values)


class TestCorrelationMatrix:
    def test_perfect_correlation_with_self(self) -> None:
        df = _make_df("TEST", list(range(1, 51)))
        corr = correlation_matrix(df)
        assert abs(corr.loc["TEST", "TEST"] - 1.0) < 1e-10

    def test_two_identical_series_corr_one(self) -> None:
        prices = list(range(100, 150))
        df1 = _make_df("A", prices)
        df2 = _make_df("B", prices)
        df = pd.concat([df1, df2], ignore_index=True)
        corr = correlation_matrix(df)
        assert abs(corr.loc["A", "B"] - 1.0) < 1e-10

    def test_matrix_is_symmetric(self) -> None:
        df1 = _make_df("A", [100 + i * 2 for i in range(50)])
        df2 = _make_df("B", [200 - i for i in range(50)])
        df = pd.concat([df1, df2], ignore_index=True)
        corr = correlation_matrix(df)
        assert abs(corr.loc["A", "B"] - corr.loc["B", "A"]) < 1e-10
