from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

import numpy as np
import pandas as pd


class BacktestInputError(ValueError):
    pass


@dataclass(frozen=True)
class BacktestResult:
    returns: pd.Series
    target_weights: pd.DataFrame
    executed_weights: pd.DataFrame
    turnover: pd.Series
    costs: pd.Series


def _validate_weights(
    weights: pd.DataFrame,
    columns: pd.Index,
    tolerance: float,
) -> None:
    if not weights.columns.equals(columns):
        raise BacktestInputError("weight columns must match price columns and order")
    values = weights.to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise BacktestInputError("weights must be finite")
    if (values < -tolerance).any():
        raise BacktestInputError("short positions are not supported")
    if not np.allclose(values.sum(axis=1), 1.0, atol=tolerance, rtol=0.0):
        raise BacktestInputError("weights must fully allocate to the supplied assets")


def run_backtest(
    prices: pd.DataFrame,
    decision_weights: pd.DataFrame,
    initial_weights: Mapping[str, float],
    cost_bps_per_side: float,
    execution_lag_sessions: int = 1,
    tolerance: float = 1e-10,
) -> BacktestResult:
    if prices.empty or prices.columns.empty:
        raise BacktestInputError("prices must contain at least one asset and session")
    if not prices.index.is_monotonic_increasing or prices.index.has_duplicates:
        raise BacktestInputError("price dates must be unique and increasing")
    if not decision_weights.index.is_monotonic_increasing or decision_weights.index.has_duplicates:
        raise BacktestInputError("decision dates must be unique and increasing")
    if not decision_weights.index.isin(prices.index).all():
        raise BacktestInputError("every decision date must exist in the price index")
    if not np.isfinite(cost_bps_per_side) or cost_bps_per_side < 0:
        raise BacktestInputError("cost must be a nonnegative finite number of basis points")
    if not isinstance(execution_lag_sessions, int) or execution_lag_sessions < 0:
        raise BacktestInputError("execution lag must be a nonnegative integer")
    if set(initial_weights) != set(prices.columns):
        raise BacktestInputError("initial weights must include every price column")

    initial = pd.Series(initial_weights, index=prices.columns, dtype=float)
    if not np.isfinite(initial.to_numpy()).all() or (initial < -tolerance).any():
        raise BacktestInputError("initial weights must be finite and nonnegative")
    if not np.isclose(initial.sum(), 1.0, atol=tolerance, rtol=0.0):
        raise BacktestInputError("initial weights must fully allocate to the supplied assets")
    _validate_weights(decision_weights, prices.columns, tolerance)

    price_values = prices.to_numpy(dtype=float)
    if not np.isfinite(price_values).all() or (price_values <= 0).any():
        raise BacktestInputError("prices must be finite and positive")
    asset_returns = np.zeros_like(price_values)
    asset_returns[1:] = price_values[1:] / price_values[:-1] - 1.0
    target_values = np.full_like(price_values, np.nan)
    date_positions = {date: position for position, date in enumerate(prices.index)}
    for decision_date, weights in decision_weights.iterrows():
        decision_position = date_positions[decision_date]
        execution_position = decision_position + execution_lag_sessions
        if execution_position >= len(prices.index):
            raise BacktestInputError("a decision has no next-session execution date")
        if np.isfinite(target_values[execution_position]).any():
            raise BacktestInputError("multiple decisions map to the same execution session")
        target_values[execution_position] = weights.to_numpy(dtype=float)

    executed_values = np.zeros_like(price_values)
    turnover_values = np.zeros(len(prices.index), dtype=float)
    cost_values = np.zeros(len(prices.index), dtype=float)
    portfolio_return_values = np.zeros(len(prices.index), dtype=float)
    current_weights = initial.to_numpy(dtype=float, copy=True)
    cost_rate = cost_bps_per_side / 10_000.0

    for position, current_date in enumerate(prices.index):
        if position:
            row_returns = asset_returns[position]
            active = np.abs(current_weights) > tolerance
            if not np.isfinite(row_returns[active]).all():
                raise BacktestInputError("held asset has a missing return")
            gross_return = float(np.dot(current_weights[active], row_returns[active]))
            wealth_factor = 1.0 + gross_return
            if not np.isfinite(wealth_factor) or wealth_factor <= 0:
                raise BacktestInputError("portfolio value became nonpositive or nonfinite")
            portfolio_return_values[position] = gross_return
            current_weights[active] *= (1.0 + row_returns[active]) / wealth_factor

        target = target_values[position]
        if np.isfinite(target).all():
            traded_notional = float(np.abs(target - current_weights).sum())
            day_cost = traded_notional * cost_rate
            if day_cost >= 1.0:
                raise BacktestInputError("execution costs consume the entire portfolio")
            turnover_values[position] = traded_notional
            cost_values[position] = day_cost
            portfolio_return_values[position] -= day_cost
            current_weights = target.copy()

        executed_values[position] = current_weights

    return BacktestResult(
        returns=pd.Series(portfolio_return_values, index=prices.index, name="return"),
        target_weights=pd.DataFrame(target_values, index=prices.index, columns=prices.columns),
        executed_weights=pd.DataFrame(executed_values, index=prices.index, columns=prices.columns),
        turnover=pd.Series(turnover_values, index=prices.index, name="turnover"),
        costs=pd.Series(cost_values, index=prices.index, name="cost"),
    )
