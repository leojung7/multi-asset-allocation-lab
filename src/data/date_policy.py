from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
import logging

DEV_END = date(2020, 12, 31)

Provider = Callable[[str, str], Iterable[Mapping[str, object]]]
PersistRows = Callable[[Sequence[dict[str, object]]], None]


class DevelopmentDateError(ValueError):
    pass


@dataclass(frozen=True)
class FetchSummary:
    accepted_rows: int
    discarded_future_rows: int


def _as_date(value: str | date, field_name: str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        if "T" in value:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise DevelopmentDateError(f"{field_name} must be an ISO date") from None


def validate_development_range(start: str | date, end: str | date) -> tuple[date, date]:
    start_date = _as_date(start, "start")
    end_date = _as_date(end, "end")
    if start_date > end_date:
        raise DevelopmentDateError("start must be on or before end")
    if end_date > DEV_END:
        raise DevelopmentDateError("development requests cannot end after 2020-12-31")
    return start_date, end_date


def fetch_development_rows(
    provider: Provider,
    persist: PersistRows,
    start: str | date,
    end: str | date,
    request_id: str,
    logger: logging.Logger,
) -> FetchSummary:
    start_date, end_date = validate_development_range(start, end)
    safe_rows: list[dict[str, object]] = []
    discarded_future_rows = 0

    row: Mapping[str, object] = {}
    for row in provider(start_date.isoformat(), end_date.isoformat()):
        raw_date = row.get("date")
        row_date = _as_date(raw_date, "provider row date") if isinstance(
            raw_date, (str, date)
        ) else None
        if row_date is None:
            raise DevelopmentDateError("provider row is missing a valid date")
        if row_date > DEV_END:
            discarded_future_rows += 1
            continue
        if row_date < start_date or row_date > end_date:
            raise DevelopmentDateError("provider returned a row outside the requested range")
        safe_rows.append(dict(row))

    row = {}
    if discarded_future_rows:
        logger.warning(
            "discarded_after_dev_end=%d request_id=%s",
            discarded_future_rows,
            request_id,
        )
    persist(safe_rows)
    return FetchSummary(
        accepted_rows=len(safe_rows),
        discarded_future_rows=discarded_future_rows,
    )
