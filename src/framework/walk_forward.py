from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Mapping

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class WalkForwardFold:
    number: int
    mode: str
    train_dates: pd.DatetimeIndex
    test_dates: pd.DatetimeIndex
    train_start: str
    train_end_exclusive: str
    embargo_period: str
    test_start: str
    test_end_exclusive: str


def build_walk_forward_folds(
    index: pd.DatetimeIndex,
    initial_train_months: int,
    test_months: int,
    step_months: int,
    embargo_months: int,
    mode: Literal["rolling", "anchored"],
) -> list[WalkForwardFold]:
    if not isinstance(index, pd.DatetimeIndex):
        raise TypeError("walk-forward index must be a DatetimeIndex")
    if index.empty or not index.is_monotonic_increasing or index.has_duplicates:
        raise ValueError("walk-forward dates must be nonempty, unique, and increasing")
    if any(
        not isinstance(value, int) or value <= 0
        for value in (initial_train_months, test_months, step_months)
    ):
        raise ValueError("training, test, and step lengths must be positive integers")
    if not isinstance(embargo_months, int) or embargo_months < 0:
        raise ValueError("embargo length must be a nonnegative integer")
    if mode not in ("rolling", "anchored"):
        raise ValueError("walk-forward mode must be rolling or anchored")

    periods = index.to_period("M")
    unique_periods = periods.drop_duplicates()
    if len(unique_periods) < initial_train_months + embargo_months + 1:
        raise ValueError("walk-forward data do not cover the initial training window")

    folds: list[WalkForwardFold] = []
    first_test_start = initial_train_months + embargo_months
    fold_number = 1
    test_start_position = first_test_start
    while test_start_position < len(unique_periods):
        train_end_position = test_start_position - embargo_months
        train_start_position = (
            0
            if mode == "anchored"
            else max(0, train_end_position - initial_train_months)
        )
        test_end_position = min(
            test_start_position + test_months,
            len(unique_periods),
        )
        train_periods = unique_periods[train_start_position:train_end_position]
        test_periods = unique_periods[test_start_position:test_end_position]
        train_mask = periods.isin(train_periods)
        test_mask = periods.isin(test_periods)
        train_dates = index[train_mask]
        test_dates = index[test_mask]
        if train_dates.empty or test_dates.empty:
            raise ValueError("walk-forward fold has an empty train or test interval")
        folds.append(
            WalkForwardFold(
                number=fold_number,
                mode=mode,
                train_dates=train_dates,
                test_dates=test_dates,
                train_start=str(train_periods[0]),
                train_end_exclusive=str(unique_periods[train_end_position]),
                embargo_period=str(unique_periods[train_end_position])
                if embargo_months
                else "",
                test_start=str(test_periods[0]),
                test_end_exclusive=(
                    str(unique_periods[test_end_position])
                    if test_end_position < len(unique_periods)
                    else str(unique_periods[-1] + 1)
                ),
            )
        )
        fold_number += 1
        test_start_position += step_months
    return folds


def select_highest_sharpe(
    returns_by_candidate: Mapping[str, pd.Series],
    train_dates: pd.DatetimeIndex,
    periods_per_year: int = 252,
) -> tuple[str, float]:
    if not returns_by_candidate:
        raise ValueError("at least one candidate return stream is required")
    if not isinstance(periods_per_year, int) or periods_per_year <= 0:
        raise ValueError("periods_per_year must be a positive integer")

    scores: list[tuple[float, str]] = []
    for candidate_id, returns in returns_by_candidate.items():
        if not returns.index.equals(train_dates):
            raise ValueError(f"{candidate_id} return dates do not match training dates")
        values = returns.to_numpy(dtype=float)
        if not np.isfinite(values).all():
            raise ValueError(f"{candidate_id} training returns contain nonfinite values")
        deviation = float(returns.std(ddof=1))
        sharpe = (
            float(returns.mean() / deviation * np.sqrt(periods_per_year))
            if deviation > 0
            else float("-inf")
        )
        scores.append((sharpe, candidate_id))
    best_score = max(score for score, _ in scores)
    if not np.isfinite(best_score):
        raise ValueError("no candidate has a finite training Sharpe")
    winner = min(candidate_id for score, candidate_id in scores if score == best_score)
    return winner, best_score
