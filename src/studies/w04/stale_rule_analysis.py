from __future__ import annotations

import csv
import json
from pathlib import Path

import pandas as pd
import yaml

from src.framework.data_validation import detect_stale_prices

ROOT = Path(__file__).resolve().parents[3]


def _write_csv_once(path: Path, fields: list[str], rows: list[dict[str, str]]) -> None:
    if path.exists():
        raise FileExistsError(f"refusing to overwrite immutable file: {path.name}")
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    settings = yaml.safe_load(
        (ROOT / "config/research_settings.yaml").read_text(encoding="utf-8")
    )
    version = settings["dataset_version"]
    rule = settings["stale_price_rule"]
    if rule["version"] != "v2" or not rule["flag_unchanged_close_with_zero_volume"]:
        raise ValueError("configured stale-price rule is not the supported v2 rule")
    dataset_path = ROOT / "data/processed" / f"{version}.parquet"
    v1_flags_path = ROOT / "data/manifests" / f"validation_flags_{version}.csv"
    if not dataset_path.is_file() or not v1_flags_path.is_file():
        raise FileNotFoundError("versioned dataset or v1 validation flags are missing")

    prices = pd.read_parquet(dataset_path, columns=["date", "symbol", "Close", "Volume"])
    prices["date"] = pd.to_datetime(prices["date"])
    v2_flags: list[dict[str, str]] = []
    max_streaks: dict[str, int] = {}
    for symbol, frame in prices.sort_values("date").groupby("symbol", sort=True):
        frame = frame.set_index("date")
        unchanged = frame["Close"].eq(frame["Close"].shift())
        run_lengths = unchanged.groupby((~unchanged).cumsum()).transform("sum")
        max_streaks[symbol] = int(run_lengths.max()) if not frame.empty else 0
        for flag in detect_stale_prices(
            frame["Close"],
            frame["Volume"],
            minimum_unchanged_streak=int(rule["minimum_unchanged_streak"]),
        ):
            v2_flags.append({"symbol": symbol, **flag})

    v1 = pd.read_csv(v1_flags_path)
    v1_stale = v1.loc[v1["reason"].eq("unchanged_close")]
    v1_keys = {
        (row.symbol, row.date)
        for row in v1_stale.itertuples(index=False)
    }
    v2_keys = {
        (row["symbol"], row["date"])
        for row in v2_flags
    }
    manifest_path = ROOT / "data/manifests" / f"stale_price_flags_{version}_v2.csv"
    _write_csv_once(
        manifest_path,
        ["symbol", "date", "reason"],
        sorted(v2_flags, key=lambda row: (row["symbol"], row["date"], row["reason"])),
    )

    comparison = {
        "dataset_version": version,
        "rule_version": rule["version"],
        "minimum_unchanged_streak": int(rule["minimum_unchanged_streak"]),
        "zero_volume_rule": "flag unchanged close with zero volume",
        "v1_unchanged_close_flags": len(v1_stale),
        "v2_stale_price_flags": len(v2_flags),
        "v1_flags_not_flagged_by_v2": len(v1_keys - v2_keys),
        "v2_flags_not_flagged_by_v1": len(v2_keys - v1_keys),
        "v2_flags_by_symbol": {
            symbol: sum(flag["symbol"] == symbol for flag in v2_flags)
            for symbol in sorted(prices["symbol"].unique())
        },
        "maximum_unchanged_streak_by_symbol": max_streaks,
    }
    comparison_path = ROOT / "logs" / f"stale-detection-comparison_{version}.json"
    with comparison_path.open("x", encoding="utf-8") as stream:
        json.dump(comparison, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(
        f"stale rule comparison: v1={len(v1_stale)} v2={len(v2_flags)} "
        f"removed={len(v1_keys - v2_keys)} added={len(v2_keys - v1_keys)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
