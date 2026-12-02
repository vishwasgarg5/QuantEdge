"""Run before/after price-jump reconciliation against one immutable cache snapshot."""
from __future__ import annotations

import argparse
from datetime import timedelta
import json
import os
from pathlib import Path
from typing import Callable

import pandas as pd

from quantedge.data.diagnose_price_jumps import diagnose_price_jumps
from quantedge.data.snapshot_fingerprint import snapshot_fingerprint, assert_same_snapshot


FINAL_CLASSES = (
    "split-explained", "dividend-explained", "stale-partition-mismatch", "unexplained"
)


def _exchange_date(value) -> pd.Timestamp:
    return pd.Timestamp(pd.Timestamp(value).date()).normalize()


def _normalize_refresh(ticker: str, history: pd.DataFrame) -> pd.DataFrame:
    if history is None or history.empty:
        return pd.DataFrame(columns=["Date", "Ticker", "Close", "Stock Splits", "Dividends"])
    frame = history.reset_index()
    if "Date" not in frame.columns:
        frame = frame.rename(columns={frame.columns[0]: "Date"})
    frame["Date"] = pd.to_datetime(frame["Date"].map(_exchange_date)).dt.normalize()
    for column in ("Close", "Stock Splits", "Dividends"):
        if column not in frame:
            frame[column] = 0.0 if column != "Close" else float("nan")
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame["Ticker"] = ticker
    return frame[["Date", "Ticker", "Close", "Stock Splits", "Dividends"]].sort_values("Date").drop_duplicates("Date", keep="last")


def _yahoo_history_fetcher(ticker: str, start: str, end: str) -> pd.DataFrame:
    import yfinance as yf
    return yf.Ticker(ticker).history(
        start=start, end=end, auto_adjust=False, actions=True, raise_errors=True
    )


def _event_rows(fresh: pd.DataFrame, column: str, day: pd.Timestamp, window_days: int) -> pd.DataFrame:
    events = fresh.loc[fresh[column].fillna(0).ne(0)].copy()
    if events.empty:
        return events
    return events.loc[(events["Date"] - day).abs().dt.days.le(window_days)].assign(
        _distance=lambda x: (x["Date"] - day).abs().dt.days
    ).sort_values(["_distance", "Date"], kind="stable")


def _matches(observed: float, expected: float, tolerance: float) -> bool:
    return bool(pd.notna(observed) and pd.notna(expected) and expected > 0
                and abs(float(observed) / float(expected) - 1.0) <= tolerance)


def reconcile_price_jumps(
    prices: pd.DataFrame,
    refreshed_by_ticker: dict[str, pd.DataFrame],
    failed_refetches: dict[str, str] | None = None,
    suspicious_move_pct: float = 40.0,
    action_window_days: int = 7,
    ratio_tolerance: float = 0.10,
    cache_mismatch_tolerance: float = 0.01,
) -> pd.DataFrame:
    """Classify each cached jump using refreshed in-memory history; failures are unexplained."""
    cache_frame = prices.copy()
    cache_frame["Date"] = pd.to_datetime(cache_frame["Date"], errors="coerce").map(_exchange_date)
    before = diagnose_price_jumps(
        cache_frame, suspicious_move_pct=suspicious_move_pct,
        action_window_days=action_window_days, ratio_tolerance=ratio_tolerance,
    )
    failed_refetches = failed_refetches or {}
    records = []
    for jump in before.to_dict("records"):
        ticker = jump["Ticker"]
        record = dict(jump)
        record["before_classification"] = (
            "dividend-explained"
            if jump["legacy_classification"] == "dividend-explained"
            else "unexplained"
        )
        record["refetch_status"] = "success"
        record["refreshed_previous_close"] = None
        record["refreshed_close"] = None
        record["evidence"] = ""
        if ticker in failed_refetches:
            record["classification"] = "unexplained"
            record["refetch_status"] = "failed"
            record["evidence"] = f"refetch failed: {failed_refetches[ticker]}"
            records.append(record)
            continue
        fresh = refreshed_by_ticker.get(ticker)
        if fresh is None or fresh.empty:
            record["classification"] = "unexplained"
            record["refetch_status"] = "failed"
            record["evidence"] = "refetch returned no usable history"
            records.append(record)
            continue
        fresh = _normalize_refresh(ticker, fresh)
        prev_day = pd.Timestamp(jump["previous_date"]).normalize()
        day = pd.Timestamp(jump["Date"]).normalize()
        previous = fresh.loc[fresh["Date"].eq(prev_day)]
        current = fresh.loc[fresh["Date"].eq(day)]
        if previous.empty or current.empty:
            record["classification"] = "unexplained"
            record["refetch_status"] = "incomplete"
            record["evidence"] = "refreshed history did not contain both cached jump dates"
            records.append(record)
            continue
        prev_close = float(previous.iloc[-1]["Close"])
        close = float(current.iloc[-1]["Close"])
        record["refreshed_previous_close"] = prev_close
        record["refreshed_close"] = close
        if not pd.notna(prev_close) or not pd.notna(close) or prev_close <= 0 or close <= 0:
            record["classification"] = "unexplained"
            record["evidence"] = "refreshed close is non-positive"
            records.append(record)
            continue
        refreshed_ratio = close / prev_close
        split_events = _event_rows(fresh, "Stock Splits", day, action_window_days)
        dividend_events = _event_rows(fresh, "Dividends", day, action_window_days)
        split_match = False
        if not split_events.empty:
            split_ratio = float(split_events.iloc[0]["Stock Splits"])
            if split_ratio > 0:
                split_match = (
                    _matches(refreshed_ratio, split_ratio, ratio_tolerance)
                    or _matches(refreshed_ratio, 1.0 / split_ratio, ratio_tolerance)
                )
        dividend_match = False
        if not dividend_events.empty:
            dividend = float(dividend_events.iloc[0]["Dividends"])
            if 0 <= dividend < prev_close:
                expected = (prev_close - dividend) / prev_close
                dividend_match = _matches(refreshed_ratio, expected, ratio_tolerance)
        cached_prev = float(jump["previous_close"])
        cached_close = float(jump["Close"])
        prev_diff = abs(prev_close / cached_prev - 1.0) if cached_prev > 0 else float("inf")
        close_diff = abs(close / cached_close - 1.0) if cached_close > 0 else float("inf")
        record["refreshed_ratio"] = refreshed_ratio
        record["previous_close_relative_difference"] = prev_diff
        record["close_relative_difference"] = close_diff
        if split_match:
            record["classification"] = "split-explained"
            record["evidence"] = (
                f"refreshed ratio {refreshed_ratio:.6f} matches split ratio "
                f"{float(split_events.iloc[0]['Stock Splits']):.6f} within {ratio_tolerance:.1%}"
            )
        elif dividend_match:
            record["classification"] = "dividend-explained"
            record["evidence"] = (
                f"refreshed ratio {refreshed_ratio:.6f} matches dividend-adjusted ratio "
                f"within {ratio_tolerance:.1%}"
            )
        elif max(prev_diff, close_diff) > cache_mismatch_tolerance:
            record["classification"] = "stale-partition-mismatch"
            record["evidence"] = (
                f"refreshed cache-date closes differ from cached values "
                f"(previous={prev_diff:.2%}, current={close_diff:.2%})"
            )
        else:
            record["classification"] = "unexplained"
            record["evidence"] = (
                "refreshed history reproduces the jump and no split/dividend event explains its size"
            )
        records.append(record)
    result = pd.DataFrame(records)
    if not result.empty:
        unknown = sorted(set(result["classification"]) - set(FINAL_CLASSES))
        if unknown:
            raise AssertionError(f"Unexpected final price-jump classifications: {unknown}")
    return result


def run_price_cache_reconciliation(
    root: str | Path,
    suspicious_move_pct: float = 40.0,
    action_window_days: int = 7,
    ratio_tolerance: float = 0.10,
    cache_mismatch_tolerance: float = 0.01,
    history_fetcher: Callable[[str, str, str], pd.DataFrame] | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Fingerprint cache, run legacy baseline, refetch in memory, and verify cache unchanged."""
    root = Path(root)
    partitions = sorted(root.rglob("part.parquet"))
    if not partitions:
        raise FileNotFoundError(f"No cached Parquet partitions found under {root}")
    frames = []
    unreadable = []
    for path in partitions:
        try:
            part = pd.read_parquet(path)
            if not part.empty:
                frames.append(part)
        except Exception as exc:
            unreadable.append({"path": str(path), "error": repr(exc)})
    if unreadable:
        raise RuntimeError(f"Refusing partial-cache diagnostic; unreadable partitions: {unreadable}")
    if not frames:
        raise RuntimeError("Cached Parquet partitions contain no price rows")
    prices = pd.concat(frames, ignore_index=True)
    required = {"Date", "Ticker", "Close"}
    missing = required.difference(prices.columns)
    if missing:
        raise ValueError(f"Cache missing columns: {sorted(missing)}")
    prices["Date"] = pd.to_datetime(prices["Date"], errors="coerce").map(_exchange_date)
    prices = prices.dropna(subset=["Date", "Ticker"]).sort_values(
        ["Ticker", "Date"], kind="stable"
    ).reset_index(drop=True)
    duplicate_mask = prices.duplicated(["Ticker", "Date"], keep=False)
    if duplicate_mask.any():
        sample = prices.loc[duplicate_mask, ["Ticker", "Date"]].head(10).to_dict("records")
        raise RuntimeError(f"Duplicate ticker/date rows across cache partitions: {sample}")

    fingerprint_before = snapshot_fingerprint(prices, partitions)
    baseline = diagnose_price_jumps(
        prices, suspicious_move_pct=suspicious_move_pct,
        action_window_days=action_window_days, ratio_tolerance=ratio_tolerance,
    )
    fetcher = history_fetcher or _yahoo_history_fetcher
    refreshed = {}
    failures = {}
    for ticker, jumps in baseline.groupby("Ticker", sort=True):
        first_day = pd.to_datetime(jumps["previous_date"]).min() - pd.Timedelta(days=action_window_days + 3)
        last_day = pd.to_datetime(jumps["Date"]).max() + pd.Timedelta(days=1)
        try:
            history = fetcher(str(ticker), first_day.date().isoformat(), last_day.date().isoformat())
            normalized = _normalize_refresh(str(ticker), history)
            if normalized.empty:
                raise RuntimeError("vendor refetch returned empty history")
            refreshed[str(ticker)] = normalized
        except Exception as exc:
            failures[str(ticker)] = repr(exc)

    result = reconcile_price_jumps(
        prices, refreshed, failures,
        suspicious_move_pct=suspicious_move_pct,
        action_window_days=action_window_days,
        ratio_tolerance=ratio_tolerance,
        cache_mismatch_tolerance=cache_mismatch_tolerance,
    )
    fingerprint_after = snapshot_fingerprint(prices, partitions)
    assert_same_snapshot(fingerprint_before, fingerprint_after)
    before_unexplained = int(result["before_classification"].eq("unexplained").sum()) if not result.empty else 0
    after_counts = (
        result["classification"].value_counts().reindex(FINAL_CLASSES, fill_value=0).to_dict()
        if not result.empty else {name: 0 for name in FINAL_CLASSES}
    )
    summary = {
        "status": "completed",
        "cache_fingerprint_before": fingerprint_before,
        "cache_fingerprint_after": fingerprint_after,
        "same_fingerprinted_cache_verified": True,
        "jump_count_before": int(len(baseline)),
        "jump_count_after": int(len(result)),
        "before_unexplained_count": before_unexplained,
        "after_unexplained_count": int(after_counts["unexplained"]),
        "after_classification_counts": {key: int(value) for key, value in after_counts.items()},
        "failed_refetch_tickers": failures,
        "refetched_ticker_count": len(refreshed),
        "refetch_failed_count": len(failures),
        "all_jumps_accounted_for": int(sum(after_counts.values())) == len(result),
    }
    return result, summary


def _json_default(value):
    if isinstance(value, (pd.Timestamp,)):
        return value.isoformat()
    if pd.isna(value):
        return None
    return str(value)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default="data/prices")
    parser.add_argument("--output", default="outputs/reports")
    parser.add_argument("--suspicious-move-pct", type=float, default=40.0)
    args = parser.parse_args()
    rows, summary = run_price_cache_reconciliation(
        args.root, suspicious_move_pct=args.suspicious_move_pct
    )
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    csv_tmp = output / "price_jump_reconciliation.csv.tmp"
    json_tmp = output / "price_jump_reconciliation.json.tmp"
    rows.to_csv(csv_tmp, index=False)
    json_tmp.write_text(json.dumps(summary, indent=2, sort_keys=True, default=_json_default) + "\n", encoding="utf-8")
    os.replace(csv_tmp, output / "price_jump_reconciliation.csv")
    os.replace(json_tmp, output / "price_jump_reconciliation.json")
    print(json.dumps(summary, indent=2, sort_keys=True, default=_json_default))


if __name__ == "__main__":
    main()
