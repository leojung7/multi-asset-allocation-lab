from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
import logging

RowProvider = Callable[[str, str], Iterable[Mapping[str, object]]]
RowWriter = Callable[[Sequence[dict[str, object]]], None]


class DateBoundaryError(ValueError):
    pass


@dataclass(frozen=True)
class FetchSummary:
    accepted_rows: int
    discarded_after_boundary: int


def parse_date(value: str | date, field_name: str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        if "T" in value:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise DateBoundaryError(f"{field_name} must be an ISO date") from None


def validate_date_range(
    start: str | date,
    end: str | date,
    boundary: str | date,
) -> tuple[date, date, date]:
    start_date = parse_date(start, "start")
    end_date = parse_date(end, "end")
    boundary_date = parse_date(boundary, "boundary")
    if start_date > end_date:
        raise DateBoundaryError("start must be on or before end")
    if end_date > boundary_date:
        raise DateBoundaryError("request end exceeds configured development boundary")
    return start_date, end_date, boundary_date


def fetch_bounded_rows(
    provider: RowProvider,
    persist: RowWriter,
    start: str | date,
    end: str | date,
    boundary: str | date,
    request_id: str,
    logger: logging.Logger,
    date_field: str,
) -> FetchSummary:
    start_date, end_date, boundary_date = validate_date_range(start, end, boundary)
    safe_rows: list[dict[str, object]] = []
    discarded = 0

    for row in provider(start_date.isoformat(), end_date.isoformat()):
        raw_date = row.get(date_field)
        if not isinstance(raw_date, (str, date)):
            raise DateBoundaryError("provider row is missing a valid date")
        row_date = parse_date(raw_date, "provider row date")
        if row_date > boundary_date:
            discarded += 1
            continue
        if row_date < start_date or row_date > end_date:
            raise DateBoundaryError("provider returned a row outside the requested range")
        safe_rows.append(dict(row))

    if discarded:
        logger.warning(
            "discarded_after_boundary=%d request_id=%s",
            discarded,
            request_id,
        )
    persist(safe_rows)
    return FetchSummary(accepted_rows=len(safe_rows), discarded_after_boundary=discarded)
