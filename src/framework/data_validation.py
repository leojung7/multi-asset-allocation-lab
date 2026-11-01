from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd


def validate_ohlc(
    frame: pd.DataFrame,
    expected_sessions: Sequence[pd.Timestamp],
    maximum_daily_move: float,
) -> list[dict[str, str]]:
    required = {"Open", "High", "Low", "Close"}
    if not required.issubset(frame.columns):
        raise ValueError("OHLC input is missing required price columns")
    if not frame.index.is_monotonic_increasing:
        raise ValueError("OHLC dates must be sorted")
    if not 0 < maximum_daily_move < 1:
        raise ValueError("maximum daily move must be a fraction between zero and one")

    flags: list[dict[str, str]] = []
    if frame.index.has_duplicates:
        duplicated = frame.index[frame.index.duplicated(keep=False)]
        for timestamp in duplicated:
            flags.append(
                {"date": timestamp.date().isoformat(), "reason": "duplicate_session"}
            )

    expected = pd.DatetimeIndex(expected_sessions).normalize()
    actual = pd.DatetimeIndex(frame.index).normalize()
    for missing in expected.difference(actual):
        flags.append(
            {"date": missing.date().isoformat(), "reason": "missing_session"}
        )

    ohlc = frame[["Open", "High", "Low", "Close"]].astype(float)
    invalid = (
        ~ohlc.map(lambda value: pd.notna(value) and value > 0).all(axis=1)
        | (
            ohlc["High"]
            + np.spacing(
                np.maximum(
                    ohlc[["Open", "Low", "Close"]].max(axis=1).abs(),
                    1.0,
                )
            )
            * 2
            < ohlc[["Open", "Low", "Close"]].max(axis=1)
        )
        | (
            ohlc["Low"]
            - np.spacing(
                np.maximum(
                    ohlc[["Open", "High", "Close"]].min(axis=1).abs(),
                    1.0,
                )
            )
            * 2
            > ohlc[["Open", "High", "Close"]].min(axis=1)
        )
    )
    for timestamp in ohlc.index[invalid]:
        flags.append(
            {"date": timestamp.date().isoformat(), "reason": "invalid_ohlc"}
        )

    close = ohlc["Close"]
    daily_moves = close.pct_change(fill_method=None).abs()
    for timestamp in daily_moves.index[daily_moves > maximum_daily_move]:
        flags.append(
            {"date": timestamp.date().isoformat(), "reason": "daily_move_exceeds_limit"}
        )

    unchanged = close.eq(close.shift(1)) & close.notna()
    for timestamp in close.index[unchanged]:
        flags.append(
            {"date": timestamp.date().isoformat(), "reason": "unchanged_close"}
        )

    return flags


def detect_stale_prices(
    close: pd.Series,
    volume: pd.Series,
    minimum_unchanged_streak: int,
) -> list[dict[str, str]]:
    if not close.index.equals(volume.index):
        raise ValueError("close and volume dates must match")
    if not close.index.is_monotonic_increasing or close.index.has_duplicates:
        raise ValueError("stale-price dates must be unique and increasing")
    if (
        not isinstance(minimum_unchanged_streak, int)
        or minimum_unchanged_streak < 1
    ):
        raise ValueError("minimum unchanged streak must be a positive integer")

    prices = pd.to_numeric(close, errors="raise").astype(float)
    volumes = pd.to_numeric(volume, errors="raise").astype(float)
    if not np.isfinite(prices.to_numpy()).all() or (prices <= 0).any():
        raise ValueError("stale-price closes must be finite and positive")
    if not np.isfinite(volumes.to_numpy()).all() or (volumes < 0).any():
        raise ValueError("stale-price volumes must be finite and nonnegative")

    unchanged = prices.eq(prices.shift()) & prices.notna()
    run_lengths = unchanged.groupby((~unchanged).cumsum()).transform("sum")
    stale_streak = unchanged & run_lengths.ge(minimum_unchanged_streak)
    no_volume = unchanged & volumes.eq(0)
    flags: list[dict[str, str]] = []
    for timestamp in close.index[stale_streak]:
        flags.append(
            {
                "date": timestamp.date().isoformat(),
                "reason": "unchanged_close_streak",
            }
        )
    for timestamp in close.index[no_volume]:
        flags.append(
            {
                "date": timestamp.date().isoformat(),
                "reason": "unchanged_close_zero_volume",
            }
        )
    return flags
