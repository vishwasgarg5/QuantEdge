"""Incremental Yahoo Finance downloader with raw OHLC and adjustment evidence."""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
import re
import time
from typing import Callable, Iterable

import pandas as pd
import yfinance as yf


PRICE_COLUMNS = ["Open", "High", "Low", "Close", "Adj Close", "Volume",
                 "Dividends", "Stock Splits", "Adjustment Factor"]
PROVENANCE_COLUMNS = ["downloaded_at_utc", "full_refresh"]


def _safe_symbol(ticker: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", ticker)


def _exchange_calendar_date(value: object) -> object:
    """Keep the vendor's exchange-local calendar date; do not shift it to UTC."""
    if pd.isna(value):
        return pd.NaT
    return pd.Timestamp(value).date()


def _normalize_history(
    ticker: str,
    history: pd.DataFrame,
    downloaded_at_utc: str | None = None,
    full_refresh: bool = False,
) -> pd.DataFrame:
    if history is None or history.empty:
        return pd.DataFrame(columns=["Date", "Ticker", *PRICE_COLUMNS, *PROVENANCE_COLUMNS])
    frame = history.reset_index()
    date_column = "Date" if "Date" in frame.columns else frame.columns[0]
    frame = frame.rename(columns={date_column: "Date"})
    # Yahoo daily indexes are exchange-local (e.g. Asia/Kolkata). Converting
    # midnight to UTC first can move the observation to the previous date.
    frame["Date"] = pd.to_datetime(frame["Date"].map(_exchange_calendar_date)).dt.normalize()
    for column in PRICE_COLUMNS:
        if column not in frame:
            frame[column] = 0.0 if column in {"Dividends", "Stock Splits"} else float("nan")
    close = pd.to_numeric(frame["Close"], errors="coerce")
    adjusted = pd.to_numeric(frame["Adj Close"], errors="coerce")
    frame["Adjustment Factor"] = adjusted.div(close.where(close.ne(0)))
    frame["Ticker"] = ticker
    frame["downloaded_at_utc"] = downloaded_at_utc
    frame["full_refresh"] = bool(full_refresh)
    return frame[["Date", "Ticker", *PRICE_COLUMNS, *PROVENANCE_COLUMNS]].sort_values("Date")


def _partition_path(root: Path, ticker: str, day: pd.Timestamp) -> Path:
    return (root / f"symbol={_safe_symbol(ticker)}" / f"year={day.year:04d}"
            / f"month={day.month:02d}" / "part.parquet")


def _merge_and_write(root: Path, ticker: str, fresh: pd.DataFrame) -> int:
    if fresh.empty:
        return 0
    written = 0
    for (year, month), group in fresh.groupby([fresh["Date"].dt.year, fresh["Date"].dt.month]):
        day = pd.Timestamp(year=int(year), month=int(month), day=1)
        path = _partition_path(root, ticker, day)
        path.parent.mkdir(parents=True, exist_ok=True)
        existing = pd.read_parquet(path) if path.exists() else pd.DataFrame()
        merged = pd.concat([existing, group], ignore_index=True)
        merged["Date"] = pd.to_datetime(merged["Date"])
        merged = (merged.sort_values("Date").drop_duplicates(["Ticker", "Date"], keep="last"))
        temporary = path.with_name("part.tmp.parquet")
        merged.to_parquet(temporary, index=False)
        temporary.replace(path)
        written += len(group)
    return written


def download_ticker_history(
    ticker: str,
    root: str | Path,
    start: str | date,
    end: str | date | None = None,
    retries: int = 3,
    backoff_seconds: float = 2.0,
    pause_seconds: float = 1.0,
    full_refresh: bool = False,
    incremental_overlap_days: int = 5,
    today: date | None = None,
    history_fetcher: Callable[..., pd.DataFrame] | None = None,
) -> dict[str, object]:
    """Fetch missing history (or a full refresh) and idempotently update monthly files."""
    root = Path(root)
    today = today or date.today()
    end_date = pd.Timestamp(end).date() if isinstance(end, str) else (end or (today + timedelta(days=1)))
    existing_dates: list[pd.Timestamp] = []
    if not full_refresh:
        for path in root.glob(f"symbol={_safe_symbol(ticker)}/year=*/month=*/part.parquet"):
            try:
                existing = pd.read_parquet(path, columns=["Date"])
                existing_dates.extend(pd.to_datetime(existing["Date"]).tolist())
            except Exception:
                continue
    fetch_start = pd.Timestamp(start).date()
    if existing_dates:
        fetch_start = max(fetch_start, max(d.date() for d in existing_dates) - timedelta(days=incremental_overlap_days))
    fetcher = history_fetcher or (lambda **kwargs: yf.Ticker(ticker).history(**kwargs))
    last_error: Exception | None = None
    for attempt in range(max(1, retries)):
        try:
            history = fetcher(start=fetch_start.isoformat(), end=end_date.isoformat(),
                              auto_adjust=False, actions=True, raise_errors=True)
            downloaded_at = pd.Timestamp.now(tz="UTC").isoformat()
            normalized = _normalize_history(
                ticker, history, downloaded_at_utc=downloaded_at, full_refresh=full_refresh
            )
            rows = _merge_and_write(root, ticker, normalized)
            return {"ticker": ticker, "rows_received": len(normalized),
                    "rows_written": rows, "downloaded_at_utc": downloaded_at,
                    "full_refresh": bool(full_refresh),
                    "status": "updated" if rows else "no_new_data"}
        except Exception as exc:
            last_error = exc
            if attempt + 1 < max(1, retries):
                time.sleep(backoff_seconds * (2 ** attempt))
    return {"ticker": ticker, "rows_received": 0, "rows_written": 0,
            "status": "error", "error": str(last_error)}


def update_tickers(
    tickers: Iterable[str],
    root: str | Path,
    start: str,
    batch_size: int = 50,
    pause_seconds: float = 1.0,
    **kwargs: object,
) -> list[dict[str, object]]:
    """Update symbols in bounded batches, pausing between requests and batches."""
    symbols = list(dict.fromkeys(tickers))
    results: list[dict[str, object]] = []
    for offset in range(0, len(symbols), max(1, batch_size)):
        batch = symbols[offset:offset + max(1, batch_size)]
        for ticker in batch:
            results.append(download_ticker_history(ticker, root, start, pause_seconds=pause_seconds, **kwargs))
            if pause_seconds:
                time.sleep(pause_seconds)
    return results
