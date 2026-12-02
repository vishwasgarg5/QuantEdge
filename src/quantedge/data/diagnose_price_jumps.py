"""Explain extreme daily Close moves using nearby corporate actions and fetch provenance.

Yahoo Finance Close is treated as split-adjusted. A split multiplier must never be
applied to Close a second time. A split-sized discontinuity is therefore surfaced
as a possible mixed-vintage partition and requires a full-history refresh.
"""
from __future__ import annotations

import re
import pandas as pd


def _safe_symbol(ticker: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", str(ticker))


def _nearest_event(events: pd.DataFrame, day: pd.Timestamp, value_column: str,
                   window_days: int) -> dict:
    if events.empty:
        return {}
    candidates = events.copy()
    candidates["_distance"] = (candidates["Date"] - day).abs().dt.days
    candidates = candidates.loc[candidates["_distance"] <= window_days]
    if candidates.empty:
        return {}
    row = candidates.sort_values(["_distance", "Date"], kind="stable").iloc[0]
    return {"date": row["Date"], "value": row[value_column],
            "distance_days": int(row["_distance"])}


def _ratio_matches(observed: float, expected: float, tolerance: float) -> bool:
    if not pd.notna(observed) or not pd.notna(expected) or expected <= 0:
        return False
    return abs(observed / expected - 1.0) <= tolerance


def diagnose_price_jumps(
    prices: pd.DataFrame,
    suspicious_move_pct: float = 40.0,
    action_window_days: int = 7,
    ratio_tolerance: float = 0.10,
) -> pd.DataFrame:
    """Return one diagnostic row per extreme move; missing legacy provenance stays explicit."""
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
    records: list[dict] = []

    for ticker, group in frame.groupby("Ticker", sort=False):
        group = group.reset_index(drop=True)
        previous_close = group["Close"].shift(1)
        previous_date = group["Date"].shift(1)
        observed_ratio = group["Close"].div(previous_close.where(previous_close.gt(0)))
        raw_return = (observed_ratio - 1.0) * 100.0
        events = group.loc[group["Stock Splits"].ne(0) | group["Dividends"].ne(0)]
        split_events = events.loc[events["Stock Splits"].ne(0)]
        dividend_events = events.loc[events["Dividends"].ne(0)]

        for idx in group.index[raw_return.abs().gt(float(suspicious_move_pct))]:
            row = group.loc[idx]
            prev_close = previous_close.loc[idx]
            ratio = observed_ratio.loc[idx]
            day = row["Date"]
            nearest_split = _nearest_event(split_events, day, "Stock Splits", action_window_days)
            nearest_dividend = _nearest_event(dividend_events, day, "Dividends", action_window_days)
            split_ratio = nearest_split.get("value")
            dividend = nearest_dividend.get("value")
            split_match = False
            if split_ratio is not None and pd.notna(split_ratio) and float(split_ratio) > 0:
                # Vendor split ratios may be expressed in either direction. Close is
                # already split-adjusted, so a ratio-sized jump signals mixed vintages.
                split_match = (_ratio_matches(float(ratio), float(split_ratio), ratio_tolerance)
                               or _ratio_matches(float(ratio), 1.0 / float(split_ratio), ratio_tolerance))

            dividend_match = False
            if (dividend is not None and pd.notna(dividend) and pd.notna(prev_close)
                    and float(prev_close) > float(dividend) >= 0):
                expected_dividend_ratio = (float(prev_close) - float(dividend)) / float(prev_close)
                dividend_match = _ratio_matches(float(ratio), expected_dividend_ratio, ratio_tolerance)

            current_download = row.get("downloaded_at_utc")
            previous_download = group.loc[idx - 1, "downloaded_at_utc"] if idx > 0 else pd.NA
            current_missing = pd.isna(current_download) or str(current_download).strip() == ""
            previous_missing = pd.isna(previous_download) or str(previous_download).strip() == ""
            timestamp_differs = (not current_missing and not previous_missing
                                 and str(current_download) != str(previous_download))
            if split_match and (current_missing or previous_missing or timestamp_differs):
                classification = "stale-partition-mismatch"
            elif split_match:
                classification = "split-explained"
            elif dividend_match:
                classification = "dividend-explained"
            else:
                classification = "truly-unexplained"

            nearest_action = {}
            if nearest_split and nearest_dividend:
                nearest_action = nearest_split if nearest_split["distance_days"] <= nearest_dividend["distance_days"] else nearest_dividend
            elif nearest_split:
                nearest_action = nearest_split
            elif nearest_dividend:
                nearest_action = nearest_dividend
            action_type = ("split" if nearest_action and nearest_action is nearest_split
                           else "dividend" if nearest_action else None)
            partition = (f"symbol={_safe_symbol(ticker)}/year={day.year:04d}/"
                         f"month={day.month:02d}/part.parquet")
            records.append({
                "Date": day,
                "Ticker": str(ticker),
                "previous_date": previous_date.loc[idx],
                "previous_close": float(prev_close) if pd.notna(prev_close) else None,
                "Close": float(row["Close"]) if pd.notna(row["Close"]) else None,
                "observed_ratio": float(ratio) if pd.notna(ratio) else None,
                "raw_return_pct": float(raw_return.loc[idx]),
                "nearest_action_type": action_type,
                "nearest_action_date": nearest_action.get("date"),
                "nearest_action_value": nearest_action.get("value"),
                "nearest_action_distance_days": nearest_action.get("distance_days"),
                "nearest_split_date": nearest_split.get("date"),
                "nearest_split_ratio": nearest_split.get("value"),
                "nearest_dividend_date": nearest_dividend.get("date"),
                "nearest_dividend_amount": nearest_dividend.get("value"),
                "current_partition_downloaded_at_utc": None if current_missing else str(current_download),
                "previous_partition_downloaded_at_utc": None if previous_missing else str(previous_download),
                "partition_timestamp_status": (
                    "legacy_timestamp_unavailable" if current_missing or previous_missing
                    else "different_fetches" if timestamp_differs else "same_fetch_timestamp"
                ),
                "partition_path": partition,
                "classification": classification,
            })

    columns = [
        "Date", "Ticker", "previous_date", "previous_close", "Close", "observed_ratio",
        "raw_return_pct", "nearest_action_type", "nearest_action_date", "nearest_action_value",
        "nearest_action_distance_days", "nearest_split_date", "nearest_split_ratio",
        "nearest_dividend_date", "nearest_dividend_amount",
        "current_partition_downloaded_at_utc", "previous_partition_downloaded_at_utc",
        "partition_timestamp_status", "partition_path", "classification",
    ]
    return pd.DataFrame(records, columns=columns).sort_values(
        ["Date", "Ticker"], kind="stable"
    ).reset_index(drop=True)
