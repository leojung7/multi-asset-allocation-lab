from __future__ import annotations

import csv
from pathlib import Path


class RegistryError(ValueError):
    pass


def load_registry(path: Path, id_field: str) -> dict[str, dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None or id_field not in reader.fieldnames:
            raise RegistryError(f"registry is missing required identifier field: {id_field}")
        records: dict[str, dict[str, str]] = {}
        for row in reader:
            record_id = row.get(id_field, "").strip()
            if not record_id:
                raise RegistryError("registry contains a blank identifier")
            if record_id in records:
                raise RegistryError(f"registry contains a duplicate identifier: {record_id}")
            records[record_id] = row
        return records
