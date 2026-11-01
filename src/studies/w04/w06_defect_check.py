from __future__ import annotations

import csv
from datetime import datetime, timezone
import hashlib
import json
import logging
from pathlib import Path

import pandas as pd
import yaml

from src.framework.date_policy import parse_date
from src.studies.w04.phase1_data import _append_provenance
from src.studies.w04.provider import (
    AllowedHostSession,
    _append_host_log,
    _configured_hosts,
    fetch_one_symbol,
)

ROOT = Path(__file__).resolve().parents[3]
REFERENCE_PATH = ROOT / "data/raw/w06_spy_close_reference.csv"
PROVENANCE_FIELDS = [
    "date",
    "Open",
    "High",
    "Low",
    "Close",
    "Adj Close",
    "Volume",
    "Dividends",
    "Stock Splits",
]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _fetch_reference(start: str, end: str) -> None:
    logger = logging.getLogger("w06-development-date-filter")
    logger.setLevel(logging.WARNING)
    handler = logging.FileHandler(
        ROOT / "logs/w06-development-date-filter.log",
        encoding="utf-8",
    )
    logger.addHandler(handler)
    session = AllowedHostSession(_configured_hosts())
    try:
        rows, _ = fetch_one_symbol(
            "SPY",
            start,
            end,
            session,
            logger,
            auto_adjust=False,
        )
    finally:
        _append_host_log(session, "W06 defect check; adjusted and unadjusted SPY close")
        handler.close()
        logger.removeHandler(handler)
        session.close()
    if not rows:
        raise ValueError("provider returned no bounded SPY reference rows")
    with REFERENCE_PATH.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=PROVENANCE_FIELDS, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)


def _append_reference_provenance(start: str, end: str) -> None:
    frame = pd.read_csv(REFERENCE_PATH, parse_dates=["date"])
    _append_provenance(
        [
            {
                "path": str(REFERENCE_PATH.relative_to(ROOT)).replace("\\", "/"),
                "sha256": _sha256(REFERENCE_PATH),
                "provider": "Yahoo Finance via yfinance",
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "instrument": "SPY",
                "requested_start": start,
                "requested_end": end,
                "actual_start": frame["date"].min().date().isoformat(),
                "actual_end": frame["date"].max().date().isoformat(),
                "granularity": "daily",
                "price_field": "unadjusted Close and adjusted Adj Close; W06 defect check only",
                "adjustment_method": "yfinance auto_adjust=False",
                "calendar": "XNYS",
                "missing_data_treatment": "retain gaps; signal comparison uses available rows",
                "validation_results": "development-date bounded; all provider rows retained",
            }
        ]
    )


def main() -> int:
    settings = yaml.safe_load(
        (ROOT / "config/research_settings.yaml").read_text(encoding="utf-8")
    )
    version = settings["dataset_version"]
    result_path = ROOT / "logs" / f"w06-defect-check_{version}.json"
    if result_path.exists():
        raise FileExistsError(f"refusing to overwrite W06 defect check: {result_path.name}")

    start = settings["warmup_start"]
    end = settings["development_end"]
    if not REFERENCE_PATH.exists():
        _fetch_reference(start, end)
    else:
        with REFERENCE_PATH.open("r", encoding="utf-8", newline="") as stream:
            if not any(csv.DictReader(stream)):
                raise ValueError("existing W06 reference dataset is empty")
    _append_reference_provenance(start, end)

    frame = pd.read_csv(REFERENCE_PATH, parse_dates=["date"]).set_index("date").sort_index()
    if frame.index.has_duplicates:
        raise ValueError("W06 reference dataset contains duplicate dates")
    if frame.index.max().date() > parse_date(end, "development_end"):
        raise ValueError("W06 reference dataset exceeds development boundary")
    adjusted = pd.to_numeric(frame["Adj Close"], errors="raise")
    unadjusted = pd.to_numeric(frame["Close"], errors="raise")
    original_sma = unadjusted.rolling(200, min_periods=200).mean()
    corrected_sma = adjusted.rolling(200, min_periods=200).mean()
    original_signal = adjusted > original_sma
    corrected_signal = adjusted > corrected_sma
    development = frame.index >= pd.Timestamp(settings["development_start"])
    comparable = development & original_sma.notna() & corrected_sma.notna()
    if not comparable.any():
        raise ValueError("W06 defect check has no fully warmed development sessions")
    original = original_signal.loc[comparable]
    corrected = corrected_signal.loc[comparable]
    differences = original.ne(corrected)

    result = {
        "status": "executed",
        "dataset_version": version,
        "reference_sha256": _sha256(REFERENCE_PATH),
        "signal_definition_original": "adjusted SPY Close > 200-session SMA of unadjusted SPY Close",
        "signal_definition_corrected": "adjusted SPY Close > 200-session SMA of adjusted SPY Close",
        "comparison_start": original.index[0].date().isoformat(),
        "comparison_end": original.index[-1].date().isoformat(),
        "sessions": int(comparable.sum()),
        "original_risk_on_sessions": int(original.sum()),
        "original_risk_on_share": float(original.mean()),
        "corrected_risk_on_sessions": int(corrected.sum()),
        "corrected_risk_on_share": float(corrected.mean()),
        "different_signal_sessions": int(differences.sum()),
        "different_signal_share": float(differences.mean()),
        "performance_comparison": "not performed; this is a source-defect feasibility check",
    }
    with result_path.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(
        f"W06 defect check: sessions={result['sessions']} "
        f"original_risk_on={result['original_risk_on_share']:.3f} "
        f"corrected_risk_on={result['corrected_risk_on_share']:.3f} "
        f"signal_differences={result['different_signal_sessions']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
