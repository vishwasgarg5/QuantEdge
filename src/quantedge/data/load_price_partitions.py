"""Read partitioned Parquet price data while tolerating damaged partitions."""
from pathlib import Path
import warnings

import pandas as pd


def load_price_partitions(root: str | Path) -> pd.DataFrame:
    """Load all part.parquet files; warn and continue when a partition is corrupt."""
    root = Path(root)
    frames: list[pd.DataFrame] = []
    for path in sorted(root.rglob("part.parquet")):
        try:
            frame = pd.read_parquet(path)
            if not frame.empty:
                frames.append(frame)
        except Exception as exc:  # a single damaged partition must not stop research
            warnings.warn(f"Skipping unreadable Parquet partition {path}: {exc}", RuntimeWarning)
    if not frames:
        return pd.DataFrame()
    result = pd.concat(frames, ignore_index=True)
    if "Date" in result.columns:
        result["Date"] = pd.to_datetime(result["Date"], errors="coerce")
        result = result.dropna(subset=["Date"])
        result = result.sort_values(["Ticker", "Date"], kind="stable")
        result = result.drop_duplicates(["Ticker", "Date"], keep="last")
    return result.reset_index(drop=True)
