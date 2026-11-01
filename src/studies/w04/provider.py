from __future__ import annotations

import csv
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import re
from urllib.parse import urljoin, urlparse

import pandas as pd
import yfinance as yf
from curl_cffi.requests import Session

from src.framework.date_policy import FetchSummary, fetch_bounded_rows, parse_date


ROOT = Path(__file__).resolve().parents[3]
OHLC_FIELDS = ["Open", "High", "Low", "Close", "Volume", "Dividends", "Stock Splits"]


def _configured_hosts() -> set[str]:
    path = ROOT / "config/allowed_hosts.yaml"
    return {
        match.group(1).lower()
        for line in path.read_text(encoding="utf-8").splitlines()
        if (match := re.match(r"^\s*-\s*([A-Za-z0-9.-]+)\s*$", line))
    }


class AllowedHostSession(Session):
    def __init__(self, allowed_hosts: set[str]) -> None:
        super().__init__(impersonate="chrome", use_thread_local_curl=False)
        self.allowed_hosts = allowed_hosts
        self.request_counts: dict[str, int] = {}
        self.success_counts: dict[str, int] = {}
        self.method_counts: dict[tuple[str, str], int] = {}
        self.market_data_hosts: set[str] = set()

    def request(self, method: str, url: str, *args: object, **kwargs: object):
        request_method = method.upper()
        current_url = url
        request_kwargs = dict(kwargs)
        request_kwargs["allow_redirects"] = False

        for _ in range(6):
            host = urlparse(current_url).hostname
            if not host or host.lower() not in self.allowed_hosts:
                raise RuntimeError("request or redirect targets a host not listed in config/allowed_hosts.yaml")
            host = host.lower()
            self.request_counts[host] = self.request_counts.get(host, 0) + 1
            method_key = (host, request_method)
            self.method_counts[method_key] = self.method_counts.get(method_key, 0) + 1
            response = super().request(
                request_method,
                current_url,
                *args,
                **request_kwargs,
            )
            status = int(response.status_code)
            self.success_counts[host] = self.success_counts.get(host, 0) + 1
            if (
                status == 200
                and host in {"query1.finance.yahoo.com", "query2.finance.yahoo.com"}
            ):
                self.market_data_hosts.add(host)

            if status not in {301, 302, 303, 307, 308}:
                return response
            location = response.headers.get("Location")
            if not location:
                raise RuntimeError("provider response redirected without a Location header")
            current_url = urljoin(response.url, location)
            request_kwargs.pop("params", None)
            if status == 303 or (status in {301, 302} and request_method != "GET"):
                request_method = "GET"
                request_kwargs.pop("data", None)
                request_kwargs.pop("json", None)

        raise RuntimeError("provider exceeded the configured redirect limit")


def _append_host_log(session: AllowedHostSession, purpose: str) -> None:
    path = ROOT / "logs/host_access.csv"
    now = datetime.now(timezone.utc).date().isoformat()
    with path.open("a", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        for host, method in sorted(session.method_counts):
            writer.writerow(
                [
                    now,
                    host,
                    purpose,
                    method,
                    session.method_counts[(host, method)],
                    str(host in session.market_data_hosts).lower(),
                    f"responses={session.success_counts.get(host, 0)}",
                ]
            )
    session.request_counts.clear()
    session.success_counts.clear()
    session.method_counts.clear()
    session.market_data_hosts.clear()


def download_symbol(
    symbol: str,
    start: str,
    end: str,
    session: AllowedHostSession,
    auto_adjust: bool = True,
) -> list[dict[str, object]]:
    start_date, end_date = parse_date(start, "start"), parse_date(end, "end")
    exclusive_end = (end_date + timedelta(days=1)).isoformat()
    result = yf.download(
        tickers=symbol,
        start=start_date.isoformat(),
        end=exclusive_end,
        interval="1d",
        auto_adjust=auto_adjust,
        actions=True,
        threads=False,
        group_by="column",
        progress=False,
        keepna=True,
        repair=False,
        rounding=False,
        timeout=30,
        session=session,
        multi_level_index=False,
    )
    if result is None or result.empty:
        raise RuntimeError(f"provider returned no observations for {symbol}")
    fields = [*OHLC_FIELDS]
    if not auto_adjust:
        fields.insert(4, "Adj Close")
    missing = set(fields).difference(result.columns)
    if missing:
        raise RuntimeError(f"provider response for {symbol} lacks required columns")

    rows: list[dict[str, object]] = []
    for timestamp, values in result.iterrows():
        row_date = pd.Timestamp(timestamp).date().isoformat()
        row: dict[str, object] = {"date": row_date}
        for field in fields:
            value = values[field]
            row[field] = None if pd.isna(value) else float(value)
        rows.append(row)
    return rows


def persist_symbol_rows(
    symbol: str,
    rows: list[dict[str, object]],
) -> Path:
    destination = ROOT / "data/raw" / f"{symbol.lower()}_adjusted.csv"
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise FileExistsError(f"refusing to overwrite immutable dataset: {destination.name}")
    fields = ["date", *OHLC_FIELDS]
    with destination.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)
    return destination


def load_config() -> dict[str, object]:
    return json.loads((ROOT / "config/framework_policy.json").read_text(encoding="utf-8"))


def fetch_one_symbol(
    symbol: str,
    start: str,
    end: str,
    session: AllowedHostSession,
    logger,
    auto_adjust: bool = True,
) -> tuple[list[dict[str, object]], FetchSummary]:
    date_policy = load_config()["date_policy"]

    def provider(request_start: str, request_end: str) -> list[dict[str, object]]:
        return download_symbol(
            symbol,
            request_start,
            request_end,
            session,
            auto_adjust=auto_adjust,
        )

    safe_rows: list[dict[str, object]] = []

    summary = fetch_bounded_rows(
        provider,
        lambda rows: safe_rows.extend(rows),
        start,
        end,
        date_policy["development_end"],
        request_id=symbol,
        logger=logger,
        date_field=date_policy["date_field"],
    )
    return safe_rows, summary
