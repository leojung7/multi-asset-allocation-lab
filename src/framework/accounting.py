from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

import numpy as np
import pandas as pd

from .backtesting import BacktestResult


@dataclass(frozen=True)
class AccountingResult:
    returns: pd.Series
    target_weights: pd.DataFrame
    executed_weights: pd.DataFrame
    turnover: pd.Series
    costs: pd.Series
    cumulative_return: float


def _maximum_absolute_error(expected: np.ndarray, actual: np.ndarray) -> float:
    if expected.shape != actual.shape:
        raise ValueError("accounting outputs have different shapes")
    expected_missing = np.isnan(expected)
    actual_missing = np.isnan(actual)
    if not np.array_equal(expected_missing, actual_missing):
        raise ValueError("accounting outputs have different missing-value positions")
    present = ~expected_missing
    if not np.isfinite(expected[present]).all() or not np.isfinite(actual[present]).all():
        raise ValueError("accounting outputs contain nonfinite values")
    if not present.any():
        return 0.0
    return float(np.max(np.abs(expected[present] - actual[present])))


def compare_accounting_results(
    engine: BacktestResult,
    audit: AccountingResult,
    tolerance: float,
) -> dict[str, float]:
    if not np.isfinite(tolerance) or tolerance < 0:
        raise ValueError("accounting comparison tolerance must be nonnegative and finite")
    fields = (
        ("daily_returns", engine.returns, audit.returns),
        ("target_weights", engine.target_weights, audit.target_weights),
        ("executed_weights", engine.executed_weights, audit.executed_weights),
        ("turnover", engine.turnover, audit.turnover),
        ("costs", engine.costs, audit.costs),
    )
    errors: dict[str, float] = {}
    for name, engine_values, audit_values in fields:
        if not engine_values.index.equals(audit_values.index):
            raise ValueError(f"{name} accounting dates differ")
        if isinstance(engine_values, pd.DataFrame):
            if not isinstance(audit_values, pd.DataFrame) or not engine_values.columns.equals(
                audit_values.columns
            ):
                raise ValueError(f"{name} accounting assets differ")
        elif isinstance(audit_values, pd.DataFrame):
            raise ValueError(f"{name} accounting output types differ")
        errors[name] = _maximum_absolute_error(
            engine_values.to_numpy(dtype=float),
            audit_values.to_numpy(dtype=float),
        )

    engine_cumulative = float((1.0 + engine.returns).prod() - 1.0)
    errors["cumulative_return"] = abs(engine_cumulative - audit.cumulative_return)
    failed = {name: error for name, error in errors.items() if error > tolerance}
    if failed:
        raise ValueError(f"accounting outputs exceed tolerance: {failed}")
    return errors


def independently_account(
    prices: pd.DataFrame,
    decision_weights: pd.DataFrame,
    initial_weights: Mapping[str, float],
    cost_bps_per_side: float,
) -> AccountingResult:
    if not prices.index.is_monotonic_increasing or prices.index.has_duplicates:
        raise ValueError("accounting input dates must be unique and increasing")
    if set(initial_weights) != set(prices.columns):
        raise ValueError("accounting initial weights must align with price columns")
    if not decision_weights.columns.equals(prices.columns):
        raise ValueError("accounting target weights must align with price columns")

    index = prices.index
    columns = prices.columns
    price_rows = prices.to_numpy(dtype=float)
    targets = decision_weights.to_numpy(dtype=float)
    if not np.isfinite(price_rows).all() or (price_rows <= 0).any():
        raise ValueError("accounting prices must be finite and positive")
    if not np.isfinite(targets).all() or (targets < 0).any():
        raise ValueError("accounting target weights must be finite and nonnegative")
    if (targets.sum(axis=1) > 1.0 + 1e-10).any():
        raise ValueError("accounting target exposure exceeds 100%")

    scheduled: dict[int, np.ndarray] = {}
    positions = {date: idx for idx, date in enumerate(index)}
    for decision_date, weights in decision_weights.iterrows():
        day = positions[decision_date]
        if day + 1 == len(index):
            raise ValueError("accounting decision has no next session")
        scheduled[day + 1] = weights.to_numpy(dtype=float)

    held = np.array([initial_weights[column] for column in columns], dtype=float)
    if (
        not np.isfinite(held).all()
        or (held < 0).any()
        or not np.isclose(held.sum(), 1.0, atol=1e-10, rtol=0.0)
    ):
        raise ValueError("accounting initial exposure is invalid")

    returns_out = np.zeros(len(index), dtype=float)
    target_out = np.full((len(index), len(columns)), np.nan, dtype=float)
    turnover_out = np.zeros(len(index), dtype=float)
    costs_out = np.zeros(len(index), dtype=float)
    weights_out = np.zeros((len(index), len(columns)), dtype=float)
    cost_rate = cost_bps_per_side / 10_000.0

    for day in range(len(index)):
        if day:
            period_returns = price_rows[day] / price_rows[day - 1] - 1.0
            invested = held != 0
            if not np.isfinite(period_returns[invested]).all():
                raise ValueError("accounting held asset has a missing return")
            growth = 1.0 + float(np.sum(held[invested] * period_returns[invested]))
            if not np.isfinite(growth) or growth <= 0:
                raise ValueError("accounting portfolio value became invalid")
            returns_out[day] = growth - 1.0
            held[invested] = held[invested] * (1.0 + period_returns[invested]) / growth

        if day in scheduled:
            desired = scheduled[day]
            target_out[day] = desired
            notional = float(np.abs(desired - held).sum())
            charge = notional * cost_rate
            if charge >= 1.0:
                raise ValueError("accounting costs consume entire portfolio")
            turnover_out[day] = notional
            costs_out[day] = charge
            returns_out[day] -= charge
            held = desired.copy()
        weights_out[day] = held

    daily = pd.Series(returns_out, index=index, name="return")
    return AccountingResult(
        returns=daily,
        target_weights=pd.DataFrame(target_out, index=index, columns=columns),
        executed_weights=pd.DataFrame(weights_out, index=index, columns=columns),
        turnover=pd.Series(turnover_out, index=index, name="turnover"),
        costs=pd.Series(costs_out, index=index, name="cost"),
        cumulative_return=float((1.0 + daily).prod() - 1.0),
    )
