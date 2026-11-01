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
