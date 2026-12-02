"""Explain extreme daily Close moves using corporate actions and row-fetch provenance.

Yahoo Finance Close is split-adjusted. A split-sized discontinuity is only explained
when refreshed history confirms the split ratio. Per-row fetch timestamps do not
prove that a whole monthly Parquet partition is stale.
"""
from __future__ import annotations

import re
import pandas as pd


def _safe_symbol(ticker: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", str(ticker))


def _nearest_event(events: pd.DataFrame, day: pd.Timestamp, column: str, window_days: int) -> dict:
    if events.empty:
        return {}
    candidates = events.copy()
    candidates["_distance"] = (candidates["Date"] - day).abs().dt.days
    candidates = candidates.loc[candidates["_distance"] <= window_days]
    if candidates.empty:
        return {}
    row = candidates.sort_values(["_distance", "Date"], kind="stable").iloc[0]
    return {"date": row["Date"], "value": row[column], "distance_days": int(row["_distance"])}


def _ratio_matches(observed: float, expected: float, tolerance: float) -> bool:
    return bool(
        pd.notna(observed) and pd.notna(expected) and expected > 0
        and abs(float(observed) / float(expected) - 1.0) <= tolerance
    )


def diagnose_price_jumps(
    prices: pd.DataFrame, suspicious_move_pct: float = 40.0,
    action_window_days: int = 7, ratio_tolerance: float = 0.10,
) -> pd.DataFrame:
    required = {"Date", "Ticker", "Close"}
    missing = required.difference(prices.columns)
    if missing:
        raise ValueError(f"Price data missing columns: {sorted(missing)}")
    frame = prices.copy()
    frame["Date"] = pd.to_datetime(frame["Date"]).dt.normalize()
    for column in ("Stock Splits", "Dividends"):
        if column not in frame:
            frame[column] = 0.0
    if "downloaded_at_utc" not in frame:
        frame["downloaded_at_utc"] = pd.NA
    frame["Close"] = pd.to_numeric(frame["Close"], errors="coerce")
    frame["Stock Splits"] = pd.to_numeric(frame["Stock Splits"], errors="coerce").fillna(0.0)
    frame["Dividends"] = pd.to_numeric(frame["Dividends"], errors="coerce").fillna(0.0)
    frame = frame.sort_values(["Ticker", "Date"], kind="stable")
    records = []
    for ticker, group in frame.groupby("Ticker", sort=False):
        group = group.reset_index(drop=True)
        previous_close = group["Close"].shift(1)
        previous_date = group["Date"].shift(1)
        ratio = group["Close"].div(previous_close.where(previous_close.gt(0)))
        returns = (ratio - 1.0) * 100.0
        splits = group.loc[group["Stock Splits"].ne(0)]
        dividends = group.loc[group["Dividends"].ne(0)]
        for idx in group.index[returns.abs().gt(float(suspicious_move_pct))]:
            row = group.loc[idx]
            day = row["Date"]
            split = _nearest_event(splits, day, "Stock Splits", action_window_days)
            dividend = _nearest_event(dividends, day, "Dividends", action_window_days)
            split_ratio = split.get("value")
            dividend_amount = dividend.get("value")
            split_sized = (
                split_ratio is not None and pd.notna(split_ratio) and float(split_ratio) > 0
                and (_ratio_matches(ratio.loc[idx], float(split_ratio), ratio_tolerance)
                     or _ratio_matches(ratio.loc[idx], 1.0 / float(split_ratio), ratio_tolerance))
            )
            dividend_match = False
            prev = previous_close.loc[idx]
            if dividend_amount is not None and pd.notna(dividend_amount) and pd.notna(prev) and float(prev) > float(dividend_amount) >= 0:
                dividend_match = _ratio_matches(
                    ratio.loc[idx], (float(prev) - float(dividend_amount)) / float(prev), ratio_tolerance
                )
            current_download = row.get("downloaded_at_utc")
            previous_download = group.loc[idx - 1, "downloaded_at_utc"] if idx > 0 else pd.NA
            current_missing = pd.isna(current_download) or not str(current_download).strip()
            previous_missing = pd.isna(previous_download) or not str(previous_download).strip()
            if current_missing or previous_missing:
                timestamp_status = "legacy_row_fetch_timestamp_unavailable"
            elif str(current_download) == str(previous_download):
                timestamp_status = "same_row_fetch_timestamp"
            else:
                timestamp_status = "different_row_fetch_timestamps"
            if split_sized:
                legacy_class = "split-sized-jump-needs-refresh"
            elif dividend_match:
                legacy_class = "dividend-explained"
            else:
                legacy_class = "truly-unexplained"
            records.append({
                "Date": day, "Ticker": str(ticker), "previous_date": previous_date.loc[idx],
                "previous_close": float(prev) if pd.notna(prev) else None,
                "Close": float(row["Close"]) if pd.notna(row["Close"]) else None,
                "observed_ratio": float(ratio.loc[idx]) if pd.notna(ratio.loc[idx]) else None,
                "raw_return_pct": float(returns.loc[idx]),
                "nearest_split_date": split.get("date"), "nearest_split_ratio": split_ratio,
                "nearest_dividend_date": dividend.get("date"), "nearest_dividend_amount": dividend_amount,
                "row_fetch_timestamp_status": timestamp_status,
                "current_row_downloaded_at_utc": None if current_missing else str(current_download),
                "previous_row_downloaded_at_utc": None if previous_missing else str(previous_download),
                "partition_path": (
                    f"symbol={_safe_symbol(ticker)}/year={day.year:04d}/month={day.month:02d}/part.parquet"
                ),
                "legacy_classification": legacy_class,
            })
    columns = [
        "Date", "Ticker", "previous_date", "previous_close", "Close", "observed_ratio",
        "raw_return_pct", "nearest_split_date", "nearest_split_ratio",
        "nearest_dividend_date", "nearest_dividend_amount", "row_fetch_timestamp_status",
        "current_row_downloaded_at_utc", "previous_row_downloaded_at_utc",
        "partition_path", "legacy_classification",
    ]
    return pd.DataFrame(records, columns=columns).sort_values(
        ["Date", "Ticker"], kind="stable"
    ).reset_index(drop=True)
