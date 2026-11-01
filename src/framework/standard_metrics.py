from __future__ import annotations

from collections.abc import Mapping

import numpy as np
import pandas as pd


def _annualized_return(returns: pd.Series, periods_per_year: int) -> float:
    if returns.empty:
        return float("nan")
    wealth = float((1.0 + returns).prod())
    if wealth <= 0:
        return -1.0
    return wealth ** (periods_per_year / len(returns)) - 1.0


def _rolling_worst_return(returns: pd.Series, window: int) -> float:
    if len(returns) < window:
        return float("nan")
    rolling_wealth = (1.0 + returns).rolling(window).apply(np.prod, raw=True)
    return float((rolling_wealth - 1.0).min())


def _drawdown_statistics(returns: pd.Series) -> tuple[float, float, int, float]:
    wealth = (1.0 + returns).cumprod()
    peaks = wealth.cummax()
    drawdown = wealth / peaks - 1.0
    underwater = drawdown < 0
    durations: list[int] = []
    recovery_lengths: list[int] = []
    start: int | None = None
    peak_position = 0
    peak_positions: list[int] = []

    for position, is_underwater in enumerate(underwater.to_numpy()):
        if not is_underwater:
            if start is not None:
                durations.append(position - start)
                recovery_lengths.append(position - peak_position)
                start = None
            peak_position = position
        elif start is None:
            start = position
    if start is not None:
        durations.append(len(returns) - start)

    average_drawdown = float(drawdown[drawdown < 0].mean()) if underwater.any() else 0.0
    longest_drawdown = max(durations, default=0)
    longest_recovery = max(recovery_lengths, default=float("nan"))
    return (
        float(drawdown.min()),
        average_drawdown,
        longest_drawdown,
        float(longest_recovery),
    )


def _capture(
    returns: pd.Series,
    benchmark_returns: pd.Series,
    direction: str,
) -> float:
    if direction == "up":
        mask = benchmark_returns > 0
    elif direction == "down":
        mask = benchmark_returns < 0
    else:
        raise ValueError("capture direction must be 'up' or 'down'")
    if not mask.any():
        return float("nan")
    benchmark_mean = float(benchmark_returns.loc[mask].mean())
    if benchmark_mean == 0:
        return float("nan")
    return float(100.0 * returns.loc[mask].mean() / benchmark_mean)


def calculate_standard_metrics(
    returns: pd.Series,
    executed_weights: pd.DataFrame,
    turnover: pd.Series,
    costs: pd.Series,
    cash_proxy_returns: pd.Series,
    benchmark_returns: pd.Series,
    cash_proxy: str,
    periods_per_year: int = 252,
) -> Mapping[str, float]:
    if not isinstance(returns.index, pd.DatetimeIndex):
        raise TypeError("returns must have a DatetimeIndex")
    if returns.empty or not returns.index.is_monotonic_increasing or returns.index.has_duplicates:
        raise ValueError("returns dates must be nonempty, unique, and increasing")
    if not isinstance(periods_per_year, int) or periods_per_year <= 0:
        raise ValueError("periods_per_year must be a positive integer")
    if cash_proxy not in executed_weights.columns:
        raise ValueError("cash proxy is missing from executed weights")

    aligned = {
        "weights": executed_weights,
        "turnover": turnover,
        "costs": costs,
        "cash_proxy_returns": cash_proxy_returns,
        "benchmark_returns": benchmark_returns,
    }
    for name, series in aligned.items():
        if not series.index.equals(returns.index):
            raise ValueError(f"{name} dates must match return dates")

    values = returns.to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values <= -1.0).any():
        raise ValueError("returns must be finite and greater than -100%")
    for name, series in (
        ("cash_proxy_returns", cash_proxy_returns),
        ("benchmark_returns", benchmark_returns),
    ):
        series_values = series.to_numpy(dtype=float)
        if not np.isfinite(series_values).all() or (series_values <= -1.0).any():
            raise ValueError(f"{name} must be finite and greater than -100%")
    weight_values = executed_weights.to_numpy(dtype=float)
    if not np.isfinite(weight_values).all() or (weight_values < -1e-10).any():
        raise ValueError("executed weights must be finite and nonnegative")
    if not np.allclose(weight_values.sum(axis=1), 1.0, atol=1e-8, rtol=0.0):
        raise ValueError("executed weights must sum to 100%")
    if not np.isfinite(turnover.to_numpy(dtype=float)).all() or (turnover < 0).any():
        raise ValueError("turnover must be finite and nonnegative")
    if not np.isfinite(costs.to_numpy(dtype=float)).all() or (costs < 0).any():
        raise ValueError("costs must be finite and nonnegative")

    years = len(returns) / periods_per_year
    daily_volatility = float(returns.std(ddof=1))
    volatility = daily_volatility * np.sqrt(periods_per_year)
    sharpe = (
        float(returns.mean() / daily_volatility * np.sqrt(periods_per_year))
        if daily_volatility > 0
        else float("nan")
    )
    downside = np.minimum(values, 0.0)
    downside_deviation = float(np.sqrt(np.mean(downside**2)) * np.sqrt(periods_per_year))
    sortino = (
        float(returns.mean() * periods_per_year / downside_deviation)
        if downside_deviation > 0
        else float("nan")
    )
    annualized_return = _annualized_return(returns, periods_per_year)
    max_drawdown, average_drawdown, longest_drawdown, recovery_time = (
        _drawdown_statistics(returns)
    )
    annualized_turnover = float(turnover.sum() / years)
    rebalance_turnover = turnover.loc[turnover > 0]
    weights = executed_weights
    cash = weights[cash_proxy]
    effective_holdings = 1.0 / weights.pow(2).sum(axis=1)

    monthly_returns = (1.0 + returns).groupby(returns.index.to_period("M")).prod() - 1.0
    quarterly_returns = (1.0 + returns).groupby(returns.index.to_period("Q")).prod() - 1.0
    yearly_returns = (1.0 + returns).groupby(returns.index.to_period("Y")).prod() - 1.0
    return {
        "annualized_net_return": annualized_return,
        "net_sharpe_zero_risk_free": sharpe,
        "max_drawdown": max_drawdown,
        "average_drawdown": average_drawdown,
        "longest_drawdown_sessions": float(longest_drawdown),
        "longest_recovery_sessions": recovery_time,
        "annualized_turnover": annualized_turnover,
        "turnover_per_rebalance": (
            float(rebalance_turnover.mean()) if not rebalance_turnover.empty else 0.0
        ),
        "maximum_rebalance_turnover": (
            float(rebalance_turnover.max()) if not rebalance_turnover.empty else 0.0
        ),
        "annualized_costs": float(costs.sum() / years),
        "cumulative_costs": float(costs.sum()),
        "cash_exposure_average": float(cash.mean()),
        "cash_exposure_maximum": float(cash.max()),
        "cash_exposure_minimum": float(cash.min()),
        "share_days_with_cash": float((cash > 1e-10).mean()),
        "effective_holdings_average": float(effective_holdings.mean()),
        "maximum_single_weight": float(weights.max(axis=1).max()),
        "volatility": float(volatility),
        "downside_deviation": downside_deviation,
        "sortino": sortino,
        "calmar": (
            float(annualized_return / abs(max_drawdown))
            if max_drawdown < 0
            else float("nan")
        ),
        "up_capture_vs_benchmark": _capture(returns, benchmark_returns, "up"),
        "down_capture_vs_benchmark": _capture(returns, benchmark_returns, "down"),
        "best_calendar_year": float(yearly_returns.max()),
        "worst_calendar_year": float(yearly_returns.min()),
        "share_positive_months": float((monthly_returns > 0).mean()),
        "share_positive_years": float((yearly_returns > 0).mean()),
        "worst_month": float(monthly_returns.min()),
        "worst_quarter": float(quarterly_returns.min()),
        "worst_rolling_12m_return": _rolling_worst_return(returns, periods_per_year),
        "worst_rolling_36m_return": _rolling_worst_return(returns, 3 * periods_per_year),
        "rolling_3y_return": _rolling_worst_return(returns, 3 * periods_per_year),
        "rolling_5y_return": _rolling_worst_return(returns, 5 * periods_per_year),
    }
