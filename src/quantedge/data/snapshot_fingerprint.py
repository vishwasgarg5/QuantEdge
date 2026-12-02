"""Content-addressed fingerprints for reproducible price-cache comparisons."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def snapshot_fingerprint(prices: pd.DataFrame, partition_paths) -> dict:
    required = {"Date", "Ticker"}
    missing = required.difference(prices.columns)
    if missing:
        raise ValueError(f"Snapshot missing columns: {sorted(missing)}")
    paths = sorted((Path(path) for path in partition_paths), key=lambda p: p.as_posix())
    if not paths:
        raise ValueError("Cannot fingerprint an empty partition list")
    manifest = []
    for path in paths:
        if not path.is_file():
            raise FileNotFoundError(f"Cache partition does not exist: {path}")
        manifest.append({
            "path": path.as_posix(),
            "size_bytes": path.stat().st_size,
            "sha256": _file_sha256(path),
        })
    path_digest = hashlib.sha256(
        "\n".join(item["path"] for item in manifest).encode("utf-8")
    ).hexdigest()
    content_digest = hashlib.sha256(
        json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    dates = pd.to_datetime(prices["Date"], errors="coerce")
    return {
        "ticker_count": int(prices["Ticker"].astype(str).nunique()),
        "row_count": int(len(prices)),
        "max_date": dates.max().date().isoformat() if dates.notna().any() else None,
        "partition_count": len(manifest),
        "partition_list_sha256": path_digest,
        "partition_content_sha256": content_digest,
        "partitions": manifest,
    }


def assert_same_snapshot(before: dict, after: dict) -> None:
    keys = (
        "ticker_count", "row_count", "max_date", "partition_count",
        "partition_list_sha256", "partition_content_sha256",
    )
    differences = {
        key: (before.get(key), after.get(key))
        for key in keys if before.get(key) != after.get(key)
    }
    if differences:
        raise ValueError(f"Before/after cache snapshots differ: {differences}")
