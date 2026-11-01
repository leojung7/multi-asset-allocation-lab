from __future__ import annotations

import csv
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import logging
from pathlib import Path

import exchange_calendars as xcals
import pandas as pd
import yaml

from src.framework.data_validation import validate_ohlc
from src.studies.w04.provider import (
    AllowedHostSession,
    _append_host_log,
    _configured_hosts,
    fetch_one_symbol,
    persist_symbol_rows,
)

ROOT = Path(__file__).resolve().parents[3]
PROVENANCE_FIELDS = [
    "path",
    "sha256",
    "provider",
    "retrieved_at",
    "instrument",
    "requested_start",
    "requested_end",
    "actual_start",
    "actual_end",
    "granularity",
    "price_field",
    "adjustment_method",
    "calendar",
    "missing_data_treatment",
    "validation_results",
]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _package_versions() -> None:
    destination = ROOT / "logs/dependency_versions.csv"
    packages = ("numpy", "pandas", "pyarrow", "PyYAML", "exchange-calendars", "yfinance")
    versions = {
        package: importlib.metadata.version(package)
        for package in packages
    }
    if destination.exists():
        with destination.open("r", encoding="utf-8", newline="") as stream:
            recorded = {
                row["package"]: row["version"]
                for row in csv.DictReader(stream)
            }
        if recorded != versions:
            raise ValueError("installed dependency versions differ from immutable record")
        return
    with destination.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["package", "version"])
        writer.writerows(versions.items())


def _append_provenance(records: list[dict[str, str]]) -> None:
    path = ROOT / "data/manifests/datasets.csv"
    if not path.is_file():
        raise FileNotFoundError("dataset provenance manifest is missing")
    with path.open("r", encoding="utf-8", newline="") as stream:
        existing = {
            row["path"]: row["sha256"]
            for row in csv.DictReader(stream)
            if row.get("path")
        }
    new_records: list[dict[str, str]] = []
    for record in records:
        old_hash = existing.get(record["path"])
        if old_hash is not None:
            if old_hash != record["sha256"]:
                raise ValueError("immutable dataset hash changed")
            continue
        new_records.append(record)
        existing[record["path"]] = record["sha256"]
    with path.open("a", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=PROVENANCE_FIELDS, extrasaction="raise")
        writer.writerows(new_records)


def _expected_sessions(calendar_name: str, start: str, end: str) -> pd.DatetimeIndex:
    calendar = xcals.get_calendar(calendar_name, start=start, end=end)
    sessions = calendar.sessions
    first = pd.Timestamp(start, tz=sessions.tz)
    last = pd.Timestamp(end, tz=sessions.tz)
    return pd.DatetimeIndex(sessions[(sessions >= first) & (sessions <= last)]).tz_localize(None)


def _raw_frame(symbol: str, path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, parse_dates=["date"])
    frame.insert(1, "symbol", symbol)
    return frame


def _prepare_outputs(
    symbols: list[str],
    dataset_paths: dict[str, Path],
    requested_start: str,
    requested_end: str,
    calendar_name: str,
    maximum_daily_move: float,
) -> tuple[pd.DataFrame, list[dict[str, str]], list[dict[str, str]], list[dict[str, str]]]:
    expected = _expected_sessions(calendar_name, requested_start, requested_end)
    first_valid: list[dict[str, str]] = []
    flags_output: list[dict[str, str]] = []
    provenance: list[dict[str, str]] = []
    frames: list[pd.DataFrame] = []
    retrieved_at = datetime.now(timezone.utc).isoformat()

    for symbol in symbols:
        path = dataset_paths[symbol]
        frame = pd.read_csv(path, parse_dates=["date"]).set_index("date")
        frame = frame.sort_index()
        if frame.empty:
            raise ValueError(f"no retained observations for {symbol}")
        symbol_sessions = expected[expected >= frame.index.min()]
        flags = validate_ohlc(frame, symbol_sessions, maximum_daily_move)
        for flag in flags:
            flags_output.append(
                {
                    "symbol": symbol,
                    "date": flag["date"],
                    "reason": flag["reason"],
                    "disposition": "pending_review",
                }
            )

        first_valid.append(
            {
                "symbol": symbol,
                "first_valid_date": frame.index.min().date().isoformat(),
                "last_valid_date": frame.index.max().date().isoformat(),
                "observations": str(len(frame)),
                "missing_sessions": str(
                    sum(flag["reason"] == "missing_session" for flag in flags)
                ),
                "flagged_rows": str(
                    sum(flag["reason"] != "missing_session" for flag in flags)
                ),
            }
        )
        frames.append(frame.reset_index().assign(symbol=symbol))
        provenance.append(
            {
                "path": str(path.relative_to(ROOT)).replace("\\", "/"),
                "sha256": _sha256(path),
                "provider": "Yahoo Finance via yfinance",
                "retrieved_at": retrieved_at,
                "instrument": symbol,
                "requested_start": requested_start,
                "requested_end": requested_end,
                "actual_start": frame.index.min().date().isoformat(),
                "actual_end": frame.index.max().date().isoformat(),
                "granularity": "daily",
                "price_field": "auto-adjusted OHLC; adjusted Close used for signals and returns",
                "adjustment_method": "yfinance auto_adjust=True",
                "calendar": calendar_name,
                "missing_data_treatment": "retain gaps; instrument ineligible when price is missing",
                "validation_results": f"flags={len(flags)}; all rows retained; dispositions=pending_review",
            }
        )

    long_prices = pd.concat(frames, ignore_index=True)
    long_prices = long_prices.sort_values(["date", "symbol"], kind="stable")
    return long_prices, first_valid, flags_output, provenance


def _write_csv_once(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    if path.exists():
        raise FileExistsError(f"refusing to overwrite immutable file: {path.name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    settings = yaml.safe_load((ROOT / "config/research_settings.yaml").read_text(encoding="utf-8"))
    universe = yaml.safe_load((ROOT / "config/universe.yaml").read_text(encoding="utf-8"))
    symbols = [*universe["risky_etfs"], universe["cash_proxy"]]
    start = settings["warmup_start"]
    end = settings["development_end"]
    version = settings["dataset_version"]
    processed_path = ROOT / "data/processed" / f"{version}.parquet"
    first_valid_path = ROOT / "data/manifests" / f"first_valid_dates_{version}.csv"
    flags_path = ROOT / "data/manifests" / f"validation_flags_{version}.csv"
    if processed_path.exists() or first_valid_path.exists() or flags_path.exists():
        raise FileExistsError("Phase 1 dataset outputs already exist; do not overwrite")
    raw_paths = [ROOT / "data/raw" / f"{symbol.lower()}_adjusted.csv" for symbol in symbols]

    logger = logging.getLogger("development-date-filter")
    logger.setLevel(logging.WARNING)
    handler = logging.FileHandler(ROOT / "logs/development-date-filter.log", encoding="utf-8")
    logger.addHandler(handler)
    session = AllowedHostSession(_configured_hosts())
    safe_rows: dict[str, list[dict[str, object]]] = {}
    summary_counts = {"accepted": 0, "discarded": 0}
    existing = [path.exists() for path in raw_paths]
    if any(existing) and not all(existing):
        raise FileExistsError("partial immutable raw datasets exist; do not overwrite or refetch")
    try:
        if all(existing):
            dataset_paths = dict(zip(symbols, raw_paths, strict=True))
            boundary = pd.Timestamp(end)
            for path in raw_paths:
                date_column = pd.read_csv(path, usecols=["date"], parse_dates=["date"])["date"]
                if date_column.empty or date_column.max() > boundary:
                    raise ValueError("existing raw data violates the configured date boundary")
                summary_counts["accepted"] += len(date_column)
        else:
            for symbol in symbols:
                try:
                    rows, summary = fetch_one_symbol(
                        symbol,
                        start,
                        end,
                        session,
                        logger,
                    )
                finally:
                    _append_host_log(session, "development daily price download")
                safe_rows[symbol] = rows
                summary_counts["accepted"] += summary.accepted_rows
                summary_counts["discarded"] += summary.discarded_after_boundary
            dataset_paths = {
                symbol: persist_symbol_rows(symbol, safe_rows[symbol])
                for symbol in symbols
            }
    finally:
        handler.close()
        logger.removeHandler(handler)
        session.close()

    long_prices, first_valid, flags, provenance = _prepare_outputs(
        symbols,
        dataset_paths,
        start,
        end,
        settings["nyse_calendar"],
        float(settings["maximum_daily_move_flag"]),
    )
    long_prices.to_parquet(processed_path, index=False)
    provenance.append(
        {
            "path": str(processed_path.relative_to(ROOT)).replace("\\", "/"),
            "sha256": _sha256(processed_path),
            "provider": "Yahoo Finance via yfinance",
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "instrument": "configured universe",
            "requested_start": start,
            "requested_end": end,
            "actual_start": long_prices["date"].min().date().isoformat(),
            "actual_end": long_prices["date"].max().date().isoformat(),
            "granularity": "daily",
            "price_field": "auto-adjusted OHLC; adjusted Close used for signals and returns",
            "adjustment_method": "yfinance auto_adjust=True",
            "calendar": settings["nyse_calendar"],
            "missing_data_treatment": "retain gaps; instrument ineligible when price is missing",
            "validation_results": f"version={version}; rows={len(long_prices)}; flagged_rows={len(flags)}; all rows retained",
        }
    )
    _append_provenance(provenance)
    _write_csv_once(
        first_valid_path,
        ["symbol", "first_valid_date", "last_valid_date", "observations", "missing_sessions", "flagged_rows"],
        first_valid,
    )
    _write_csv_once(
        flags_path,
        ["symbol", "date", "reason", "disposition"],
        flags,
    )
    _package_versions()
    print(
        f"development data: instruments={len(symbols)} rows={summary_counts['accepted']} "
        f"discarded_after_boundary={summary_counts['discarded']} flags={len(flags)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
