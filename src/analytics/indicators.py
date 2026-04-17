"""Technical indicators: moving averages, volatility, correlations (pandas)."""

import numpy as np
import pandas as pd


def moving_averages(df: pd.DataFrame, windows: list[int] | None = None) -> pd.DataFrame:
    """Calculate moving averages for close prices.

    Args:
        df: DataFrame with columns [secid, trade_date, close].
        windows: List of MA windows (default: [20, 50, 200]).

    Returns:
        Original DataFrame with added MA columns (ma_20, ma_50, ma_200).
    """
    if windows is None:
        windows = [20, 50, 200]

    result = df.copy()
    for w in windows:
        result[f"ma_{w}"] = result.groupby("secid")["close"].transform(
            lambda s: s.rolling(window=w).mean()
        )
    return result


def log_returns(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate log returns per security.

    Args:
        df: DataFrame with columns [secid, trade_date, close].

    Returns:
        DataFrame with added 'log_return' column.
    """
    result = df.copy()
    result["log_return"] = result.groupby("secid")["close"].transform(
        lambda s: np.log(s / s.shift(1))
    )
    return result


def annualized_volatility(
    df: pd.DataFrame, window: int = 20, trading_days: int = 252
) -> pd.DataFrame:
    """Calculate annualized rolling volatility.

    Formula: std(log_returns) * sqrt(252)

    Args:
        df: DataFrame with columns [secid, trade_date, close].
        window: Rolling window for std calculation.
        trading_days: Number of trading days per year.

    Returns:
        DataFrame with added 'volatility' column.
    """
    result = log_returns(df)
    result["volatility"] = result.groupby("secid")["log_return"].transform(
        lambda s: s.rolling(window=window).std() * np.sqrt(trading_days)
    )
    return result


def correlation_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """Build correlation matrix of daily log returns across securities.

    Args:
        df: DataFrame with columns [secid, trade_date, close].

    Returns:
        Correlation matrix (secid × secid).
    """
    returns_df = log_returns(df)
    pivot = returns_df.pivot_table(index="trade_date", columns="secid", values="log_return")
    return pivot.corr()
