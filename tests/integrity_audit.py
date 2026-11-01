from __future__ import annotations

import csv
from datetime import date, datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEV_END = date(2020, 12, 31)
EXPECTED_MANIFEST_SHA256 = "bf8b80dddf029e68477826e86734c4948b820399a9d8b11305d3079817ae7789"
DATE_FIELDS = {"date", "session_date", "datetime", "timestamp"}
DATA_ROOTS = (Path("data/raw"), Path("data/processed"), Path("data/snapshots"))
PROVENANCE_FIELDS = {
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
}


def _date_value(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        if "T" in value:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
        return date.fromisoformat(value)
    raise ValueError("unparseable dataset date")


def _is_dataset_file(path: Path) -> bool:
    return path.is_file() and path.name != ".gitkeep"


def _collect_data_files(errors: list[str]) -> list[Path]:
    files: list[Path] = []
    for relative_root in DATA_ROOTS:
        root = ROOT / relative_root
        if not root.exists():
            continue
        for current, directories, filenames in os.walk(root, topdown=True):
            forbidden = [
                directory
                for directory in directories
                if directory.lower() in {"holdout", "forward"}
            ]
            if forbidden:
                errors.append(
                    f"{relative_root}: restricted data subdirectory exists; contents not inspected"
                )
                directories[:] = [
                    directory for directory in directories if directory not in forbidden
                ]
            for filename in filenames:
                path = Path(current) / filename
                if _is_dataset_file(path):
                    if path.suffix.lower() not in {".csv", ".json", ".parquet"}:
                        errors.append(f"{path.relative_to(ROOT)}: unsupported dataset format")
                    else:
                        files.append(path)
    return files


def _scan_csv_dates(path: Path) -> list[date]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None:
            raise ValueError("CSV has no header")
        date_field = next(
            (field for field in reader.fieldnames if field.lower() in DATE_FIELDS),
            None,
        )
        if date_field is None:
            raise ValueError("CSV has no recognized date column")
        return [_date_value(row[date_field]) for row in reader if row.get(date_field)]


def _json_dates(value: Any) -> list[date]:
    found: list[date] = []
    if isinstance(value, dict):
        for key, child in value.items():
            if str(key).lower() in DATE_FIELDS:
                if isinstance(child, list):
                    found.extend(_date_value(item) for item in child)
                else:
                    found.append(_date_value(child))
            else:
                found.extend(_json_dates(child))
    elif isinstance(value, list):
        for child in value:
            found.extend(_json_dates(child))
    return found


def _scan_parquet_dates(path: Path) -> list[date]:
    if importlib.util.find_spec("pyarrow") is None:
        raise ImportError("pyarrow is required to audit Parquet datasets")
    import pyarrow.parquet as parquet

    schema = parquet.read_schema(path)
    date_field = next(
        (field for field in schema.names if field.lower() in DATE_FIELDS),
        None,
    )
    if date_field is None:
        raise ValueError("Parquet dataset has no recognized date column")
    values = parquet.read_table(path, columns=[date_field]).column(date_field).to_pylist()
    return [_date_value(value) for value in values]


def _scan_dataset_dates(path: Path) -> list[date]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return _scan_csv_dates(path)
    if suffix == ".json":
        values = _json_dates(json.loads(path.read_text(encoding="utf-8")))
        if not values:
            raise ValueError("JSON dataset has no recognized date values")
        return values
    if suffix == ".parquet":
        return _scan_parquet_dates(path)
    raise ValueError("unsupported dataset format")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _check_provenance(data_files: list[Path], errors: list[str]) -> None:
    manifest_path = ROOT / "data/manifests/datasets.csv"
    with manifest_path.open("r", encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None or not PROVENANCE_FIELDS.issubset(reader.fieldnames):
            errors.append("dataset provenance manifest is missing required columns")
            return
        records = list(reader)

    registered: dict[Path, dict[str, str]] = {}
    for record in records:
        relative = Path(record["path"])
        if relative.is_absolute() or ".." in relative.parts:
            errors.append("dataset provenance contains an unsafe path")
            continue
        candidate = (ROOT / relative).resolve()
        if ROOT not in candidate.parents or not candidate.is_file():
            errors.append("dataset provenance points to a missing or out-of-scope file")
            continue
        if candidate in registered:
            errors.append("dataset provenance contains a duplicate path")
            continue
        registered[candidate] = record
        if any(not record.get(field, "").strip() for field in PROVENANCE_FIELDS):
            errors.append(f"{relative}: dataset provenance is incomplete")
            continue
        try:
            actual_end = _date_value(record["actual_end"])
            requested_end = _date_value(record["requested_end"])
        except ValueError:
            errors.append(f"{relative}: dataset provenance has an invalid end date")
            continue
        if actual_end > DEV_END or requested_end > DEV_END:
            errors.append(f"{relative}: dataset provenance exceeds DEV_END")
        if not re.fullmatch(r"[0-9a-f]{64}", record["sha256"]):
            errors.append(f"{relative}: invalid dataset SHA-256")
        elif _sha256(candidate) != record["sha256"]:
            errors.append(f"{relative}: dataset SHA-256 mismatch")

    actual_files = {path.resolve() for path in data_files}
    if actual_files != set(registered):
        errors.append("development data files and provenance entries do not match")


def _check_hosts(errors: list[str]) -> None:
    allowed_path = ROOT / "config/allowed_hosts.yaml"
    hosts = {
        match.group(1).lower()
        for line in allowed_path.read_text(encoding="utf-8").splitlines()
        if (match := re.match(r"^\s*-\s*([A-Za-z0-9.-]+)\s*$", line))
    }
    with (ROOT / "logs/host_access.csv").open("r", encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            host = row.get("host", "").lower()
            if not host or host not in hosts:
                errors.append("network log contains an unapproved or missing host")
            if row.get("market_data_returned", "").lower() != "false":
                errors.append("Phase 0 network log reports returned market data")


def _check_experiments(errors: list[str]) -> None:
    registry_path = ROOT / "experiments/preregistration/trial_registry.csv"
    with registry_path.open("r", encoding="utf-8", newline="") as stream:
        registered_ids = {
            row["trial_id"]
            for row in csv.DictReader(stream)
            if row.get("trial_id")
        }

    experiments_root = ROOT / "experiments"
    for folder in experiments_root.iterdir():
        if not folder.is_dir() or not folder.name.startswith("EXP-"):
            continue
        payload_files = [
            path
            for path in folder.rglob("*")
            if path.is_file() and path.name != ".gitkeep"
        ]
        if not payload_files:
            continue
        metadata_path = folder / "experiment.json"
        if not metadata_path.is_file():
            errors.append(f"{folder.name}: experiment has no registry metadata")
            continue
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if metadata.get("trial_id") not in registered_ids:
            errors.append(f"{folder.name}: experiment trial is not registered")


def run_integrity_audit() -> list[str]:
    errors: list[str] = []

    manifest_path = ROOT / "config/holdout_manifest.txt"
    if _sha256(manifest_path) != EXPECTED_MANIFEST_SHA256:
        errors.append("holdout manifest SHA-256 mismatch")

    unlock_text = (ROOT / "config/holdout_unlock.yaml").read_text(encoding="utf-8")
    flags = dict(
        (match.group(1), match.group(2).lower())
        for line in unlock_text.splitlines()
        if (match := re.match(r"^\s*(HOLDOUT_UNLOCKED|FORWARD_SHADOW_ENABLED):\s*(true|false)\s*$", line))
    )
    if flags != {"HOLDOUT_UNLOCKED": "false", "FORWARD_SHADOW_ENABLED": "false"}:
        errors.append("holdout or forward-shadow permission flags are not both false")

    for restricted in (ROOT / "data/holdout", ROOT / "data/forward"):
        if restricted.exists():
            errors.append(f"{restricted.relative_to(ROOT)} exists; contents not inspected")

    data_files = _collect_data_files(errors)
    for path in data_files:
        try:
            dates = _scan_dataset_dates(path)
            if any(value > DEV_END for value in dates):
                errors.append(f"{path.relative_to(ROOT)} contains a row after DEV_END")
        except (ImportError, OSError, ValueError):
            errors.append(f"{path.relative_to(ROOT)} could not be fully audited")
    _check_provenance(data_files, errors)
    _check_hosts(errors)
    _check_experiments(errors)

    result_path = ROOT / "logs/fast-test-result.json"
    if not result_path.is_file():
        errors.append("fast test result is missing")
    else:
        result = json.loads(result_path.read_text(encoding="utf-8"))
        if (
            result.get("test_status") != "passed"
            or result.get("failed") != 0
            or result.get("errors") != 0
        ):
            errors.append("fast test result reports failures")

    return errors


def main() -> int:
    errors = run_integrity_audit()
    if errors:
        print(f"integrity audit: FAIL errors={len(errors)}")
        return 1
    print("integrity audit: PASS errors=0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
