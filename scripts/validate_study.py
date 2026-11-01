from __future__ import annotations

import argparse
import csv
from datetime import date
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.framework.accounting import compare_accounting_results, independently_account
from src.framework.backtesting import run_backtest
from src.framework.bootstrap import (
    paired_stationary_bootstrap,
    stationary_bootstrap_indices,
)
from src.framework.date_policy import parse_date
from src.framework.deflated_sharpe import deflated_sharpe_confidence
from src.framework.exposure_benchmark import exposure_matched_benchmark
from src.framework.exposure_benchmark import ExposureBenchmarkResult
from src.framework.integrity import run_integrity_audit
from src.framework.verification import (
    assert_future_perturbation_invariant,
    validate_feature_timestamps,
)
from src.framework.walk_forward import build_walk_forward_folds


class StudyConfigError(ValueError):
    pass


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    if not slug:
        raise StudyConfigError("study_name must contain at least one alphanumeric character")
    return slug


def _mapping(value: object, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise StudyConfigError(f"{name} must be a mapping")
    return value


def _required(mapping: dict[str, Any], names: tuple[str, ...], section: str) -> None:
    missing = [name for name in names if name not in mapping]
    if missing:
        raise StudyConfigError(f"{section} is missing required fields: {', '.join(missing)}")


def _load_yaml(path: Path) -> dict[str, Any]:
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    return _mapping(loaded, "study configuration")


def _validate_config(config: dict[str, Any]) -> None:
    required = (
        "study_name",
        "hypothesis",
        "assets",
        "benchmark_assets",
        "cost_assumptions",
        "walk_forward_settings",
        "bootstrap_settings",
        "dsr_settings",
        "holdout_dates",
        "required_validations",
        "data_settings",
        "accounting_validation",
        "leakage_validation",
    )
    _required(config, required, "study configuration")
    if not isinstance(config["study_name"], str) or not config["study_name"].strip():
        raise StudyConfigError("study_name must be a nonempty string")
    if not isinstance(config["hypothesis"], str) or not config["hypothesis"].strip():
        raise StudyConfigError("hypothesis must be a nonempty string")
    if (
        not isinstance(config["assets"], list)
        or not config["assets"]
        or not all(isinstance(asset, str) and asset for asset in config["assets"])
        or len(set(config["assets"])) != len(config["assets"])
    ):
        raise StudyConfigError("assets must be a nonempty list of unique names")
    if (
        not isinstance(config["benchmark_assets"], list)
        or not config["benchmark_assets"]
        or not all(isinstance(asset, str) for asset in config["benchmark_assets"])
        or not set(config["benchmark_assets"]).issubset(set(config["assets"]))
    ):
        raise StudyConfigError("benchmark_assets must be a list selected from assets")
    if (
        not isinstance(config["required_validations"], list)
        or not all(isinstance(name, str) for name in config["required_validations"])
    ):
        raise StudyConfigError("required_validations must be a list of validation names")
    if len(set(config["required_validations"])) != len(config["required_validations"]):
        raise StudyConfigError("required_validations cannot contain duplicates")
    foundational = {"integrity", "accounting", "leakage", "bootstrap"}
    if not foundational.issubset(set(config["required_validations"])):
        raise StudyConfigError(
            "required_validations must include integrity, accounting, leakage, and bootstrap"
        )
    allowed = {"integrity", "accounting", "leakage", "walk_forward", "bootstrap", "dsr"}
    unknown = set(config["required_validations"]) - allowed
    if unknown:
        raise StudyConfigError(f"unknown required validations: {', '.join(sorted(unknown))}")

    cost = _mapping(config["cost_assumptions"], "cost_assumptions")
    _required(cost, ("base_cost_bps_per_side",), "cost_assumptions")
    if not np.isfinite(float(cost["base_cost_bps_per_side"])) or float(
        cost["base_cost_bps_per_side"]
    ) < 0:
        raise StudyConfigError("base_cost_bps_per_side must be finite and nonnegative")

    walk = _mapping(config["walk_forward_settings"], "walk_forward_settings")
    _required(
        walk,
        ("mode", "initial_train_months", "test_months", "step_months", "embargo_months"),
        "walk_forward_settings",
    )
    if walk["mode"] not in ("rolling", "anchored"):
        raise StudyConfigError("walk_forward_settings.mode must be rolling or anchored")
    for key in ("initial_train_months", "test_months", "step_months"):
        if not isinstance(walk[key], int) or walk[key] <= 0:
            raise StudyConfigError(f"walk_forward_settings.{key} must be a positive integer")
    if not isinstance(walk["embargo_months"], int) or walk["embargo_months"] < 0:
        raise StudyConfigError("walk_forward_settings.embargo_months must be nonnegative")

    bootstrap = _mapping(config["bootstrap_settings"], "bootstrap_settings")
    _required(
        bootstrap,
        ("replicates", "mean_block_length", "seed", "confidence_level", "periods_per_year"),
        "bootstrap_settings",
    )
    dsr = _mapping(config["dsr_settings"], "dsr_settings")
    _required(dsr, ("trial_count", "minimum_confidence", "periods_per_year"), "dsr_settings")
    for key in ("replicates", "mean_block_length", "periods_per_year"):
        if not isinstance(bootstrap[key], int) or bootstrap[key] <= 0:
            raise StudyConfigError(f"bootstrap_settings.{key} must be a positive integer")
    if not isinstance(bootstrap["seed"], int) or bootstrap["seed"] < 0:
        raise StudyConfigError("bootstrap_settings.seed must be a nonnegative integer")
    if not 0 < float(bootstrap["confidence_level"]) < 1:
        raise StudyConfigError("bootstrap_settings.confidence_level must be in (0, 1)")
    for key in ("trial_count", "periods_per_year"):
        if not isinstance(dsr[key], int) or dsr[key] <= 0:
            raise StudyConfigError(f"dsr_settings.{key} must be a positive integer")
    if dsr["trial_count"] < 2 or not 0 < float(dsr["minimum_confidence"]) < 1:
        raise StudyConfigError("DSR trial_count must be >=2 and minimum_confidence in (0, 1)")
    data_settings = _mapping(config["data_settings"], "data_settings")
    _required(data_settings, ("development_end", "periods_per_year", "validation_data"), "data_settings")
    if (
        bootstrap["periods_per_year"] != data_settings["periods_per_year"]
        or dsr["periods_per_year"] != data_settings["periods_per_year"]
    ):
        raise StudyConfigError(
            "data, bootstrap, and DSR periods_per_year settings must agree"
        )

    holdout = _mapping(config["holdout_dates"], "holdout_dates")
    _required(holdout, ("start", "end"), "holdout_dates")
    holdout_start = parse_date(holdout["start"], "holdout start")
    holdout_end = parse_date(holdout["end"], "holdout end")
    if holdout_start > holdout_end:
        raise StudyConfigError("holdout start must be on or before holdout end")
    if holdout_start <= parse_date(data_settings["development_end"], "development_end"):
        raise StudyConfigError("holdout dates must begin after development_end")

    parse_date(data_settings["development_end"], "development_end")
    if (
        not isinstance(data_settings["periods_per_year"], int)
        or data_settings["periods_per_year"] <= 0
    ):
        raise StudyConfigError("data_settings.periods_per_year must be positive")
    validation_data = _mapping(
        data_settings["validation_data"],
        "data_settings.validation_data",
    )
    _required(
        validation_data,
        (
            "path",
            "date_column",
            "asset_return_columns",
            "position_columns",
            "strategy_net_return_column",
            "risk_free_return_column",
        ),
        "data_settings.validation_data",
    )
    asset_return_columns = _mapping(
        validation_data["asset_return_columns"],
        "asset_return_columns",
    )
    position_columns = _mapping(validation_data["position_columns"], "position_columns")
    for name, mapping in (
        ("asset_return_columns", asset_return_columns),
        ("position_columns", position_columns),
    ):
        if set(mapping) != set(config["assets"]) or not all(
            isinstance(column, str) and column for column in mapping.values()
        ):
            raise StudyConfigError(f"{name} must map every configured asset to a column")

    accounting = _mapping(config["accounting_validation"], "accounting_validation")
    _required(
        accounting,
        ("prices_path", "weights_path", "date_column", "initial_weights", "tolerance"),
        "accounting_validation",
    )
    if not isinstance(accounting["initial_weights"], dict):
        raise StudyConfigError("accounting_validation.initial_weights must be a mapping")
    if not np.isfinite(float(accounting["tolerance"])) or float(accounting["tolerance"]) < 0:
        raise StudyConfigError("accounting_validation.tolerance must be finite and nonnegative")

    leakage = _mapping(config["leakage_validation"], "leakage_validation")
    _required(
        leakage,
        ("path", "decision_date_column", "feature_timestamp_columns"),
        "leakage_validation",
    )
    if (
        not isinstance(leakage["feature_timestamp_columns"], list)
        or not leakage["feature_timestamp_columns"]
        or not all(isinstance(column, str) and column for column in leakage["feature_timestamp_columns"])
    ):
        raise StudyConfigError(
            "leakage_validation.feature_timestamp_columns must be a nonempty list"
        )


def _resolve_path(config_path: Path, value: str) -> Path:
    path = Path(value)
    return path.resolve() if path.is_absolute() else (config_path.parent / path).resolve()


def _read_development_csv(
    path: Path,
    date_column: str,
    development_end: date,
) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(f"validation input is missing: {path.name}")
    rows: list[dict[str, str]] = []
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None or date_column not in reader.fieldnames:
            raise ValueError(f"{path.name} is missing date column {date_column!r}")
        previous: date | None = None
        for row in reader:
            row_date = parse_date(row.get(date_column, ""), "validation row date")
            if row_date > development_end:
                raise ValueError(
                    f"{path.name} contains a row after development_end; "
                    "the runner stopped before reading subsequent rows"
                )
            if previous is not None and row_date <= previous:
                raise ValueError(f"{path.name} dates must be unique and increasing")
            previous = row_date
            rows.append(row)
    if not rows:
        raise ValueError(f"{path.name} contains no development rows")
    frame = pd.DataFrame(rows)
    frame[date_column] = pd.to_datetime(frame[date_column], errors="raise")
    return frame


def _run_integrity(development_end: date) -> tuple[str, str]:
    policy_path = ROOT / "config" / "framework_policy.json"
    policy_config = json.loads(policy_path.read_text(encoding="utf-8"))
    policy = {**policy_config["integrity"], **policy_config["date_policy"]}
    policy["development_end"] = development_end.isoformat()
    errors = run_integrity_audit(ROOT, policy)
    if errors:
        return "FAIL", "; ".join(errors)
    return "PASS", "Repository integrity audit passed."


def _run_accounting(
    config: dict[str, Any],
    config_path: Path,
    development_end: date,
) -> tuple[str, str, dict[str, str]]:
    section = config["accounting_validation"]
    _required(
        section,
        ("prices_path", "weights_path", "date_column", "initial_weights", "tolerance"),
        "accounting_validation",
    )
    date_column = str(section["date_column"])
    prices_path = _resolve_path(config_path, str(section["prices_path"]))
    weights_path = _resolve_path(config_path, str(section["weights_path"]))
    prices_frame = _read_development_csv(prices_path, date_column, development_end)
    weights_frame = _read_development_csv(weights_path, date_column, development_end)
    prices = prices_frame.set_index(date_column).astype(float)
    weights = weights_frame.set_index(date_column).astype(float)
    if not prices.columns.equals(weights.columns):
        raise ValueError("accounting price and target-weight assets must match in order")
    if not weights.index.isin(prices.index).all():
        raise ValueError("all accounting decision dates must exist in the price data")
    initial = {str(key): float(value) for key, value in section["initial_weights"].items()}
    if set(initial) != set(prices.columns):
        raise ValueError("accounting initial_weights must match price assets")
    cost = float(config["cost_assumptions"]["base_cost_bps_per_side"])
    engine = run_backtest(prices, weights, initial, cost_bps_per_side=cost)
    audit = independently_account(prices, weights, initial, cost_bps_per_side=cost)
    errors = compare_accounting_results(
        engine,
        audit,
        tolerance=float(section["tolerance"]),
    )
    maximum_error = max(errors.values(), default=0.0)
    return (
        "PASS",
        f"Independent accounting matched the backtest engine; maximum absolute error "
        f"{maximum_error:.3g} at tolerance {float(section['tolerance']):.3g}.",
        {"prices": _sha256(prices_path), "decision_weights": _sha256(weights_path)},
    )


def _run_leakage(
    config: dict[str, Any],
    config_path: Path,
    development_end: date,
) -> tuple[str, str, str]:
    section = config["leakage_validation"]
    _required(
        section,
        ("path", "decision_date_column", "feature_timestamp_columns"),
        "leakage_validation",
    )
    path = _resolve_path(config_path, str(section["path"]))
    frame = _read_development_csv(
        path,
        str(section["decision_date_column"]),
        development_end,
    )
    decisions = pd.to_datetime(frame[section["decision_date_column"]], errors="raise")
    features = section["feature_timestamp_columns"]
    if not isinstance(features, list) or not features:
        raise ValueError("feature_timestamp_columns must be a nonempty list")
    for column in features:
        if column not in frame.columns:
            raise ValueError(f"leakage input is missing feature timestamp column {column!r}")
        for decision, feature in zip(decisions, frame[column], strict=True):
            validate_feature_timestamps([feature], decision)

    dates = pd.date_range("2000-01-01", periods=5, freq="D")
    original = pd.DataFrame({"value": [1.0, 2.0, 3.0, 4.0, 5.0]}, index=dates)
    perturbed = original.copy()
    perturbed.loc[dates[3]:, "value"] *= 100.0
    assert_future_perturbation_invariant(
        original,
        perturbed,
        dates[2],
        lambda values, at: float(values.loc[:at, "value"].iloc[-1]),
    )
    return (
        "PASS",
        f"Checked {len(frame)} study decisions across {len(features)} feature timestamp "
        "columns; future-perturbation control passed.",
        _sha256(path),
    )


def _run_study_validation(
    config: dict[str, Any],
    config_path: Path,
    output_dir: Path,
) -> int:
    _validate_config(config)
    if output_dir.exists():
        raise FileExistsError(
            f"validation archive already exists: {output_dir.relative_to(ROOT)}; "
            "use a new study name or version to preserve prior results"
        )
    output_dir.mkdir(parents=True)
    shutil.copyfile(config_path, output_dir / "study_config.yaml")

    results: dict[str, dict[str, str]] = {}
    input_hashes: dict[str, str] = {"study_config": _sha256(config_path)}
    data_settings = config["data_settings"]
    development_end = parse_date(data_settings["development_end"], "development_end")
    validation_data = config["data_settings"]["validation_data"]
    returns_path = _resolve_path(config_path, str(validation_data["path"]))

    try:
        integrity_status, integrity_detail = _run_integrity(development_end)
        returns_frame = _read_development_csv(
            returns_path,
            str(validation_data["date_column"]),
            development_end,
        )
        input_hashes["returns"] = _sha256(returns_path)
        results["integrity"] = {
            "status": integrity_status,
            "detail": integrity_detail
            + f" Validation returns are development-bounded through {development_end.isoformat()}.",
        }
    except (OSError, ValueError, TypeError, KeyError) as exc:
        returns_frame = None
        results["integrity"] = {"status": "FAIL", "detail": f"Integrity validation failed: {exc}"}

    accounting_hashes: dict[str, str] = {}
    try:
        status, detail, accounting_hashes = _run_accounting(
            config,
            config_path,
            development_end,
        )
        input_hashes.update(
            {f"accounting_{key}": value for key, value in accounting_hashes.items()}
        )
        results["accounting"] = {"status": status, "detail": detail}
    except (OSError, ValueError, TypeError, KeyError) as exc:
        results["accounting"] = {"status": "FAIL", "detail": f"Accounting validation failed: {exc}"}

    try:
        status, detail, digest = _run_leakage(config, config_path, development_end)
        input_hashes["leakage"] = digest
        results["leakage"] = {"status": status, "detail": detail}
    except (OSError, ValueError, TypeError, KeyError) as exc:
        results["leakage"] = {"status": "FAIL", "detail": f"Leakage validation failed: {exc}"}

    try:
        if returns_frame is None:
            raise ValueError("valid development return dates are required")
        walk = config["walk_forward_settings"]
        folds = build_walk_forward_folds(
            pd.DatetimeIndex(pd.to_datetime(returns_frame[validation_data["date_column"]])),
            initial_train_months=walk["initial_train_months"],
            test_months=walk["test_months"],
            step_months=walk["step_months"],
            embargo_months=walk["embargo_months"],
            mode=walk["mode"],
        )
        results["walk_forward"] = {
            "status": "PASS",
            "detail": f"Configured {walk['mode']} folds validated: {len(folds)} folds; "
            "this is a schedule check, not a strategy backtest.",
        }
    except (ValueError, TypeError, KeyError) as exc:
        results["walk_forward"] = {
            "status": "FAIL",
            "detail": f"Walk-forward schedule validation failed: {exc}",
        }

    exposure_result = None
    try:
        if returns_frame is None:
            raise ValueError("development-bounded return data could not be loaded")
        returns_frame = returns_frame.set_index(validation_data["date_column"])
        asset_columns = validation_data["asset_return_columns"]
        position_columns = validation_data["position_columns"]
        if set(asset_columns) != set(config["assets"]) or set(position_columns) != set(
            config["assets"]
        ):
            raise ValueError("asset and position column mappings must cover configured assets")
        benchmark_assets = config["benchmark_assets"]
        asset_returns = returns_frame[
            [asset_columns[asset] for asset in benchmark_assets]
        ].copy()
        asset_returns.columns = benchmark_assets
        positions = returns_frame[
            [position_columns[asset] for asset in benchmark_assets]
        ].copy()
        positions.columns = benchmark_assets
        strategy_returns = returns_frame[validation_data["strategy_net_return_column"]].astype(float)
        risk_free_returns = returns_frame[validation_data["risk_free_return_column"]].astype(float)
        bootstrap_settings = config["bootstrap_settings"]
        exposure_result = exposure_matched_benchmark(
            asset_returns,
            positions,
            strategy_returns,
            risk_free_returns,
            replicates=bootstrap_settings["replicates"],
            mean_block_length=bootstrap_settings["mean_block_length"],
            seed=bootstrap_settings["seed"],
            confidence_level=float(bootstrap_settings["confidence_level"]),
            periods_per_year=bootstrap_settings["periods_per_year"],
        )
        first = stationary_bootstrap_indices(20, 20, 3, bootstrap_settings["seed"])
        second = stationary_bootstrap_indices(20, 20, 3, bootstrap_settings["seed"])
        if not np.array_equal(first, second):
            raise ValueError("stationary-bootstrap seed reproducibility check failed")
        paired_check = paired_stationary_bootstrap(
            np.tile([0.01, -0.005, 0.004, 0.0], 5),
            np.zeros(20),
            replicates=100,
            mean_block_length=bootstrap_settings["mean_block_length"],
            seed=bootstrap_settings["seed"],
            periods_per_year=bootstrap_settings["periods_per_year"],
        )
        if not np.isfinite(
            [
                exposure_result.excess_annual_return_ci_lower,
                exposure_result.excess_annual_return_ci_upper,
                exposure_result.excess_sharpe_ci_lower,
                exposure_result.excess_sharpe_ci_upper,
                exposure_result.annual_alpha_ci_lower,
                exposure_result.annual_alpha_ci_upper,
                paired_check.confidence_interval_lower,
                paired_check.confidence_interval_upper,
            ]
        ).all():
            raise ValueError("bootstrap confidence interval contains nonfinite values")
        results["bootstrap"] = {
            "status": "PASS",
            "detail": f"Paired stationary bootstrap completed with {exposure_result.replicates} "
            f"study replicates; paired-helper smoke test and seed reproducibility passed.",
        }
        results["exposure_benchmark"] = {
            "status": "SUPPLEMENTAL",
            "detail": "Exposure-matched benchmark computed; interpretation is non-gating.",
        }
    except (OSError, ValueError, TypeError, KeyError) as exc:
        results["bootstrap"] = {"status": "FAIL", "detail": f"Bootstrap validation failed: {exc}"}
        results["exposure_benchmark"] = {
            "status": "UNAVAILABLE",
            "detail": "Exposure benchmark could not be computed from valid development inputs.",
        }

    try:
        if returns_frame is None or exposure_result is None:
            raise ValueError("valid development return inputs are required")
        dsr_settings = config["dsr_settings"]
        dsr = deflated_sharpe_confidence(
            strategy_returns,
            trial_count=dsr_settings["trial_count"],
            periods_per_year=dsr_settings["periods_per_year"],
        )
        threshold = float(dsr_settings["minimum_confidence"])
        dsr_status = "PASS" if dsr["confidence"] >= threshold else "FAIL"
        results["dsr"] = {
            "status": dsr_status,
            "detail": f"Deflated Sharpe confidence {dsr['confidence']:.4f}; "
            f"configured minimum {threshold:.4f}.",
        }
    except (ValueError, TypeError, KeyError) as exc:
        dsr = None
        results["dsr"] = {"status": "FAIL", "detail": f"DSR validation failed: {exc}"}

    required = config["required_validations"]
    missing = [
        name
        for name in required
        if results.get(name, {}).get("status") != "PASS"
    ]
    optional_failures = [
        name
        for name, result in results.items()
        if name not in required and result["status"] == "FAIL"
    ]
    if missing:
        classification = "NOT VALIDATED"
        decision_reason = "Required validation(s) did not pass: " + ", ".join(missing)
    elif exposure_result is None:
        classification = "VALIDATED WITH CAVEAT"
        decision_reason = "Required checks passed, but supplemental exposure benchmarking was unavailable."
    elif exposure_result.excess_annual_return_ci_lower > 0.0 and not optional_failures:
        classification = "VALIDATED"
        decision_reason = "Required checks passed and the exposure-matched annual-return interval is above zero."
    else:
        classification = "VALIDATED WITH CAVEAT"
        caveats = []
        if optional_failures:
            caveats.append("additional non-required checks failed: " + ", ".join(optional_failures))
        if exposure_result.excess_annual_return_ci_lower <= 0.0:
            caveats.append(
                "the supplemental exposure-matched annual-return interval includes or falls "
                "below zero, so a timing edge is not established"
            )
        decision_reason = "Required checks passed, with caveat: " + "; ".join(caveats) + "."

    bootstrap = config["bootstrap_settings"]
    walk = config["walk_forward_settings"]
    cost = config["cost_assumptions"]
    dsr_settings = config["dsr_settings"]
    holdout = config["holdout_dates"]
    _write_report(
        output_dir,
        config,
        results,
        exposure_result,
        dsr,
        classification,
        decision_reason,
        required,
        input_hashes,
        {
            "development_end": development_end.isoformat(),
            "walk_forward": walk,
            "bootstrap": bootstrap,
            "dsr": dsr_settings,
            "cost_assumptions": cost,
            "holdout_dates": holdout,
        },
    )
    try:
        displayed_path = output_dir.relative_to(ROOT)
    except ValueError:
        displayed_path = output_dir
    print(f"Validation {classification}: {displayed_path}")
    return 0 if classification != "NOT VALIDATED" else 1


def _write_report(
    output_dir: Path,
    config: dict[str, Any],
    results: dict[str, dict[str, str]],
    exposure: ExposureBenchmarkResult | None,
    dsr: dict[str, float] | None,
    classification: str,
    decision_reason: str,
    required: list[str],
    input_hashes: dict[str, str],
    settings: dict[str, Any],
) -> None:
    exposure_status = results["exposure_benchmark"]
    exposure_body = exposure_status["detail"]
    if exposure is not None:
        exposure_body += (
            f"\n\n- Mean exposure: {exposure.mean_exposure:.6f}"
            f"\n- Excess annual return: {exposure.excess_annual_return:.6%} "
            f"(CI {exposure.excess_annual_return_ci_lower:.6%}, "
            f"{exposure.excess_annual_return_ci_upper:.6%})"
            f"\n- Excess Sharpe: {exposure.excess_sharpe:.6f} "
            f"(CI {exposure.excess_sharpe_ci_lower:.6f}, "
            f"{exposure.excess_sharpe_ci_upper:.6f})"
            f"\n- Annual alpha: {exposure.annual_alpha:.6%} "
            f"(CI {exposure.annual_alpha_ci_lower:.6%}, "
            f"{exposure.annual_alpha_ci_upper:.6%})"
            f"\n- Bootstrap: {exposure.replicates} replicates; mean block "
            f"{exposure.mean_block_length}; seed {exposure.seed}; "
            f"confidence {exposure.confidence_level:.1%}"
        )

    dsr_body = results["dsr"]["detail"]
    if dsr is not None:
        dsr_body += (
            f"\n\n- Sharpe: {dsr['sharpe']:.6f}"
            f"\n- Expected maximum Sharpe: {dsr['expected_max_sharpe']:.6f}"
            f"\n- Standard error: {dsr['sharpe_standard_error']:.6f}"
        )

    reports = {
        "THRESHOLDS.md": "\n".join(
            [
                "# Preregistered Validation Settings",
                "",
                f"- Study: {config['study_name']}",
                f"- Hypothesis: {config['hypothesis']}",
                f"- Development end: {settings['development_end']}",
                f"- Base cost: {settings['cost_assumptions']['base_cost_bps_per_side']} bps per side",
                f"- Walk-forward: {json.dumps(settings['walk_forward'], sort_keys=True)}",
                f"- Bootstrap: {json.dumps(settings['bootstrap'], sort_keys=True)}",
                f"- DSR: {json.dumps(settings['dsr'], sort_keys=True)}",
                f"- Required validations: {', '.join(required)}",
                f"- Holdout dates recorded only (not accessed): {settings['holdout_dates']}",
                "",
                "The exposure-matched benchmark is supplemental and does not create a mandatory gate.",
            ]
        )
        + "\n",
        "ACCOUNTING_REPORT.md": f"# Accounting Validation\n\n**{results['accounting']['status']}** — {results['accounting']['detail']}\n",
        "LEAKAGE_REPORT.md": f"# Leakage Validation\n\n**{results['leakage']['status']}** — {results['leakage']['detail']}\n",
        "BOOTSTRAP_REPORT.md": f"# Bootstrap Validation\n\n**{results['bootstrap']['status']}** — {results['bootstrap']['detail']}\n",
        "EXPOSURE_BENCHMARK.md": f"# Exposure-Matched Benchmark\n\n**{exposure_status['status']}** — {exposure_body}\n",
        "DSR_REPORT.md": f"# Deflated Sharpe Validation\n\n**{results['dsr']['status']}** — {dsr_body}\n",
        "FINAL_VALIDATION_REPORT.md": "\n".join(
            [
                "# Final Validation Report",
                "",
                f"**Classification: {classification}**",
                "",
                decision_reason,
                "",
                "## Evidence",
                "",
                *[
                    f"- {name}: {results[name]['status']} — {results[name]['detail']}"
                    for name in (
                        "integrity",
                        "accounting",
                        "leakage",
                        "walk_forward",
                        "bootstrap",
                        "dsr",
                    )
                ],
                f"- Exposure benchmark (supplemental): {exposure_status['status']} — "
                f"{exposure_status['detail']}",
                "",
                "PASS means eligible for future consideration, not automatic advancement. "
                "FAIL means archive; do not delete the study.",
                "No holdout data were accessed. The exposure benchmark is supplemental, "
                "and its failure does not invalidate other strategy benefits.",
            ]
        )
        + "\n",
    }
    for name, body in reports.items():
        (output_dir / name).write_text(body, encoding="utf-8")

    output_hashes = {
        path.name: _sha256(path)
        for path in output_dir.iterdir()
        if path.is_file()
    }
    manifest = {
        "study_name": config["study_name"],
        "classification": classification,
        "generated_utc": pd.Timestamp.now(tz="UTC").isoformat(),
        "holdout_accessed": False,
        "development_end": settings["development_end"],
        "input_sha256": input_hashes,
        "output_sha256": output_hashes,
        "validation_status": results,
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run configuration-driven study validation and archive reports."
    )
    parser.add_argument("study_config", help="Path to a completed study_config.yaml")
    arguments = parser.parse_args()
    config_path = Path(arguments.study_config).resolve()
    try:
        if not config_path.is_file():
            raise FileNotFoundError(f"study configuration not found: {config_path}")
        config = _load_yaml(config_path)
        _validate_config(config)
        output_dir = ROOT / "validation" / _slug(config["study_name"])
        return _run_study_validation(config, config_path, output_dir)
    except (FileNotFoundError, OSError, StudyConfigError, ValueError, TypeError, KeyError) as exc:
        print(f"Study validation could not start: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
