from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd
import yaml

from src.framework.accounting import (
    compare_accounting_results,
    independently_account,
)
from src.framework.backtesting import run_backtest

ROOT = Path(__file__).resolve().parents[3]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    settings = yaml.safe_load(
        (ROOT / "config/research_settings.yaml").read_text(encoding="utf-8")
    )
    universe = yaml.safe_load(
        (ROOT / "config/universe.yaml").read_text(encoding="utf-8")
    )
    version = settings["dataset_version"]
    dataset_path = ROOT / "data/processed" / f"{version}.parquet"
    if not dataset_path.is_file():
        raise FileNotFoundError(f"configured development dataset is missing: {version}")

    long_prices = pd.read_parquet(dataset_path, columns=["date", "symbol", "Close"])
    prices = (
        long_prices.pivot(index="date", columns="symbol", values="Close")
        .sort_index()
        .astype(float)
    )
    symbols = [*universe["risky_etfs"], universe["cash_proxy"]]
    prices = prices.reindex(columns=symbols)
    prices = prices.dropna(how="any")
    if prices.empty or not prices.index.is_monotonic_increasing:
        raise ValueError("real-basket dataset has no valid common coverage")

    month_ends = prices.index.to_period("M").drop_duplicates()
    decision_dates = [
        prices.index[prices.index.to_period("M") == month][-1]
        for month in month_ends
    ]
    decision_dates = [day for day in decision_dates if day != prices.index[-1]]
    target = pd.DataFrame(
        1.0 / len(symbols),
        index=pd.DatetimeIndex(decision_dates),
        columns=symbols,
    )
    initial = {symbol: float(symbol == universe["cash_proxy"]) for symbol in symbols}
    cost = float(settings["base_cost_bps_per_side"])
    engine = run_backtest(prices, target, initial, cost_bps_per_side=cost)
    audit = independently_account(
        prices,
        target,
        initial,
        cost_bps_per_side=cost,
    )
    errors = compare_accounting_results(
        engine,
        audit,
        tolerance=float(settings["accounting_tolerance"]),
    )

    result_path = ROOT / "logs" / f"real-basket-accounting_{version}.json"
    result = {
        "status": "passed",
        "dataset_version": version,
        "dataset_sha256": _sha256(dataset_path),
        "start_date": prices.index[0].date().isoformat(),
        "end_date": prices.index[-1].date().isoformat(),
        "sessions": len(prices),
        "assets": len(symbols),
        "cost_bps_per_side": cost,
        "tolerance": float(settings["accounting_tolerance"]),
        "maximum_absolute_errors": errors,
    }
    with result_path.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(
        f"real-basket accounting: PASS sessions={len(prices)} assets={len(symbols)} "
        f"max_error={max(errors.values()):.3g}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
