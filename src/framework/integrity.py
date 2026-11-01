from __future__ import annotations

import csv
from datetime import date, datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
from typing import Any, Mapping

from .date_policy import parse_date
from .registry import RegistryError, load_registry


def _relative_path(root: Path, value: str) -> Path:
    path = Path(value)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("configured path must stay inside the project root")
    return root / path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _collect_data_files(
    root: Path,
    configured_roots: list[str],
    restricted_names: set[str],
    errors: list[str],
) -> list[Path]:
    files: list[Path] = []
    for configured_root in configured_roots:
        data_root = _relative_path(root, configured_root)
        if not data_root.exists():
            continue
        for current, directories, filenames in os.walk(data_root, topdown=True):
            restricted = [
                name
                for name in directories
                if name.lower() in restricted_names
            ]
            if restricted:
                errors.append(
                    f"{configured_root}: restricted data subdirectory exists; contents not inspected"
                )
                directories[:] = [
                    name for name in directories if name not in restricted
                ]
            for filename in filenames:
                path = Path(current) / filename
                if path.name == ".gitkeep":
                    continue
                if path.suffix.lower() not in {".csv", ".json", ".parquet"}:
                    errors.append(f"{path.relative_to(root)}: unsupported dataset format")
                else:
                    files.append(path)
    return files


def _csv_dates(path: Path, date_fields: set[str]) -> list[date]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None:
            raise ValueError("CSV has no header")
        date_field = next(
            (field for field in reader.fieldnames if field.lower() in date_fields),
            None,
        )
        if date_field is None:
            raise ValueError("CSV has no recognized date column")
        return [
            parse_date(row[date_field], "dataset date")
            for row in reader
            if row.get(date_field)
        ]


def _json_dates(value: Any, date_fields: set[str]) -> list[date]:
    found: list[date] = []
    if isinstance(value, dict):
        for key, child in value.items():
            if str(key).lower() in date_fields:
                if isinstance(child, list):
                    found.extend(parse_date(item, "dataset date") for item in child)
                else:
                    found.append(parse_date(child, "dataset date"))
            else:
                found.extend(_json_dates(child, date_fields))
    elif isinstance(value, list):
        for child in value:
            found.extend(_json_dates(child, date_fields))
    return found


def _parquet_dates(path: Path, date_fields: set[str]) -> list[date]:
    if importlib.util.find_spec("pyarrow") is None:
        raise ImportError("pyarrow is required to audit Parquet datasets")
    import pyarrow.parquet as parquet

    schema = parquet.read_schema(path)
    date_field = next(
        (field for field in schema.names if field.lower() in date_fields),
        None,
    )
    if date_field is None:
        raise ValueError("Parquet dataset has no recognized date column")
    values = parquet.read_table(path, columns=[date_field]).column(date_field).to_pylist()
    return [parse_date(value, "dataset date") for value in values]


def _dataset_dates(path: Path, date_fields: set[str]) -> list[date]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return _csv_dates(path, date_fields)
    if suffix == ".json":
        values = _json_dates(json.loads(path.read_text(encoding="utf-8")), date_fields)
        if not values:
            raise ValueError("JSON dataset has no recognized date values")
        return values
    if suffix == ".parquet":
        return _parquet_dates(path, date_fields)
    raise ValueError("unsupported dataset format")


def _check_data_dates(
    files: list[Path],
    date_fields: set[str],
    boundary: date,
    root: Path,
    errors: list[str],
) -> None:
    for path in files:
        try:
            if any(value > boundary for value in _dataset_dates(path, date_fields)):
                errors.append(f"{path.relative_to(root)} contains a row after the configured boundary")
        except (ImportError, OSError, TypeError, ValueError):
            errors.append(f"{path.relative_to(root)} could not be fully audited")


def _check_provenance(
    root: Path,
    data_files: list[Path],
    policy: Mapping[str, Any],
    boundary: date,
    errors: list[str],
) -> None:
    manifest_path = _relative_path(root, policy["provenance_manifest_path"])
    required_fields = set(policy["provenance_fields"])
    with manifest_path.open("r", encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None or not required_fields.issubset(reader.fieldnames):
            errors.append("dataset provenance manifest is missing required columns")
            return
        records = list(reader)

    registered: dict[Path, dict[str, str]] = {}
    for record in records:
        relative = Path(record["path"])
        if relative.is_absolute() or ".." in relative.parts:
            errors.append("dataset provenance contains an unsafe path")
            continue
        candidate = (root / relative).resolve()
        if root.resolve() not in candidate.parents or not candidate.is_file():
            errors.append("dataset provenance points to a missing or out-of-scope file")
            continue
        if candidate in registered:
            errors.append("dataset provenance contains a duplicate path")
            continue
        registered[candidate] = record
        if any(not record.get(field, "").strip() for field in required_fields):
            errors.append(f"{relative}: dataset provenance is incomplete")
            continue
        try:
            actual_end = parse_date(record["actual_end"], "actual_end")
            requested_end = parse_date(record["requested_end"], "requested_end")
        except (TypeError, ValueError):
            errors.append(f"{relative}: dataset provenance has an invalid end date")
            continue
        if actual_end > boundary or requested_end > boundary:
            errors.append(f"{relative}: dataset provenance exceeds the configured boundary")
        if not re.fullmatch(r"[0-9a-f]{64}", record["sha256"]):
            errors.append(f"{relative}: invalid dataset SHA-256")
        elif _sha256(candidate) != record["sha256"]:
            errors.append(f"{relative}: dataset SHA-256 mismatch")

    actual_files = {path.resolve() for path in data_files}
    if actual_files != set(registered):
        errors.append("development data files and provenance entries do not match")


def _yaml_list_values(path: Path) -> set[str]:
    return {
        match.group(1).lower()
        for line in path.read_text(encoding="utf-8").splitlines()
        if (match := re.match(r"^\s*-\s*([A-Za-z0-9.-]+)\s*$", line))
    }


def _check_hosts(root: Path, policy: Mapping[str, Any], errors: list[str]) -> None:
    allowed_hosts = _yaml_list_values(_relative_path(root, policy["allowed_hosts_path"]))
    log_path = _relative_path(root, policy["host_access_log_path"])
    with log_path.open("r", encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            host = row.get("host", "").lower()
            if not host or host not in allowed_hosts:
                errors.append("network log contains an unapproved or missing host")


def _check_experiments(root: Path, policy: Mapping[str, Any], errors: list[str]) -> None:
    registry_path = _relative_path(root, policy["registry_path"])
    try:
        registered = load_registry(registry_path, policy["registry_id_field"])
    except RegistryError as exc:
        errors.append(str(exc))
        return

    experiments_root = _relative_path(root, policy["experiments_root"])
    metadata_name = policy["experiment_metadata_file"]
    experiment_prefix = policy["experiment_prefix"]
    for folder in experiments_root.iterdir():
        if not folder.is_dir() or not folder.name.startswith(experiment_prefix):
            continue
        payloads = [
            path
            for path in folder.rglob("*")
            if path.is_file() and path.name != ".gitkeep"
        ]
        if not payloads:
            continue
        metadata_path = folder / metadata_name
        if not metadata_path.is_file():
            errors.append(f"{folder.name}: experiment has no registry metadata")
            continue
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if metadata.get(policy["registry_id_field"]) not in registered:
            errors.append(f"{folder.name}: experiment trial is not registered")


def _read_flags(path: Path, field_names: list[str]) -> dict[str, str]:
    flags: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^\s*([A-Za-z0-9_]+):\s*(true|false)\s*$", line, re.I)
        if match and match.group(1) in field_names:
            flags[match.group(1)] = match.group(2).lower()
    return flags


def run_integrity_audit(root: Path, policy: Mapping[str, Any]) -> list[str]:
    errors: list[str] = []
    boundary = parse_date(policy["development_end"], "development_end")

    manifest = _relative_path(root, policy["manifest_path"])
    if _sha256(manifest) != policy["manifest_sha256"]:
        errors.append("configured manifest SHA-256 mismatch")

    flags = _read_flags(
        _relative_path(root, policy["unlock_config_path"]),
        list(policy["unlock_flags"]),
    )
    if flags != {name: "false" for name in policy["unlock_flags"]}:
        errors.append("restricted-access permission flags are not all false")

    for relative in policy["restricted_paths"]:
        restricted = _relative_path(root, relative)
        if restricted.exists():
            errors.append(f"{relative} exists; contents not inspected")

    files = _collect_data_files(
        root,
        list(policy["data_roots"]),
        {name.lower() for name in policy["restricted_subdirectories"]},
        errors,
    )
    _check_data_dates(files, set(policy["date_fields"]), boundary, root, errors)
    _check_provenance(root, files, policy, boundary, errors)
    _check_hosts(root, policy, errors)
    _check_experiments(root, policy, errors)

    result_path = _relative_path(root, policy["fast_test_result_path"])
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
