from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from typing import Any, Literal

import numpy as np
import pandas as pd
import yaml

from src.framework.backtesting import run_backtest
from src.framework.bootstrap import (
    paired_stationary_bootstrap,
    stationary_bootstrap_indices,
)
from src.framework.deflated_sharpe import deflated_sharpe_confidence
from src.framework.registry import load_registry
from src.framework.standard_metrics import calculate_standard_metrics
from src.framework.walk_forward import (
    WalkForwardFold,
    build_walk_forward_folds,
    select_highest_sharpe,
)
from src.studies.w04.phase2_baselines import (
    BASELINE_STRATEGIES,
    METRIC_FIELDS,
    ROOT,
    RISKY_ETFS,
    _initial_cash,
    _last_sessions,
    _month_end_prices,
    _sha256,
    _strategy_result,
    _write_csv_once,
)

DATASET_SHA256 = "2136781cc21c4329f6f8ede7aa5e0432596925df148ac67232bbd9616c1e6221"
BOOTSTRAP_REPLICATES = 10_000
BOOTSTRAP_SEED = 20261101
WALK_FORWARD_INITIAL_TRAIN_MONTHS = 60
WALK_FORWARD_TEST_MONTHS = 12
WALK_FORWARD_STEP_MONTHS = 12
WALK_FORWARD_EMBARGO_MONTHS = 1
PRIMARY_COMPARATORS = (
    "equal_weight",
    "60_40",
    "12_month_trend",
    "W06_lab",
    "W17",
)
DESCRIPTIVE_CONTROL = "SPY_buy_hold"
BASELINE_OUTPUT_STRATEGIES = (*PRIMARY_COMPARATORS, DESCRIPTIVE_CONTROL)
OUTPUT_DIRECTORY = ROOT / "results" / "phase3"
RESULTS_DIRECTORY = ROOT / "results"


@dataclass(frozen=True)
class TrialConfig:
    trial_id: str
    role: str
    strategy: str
    lookbacks: tuple[int, ...]
    top_k: int
    calendar: str


@dataclass(frozen=True)
class RunData:
    returns: pd.Series
    weights: pd.DataFrame
    turnover: pd.Series
    costs: pd.Series


def _read_yaml(path: Path) -> dict[str, Any]:
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError(f"expected a YAML mapping in {path.name}")
    return loaded


def _read_configs(registry_path: Path) -> tuple[list[TrialConfig], dict[str, dict[str, str]]]:
    records = load_registry(registry_path, "trial_id")
    configs: list[TrialConfig] = []
    for row in records.values():
        if row["role"] not in ("primary", "robustness"):
            continue
        lookback_field = row["lookback_months"]
        lookbacks = (
            tuple(int(value) for value in lookback_field.split("+"))
            if "+" in lookback_field
            else (int(lookback_field),)
        )
        configs.append(
            TrialConfig(
                trial_id=row["trial_id"],
                role=row["role"],
                strategy=row["strategy"],
                lookbacks=lookbacks,
                top_k=int(row["top_k"]),
                calendar=row["calendar"],
            )
        )
    primary = [config for config in configs if config.role == "primary"]
    robustness = [config for config in configs if config.role == "robustness"]
    if len(primary) != 16 or len(robustness) != 4:
        raise ValueError("trial registry does not contain the preregistered 16+4 W04 grid")
    if {config.calendar for config in configs} != {"monthly", "quarterly"}:
        raise ValueError("trial registry calendars differ from the preregistered grid")
    if set(PRIMARY_COMPARATORS) - set(BASELINE_STRATEGIES):
        raise ValueError("a preregistered comparator has no baseline implementation")
    return configs, records


def _month_momentum(prices: pd.DataFrame) -> dict[int, pd.DataFrame]:
    monthly = _month_end_prices(prices)
    return {
        horizon: monthly / monthly.shift(horizon) - 1.0
        for horizon in (3, 6, 9, 12)
    }


def _w04_decision_weights(
    prices: pd.DataFrame,
    decision_dates: pd.DatetimeIndex,
    config: TrialConfig,
    risky: tuple[str, ...],
    cash_proxy: str,
    relative_momentum_only: bool = False,
) -> pd.DataFrame:
    columns = [*risky, cash_proxy]
    targets = pd.DataFrame(0.0, index=decision_dates, columns=columns)
    targets[cash_proxy] = 1.0
    momenta = _month_momentum(prices.loc[:, columns])
    monthly_index = next(iter(momenta.values())).index
    month_positions = {period: position for position, period in enumerate(monthly_index)}

    for decision_date in decision_dates:
        row = targets.loc[decision_date].copy()
        position = month_positions.get(decision_date.to_period("M"))
        if position is None:
            raise ValueError("W04 decision date is absent from month-end prices")
        window_returns = [momenta[horizon].iloc[position] for horizon in config.lookbacks]
        scores = pd.concat(window_returns, axis=1).mean(axis=1)
        cash_score = float(scores[cash_proxy])
        eligible = [
            symbol
            for symbol in risky
            if pd.notna(scores[symbol])
            and (relative_momentum_only or float(scores[symbol]) > cash_score)
        ]
        ranked = sorted(eligible, key=lambda symbol: (-float(scores[symbol]), symbol))
        selected = ranked[: config.top_k]
        if selected:
            row.loc[selected] = 1.0 / config.top_k
            row[cash_proxy] = 1.0 - len(selected) / config.top_k
        if not np.isclose(row.sum(), 1.0, atol=1e-10, rtol=0.0):
            raise ValueError(f"{config.trial_id} weights do not sum to 100%")
        targets.loc[decision_date] = row
    return targets


def _run_w04(
    prices: pd.DataFrame,
    evaluation_start: pd.Timestamp,
    config: TrialConfig,
    cash_proxy: str,
    cost_bps_per_side: float,
    risky: tuple[str, ...] = RISKY_ETFS,
    relative_momentum_only: bool = False,
) -> tuple[RunData, pd.DataFrame]:
    schedule = _last_sessions(prices.index, config.calendar)
    schedule = schedule[(schedule >= evaluation_start) & (schedule < prices.index[-1])]
    targets = _w04_decision_weights(
        prices,
        schedule,
        config,
        risky,
        cash_proxy,
        relative_momentum_only,
    )
    result = run_backtest(
        prices.loc[:, [*risky, cash_proxy]],
        targets,
        _initial_cash(pd.Index([*risky, cash_proxy]), cash_proxy),
        cost_bps_per_side=cost_bps_per_side,
    )
    return (
        RunData(
            result.returns.loc[evaluation_start:],
            result.executed_weights.loc[evaluation_start:],
            result.turnover.loc[evaluation_start:],
            result.costs.loc[evaluation_start:],
        ),
        targets,
    )


def _run_targets(
    prices: pd.DataFrame,
    targets: pd.DataFrame,
    cash_proxy: str,
    cost_bps_per_side: float,
    evaluation_start: pd.Timestamp,
) -> RunData:
    result = run_backtest(
        prices,
        targets,
        _initial_cash(prices.columns, cash_proxy),
        cost_bps_per_side=cost_bps_per_side,
    )
    return RunData(
        result.returns.loc[evaluation_start:],
        result.executed_weights.loc[evaluation_start:],
        result.turnover.loc[evaluation_start:],
        result.costs.loc[evaluation_start:],
    )


def _metrics_row(
    stream: str,
    strategy: str,
    trial_id: str,
    calendar: str,
    run: RunData,
    prices: pd.DataFrame,
    cash_proxy: str,
) -> dict[str, object]:
    benchmark = prices.pct_change(fill_method=None).loc[run.returns.index, "SPY"]
    cash = prices.pct_change(fill_method=None).loc[run.returns.index, cash_proxy]
    metrics = calculate_standard_metrics(
        run.returns,
        run.weights,
        run.turnover,
        run.costs,
        cash,
        benchmark,
        cash_proxy,
    )
    return {
        "stream": stream,
        "strategy": strategy,
        "trial_id": trial_id,
        "calendar": calendar,
        "evaluation_start": run.returns.index[0].date().isoformat(),
        "evaluation_end": run.returns.index[-1].date().isoformat(),
        "observations": len(run.returns),
        **metrics,
    }


def _slice_run(run: RunData, dates: pd.DatetimeIndex) -> RunData:
    return RunData(
        run.returns.loc[dates],
        run.weights.loc[dates],
        run.turnover.loc[dates],
        run.costs.loc[dates],
    )


def _annualized_return(values: pd.Series) -> float:
    if values.empty:
        return float("nan")
    wealth = float(np.prod(1.0 + values.to_numpy(dtype=float)))
    if wealth <= 0:
        return -1.0
    return wealth ** (252.0 / len(values)) - 1.0


def _calendar_returns(values: pd.Series) -> pd.Series:
    return (1.0 + values).groupby(values.index.to_period("Y")).prod() - 1.0


def _build_folds(
    evaluation_index: pd.DatetimeIndex,
    primary_configs: list[TrialConfig],
    primary_runs: dict[str, RunData],
    mode: Literal["rolling", "anchored"],
) -> tuple[list[WalkForwardFold], list[dict[str, object]], dict[int, str]]:
    folds = build_walk_forward_folds(
        evaluation_index,
        WALK_FORWARD_INITIAL_TRAIN_MONTHS,
        WALK_FORWARD_TEST_MONTHS,
        WALK_FORWARD_STEP_MONTHS,
        WALK_FORWARD_EMBARGO_MONTHS,
        mode,
    )
    returns_by_candidate = {
        config.trial_id: primary_runs[config.trial_id].returns
        for config in primary_configs
    }
    fold_rows: list[dict[str, object]] = []
    selected: dict[int, str] = {}
    for fold in folds:
        train_streams = {
            trial_id: returns.loc[fold.train_dates]
            for trial_id, returns in returns_by_candidate.items()
        }
        winner, training_sharpe = select_highest_sharpe(
            train_streams,
            fold.train_dates,
        )
        selected[fold.number] = winner
        fold_rows.append(
            {
                "mode": mode,
                "fold": fold.number,
                "selected_trial_id": winner,
                "training_net_sharpe": training_sharpe,
                "train_start_period": fold.train_start,
                "train_end_exclusive": fold.train_end_exclusive,
                "embargo_period": fold.embargo_period,
                "test_start_period": fold.test_start,
                "test_end_exclusive": fold.test_end_exclusive,
                "test_sessions": len(fold.test_dates),
                "partial_final_fold": (
                    len(fold.test_dates.to_period("M").unique())
                    < WALK_FORWARD_TEST_MONTHS
                ),
            }
        )
    return folds, fold_rows, selected


def _walk_forward_run(
    prices: pd.DataFrame,
    evaluation_start: pd.Timestamp,
    configs: list[TrialConfig],
    folds: list[WalkForwardFold],
    selected: dict[int, str],
    target_frames: dict[str, pd.DataFrame],
    cash_proxy: str,
    cost_bps_per_side: float,
    baseline_targets: dict[str, dict[str, pd.DataFrame]] | None = None,
    baseline_strategy: str | None = None,
) -> tuple[RunData, pd.DatetimeIndex]:
    config_by_id = {config.trial_id: config for config in configs}
    decision_choice: dict[pd.Timestamp, tuple[int, str]] = {}
    calendar_choice: dict[pd.Timestamp, tuple[int, str]] = {}
    for fold in folds:
        trial_id = selected[fold.number]
        config = config_by_id[trial_id]
        allowed_periods = set(fold.test_dates.to_period("M").unique())
        if fold.embargo_period:
            allowed_periods.add(pd.Period(fold.embargo_period, freq="M"))
        schedule = _last_sessions(prices.index, config.calendar)
        for decision_date in schedule:
            if decision_date < evaluation_start or decision_date >= prices.index[-1]:
                continue
            if decision_date.to_period("M") in allowed_periods:
                decision_choice[decision_date] = (fold.number, trial_id)
                calendar_choice[decision_date] = (fold.number, config.calendar)

    if baseline_strategy is None:
        rows: list[pd.Series] = []
        for decision_date in sorted(decision_choice):
            _, trial_id = decision_choice[decision_date]
            rows.append(target_frames[trial_id].loc[decision_date])
        targets = pd.DataFrame(
            rows,
            index=pd.DatetimeIndex(sorted(decision_choice)),
            columns=prices.columns,
        )
    else:
        if baseline_targets is None:
            raise ValueError("baseline target streams are required for matched controls")
        chosen_dates: list[pd.Timestamp] = []
        chosen_rows: list[pd.Series] = []
        for calendar in ("monthly", "quarterly"):
            schedule = _last_sessions(prices.index, calendar)
            for decision_date in schedule:
                if decision_date not in calendar_choice:
                    continue
                if calendar_choice[decision_date][1] == calendar:
                    chosen_dates.append(decision_date)
                    chosen_rows.append(
                        baseline_targets[baseline_strategy][calendar].loc[decision_date]
                    )
        order = np.argsort(chosen_dates)
        targets = pd.DataFrame(
            [chosen_rows[position] for position in order],
            index=pd.DatetimeIndex([chosen_dates[position] for position in order]),
            columns=prices.columns,
        )
    if targets.empty or targets.index.has_duplicates:
        raise ValueError("walk-forward target schedule is empty or duplicated")
    result = _run_targets(prices, targets, cash_proxy, cost_bps_per_side, evaluation_start)
    oos_dates = pd.DatetimeIndex(
        sorted(date for fold in folds for date in fold.test_dates)
    )
    if oos_dates.has_duplicates:
        raise ValueError("walk-forward test folds overlap")
    expected_periods = evaluation_index_periods = prices.index[
        (prices.index >= evaluation_start)
    ].to_period("M").unique()
    first_test_period = folds[0].test_dates[0].to_period("M")
    expected_test_periods = evaluation_index_periods[
        evaluation_index_periods >= first_test_period
    ]
    if not np.array_equal(oos_dates.to_period("M").unique(), expected_test_periods):
        raise ValueError("walk-forward test folds leave a gap or extend outside development")
    return result, oos_dates


def _monthly_excess(returns: pd.Series, cash_returns: pd.Series) -> np.ndarray:
    monthly_returns = (1.0 + returns).groupby(returns.index.to_period("M")).prod() - 1.0
    monthly_cash = (1.0 + cash_returns).groupby(cash_returns.index.to_period("M")).prod() - 1.0
    return (monthly_returns - monthly_cash).to_numpy(dtype=float)


def _sharpe(values: np.ndarray, periods_per_year: int = 12) -> float:
    deviation = float(np.std(values, ddof=1))
    return (
        float(np.mean(values) / deviation * np.sqrt(periods_per_year))
        if deviation > 0
        else float("nan")
    )


def _d1_pair(
    asset_returns: pd.Series,
    portfolio_returns: pd.Series,
    cash_returns: pd.Series,
    replicates: int,
    seed: int,
) -> dict[str, float]:
    asset = _monthly_excess(asset_returns, cash_returns)
    portfolio = _monthly_excess(portfolio_returns, cash_returns)
    if asset.shape != portfolio.shape or len(asset) < 3:
        raise ValueError("D-1 paired monthly excess returns are misaligned")
    correlation = float(np.corrcoef(asset, portfolio)[0, 1])
    sr_asset = _sharpe(asset)
    sr_portfolio = _sharpe(portfolio)
    observed_m = sr_asset - correlation * sr_portfolio
    indices = stationary_bootstrap_indices(len(asset), replicates, 3, seed)
    boot_asset = asset[indices]
    boot_portfolio = portfolio[indices]
    asset_means = boot_asset.mean(axis=1)
    portfolio_means = boot_portfolio.mean(axis=1)
    asset_std = boot_asset.std(axis=1, ddof=1)
    portfolio_std = boot_portfolio.std(axis=1, ddof=1)
    asset_sharpes = np.divide(
        asset_means * np.sqrt(12),
        asset_std,
        out=np.full(replicates, np.nan),
        where=asset_std > 0,
    )
    portfolio_sharpes = np.divide(
        portfolio_means * np.sqrt(12),
        portfolio_std,
        out=np.full(replicates, np.nan),
        where=portfolio_std > 0,
    )
    correlations = np.sum(
        (boot_asset - asset_means[:, np.newaxis])
        * (boot_portfolio - portfolio_means[:, np.newaxis]),
        axis=1,
    ) / (len(asset) - 1)
    correlations /= asset_std * portfolio_std
    correlations[~np.isfinite(correlations)] = np.nan
    m_values = asset_sharpes - correlations * portfolio_sharpes
    lower, upper = np.nanquantile(m_values, [0.025, 0.975])
    return {
        "asset_excess_sharpe": sr_asset,
        "portfolio_excess_sharpe": sr_portfolio,
        "correlation": correlation,
        "M": float(observed_m),
        "M_ci_95_lower": float(lower),
        "M_ci_95_upper": float(upper),
    }


def _holm_adjust(p_values: dict[str, float]) -> dict[str, float]:
    ordered = sorted(p_values.items(), key=lambda item: (item[1], item[0]))
    adjusted: dict[str, float] = {}
    running_maximum = 0.0
    count = len(ordered)
    for position, (name, p_value) in enumerate(ordered):
        running_maximum = max(running_maximum, (count - position) * p_value)
        adjusted[name] = min(1.0, running_maximum)
    return adjusted


def _metric_difference(
    candidate: RunData,
    comparator: RunData,
) -> tuple[float, float, float]:
    candidate_return = _annualized_return(candidate.returns)
    comparator_return = _annualized_return(comparator.returns)
    return candidate_return - comparator_return, candidate_return, comparator_return


def _write_rows(path: Path, fields: list[str], rows: list[dict[str, object]]) -> None:
    _write_csv_once(path, fields, rows)


def _run_fingerprint(paths: list[Path], dataset_hash: str) -> tuple[str, dict[str, str]]:
    hashes = {path.relative_to(ROOT).as_posix(): _sha256(path) for path in paths}
    payload = json.dumps(
        {"dataset_sha256": dataset_hash, "inputs": hashes},
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    return hashlib.sha256(payload).hexdigest(), hashes


def _reuse_completed_run(fingerprint: str) -> bool:
    manifest_path = OUTPUT_DIRECTORY / "phase3_manifest.json"
    if not OUTPUT_DIRECTORY.exists():
        return False
    if not manifest_path.is_file():
        raise FileExistsError("Phase 3 output directory exists without a completion manifest")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("input_fingerprint") != fingerprint:
        raise ValueError("existing Phase 3 cache does not match frozen inputs and code")
    for name, expected_hash in manifest["output_sha256"].items():
        path = OUTPUT_DIRECTORY / name
        if not path.is_file() or _sha256(path) != expected_hash:
            raise ValueError(f"Phase 3 cached output failed verification: {name}")
    print(
        f"Phase 3 cache reused: outputs={len(manifest['output_sha256'])} "
        f"dataset_sha256={manifest['dataset_sha256']}"
    )
    return True


def _store_outputs(
    outputs: dict[str, tuple[list[str], list[dict[str, object]]]],
    json_outputs: dict[str, dict[str, object]],
    report: str,
    fingerprint: str,
    input_hashes: dict[str, str],
    dataset_hash: str,
    source_commit: str,
) -> None:
    RESULTS_DIRECTORY.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".phase3-stage-", dir=RESULTS_DIRECTORY) as temp:
        stage = Path(temp) / "phase3"
        stage.mkdir()
        for name, (fields, rows) in outputs.items():
            _write_rows(stage / name, fields, rows)
        for name, value in json_outputs.items():
            (stage / name).write_text(
                json.dumps(value, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
        (stage / "phase3_report.md").write_text(report, encoding="utf-8")
        output_hashes = {
            path.name: _sha256(path)
            for path in stage.iterdir()
            if path.name != "phase3_manifest.json"
        }
        manifest = {
            "phase": 3,
            "dataset_version": "dev_v3",
            "dataset_sha256": dataset_hash,
            "source_commit": source_commit,
            "input_fingerprint": fingerprint,
            "input_sha256": input_hashes,
            "output_sha256": output_hashes,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "development_end": "2020-12-31",
            "holdout_accessed": False,
        }
        (stage / "phase3_manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        os.replace(stage, OUTPUT_DIRECTORY)


def main() -> int:
    settings_path = ROOT / "config" / "research_settings.yaml"
    universe_path = ROOT / "config" / "universe.yaml"
    registry_path = ROOT / "experiments" / "preregistration" / "trial_registry.csv"
    preregistration_path = ROOT / "experiments" / "preregistration" / "preregistration.md"
    stress_path = ROOT / "config" / "stress_periods.yaml"
    freeze_path = ROOT / "data" / "manifests" / "development_freeze_dev_v3.json"
    dataset_path = ROOT / "data" / "processed" / "dev_v3.parquet"
    baseline_metrics_path = ROOT / "results" / "baselines" / "standard_metrics_dev_v3.csv"
    baseline_correlations_path = ROOT / "results" / "baselines" / "universe_correlations_dev_v3.csv"
    baseline_rolling_correlations_path = ROOT / "results" / "baselines" / "rolling_36m_correlations_dev_v3.csv"
    first_valid_path = ROOT / "data" / "manifests" / "first_valid_dates_dev_v3.csv"
    input_paths = [
        settings_path,
        universe_path,
        registry_path,
        preregistration_path,
        stress_path,
        freeze_path,
        first_valid_path,
        baseline_metrics_path,
        baseline_correlations_path,
        baseline_rolling_correlations_path,
        Path(__file__),
        Path(__file__).with_name("phase2_baselines.py"),
        Path(__file__).parents[2] / "framework" / "backtesting.py",
        Path(__file__).parents[2] / "framework" / "registry.py",
        Path(__file__).parents[2] / "framework" / "walk_forward.py",
        Path(__file__).parents[2] / "framework" / "bootstrap.py",
        Path(__file__).parents[2] / "framework" / "deflated_sharpe.py",
        Path(__file__).parents[2] / "framework" / "standard_metrics.py",
    ]
    if not dataset_path.is_file():
        raise FileNotFoundError("frozen development dataset dev_v3 is missing")
    dataset_hash = _sha256(dataset_path)
    if dataset_hash != DATASET_SHA256:
        raise ValueError("development dataset differs from the owner-approved frozen hash")
    freeze = json.loads(freeze_path.read_text(encoding="utf-8"))
    if freeze["dataset_sha256"] != dataset_hash:
        raise ValueError("Phase 2 freeze does not match the development dataset")
    for relative_path, expected_hash in freeze["configuration_sha256"].items():
        if _sha256(ROOT / relative_path) != expected_hash:
            raise ValueError(f"Phase 2 frozen configuration changed: {relative_path}")
    input_fingerprint, input_hashes = _run_fingerprint(input_paths, dataset_hash)
    if _reuse_completed_run(input_fingerprint):
        return 0

    settings = _read_yaml(settings_path)
    universe = _read_yaml(universe_path)
    stress_periods = _read_yaml(stress_path)["periods"]
    configs, registry = _read_configs(registry_path)
    primary_configs = [config for config in configs if config.role == "primary"]
    base_cost = float(settings["base_cost_bps_per_side"])
    sensitivity_costs = [float(cost) for cost in settings["sensitivity_cost_bps_per_side"]]
    cost_levels = sorted(set([base_cost, *sensitivity_costs]))
    ten_bps_cost = next((cost for cost in sensitivity_costs if cost == 10.0), None)
    if ten_bps_cost is None:
        raise ValueError("configured cost sensitivities do not include the preregistered 10 bps")
    for row in registry.values():
        if row["role"] in ("primary", "robustness") and float(row["cost_bps_per_side"]) != base_cost:
            raise ValueError("registered W04 trial cost differs from the frozen base cost")
    if set(universe["risky_etfs"]) != set(RISKY_ETFS):
        raise ValueError("configured universe differs from the frozen baseline universe")

    long_prices = pd.read_parquet(dataset_path, columns=["date", "symbol", "Close"])
    if long_prices.duplicated(["date", "symbol"]).any():
        raise ValueError("development dataset contains duplicate symbol dates")
    symbols = [*RISKY_ETFS, settings["cash_proxy"]]
    first_valid = pd.read_csv(ROOT / "data" / "manifests" / "first_valid_dates_dev_v3.csv")
    common_start = pd.to_datetime(first_valid["first_valid_date"]).max()
    prices = long_prices.pivot(index="date", columns="symbol", values="Close").sort_index()
    prices = prices.reindex(columns=symbols).loc[lambda frame: frame.index >= common_start]
    if prices.isna().any().any() or (prices <= 0).any().any():
        raise ValueError("common development price panel is incomplete or invalid")
    if common_start.date().isoformat() != freeze["common_coverage_start"]:
        raise ValueError("first-valid-date manifest differs from the Phase 2 freeze")
    if prices.index.max() > pd.Timestamp(settings["development_end"]):
        raise ValueError("development panel contains observations after DEV_END")
    evaluation_start = pd.Timestamp(freeze["evaluation_start_after_12_month_lookback"])
    evaluation_end = pd.Timestamp(freeze["development_end"])
    evaluation_index = prices.index[(prices.index >= evaluation_start) & (prices.index <= evaluation_end)]
    if not evaluation_index.equals(prices.index[prices.index >= evaluation_start]):
        raise ValueError("evaluation index differs from the frozen development end")
    cash_proxy = str(settings["cash_proxy"])
    price_returns = prices.pct_change(fill_method=None)
    evaluation_returns = price_returns.loc[evaluation_index]
    if evaluation_returns.isna().any().any():
        raise ValueError("evaluation return matrix contains missing values")

    base_runs: dict[str, RunData] = {}
    target_frames: dict[str, pd.DataFrame] = {}
    grid_rows: list[dict[str, object]] = []
    cost_rows: list[dict[str, object]] = []
    baseline_runs: dict[tuple[str, str], RunData] = {}
    baseline_targets: dict[str, dict[str, pd.DataFrame]] = {}
    bootstrap_rows: list[dict[str, object]] = []
    for strategy in BASELINE_OUTPUT_STRATEGIES:
        baseline_targets[strategy] = {}
        for calendar in ("monthly", "quarterly"):
            schedule = _last_sessions(prices.index, calendar)
            schedule = schedule[(schedule >= evaluation_start) & (schedule < prices.index[-1])]
            if strategy == DESCRIPTIVE_CONTROL:
                weights = pd.DataFrame(0.0, index=schedule, columns=prices.columns)
                weights["SPY"] = 1.0
                baseline_targets[strategy][calendar] = weights
            else:
                from src.studies.w04.phase2_baselines import _decision_weights

                baseline_targets[strategy][calendar] = _decision_weights(
                    prices,
                    schedule,
                    strategy,
                    cash_proxy,
                )
            baseline_runs[(strategy, calendar)] = _run_targets(
                prices,
                baseline_targets[strategy][calendar],
                cash_proxy,
                base_cost,
                evaluation_start,
            )
            for cost in cost_levels:
                run = (
                    baseline_runs[(strategy, calendar)]
                    if cost == base_cost
                    else _run_targets(
                        prices,
                        baseline_targets[strategy][calendar],
                        cash_proxy,
                        cost,
                        evaluation_start,
                    )
                )
                cost_rows.append(
                    _metrics_row(
                        "F",
                        strategy,
                        f"BASELINE-{strategy}-{calendar}",
                        calendar,
                        run,
                        prices,
                        cash_proxy,
                    )
                    | {"cost_bps_per_side": cost}
                )

    prior_baseline_rows = pd.read_csv(baseline_metrics_path).set_index(["strategy", "calendar"])
    for (strategy, calendar), run in baseline_runs.items():
        if strategy not in PRIMARY_COMPARATORS:
            continue
        current_metrics = calculate_standard_metrics(
            run.returns,
            run.weights,
            run.turnover,
            run.costs,
            price_returns.loc[run.returns.index, cash_proxy],
            price_returns.loc[run.returns.index, "SPY"],
            cash_proxy,
        )
        prior = prior_baseline_rows.loc[(strategy, calendar)]
        for field in (
            "annualized_net_return",
            "net_sharpe_zero_risk_free",
            "max_drawdown",
            "annualized_turnover",
        ):
            if not np.isclose(
                float(current_metrics[field]),
                float(prior[field]),
                atol=1e-11,
                rtol=0.0,
            ):
                raise ValueError(f"recomputed {strategy}/{calendar} differs from Phase 2")

    for config in configs:
        base_run, target = _run_w04(
            prices,
            evaluation_start,
            config,
            cash_proxy,
            base_cost,
        )
        base_runs[config.trial_id] = base_run
        target_frames[config.trial_id] = target
        grid_rows.append(
            _metrics_row(
                "F",
                config.strategy,
                config.trial_id,
                config.calendar,
                base_run,
                prices,
                cash_proxy,
            )
        )
        for cost in cost_levels:
            run = (
                base_run
                if cost == base_cost
                else _run_targets(
                    prices,
                    target,
                    cash_proxy,
                    cost,
                    evaluation_start,
                )
            )
            cost_rows.append(
                _metrics_row(
                    "F",
                    config.strategy,
                    config.trial_id,
                    config.calendar,
                    run,
                    prices,
                    cash_proxy,
                )
                | {"cost_bps_per_side": cost}
            )

    primary_ranked = sorted(
        primary_configs,
        key=lambda config: (
            -float(
                calculate_standard_metrics(
                    base_runs[config.trial_id].returns,
                    base_runs[config.trial_id].weights,
                    base_runs[config.trial_id].turnover,
                    base_runs[config.trial_id].costs,
                    price_returns.loc[base_runs[config.trial_id].returns.index, cash_proxy],
                    price_returns.loc[base_runs[config.trial_id].returns.index, "SPY"],
                    cash_proxy,
                )["net_sharpe_zero_risk_free"]
            ),
            config.trial_id,
        ),
    )
    candidate = primary_ranked[0]
    candidate_f = base_runs[candidate.trial_id]
    folds_by_mode: dict[str, list[WalkForwardFold]] = {}
    selected_by_mode: dict[str, dict[int, str]] = {}
    oos_by_mode: dict[str, RunData] = {}
    oos_dates_by_mode: dict[str, pd.DatetimeIndex] = {}
    fold_rows: list[dict[str, object]] = []
    matched_controls: dict[str, dict[str, RunData]] = {}
    for mode in ("rolling", "anchored"):
        folds, rows, selected = _build_folds(
            evaluation_index,
            primary_configs,
            base_runs,
            mode,
        )
        folds_by_mode[mode] = folds
        selected_by_mode[mode] = selected
        fold_rows.extend(rows)
        oos_run, oos_dates = _walk_forward_run(
            prices,
            evaluation_start,
            primary_configs,
            folds,
            selected,
            target_frames,
            cash_proxy,
            base_cost,
        )
        oos_by_mode[mode] = oos_run
        oos_dates_by_mode[mode] = oos_dates
        matched_controls[mode] = {}
        for strategy in BASELINE_OUTPUT_STRATEGIES:
            control, _ = _walk_forward_run(
                prices,
                evaluation_start,
                primary_configs,
                folds,
                selected,
                target_frames,
                cash_proxy,
                base_cost,
                baseline_targets,
                strategy,
            )
            matched_controls[mode][strategy] = control
        for trial_id, chosen in selected.items():
            if chosen not in {config.trial_id for config in primary_configs}:
                raise ValueError("walk-forward selection chose an unregistered trial")

    candidate_metric_lookup = {
        config.trial_id: row for config, row in zip(configs, grid_rows, strict=True)
    }
    surface_rows: list[dict[str, object]] = []
    for config in primary_configs:
        metric = candidate_metric_lookup[config.trial_id]
        controls = {
            strategy: prior_baseline_rows.loc[(strategy, config.calendar)]
            for strategy in PRIMARY_COMPARATORS
        }
        surface_rows.append(
            {
                "trial_id": config.trial_id,
                "calendar": config.calendar,
                "annualized_net_return": metric["annualized_net_return"],
                "beats_equal_weight": bool(
                    metric["annualized_net_return"]
                    > float(controls["equal_weight"]["annualized_net_return"])
                ),
                "beats_W06_lab": bool(
                    metric["annualized_net_return"]
                    > float(controls["W06_lab"]["annualized_net_return"])
                ),
                "beats_W17": bool(
                    metric["annualized_net_return"]
                    > float(controls["W17"]["annualized_net_return"])
                ),
                "net_difference_vs_equal_weight": (
                    float(metric["annualized_net_return"])
                    - float(controls["equal_weight"]["annualized_net_return"])
                ),
            }
        )
    surface_counts = [
        {
            "comparator": comparator,
            "configs_beaten": sum(row[f"beats_{comparator}"] for row in surface_rows),
            "primary_config_count": len(primary_configs),
        }
        for comparator in ("equal_weight", "W06_lab", "W17")
    ]

    candidate_at_cost: dict[str, dict[float, RunData]] = {}
    baseline_at_cost: dict[str, dict[float, dict[str, RunData]]] = {}
    for mode, folds in folds_by_mode.items():
        combined_targets = _combined_wf_targets(
            prices,
            primary_configs,
            folds,
            selected_by_mode[mode],
            target_frames,
        )
        candidate_at_cost[mode] = {}
        baseline_at_cost[mode] = {}
        for cost in cost_levels:
            candidate_run = (
                oos_by_mode[mode]
                if cost == base_cost
                else _run_targets(
                    prices,
                    combined_targets,
                    cash_proxy,
                    cost,
                    evaluation_start,
                )
            )
            candidate_at_cost[mode][cost] = candidate_run
            cost_rows.append(
                _metrics_row(
                    f"S_{mode}",
                    "W04_walk_forward",
                    f"WFO-{mode.upper()}-STITCHED",
                    "fold_selected",
                    _slice_run(candidate_run, oos_dates_by_mode[mode]),
                    prices,
                    cash_proxy,
                )
                | {"cost_bps_per_side": cost}
            )
            baseline_at_cost[mode][cost] = {}
            for strategy in BASELINE_OUTPUT_STRATEGIES:
                control = (
                    matched_controls[mode][strategy]
                    if cost == base_cost
                    else _walk_forward_run(
                        prices,
                        evaluation_start,
                        primary_configs,
                        folds,
                        selected_by_mode[mode],
                        target_frames,
                        cash_proxy,
                        cost,
                        baseline_targets,
                        strategy,
                    )[0]
                )
                baseline_at_cost[mode][cost][strategy] = control
                cost_rows.append(
                    _metrics_row(
                        f"S_{mode}",
                        strategy,
                        f"WFO-MATCHED-{strategy}",
                        "fold_selected",
                        _slice_run(control, oos_dates_by_mode[mode]),
                        prices,
                        cash_proxy,
                    )
                    | {"cost_bps_per_side": cost}
                )

    candidate_at_10bp_rows = {
        mode: candidate_at_cost[mode][ten_bps_cost]
        for mode in candidate_at_cost
    }
    baseline_at_10bp = {
        mode: {
            strategy: baseline_at_cost[mode][ten_bps_cost][strategy]
            for strategy in PRIMARY_COMPARATORS
        }
        for mode in baseline_at_cost
    }

    robustness_rows = _leave_one_out(
        prices,
        evaluation_start,
        candidate,
        cash_proxy,
        base_cost,
    )
    drop_year = _drop_best_year(
        candidate_f,
        baseline_runs[( "equal_weight", candidate.calendar)],
    )
    dsr_rows = [
        {
            "trial_id": candidate.trial_id,
            "trial_count": trial_count,
            **deflated_sharpe_confidence(candidate_f.returns, trial_count),
        }
        for trial_count in (len(registry), 50, 100)
    ]

    wf_metric_rows: list[dict[str, object]] = []
    standard_rows: list[dict[str, object]] = list(grid_rows)
    for strategy in BASELINE_OUTPUT_STRATEGIES:
        for calendar in ("monthly", "quarterly"):
            standard_rows.append(
                _metrics_row(
                    "F",
                    strategy,
                    f"BASELINE-{strategy}-{calendar}",
                    calendar,
                    baseline_runs[(strategy, calendar)],
                    prices,
                    cash_proxy,
                )
            )
    for mode, oos_run in oos_by_mode.items():
        oos_dates = oos_dates_by_mode[mode]
        selected_run = _slice_run(oos_run, oos_dates)
        standard_rows.append(
            _metrics_row(
                f"S_{mode}",
                "W04_walk_forward",
                f"WFO-{mode.upper()}-STITCHED",
                "fold_selected",
                selected_run,
                prices,
                cash_proxy,
            )
        )
        wf_metric_rows.append(
            _metrics_row(
                f"S_{mode}",
                "W04_walk_forward",
                f"WFO-{mode.upper()}-STITCHED",
                "fold_selected",
                selected_run,
                prices,
                cash_proxy,
            )
        )
        for strategy, control in matched_controls[mode].items():
            matched = _slice_run(control, oos_dates)
            row = _metrics_row(
                f"S_{mode}",
                strategy,
                f"WFO-MATCHED-{strategy}",
                "fold_selected",
                matched,
                prices,
                cash_proxy,
            )
            standard_rows.append(row)
            wf_metric_rows.append(row)
        for strategy in PRIMARY_COMPARATORS:
            control = matched_controls[mode][strategy]
            comparator_run = _slice_run(control, oos_dates)
            bootstrap = _bootstrap_comparison_rows(
                f"S_{mode}",
                selected_run,
                comparator_run,
                strategy,
                base_cost,
            )
            bootstrap_rows.extend(bootstrap)

    # Full-development inference uses the preregistered comparator calendars.
    for strategy in PRIMARY_COMPARATORS:
        comparator_run = baseline_runs[(strategy, candidate.calendar)]
        bootstrap_rows.extend(
            _bootstrap_comparison_rows(
                "F",
                candidate_f,
                comparator_run,
                strategy,
                base_cost,
            )
        )

    # Results from the predeclared cost levels are already available in cost_rows.
    relative_run, _ = _run_w04(
        prices,
        evaluation_start,
        candidate,
        cash_proxy,
        base_cost,
        relative_momentum_only=True,
    )
    standard_rows.append(
        _metrics_row(
            "F",
            "relative_momentum_only_control",
            "A2-RELATIVE-MOMENTUM-CONTROL",
            candidate.calendar,
            relative_run,
            prices,
            cash_proxy,
        )
    )

    stress_rows = _stress_metrics(
        configs,
        base_runs,
        baseline_runs,
        prices,
        cash_proxy,
        evaluation_start,
        evaluation_end,
        stress_periods,
        {
            f"S_{mode}": [
                (
                    "W04_walk_forward",
                    f"WFO-{mode.upper()}-STITCHED",
                    "fold_selected",
                    _slice_run(oos_by_mode[mode], oos_dates_by_mode[mode]),
                ),
                *[
                    (
                        strategy,
                        f"WFO-MATCHED-{strategy}",
                        "fold_selected",
                        _slice_run(run, oos_dates_by_mode[mode]),
                    )
                    for strategy, run in matched_controls[mode].items()
                ],
            ]
            for mode in ("rolling", "anchored")
        },
    )

    d1_rows = _d1_outputs(
        prices,
        cash_proxy,
        candidate,
        candidate_f,
        oos_by_mode,
        oos_dates_by_mode,
        matched_controls,
        baseline_runs,
    )

    # The full set of five one-sided comparisons is Holm-adjusted per stream.
    for stream in {str(row["stream"]) for row in bootstrap_rows}:
        subset = [row for row in bootstrap_rows if row["stream"] == stream and row["mean_block_months"] == 3]
        adjusted = _holm_adjust(
            {str(row["comparator"]): float(row["one_sided_p_value"]) for row in subset}
        )
        for row in subset:
            row["holm_adjusted_p_value"] = adjusted[str(row["comparator"])]
            row["holm_significant_5pct"] = adjusted[str(row["comparator"])] < 0.05
        for row in bootstrap_rows:
            if row["stream"] == stream and row["mean_block_months"] != 3:
                row["holm_adjusted_p_value"] = ""
                row["holm_significant_5pct"] = ""

    gate_rows = _gate_assessment(
        candidate,
        candidate_f,
        baseline_runs,
        oos_by_mode,
        oos_dates_by_mode,
        matched_controls,
        candidate_at_10bp_rows,
        baseline_at_10bp,
        robustness_rows,
        drop_year,
        surface_rows,
        dsr_rows,
        len(registry),
        bootstrap_rows,
    )

    blend_rows = _blend_outputs(
        prices,
        cash_proxy,
        evaluation_start,
        candidate_f,
        oos_by_mode,
        oos_dates_by_mode,
        base_cost,
    )
    standard_rows.extend(blend_rows["standard_rows"])
    d1_rows.extend(blend_rows["d1_rows"])

    report, recommendation = _phase3_report(
        candidate,
        primary_ranked,
        grid_rows,
        standard_rows,
        surface_counts,
        folds_by_mode,
        gate_rows,
        dsr_rows,
        drop_year,
        robustness_rows,
        dataset_hash,
    )
    source_commit = subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()

    standard_fields = [
        "stream",
        "strategy",
        "trial_id",
        "calendar",
        *METRIC_FIELDS[2:],
    ]
    wf_fields = standard_fields
    outputs = {
        "grid_metrics.csv": (standard_fields, grid_rows),
        "standard_metrics.csv": (standard_fields, standard_rows),
        "cost_sensitivity.csv": (
            ["cost_bps_per_side", *standard_fields],
            cost_rows,
        ),
        "parameter_surface_counts.csv": (
            list(surface_rows[0].keys()),
            surface_rows,
        ),
        "parameter_surface_summary.csv": (
            ["comparator", "configs_beaten", "primary_config_count"],
            surface_counts,
        ),
        "walk_forward_folds.csv": (
            list(fold_rows[0].keys()),
            fold_rows,
        ),
        "walk_forward_metrics.csv": (wf_fields, wf_metric_rows),
        "robustness.csv": (
            list(robustness_rows[0].keys()),
            robustness_rows,
        ),
        "drop_best_year.csv": (list(drop_year.keys()), [drop_year]),
        "stress_period_metrics.csv": (
            list(stress_rows[0].keys()),
            stress_rows,
        ),
        "bootstrap_comparisons.csv": (
            list(bootstrap_rows[0].keys()),
            bootstrap_rows,
        ),
        "deflated_sharpe.csv": (
            list(dsr_rows[0].keys()),
            dsr_rows,
        ),
        "d1_diagnostic.csv": (
            list(d1_rows[0].keys()),
            d1_rows,
        ),
        "gate_assessment.csv": (
            list(gate_rows[0].keys()),
            gate_rows,
        ),
    }
    json_outputs = {
        "candidate_selection.json": {
            "candidate_trial_id": candidate.trial_id,
            "candidate_strategy": candidate.strategy,
            "candidate_calendar": candidate.calendar,
            "ranked_primary_trial_ids": [config.trial_id for config in primary_ranked],
            "rolling_walk_forward_selected": selected_by_mode["rolling"],
            "anchored_walk_forward_selected": selected_by_mode["anchored"],
            "recommendation": recommendation,
            "dataset_sha256": dataset_hash,
            "source_commit_before_phase3": source_commit,
            "class_d_limitation": (
                "Four EFA/EEM observations were not independently corroborated and remain "
                "documented as Class D."
            ),
        }
    }
    _store_outputs(
        outputs,
        json_outputs,
        report,
        input_fingerprint,
        input_hashes,
        dataset_hash,
        source_commit,
    )
    print(
        f"Phase 3 complete: primary=16 robustness=4 candidate={candidate.trial_id} "
        f"outputs={len(outputs) + len(json_outputs) + 1} dataset_sha256={dataset_hash}"
    )
    return 0


def _combined_wf_targets(
    prices: pd.DataFrame,
    configs: list[TrialConfig],
    folds: list[WalkForwardFold],
    selected: dict[int, str],
    target_frames: dict[str, pd.DataFrame],
) -> pd.DataFrame:
    by_id = {config.trial_id: config for config in configs}
    choices: dict[pd.Timestamp, str] = {}
    for fold in folds:
        config = by_id[selected[fold.number]]
        periods = set(fold.test_dates.to_period("M").unique())
        if fold.embargo_period:
            periods.add(pd.Period(fold.embargo_period, freq="M"))
        for date in _last_sessions(prices.index, config.calendar):
            if date.to_period("M") in periods and date < prices.index[-1]:
                choices[date] = config.trial_id
    dates = sorted(choices)
    return pd.DataFrame(
        [target_frames[choices[date]].loc[date] for date in dates],
        index=pd.DatetimeIndex(dates),
        columns=prices.columns,
    )


def _bootstrap_comparison_rows(
    stream: str,
    candidate: RunData,
    comparator: RunData,
    comparator_name: str,
    cost: float,
) -> list[dict[str, object]]:
    if not candidate.returns.index.equals(comparator.returns.index):
        raise ValueError(f"{stream} bootstrap streams are not paired for {comparator_name}")
    candidate_monthly = (
        (1.0 + candidate.returns).groupby(candidate.returns.index.to_period("M")).prod() - 1.0
    )
    comparator_monthly = (
        (1.0 + comparator.returns)
        .groupby(comparator.returns.index.to_period("M"))
        .prod()
        - 1.0
    )
    if not candidate_monthly.index.equals(comparator_monthly.index):
        raise ValueError("paired monthly bootstrap observations are misaligned")
    rows: list[dict[str, object]] = []
    for block in (3, 6, 12):
        result = paired_stationary_bootstrap(
            candidate_monthly.to_numpy(),
            comparator_monthly.to_numpy(),
            BOOTSTRAP_REPLICATES,
            block,
            BOOTSTRAP_SEED,
        )
        rows.append(
            {
                "stream": stream,
                "comparator": comparator_name,
                "cost_bps_per_side": cost,
                "mean_block_months": block,
                "replicates": BOOTSTRAP_REPLICATES,
                "observations_months": len(candidate_monthly),
                "annualized_return_difference": result.observed_annualized_difference,
                "ci_95_lower": result.confidence_interval_lower,
                "ci_95_upper": result.confidence_interval_upper,
                "one_sided_p_value": result.one_sided_p_value,
                "holm_adjusted_p_value": "",
                "holm_significant_5pct": "",
            }
        )
    return rows


def _leave_one_out(
    prices: pd.DataFrame,
    evaluation_start: pd.Timestamp,
    candidate: TrialConfig,
    cash_proxy: str,
    cost: float,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for excluded in RISKY_ETFS:
        remaining = tuple(symbol for symbol in RISKY_ETFS if symbol != excluded)
        candidate_run, _ = _run_w04(
            prices,
            evaluation_start,
            candidate,
            cash_proxy,
            cost,
            risky=remaining,
        )
        schedule = _last_sessions(prices.index, candidate.calendar)
        schedule = schedule[(schedule >= evaluation_start) & (schedule < prices.index[-1])]
        equal_targets = pd.DataFrame(
            0.0,
            index=schedule,
            columns=[*remaining, cash_proxy],
        )
        equal_targets.loc[:, list(remaining)] = 1.0 / len(remaining)
        equal_run = _run_targets(
            prices.loc[:, [*remaining, cash_proxy]],
            equal_targets,
            cash_proxy,
            cost,
            evaluation_start,
        )
        difference, candidate_return, equal_return = _metric_difference(
            candidate_run,
            equal_run,
        )
        rows.append(
            {
                "test": "leave_one_instrument_out",
                "excluded_instrument": excluded,
                "candidate_trial_id": candidate.trial_id,
                "calendar": candidate.calendar,
                "candidate_annualized_net_return": candidate_return,
                "equal_weight_annualized_net_return": equal_return,
                "net_difference": difference,
                "positive_vs_equal_weight": difference > 0,
            }
        )
    return rows


def _drop_best_year(candidate: RunData, equal_weight: RunData) -> dict[str, object]:
    years = _calendar_returns(candidate.returns)
    best_year = str(years.idxmax())
    keep = candidate.returns.index.to_period("Y").astype(str) != best_year
    candidate_returns = candidate.returns.loc[keep]
    equal_returns = equal_weight.returns.loc[keep]
    difference = _annualized_return(candidate_returns) - _annualized_return(equal_returns)
    return {
        "test": "drop_candidate_best_calendar_year",
        "dropped_calendar_year": best_year,
        "candidate_observations": len(candidate_returns),
        "candidate_annualized_net_return": _annualized_return(candidate_returns),
        "equal_weight_annualized_net_return": _annualized_return(equal_returns),
        "net_difference": difference,
        "positive_vs_equal_weight": difference > 0,
    }


def _stress_metrics(
    configs: list[TrialConfig],
    w04_runs: dict[str, RunData],
    baseline_runs: dict[tuple[str, str], RunData],
    prices: pd.DataFrame,
    cash_proxy: str,
    evaluation_start: pd.Timestamp,
    evaluation_end: pd.Timestamp,
    periods: list[dict[str, str]],
    additional_streams: dict[
        str, list[tuple[str, str, str, RunData]]
    ] | None = None,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    strategies: list[tuple[str, str, str, RunData]] = [
        (config.strategy, config.trial_id, config.calendar, w04_runs[config.trial_id])
        for config in configs
    ]
    strategies.extend(
        (strategy, f"BASELINE-{strategy}-{calendar}", calendar, run)
        for (strategy, calendar), run in baseline_runs.items()
    )
    streams = additional_streams or {}
    for period in periods:
        start = max(pd.Timestamp(period["start"]), evaluation_start)
        end = min(pd.Timestamp(period["end"]), evaluation_end)
        if start > evaluation_end or end < evaluation_start:
            rows.append(
                {
                    "period": period["name"],
                    "status": "outside_development_window",
                    "strategy": "",
                    "trial_id": "",
                    "calendar": "",
                    "evaluation_start": "",
                    "evaluation_end": "",
                    "observations": 0,
                }
            )
            continue
        for strategy, trial_id, calendar, run in strategies:
            mask = (run.returns.index >= start) & (run.returns.index <= end)
            if not mask.any():
                continue
            sliced = RunData(
                run.returns.loc[mask],
                run.weights.loc[mask],
                run.turnover.loc[mask],
                run.costs.loc[mask],
            )
            row = _metrics_row(
                f"stress_{period['name']}",
                strategy,
                trial_id,
                calendar,
                sliced,
                prices,
                cash_proxy,
            )
            row["period"] = period["name"]
            row["status"] = "computed"
            rows.append(row)
        for stream, stream_runs in streams.items():
            for strategy, trial_id, calendar, run in stream_runs:
                mask = (run.returns.index >= start) & (run.returns.index <= end)
                if not mask.any():
                    rows.append(
                        {
                            "period": period["name"],
                            "status": "not_in_oos_stream",
                            "stream": stream,
                            "strategy": strategy,
                            "trial_id": trial_id,
                            "calendar": calendar,
                            "evaluation_start": "",
                            "evaluation_end": "",
                            "observations": 0,
                        }
                    )
                    continue
                sliced = RunData(
                    run.returns.loc[mask],
                    run.weights.loc[mask],
                    run.turnover.loc[mask],
                    run.costs.loc[mask],
                )
                row = _metrics_row(
                    stream,
                    strategy,
                    trial_id,
                    calendar,
                    sliced,
                    prices,
                    cash_proxy,
                )
                row["period"] = period["name"]
                row["status"] = "computed"
                rows.append(row)
    return rows


def _d1_outputs(
    prices: pd.DataFrame,
    cash_proxy: str,
    candidate: TrialConfig,
    candidate_f: RunData,
    oos_runs: dict[str, RunData],
    oos_dates: dict[str, pd.DatetimeIndex],
    matched_controls: dict[str, dict[str, RunData]],
    baseline_runs: dict[tuple[str, str], RunData],
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    series_by_stream: dict[str, tuple[RunData, dict[str, RunData]]] = {
        "F": (
            candidate_f,
            {
                strategy: baseline_runs[(strategy, candidate.calendar)]
                for strategy in PRIMARY_COMPARATORS
            },
        )
    }
    for mode in ("rolling", "anchored"):
        dates = oos_dates[mode]
        series_by_stream[f"S_{mode}"] = (
            _slice_run(oos_runs[mode], dates),
            {
                strategy: _slice_run(run, dates)
                for strategy, run in matched_controls[mode].items()
            },
        )

    daily_asset_returns = prices.pct_change(fill_method=None)
    for stream, (candidate_run, controls) in series_by_stream.items():
        dates = candidate_run.returns.index
        cash = daily_asset_returns.loc[dates, cash_proxy]
        stream_candidate_id = (
            candidate.trial_id
            if stream == "F"
            else f"WFO-{stream[2:].upper()}-STITCHED"
        )
        for comparator in ("equal_weight", "60_40"):
            diagnostic = _d1_pair(
                candidate_run.returns,
                controls[comparator].returns,
                cash,
                BOOTSTRAP_REPLICATES,
                BOOTSTRAP_SEED,
            )
            rows.append(
                {
                    "stream": stream,
                    "diagnostic": "candidate_vs_comparator",
                    "candidate_trial_id": stream_candidate_id,
                    "asset": stream_candidate_id,
                    "comparator": comparator,
                    **diagnostic,
                }
            )
        ew = controls["equal_weight"]
        for asset in RISKY_ETFS:
            diagnostic = _d1_point(
                daily_asset_returns.loc[dates, asset],
                ew.returns,
                cash,
            )
            rows.append(
                {
                    "stream": stream,
                    "diagnostic": "risky_asset_vs_equal_weight",
                    "candidate_trial_id": stream_candidate_id,
                    "asset": asset,
                    "comparator": "equal_weight",
                    **diagnostic,
                }
            )
    return rows


def _d1_point(
    asset_returns: pd.Series,
    portfolio_returns: pd.Series,
    cash_returns: pd.Series,
) -> dict[str, float]:
    asset = _monthly_excess(asset_returns, cash_returns)
    portfolio = _monthly_excess(portfolio_returns, cash_returns)
    correlation = float(np.corrcoef(asset, portfolio)[0, 1])
    sr_asset = _sharpe(asset)
    sr_portfolio = _sharpe(portfolio)
    return {
        "asset_excess_sharpe": sr_asset,
        "portfolio_excess_sharpe": sr_portfolio,
        "correlation": correlation,
        "M": sr_asset - correlation * sr_portfolio,
        "M_ci_95_lower": float("nan"),
        "M_ci_95_upper": float("nan"),
    }


def _blend_outputs(
    prices: pd.DataFrame,
    cash_proxy: str,
    evaluation_start: pd.Timestamp,
    candidate_f: RunData,
    oos_runs: dict[str, RunData],
    oos_dates: dict[str, pd.DatetimeIndex],
    base_cost: float,
) -> dict[str, list[dict[str, object]]]:
    standard_rows: list[dict[str, object]] = []
    d1_rows: list[dict[str, object]] = []
    candidates = {"F": candidate_f}
    candidates.update({f"S_{mode}": run for mode, run in oos_runs.items()})
    for stream, candidate_run in candidates.items():
        for portfolio_share in (0.90, 0.80):
            schedule = _last_sessions(prices.index, "monthly")
            schedule = schedule[(schedule >= evaluation_start) & (schedule < prices.index[-1])]
            target_rows: list[pd.Series] = []
            for decision_date in schedule:
                target_rows.append(candidate_run.weights.loc[decision_date])
            targets = pd.DataFrame(
                target_rows,
                index=schedule,
                columns=prices.columns,
            ) * portfolio_share
            targets[cash_proxy] += 1.0 - portfolio_share
            if not np.allclose(targets.sum(axis=1), 1.0, atol=1e-8, rtol=0.0):
                raise ValueError("monthly blend targets do not sum to 100%")
            blend_run = _run_targets(
                prices,
                targets,
                cash_proxy,
                base_cost,
                evaluation_start,
            )
            if stream != "F":
                blend_run = _slice_run(blend_run, oos_dates[stream[2:]])
            standard_rows.append(
                _metrics_row(
                    stream,
                    "monthly_cash_blend",
                    f"A2-BLEND-{int(portfolio_share * 100)}-{int((1-portfolio_share)*100)}",
                    "monthly",
                    blend_run,
                    prices,
                    cash_proxy,
                )
            )
            comparison_dates = blend_run.returns.index
            difference = _d1_point(
                blend_run.returns,
                candidate_run.returns.loc[comparison_dates],
                prices.pct_change(fill_method=None).loc[
                    comparison_dates, cash_proxy
                ],
            )
            d1_rows.append(
                {
                    "stream": stream,
                    "diagnostic": "monthly_cash_blend_vs_candidate",
                    "candidate_trial_id": (
                        "selected_candidate"
                        if stream == "F"
                        else f"WFO-{stream[2:].upper()}-STITCHED"
                    ),
                    "asset": f"{int(portfolio_share * 100)}/{int((1-portfolio_share)*100)}",
                    "comparator": "candidate_alone",
                    **difference,
                }
            )
    return {"standard_rows": standard_rows, "d1_rows": d1_rows}


def _gate_assessment(
    candidate: TrialConfig,
    candidate_f: RunData,
    baseline_runs: dict[tuple[str, str], RunData],
    oos_runs: dict[str, RunData],
    oos_dates: dict[str, pd.DatetimeIndex],
    matched_controls: dict[str, dict[str, RunData]],
    candidate_at_10bp: dict[str, RunData],
    baseline_at_10bp: dict[str, dict[str, RunData]],
    robustness_rows: list[dict[str, object]],
    drop_year: dict[str, object],
    surface_rows: list[dict[str, object]],
    dsr_rows: list[dict[str, object]],
    registered_trial_count: int,
    bootstrap_rows: list[dict[str, object]],
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    dsr_actual = next(
        row for row in dsr_rows if row["trial_count"] == registered_trial_count
    )
    count_beating = sum(
        row["net_difference_vs_equal_weight"] > 0
        for row in surface_rows
        if row["trial_id"] != candidate.trial_id
    )
    leave_out_pass = all(
        bool(row["positive_vs_equal_weight"]) for row in robustness_rows
    )
    for mode in ("rolling", "anchored"):
        dates = oos_dates[mode]
        candidate_oos = _slice_run(oos_runs[mode], dates)
        controls = {
            name: _slice_run(run, dates)
            for name, run in matched_controls[mode].items()
        }
        metrics = {
            name: _annualized_return(run.returns)
            for name, run in {"candidate": candidate_oos, **controls}.items()
        }
        differences = {
            name: metrics["candidate"] - metrics[name]
            for name in PRIMARY_COMPARATORS
        }
        strongest = max(
            PRIMARY_COMPARATORS,
            key=lambda name: _daily_sharpe(controls[name].returns),
        )
        max_drawdown_candidate = _max_drawdown(candidate_oos.returns)
        max_drawdown_strongest = _max_drawdown(controls[strongest].returns)
        ten_bp_candidate = _slice_run(candidate_at_10bp[mode], dates)
        ten_bp_equal = _slice_run(baseline_at_10bp[mode]["equal_weight"], dates)
        ten_bp_difference = _annualized_return(ten_bp_candidate.returns) - _annualized_return(
            ten_bp_equal.returns
        )
        stream_name = f"S_{mode}"
        pvals = {
            row["comparator"]: float(row["one_sided_p_value"])
            for row in bootstrap_rows
            if row["stream"] == stream_name and row["mean_block_months"] == 3
        }
        holm = _holm_adjust(pvals)
        gate_checks = {
            "gate_1_vs_equal_weight_plus_1pp": differences["equal_weight"] >= 0.01,
            "gate_2_vs_W06_and_W17_plus_0_5pp": (
                differences["W06_lab"] >= 0.005 and differences["W17"] >= 0.005
            ),
            "gate_3_positive_vs_60_40_and_trend": (
                differences["60_40"] > 0
                and differences["12_month_trend"] > 0
            ),
            "gate_4_drawdown_within_2pp_of_strongest_sharpe_control": (
                max_drawdown_candidate >= max_drawdown_strongest - 0.02
            ),
            "gate_5_positive_net_benefit_at_10bps": ten_bp_difference > 0,
            "gate_6_holm_significant_vs_all_five": (
                len(holm) == 5 and all(value < 0.05 for value in holm.values())
            ),
        }
        for gate_name, passed in gate_checks.items():
            rows.append(
                {
                    "stream": stream_name,
                    "gate": gate_name,
                    "candidate_trial_id": f"WFO-{mode.upper()}-STITCHED",
                    "passed": passed,
                    "value": json.dumps(
                        {
                            "differences_vs_controls": differences,
                            "drawdown": max_drawdown_candidate,
                            "strongest_control": strongest,
                            "strongest_control_drawdown": max_drawdown_strongest,
                            "10bp_difference_vs_equal_weight": ten_bp_difference,
                            "holm_adjusted_p": holm,
                        },
                        sort_keys=True,
                    ),
                }
            )
    rows.extend(
        [
            {
                "stream": "F",
                "gate": "gate_7_deflated_sharpe_confidence_at_least_95pct",
                "candidate_trial_id": candidate.trial_id,
                "passed": float(dsr_actual["confidence"]) >= 0.95,
                "value": json.dumps(dsr_actual, sort_keys=True),
            },
            {
                "stream": "F",
                "gate": "gate_8_leave_out_drop_year_and_grid_count",
                "candidate_trial_id": candidate.trial_id,
                "passed": (
                    leave_out_pass
                    and bool(drop_year["positive_vs_equal_weight"])
                    and count_beating >= 8
                ),
                "value": json.dumps(
                    {
                        "leave_one_out_all_positive": leave_out_pass,
                        "drop_best_year": drop_year,
                        "other_primary_configs_beating_equal_weight": count_beating,
                        "required_count": 8,
                    },
                    sort_keys=True,
                ),
            },
        ]
    )
    return rows


def _max_drawdown(returns: pd.Series) -> float:
    wealth = (1.0 + returns).cumprod()
    return float((wealth / wealth.cummax() - 1.0).min())


def _daily_sharpe(returns: pd.Series) -> float:
    deviation = float(returns.std(ddof=1))
    return (
        float(returns.mean() / deviation * np.sqrt(252))
        if deviation > 0
        else float("-inf")
    )


def _phase3_report(
    candidate: TrialConfig,
    ranked: list[TrialConfig],
    grid_rows: list[dict[str, object]],
    standard_rows: list[dict[str, object]],
    surface_counts: list[dict[str, object]],
    folds: dict[str, list[WalkForwardFold]],
    gates: list[dict[str, object]],
    dsr_rows: list[dict[str, object]],
    drop_year: dict[str, object],
    robustness_rows: list[dict[str, object]],
    dataset_hash: str,
) -> tuple[str, str]:
    pass_flags = [bool(row["passed"]) for row in gates]
    recommendation = "continue to Phase 4" if all(pass_flags) else "stop"
    leave_out_pass_count = sum(
        bool(row["positive_vs_equal_weight"]) for row in robustness_rows
    )
    registered_trial_count = int(dsr_rows[0]["trial_count"])
    metrics_by_id = {str(row["trial_id"]): row for row in grid_rows}
    candidate_metrics = metrics_by_id[candidate.trial_id]
    full_controls = {
        str(row["strategy"]): row
        for row in standard_rows
        if row["stream"] == "F" and row["calendar"] == candidate.calendar
    }
    rank_lines = []
    for position, config in enumerate(ranked, start=1):
        metric = metrics_by_id[config.trial_id]
        rank_lines.append(
            f"| {position} | {config.trial_id} | {metric['annualized_net_return']:.3%} | "
            f"{metric['net_sharpe_zero_risk_free']:.3f} | {metric['max_drawdown']:.3%} |"
        )
    gate_lines = [
        f"| {row['stream']} | {row['gate']} | {'PASS' if row['passed'] else 'FAIL'} |"
        for row in gates
    ]
    counts = ", ".join(
        f"{row['comparator']}: {row['configs_beaten']}/16"
        for row in surface_counts
    )
    report = "\n".join(
        [
            "# Phase 3 W04 candidate-selection package",
            "",
            f"Status: complete. Frozen dataset SHA-256: `{dataset_hash}`. Development only through 2020-12-31.",
            "",
            f"Selected full-development primary configuration: **{candidate.trial_id}**. "
            "Selection ranks the 16 primary configurations by full-development net Sharpe; "
            "this is Stream F and is in-sample, not OOS.",
            "",
            "## Primary configuration ranking",
            "",
            "| Rank | Trial | Net annualized return | Net Sharpe | Max drawdown |",
            "|---:|---|---:|---:|---:|",
            *rank_lines,
            "",
            "## Walk-forward",
            "",
            f"Rolling folds: {len(folds['rolling'])}; anchored folds: {len(folds['anchored'])}. "
            "Both use 60-month training, 12-month tests and steps, and one-month embargo. "
            "Any final partial test segment is identified in `walk_forward_folds.csv`.",
            "",
            "## Methods and interpretation",
            "",
            "Base cost is 5 bps per side. `cost_sensitivity.csv` reports 2/5/10/20 bps "
            "for the full registered W04 surface, descriptive controls, and both stitched "
            "walk-forward streams; fold selections remain those selected at base cost.",
            f"Paired stationary bootstrap: {BOOTSTRAP_REPLICATES:,} resamples, "
            f"seed {BOOTSTRAP_SEED}, mean blocks 3/6/12 months; Holm adjustment is applied "
            "to the five one-sided 3-month-block tests within each stream. Deflated Sharpe "
            f"uses N={registered_trial_count}, 50, and 100.",
            f"Leave-one-instrument-out cases positive versus equal weight: "
            f"{leave_out_pass_count}/{len(robustness_rows)}. Dropping the best candidate "
            f"calendar year ({drop_year['dropped_calendar_year']}) remains "
            f"{'positive' if drop_year['positive_vs_equal_weight'] else 'non-positive'} "
            "versus equal weight.",
            "Economic merit is assessed by gates 1-5; statistical evidence by gate 6; "
            "robustness by gate 8, cost sensitivities, and the full parameter surface. "
            "Generalizability remains limited by the short stitched OOS window, single-source "
            "data, hindsight-selected universe, and the four retained Class D events.",
            "",
            "## Complexity versus benefit",
            "",
            "| Dimension | Selected configuration |",
            "|---|---|",
            "| Inputs | Adjusted daily closes for the nine risky ETFs and BIL |",
            f"| Parameters | {candidate.lookbacks} month lookback; top {candidate.top_k} |",
            f"| Rebalancing | {candidate.calendar}; annualized turnover "
            f"{candidate_metrics['annualized_turnover']:.3f} |",
            "| Data needs | Full common-coverage universe and BIL, including the 12-month warm-up |",
            f"| Net annualized return difference vs 12-month trend | "
            f"{candidate_metrics['annualized_net_return'] - float(full_controls['12_month_trend']['annualized_net_return']):+.3%} |",
            f"| Net annualized return difference vs 60/40 | "
            f"{candidate_metrics['annualized_net_return'] - float(full_controls['60_40']['annualized_net_return']):+.3%} |",
            "",
            "## Parameter surface",
            "",
            f"Primary configurations beating controls by annualized net return: {counts}.",
            "",
            "## Development gates",
            "",
            "| Stream | Gate | Result |",
            "|---|---|---|",
            *gate_lines,
            "",
            f"Recommendation: **{recommendation}**. This is a Phase 3 recommendation only; "
            "it does not authorize or start Phase 4.",
            "",
            "## Limitations",
            "",
            "Four EFA/EEM observations were not independently corroborated and remain documented as Class D. "
            "The data are single-source; independent comparison remains a G2 precondition. "
            "Universe history is hindsight-selected, ETF inception dates differ, and the sample is short. "
            "The 2022 stress period was not evaluated because it lies beyond DEV_END. "
            "Yahoo use is private, non-commercial only; raw data are not included.",
            "",
            "## Reproducible outputs",
            "",
            "See the adjacent CSV/JSON outputs for standard metrics, cost sensitivities, "
            "walk-forward folds, robustness, stress metrics, bootstrap intervals, Deflated Sharpe, "
            "D-1 diagnostics, and gate evidence. Phase 2 frozen metrics and correlations were reused "
            "as baseline verification; no Phase 2 outputs were regenerated.",
        ]
    ) + "\n"
    return report, recommendation


if __name__ == "__main__":
    raise SystemExit(main())
