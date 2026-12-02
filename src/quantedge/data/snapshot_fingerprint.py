"""Stable fingerprints for reproducible before/after cache audits."""
from __future__ import annotations

import hashlib
from pathlib import Path
import pandas as pd


def snapshot_fingerprint(prices: pd.DataFrame, partition_paths) -> dict:
    required = {"Date", "Ticker"}
    missing = required.difference(prices.columns)
    if missing:
        raise ValueError(f"Snapshot missing columns: {sorted(missing)}")
    paths = sorted(str(Path(path).as_posix()) for path in partition_paths)
    digest = hashlib.sha256("\n".join(paths).encode("utf-8")).hexdigest()
    dates = pd.to_datetime(prices["Date"], errors="coerce")
    return {
        "ticker_count": int(prices["Ticker"].astype(str).nunique()),
        "row_count": int(len(prices)),
        "max_date": dates.max().date().isoformat() if dates.notna().any() else None,
        "partition_list_sha256": digest,
    }


def assert_same_snapshot(before: dict, after: dict) -> None:
    keys = ("ticker_count", "row_count", "max_date", "partition_list_sha256")
    differences = {key: (before.get(key), after.get(key)) for key in keys
                   if before.get(key) != after.get(key)}
    if differences:
        raise ValueError(f"Before/after cache snapshots differ: {differences}")
