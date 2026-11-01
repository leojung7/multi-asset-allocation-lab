from __future__ import annotations

import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd
import yaml

from src.framework.backtesting import run_backtest
from src.framework.standard_metrics import calculate_standard_metrics

ROOT = Path(__file__).resolve().parents[3]
RISKY_ETFS = ("SPY", "QQQ", "IWM", "EFA", "EEM", "TLT", "IEF", "GLD", "DBC")
BASELINE_STRATEGIES = ("equal_weight", "60_40", "12_month_trend", "W06_lab", "W17")
METRIC_FIELDS = [
    "strategy",
    "calendar",
    "evaluation_start",
    "evaluation_end",
    "observations",
    "annualized_net_return",
    "net_sharpe_zero_risk_free",
    "max_drawdown",
    "annualized_turnover",
    "average_drawdown",
    "longest_drawdown_sessions",
    "longest_recovery_sessions",
    "turnover_per_rebalance",
    "maximum_rebalance_turnover",
    "annualized_costs",
    "cumulative_costs",
    "cash_exposure_average",
    "cash_exposure_maximum",
    "cash_exposure_minimum",
    "share_days_with_cash",
    "effective_holdings_average",
    "maximum_single_weight",
    "volatility",
    "downside_deviation",
    "sortino",
    "calmar",
    "up_capture_vs_benchmark",
    "down_capture_vs_benchmark",
    "best_calendar_year",
    "worst_calendar_year",
    "share_positive_months",
    "share_positive_years",
    "worst_month",
    "worst_quarter",
    "worst_rolling_12m_return",
    "worst_rolling_36m_return",
    "rolling_3y_return",
    "rolling_5y_return",
]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_csv_once(path: Path, fields: list[str], rows: list[dict[str, object]]) -> None:
    if path.exists():
        raise FileExistsError(f"refusing to overwrite immutable baseline output: {path.name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)


def _last_sessions(index: pd.DatetimeIndex, calendar: str) -> pd.DatetimeIndex:
    periods = index.to_period("M" if calendar == "monthly" else "Q")
    return pd.DatetimeIndex(
        [index[periods == period][-1] for period in periods.drop_duplicates()]
    )


def _initial_cash(columns: pd.Index, cash_proxy: str) -> dict[str, float]:
    return {str(column): float(column == cash_proxy) for column in columns}


def _month_end_prices(prices: pd.DataFrame) -> pd.DataFrame:
    periods = prices.index.to_period("M")
    return prices.groupby(periods).tail(1).set_index(periods.drop_duplicates())


def _monthly_momentum(monthly: pd.DataFrame, lookback_months: int) -> pd.DataFrame:
    return monthly / monthly.shift(lookback_months) - 1.0


def _decision_weights(
    prices: pd.DataFrame,
    decision_dates: pd.DatetimeIndex,
    strategy: str,
    cash_proxy: str,
) -> pd.DataFrame:
    weights = pd.DataFrame(0.0, index=decision_dates, columns=prices.columns)
    weights[cash_proxy] = 1.0
    risky = list(RISKY_ETFS)
    monthly = _month_end_prices(prices)
    momentum = _monthly_momentum(monthly, 12)
    month_positions = {period: position for position, period in enumerate(monthly.index)}
    daily_returns = prices.pct_change(fill_method=None)
    sma_50 = prices.rolling(50, min_periods=50).mean()
    sma_200 = prices.rolling(200, min_periods=200).mean()

    for decision_date in decision_dates:
        row = weights.loc[decision_date].copy()
        if strategy == "equal_weight":
            row.loc[risky] = 1.0 / len(risky)
            row[cash_proxy] = 0.0
        elif strategy == "60_40":
            row.loc["SPY"] = 0.60
            row.loc["IEF"] = 0.40
            row[cash_proxy] = 0.0
        elif strategy == "12_month_trend":
            period = decision_date.to_period("M")
            position = month_positions.get(period)
            if position is None or position < 12:
                raise ValueError("12-month trend signal lacks a full monthly lookback")
            current_returns = momentum.iloc[position]
            cash_return = float(current_returns[cash_proxy])
            active = [
                symbol
                for symbol in risky
                if pd.notna(current_returns[symbol]) and current_returns[symbol] > cash_return
            ]
            if active:
                row.loc[active] = 1.0 / len(risky)
                row[cash_proxy] = 1.0 - len(active) / len(risky)
        elif strategy == "W06_lab":
            if pd.isna(sma_200.at[decision_date, "SPY"]):
                raise ValueError("W06-lab signal lacks its 200-session lookback")
            if prices.at[decision_date, "SPY"] > sma_200.at[decision_date, "SPY"]:
                basket = ("SPY", "QQQ", "IWM", "EFA", "EEM", "GLD", "DBC")
                row.loc[list(basket)] = 1.0 / len(basket)
                row[cash_proxy] = 0.0
            else:
                row.loc["IEF"] = 0.50
                row[cash_proxy] = 0.50
        elif strategy == "W17":
            if sma_50.loc[decision_date, list(risky)].isna().any() or sma_200.loc[
                decision_date, list(risky)
            ].isna().any():
                raise ValueError("W17 signal lacks its moving-average lookback")
            active = [
                symbol
                for symbol in risky
                if sma_50.at[decision_date, symbol] > sma_200.at[decision_date, symbol]
            ]
            if active:
                position = prices.index.get_loc(decision_date)
                if position < 63:
                    raise ValueError("W17 volatility estimate lacks 63 prior sessions")
                trailing = daily_returns.iloc[position - 63 : position].loc[:, active]
                portfolio_history = trailing.mean(axis=1)
                annualized_volatility = float(portfolio_history.std(ddof=1) * np.sqrt(252))
                exposure = (
                    1.0
                    if annualized_volatility <= 0
                    else min(1.0, 0.10 / annualized_volatility)
                )
                row.loc[active] = exposure / len(active)
                row[cash_proxy] = 1.0 - exposure
        else:
            raise ValueError(f"unknown baseline strategy: {strategy}")
        if not np.isclose(row.sum(), 1.0, atol=1e-10, rtol=0.0):
            raise ValueError(f"{strategy} weights do not sum to 100%")
        weights.loc[decision_date] = row
    return weights


def _strategy_result(
    prices: pd.DataFrame,
    evaluation_start: pd.Timestamp,
    calendar: str,
    strategy: str,
    cash_proxy: str,
    cost_bps_per_side: float,
) -> tuple[pd.Series, pd.DataFrame, pd.Series, pd.Series]:
    schedule = _last_sessions(prices.index, calendar)
    schedule = schedule[(schedule >= evaluation_start) & (schedule < prices.index[-1])]
    targets = _decision_weights(prices, schedule, strategy, cash_proxy)
    result = run_backtest(
        prices,
        targets,
        _initial_cash(prices.columns, cash_proxy),
        cost_bps_per_side=cost_bps_per_side,
    )
    return (
        result.returns.loc[evaluation_start:],
        result.executed_weights.loc[evaluation_start:],
        result.turnover.loc[evaluation_start:],
        result.costs.loc[evaluation_start:],
    )


def _append_sensitivity_registry_entry(path: Path) -> None:
    fields = [
        "trial_id",
        "role",
        "strategy",
        "lookback_months",
        "top_k",
        "calendar",
        "cost_bps_per_side",
        "status",
    ]
    with path.open("r", encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != fields:
            raise ValueError("trial registry schema changed")
        existing = list(reader)
    trial_id = "P2-BASELINE-CLASS-D-EXCLUSION-SENSITIVITY"
    if any(row["trial_id"] == trial_id for row in existing):
        raise ValueError("sensitivity trial is already registered; refusing duplicate run")
    with path.open("a", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="raise")
        writer.writerow(
            {
                "trial_id": trial_id,
                "role": "descriptive_non_candidate",
                "strategy": "baseline_metrics_excluding_class_d_return_dates",
                "lookback_months": "",
                "top_k": "",
                "calendar": "monthly_and_quarterly",
                "cost_bps_per_side": "5",
                "status": "registered",
            }
        )


def main() -> int:
    settings = yaml.safe_load(
        (ROOT / "config" / "research_settings.yaml").read_text(encoding="utf-8")
    )
    universe = yaml.safe_load((ROOT / "config" / "universe.yaml").read_text(encoding="utf-8"))
    version = settings["dataset_version"]
    dataset_path = ROOT / "data" / "processed" / f"{version}.parquet"
    provenance_path = ROOT / "data" / "manifests" / "datasets.csv"
    dispositions_path = ROOT / "data" / "manifests" / "flag_dispositions.csv"
    registry_path = ROOT / "experiments" / "preregistration" / "trial_registry.csv"
    if not dataset_path.is_file():
        raise FileNotFoundError(f"configured development dataset is missing: {version}")
    dataset_hash = _sha256(dataset_path)
    with provenance_path.open("r", encoding="utf-8", newline="") as stream:
        records = list(csv.DictReader(stream))
    matching = [
        row for row in records
        if row["path"] == f"data/processed/{version}.parquet"
    ]
    if len(matching) != 1 or matching[0]["sha256"] != dataset_hash:
        raise ValueError("development dataset hash does not match provenance manifest")

    if universe["risky_etfs"] != list(RISKY_ETFS):
        raise ValueError("configured risky-asset universe differs from baseline implementation")
    cash_proxy = str(settings["cash_proxy"])
    symbols = [*RISKY_ETFS, cash_proxy]
    long_prices = pd.read_parquet(dataset_path, columns=["date", "symbol", "Close"])
    if long_prices["date"].isna().any() or long_prices["symbol"].isna().any():
        raise ValueError("development dataset contains missing date or symbol values")
    if long_prices.duplicated(["date", "symbol"]).any():
        raise ValueError("development dataset contains duplicate symbol dates")
    first_valid_path = ROOT / "data" / "manifests" / f"first_valid_dates_{version}.csv"
    first_valid = pd.read_csv(first_valid_path)
    if set(first_valid["symbol"]) != set(symbols):
        raise ValueError("first-valid-date manifest does not cover the configured universe")
    first_dates = pd.to_datetime(first_valid["first_valid_date"])
    common_start = max(first_dates)
    prices = long_prices.pivot(index="date", columns="symbol", values="Close").sort_index()
    prices = prices.reindex(columns=symbols).astype(float)
    prices = prices.loc[prices.index >= common_start]
    if common_start not in prices.index:
        raise ValueError("common-coverage start is absent from the development dataset")
    if prices.isna().any().any() or not np.isfinite(prices.to_numpy()).all():
        raise ValueError("common instrument coverage contains missing or nonfinite prices")
    if (prices <= 0).any().any():
        raise ValueError("development dataset contains nonpositive prices")
    dev_end = pd.Timestamp(settings["development_end"])
    if prices.index.max() > dev_end:
        raise ValueError("development dataset contains observations after DEV_END")

    lookback_start = common_start + pd.DateOffset(months=12)
    eligible = prices.index[prices.index >= lookback_start]
    if eligible.empty:
        raise ValueError("development data has no post-lookback evaluation coverage")
    evaluation_start = eligible[0]
    evaluation_end = prices.index[-1]

    price_returns = prices.pct_change(fill_method=None)
    evaluation_returns = price_returns.loc[evaluation_start:]
    if evaluation_returns.isna().any().any():
        raise ValueError("evaluation returns contain missing values")
    if len(evaluation_returns) <= 3 * 252:
        raise ValueError("common development evaluation window is unexpectedly short")

    disps = pd.read_csv(dispositions_path)
    original_events = disps.loc[
        (disps["dataset_version"] == version)
        & (disps["rule"] == "daily_move_exceeds_limit")
        & (disps["class"] == "D")
    ]
    event_pairs = set(zip(original_events["symbol"], original_events["date"], strict=True))
    expected_pairs = {
        ("EFA", "2008-10-13"),
        ("EEM", "2008-10-13"),
        ("EEM", "2008-10-15"),
        ("EEM", "2008-10-28"),
    }
    if event_pairs != expected_pairs:
        raise ValueError("Class D event set differs from owner-accepted observations")
    event_dates = sorted({pd.Timestamp(day) for _, day in event_pairs})

    baselines_dir = ROOT / "results" / "baselines"
    standard_path = baselines_dir / f"standard_metrics_{version}.csv"
    sensitivity_path = baselines_dir / f"class_d_exclusion_sensitivity_{version}.csv"
    matrix_path = baselines_dir / f"universe_correlations_{version}.csv"
    rolling_path = baselines_dir / f"rolling_36m_correlations_{version}.csv"
    freeze_path = ROOT / "data" / "manifests" / f"development_freeze_{version}.json"
    for path in (standard_path, sensitivity_path, matrix_path, rolling_path, freeze_path):
        if path.exists():
            raise FileExistsError(f"refusing to overwrite frozen Phase 2 output: {path.name}")

    metrics_rows: list[dict[str, object]] = []
    sensitivity_rows: list[dict[str, object]] = []
    cost = float(settings["base_cost_bps_per_side"])
    for strategy in BASELINE_STRATEGIES:
        for calendar in ("monthly", "quarterly"):
            returns, weights, turnover, costs = _strategy_result(
                prices,
                evaluation_start,
                calendar,
                strategy,
                cash_proxy,
                cost,
            )
            benchmark = price_returns.loc[returns.index, "SPY"]
            cash_returns = price_returns.loc[returns.index, cash_proxy]
            metrics = calculate_standard_metrics(
                returns,
                weights,
                turnover,
                costs,
                cash_returns,
                benchmark,
                cash_proxy,
            )
            metrics_rows.append(
                {
                    "strategy": strategy,
                    "calendar": calendar,
                    "evaluation_start": returns.index[0].date().isoformat(),
                    "evaluation_end": returns.index[-1].date().isoformat(),
                    "observations": len(returns),
                    **metrics,
                }
            )
            sensitivity_mask = ~returns.index.isin(event_dates)
            if int(sensitivity_mask.sum()) != len(returns) - len(event_dates):
                raise ValueError("Class D sensitivity dates do not align with evaluation stream")
            sensitivity_returns = returns.loc[sensitivity_mask]
            sensitivity_weights = weights.loc[sensitivity_mask]
            sensitivity_turnover = turnover.loc[sensitivity_mask]
            sensitivity_costs = costs.loc[sensitivity_mask]
            sensitivity_metrics = calculate_standard_metrics(
                sensitivity_returns,
                sensitivity_weights,
                sensitivity_turnover,
                sensitivity_costs,
                cash_returns.loc[sensitivity_mask],
                benchmark.loc[sensitivity_mask],
                cash_proxy,
            )
            sensitivity_rows.append(
                {
                    "trial_id": "P2-BASELINE-CLASS-D-EXCLUSION-SENSITIVITY",
                    "strategy": strategy,
                    "calendar": calendar,
                    "excluded_class_d_asset_return_pairs": len(event_pairs),
                    "excluded_portfolio_return_sessions": len(event_dates),
                    "observations": len(sensitivity_returns),
                    **sensitivity_metrics,
                }
            )

    _write_csv_once(standard_path, METRIC_FIELDS, metrics_rows)
    sensitivity_fields = [
        "trial_id",
        "strategy",
        "calendar",
        "excluded_class_d_asset_return_pairs",
        "excluded_portfolio_return_sessions",
        "observations",
        *METRIC_FIELDS[5:],
    ]
    _write_csv_once(sensitivity_path, sensitivity_fields, sensitivity_rows)
    _append_sensitivity_registry_entry(registry_path)

    correlation_matrix = evaluation_returns.corr()
    matrix_rows = [
        {"asset": asset, **{column: float(correlation_matrix.at[asset, column]) for column in symbols}}
        for asset in symbols
    ]
    _write_csv_once(matrix_path, ["asset", *symbols], matrix_rows)
    rolling_rows: list[dict[str, object]] = []
    rolling_window = 36 * 21
    for first_position, asset_a in enumerate(symbols):
        for asset_b in symbols[first_position + 1 :]:
            series = evaluation_returns[asset_a].rolling(
                rolling_window,
                min_periods=rolling_window,
            ).corr(evaluation_returns[asset_b])
            for timestamp, value in series.dropna().items():
                rolling_rows.append(
                    {
                        "date": timestamp.date().isoformat(),
                        "asset_a": asset_a,
                        "asset_b": asset_b,
                        "correlation": float(value),
                    }
                )
    _write_csv_once(
        rolling_path,
        ["date", "asset_a", "asset_b", "correlation"],
        rolling_rows,
    )

    source_commit = subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    config_hashes = {
        path.as_posix(): _sha256(ROOT / path)
        for path in (
            Path("config") / "research_settings.yaml",
            Path("config") / "universe.yaml",
            Path("experiments") / "preregistration" / "preregistration.md",
            Path("experiments") / "preregistration" / "trial_registry.csv",
        )
    }
    freeze = {
        "dataset_version": version,
        "dataset_path": (Path("data") / "processed" / f"{version}.parquet").as_posix(),
        "dataset_sha256": dataset_hash,
        "provenance_sha256": matching[0]["sha256"],
        "source_commit_before_baselines": source_commit,
        "frozen_at": datetime.now(timezone.utc).isoformat(),
        "common_universe": symbols,
        "common_coverage_start": prices.index[0].date().isoformat(),
        "evaluation_start_after_12_month_lookback": evaluation_start.date().isoformat(),
        "development_end": evaluation_end.date().isoformat(),
        "common_sessions": len(prices),
        "evaluation_sessions": len(evaluation_returns),
        "missing_common_prices": 0,
        "adjustment_method": "Yahoo Finance via yfinance auto_adjust=True; adjusted Close",
        "base_cost_bps_per_side": cost,
        "class_d_observations": [
            {"symbol": symbol, "date": day}
            for symbol, day in sorted(event_pairs)
        ],
        "class_d_limitation": (
            "Four EFA/EEM observations were not independently corroborated and remain "
            "documented as Class D."
        ),
        "configuration_sha256": config_hashes,
        "baseline_metrics_path": standard_path.relative_to(ROOT).as_posix(),
        "class_d_sensitivity_path": sensitivity_path.relative_to(ROOT).as_posix(),
        "correlation_matrix_path": matrix_path.relative_to(ROOT).as_posix(),
        "rolling_correlations_path": rolling_path.relative_to(ROOT).as_posix(),
    }
    with freeze_path.open("x", encoding="utf-8") as stream:
        json.dump(freeze, stream, indent=2, sort_keys=True)
        stream.write("\n")

    print(
        f"Phase 2 baselines: strategies={len(BASELINE_STRATEGIES)} calendars=2 "
        f"metrics={len(metrics_rows)} evaluation={evaluation_start.date()}..{evaluation_end.date()} "
        f"sessions={len(evaluation_returns)} dataset_sha256={dataset_hash}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
