from __future__ import annotations

from dataclasses import dataclass
from math import sqrt

import numpy as np
import pandas as pd

from .bootstrap import stationary_bootstrap_indices


@dataclass(frozen=True)
class ExposureBenchmarkResult:
    benchmark_returns: pd.Series
    excess_annual_return: float
    excess_annual_return_ci_lower: float
    excess_annual_return_ci_upper: float
    excess_sharpe: float
    excess_sharpe_ci_lower: float
    excess_sharpe_ci_upper: float
    annual_alpha: float
    annual_alpha_ci_lower: float
    annual_alpha_ci_upper: float
    mean_exposure: float
    replicates: int
    mean_block_length: int
    seed: int
    confidence_level: float


def _as_frame(
    values: pd.Series | pd.DataFrame,
    name: str,
) -> tuple[pd.DataFrame, bool]:
    if isinstance(values, pd.Series):
        frame = values.to_frame(name=values.name or name)
        return frame, True
    if isinstance(values, pd.DataFrame):
        return values.copy(), False
    raise TypeError(f"{name} must be a pandas Series or DataFrame")


def _validate_series(
    values: pd.Series,
    name: str,
    index: pd.Index,
) -> np.ndarray:
    if not values.index.equals(index):
        raise ValueError(f"{name} dates must match asset returns")
    array = values.to_numpy(dtype=float)
    if not np.isfinite(array).all() or (array <= -1.0).any():
        raise ValueError(f"{name} must be finite and greater than -100%")
    return array


def _annualized_return(values: np.ndarray, periods_per_year: int) -> float:
    wealth = float(np.prod(1.0 + values))
    if wealth <= 0.0:
        return -1.0
    return wealth ** (periods_per_year / len(values)) - 1.0


def _annualized_sharpe(
    returns: np.ndarray,
    risk_free: np.ndarray,
    periods_per_year: int,
) -> float:
    excess = returns - risk_free
    deviation = float(np.std(excess, ddof=1))
    if deviation == 0.0:
        return 0.0
    return float(np.mean(excess) / deviation * sqrt(periods_per_year))


def _annual_alpha(
    strategy: np.ndarray,
    benchmark: np.ndarray,
    risk_free: np.ndarray,
    periods_per_year: int,
) -> float:
    benchmark_excess = benchmark - risk_free
    strategy_excess = strategy - risk_free
    centered_benchmark = benchmark_excess - benchmark_excess.mean()
    variance = float(np.dot(centered_benchmark, centered_benchmark))
    beta = (
        float(np.dot(centered_benchmark, strategy_excess - strategy_excess.mean()) / variance)
        if variance > 0.0
        else 0.0
    )
    daily_intercept = float(strategy_excess.mean() - beta * benchmark_excess.mean())
    return daily_intercept * periods_per_year


def _statistics(
    strategy: np.ndarray,
    benchmark: np.ndarray,
    risk_free: np.ndarray,
    periods_per_year: int,
) -> tuple[float, float, float]:
    return (
        _annualized_return(strategy, periods_per_year)
        - _annualized_return(benchmark, periods_per_year),
        _annualized_sharpe(strategy, risk_free, periods_per_year)
        - _annualized_sharpe(benchmark, risk_free, periods_per_year),
        _annual_alpha(strategy, benchmark, risk_free, periods_per_year),
    )


def _confidence_interval(
    values: np.ndarray,
    confidence_level: float,
) -> tuple[float, float]:
    tail = (1.0 - confidence_level) / 2.0
    lower, upper = np.quantile(values, [tail, 1.0 - tail])
    return float(lower), float(upper)


def exposure_matched_benchmark(
    asset_returns: pd.Series | pd.DataFrame,
    position_held: pd.Series | pd.DataFrame,
    strategy_net_return: pd.Series,
    risk_free_return: pd.Series,
    *,
    replicates: int = 10_000,
    mean_block_length: int = 3,
    seed: int = 20261101,
    confidence_level: float = 0.95,
    periods_per_year: int = 252,
) -> ExposureBenchmarkResult:
    assets, _ = _as_frame(asset_returns, "asset return")
    positions, _ = _as_frame(position_held, "position held")

    if not isinstance(assets.index, pd.DatetimeIndex):
        raise TypeError("asset returns must have a DatetimeIndex")
    if assets.empty or not assets.index.is_monotonic_increasing or assets.index.has_duplicates:
        raise ValueError("asset return dates must be nonempty, unique, and increasing")
    if not assets.columns.is_unique or not positions.columns.is_unique:
        raise ValueError("asset and position columns must be unique")
    if not assets.index.equals(positions.index):
        raise ValueError("position dates must exactly match asset returns")
    if assets.shape[1] != positions.shape[1]:
        raise ValueError("asset returns and positions must have matching asset counts")
    if assets.shape[1] == 1:
        positions.columns = assets.columns
    elif not assets.columns.equals(positions.columns):
        raise ValueError("multi-asset positions must match asset columns and order")
    if len(assets) < 3:
        raise ValueError("at least three return observations are required")
    if not isinstance(replicates, int) or replicates <= 0:
        raise ValueError("bootstrap replicates must be a positive integer")
    if not isinstance(mean_block_length, int) or mean_block_length <= 0:
        raise ValueError("mean block length must be a positive integer")
    if not isinstance(seed, int) or seed < 0:
        raise ValueError("bootstrap seed must be a nonnegative integer")
    if not isinstance(periods_per_year, int) or periods_per_year <= 0:
        raise ValueError("periods_per_year must be a positive integer")
    if not 0.0 < confidence_level < 1.0:
        raise ValueError("confidence_level must be strictly between zero and one")

    asset_values = assets.to_numpy(dtype=float)
    position_values = positions.to_numpy(dtype=float)
    if not np.isfinite(asset_values).all() or (asset_values <= -1.0).any():
        raise ValueError("asset returns must be finite and greater than -100%")
    if not np.isfinite(position_values).all():
        raise ValueError("positions must be finite")

    strategy = _validate_series(strategy_net_return, "strategy net return", assets.index)
    risk_free = _validate_series(risk_free_return, "risk-free return", assets.index)
    mean_positions = position_values.mean(axis=0)
    benchmark_values = (
        asset_values @ mean_positions
        + (1.0 - float(mean_positions.sum())) * risk_free
    )
    if not np.isfinite(benchmark_values).all() or (benchmark_values <= -1.0).any():
        raise ValueError("exposure-matched benchmark returns are invalid")

    observed = _statistics(strategy, benchmark_values, risk_free, periods_per_year)
    bootstrap_values = np.empty((replicates, 3), dtype=float)
    batch_size = 256
    for batch_start in range(0, replicates, batch_size):
        batch_end = min(batch_start + batch_size, replicates)
        batch_number = batch_start // batch_size
        batch_seed = int(
            np.random.SeedSequence([seed, batch_number]).generate_state(1)[0]
        )
        sampled_indices = stationary_bootstrap_indices(
            len(strategy),
            batch_end - batch_start,
            mean_block_length,
            batch_seed,
        )
        for offset, indices in enumerate(sampled_indices, start=batch_start):
            resampled_assets = asset_values[indices]
            resampled_positions = position_values[indices]
            resampled_risk_free = risk_free[indices]
            resampled_mean_positions = resampled_positions.mean(axis=0)
            resampled_benchmark = (
                resampled_assets @ resampled_mean_positions
                + (1.0 - float(resampled_mean_positions.sum())) * resampled_risk_free
            )
            bootstrap_values[offset] = _statistics(
                strategy[indices],
                resampled_benchmark,
                resampled_risk_free,
                periods_per_year,
            )

    intervals = [
        _confidence_interval(bootstrap_values[:, position], confidence_level)
        for position in range(3)
    ]
    benchmark_series = pd.Series(
        benchmark_values,
        index=assets.index,
        name="exposure_matched_benchmark",
    )
    return ExposureBenchmarkResult(
        benchmark_returns=benchmark_series,
        excess_annual_return=observed[0],
        excess_annual_return_ci_lower=intervals[0][0],
        excess_annual_return_ci_upper=intervals[0][1],
        excess_sharpe=observed[1],
        excess_sharpe_ci_lower=intervals[1][0],
        excess_sharpe_ci_upper=intervals[1][1],
        annual_alpha=observed[2],
        annual_alpha_ci_lower=intervals[2][0],
        annual_alpha_ci_upper=intervals[2][1],
        mean_exposure=float(mean_positions.sum()),
        replicates=replicates,
        mean_block_length=mean_block_length,
        seed=seed,
        confidence_level=confidence_level,
    )
