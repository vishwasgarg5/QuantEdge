"""Expanding date-based walk-forward splits with label-aware embargo."""
from __future__ import annotations
import pandas as pd

def make_walk_forward_splits(frame: pd.DataFrame, settings: dict, date_col: str = "Date") -> list[dict]:
    """Return expanding folds; training labels must mature before validation begins."""
    if date_col not in frame: raise ValueError(f"Missing date column: {date_col}")
    cfg=settings["validation"]; horizon=int(settings["labels"]["horizon_trading_days"])
    embargo=max(int(cfg["walk_forward_gap_days"]),horizon+1)
    dates=pd.DatetimeIndex(sorted(pd.to_datetime(frame[date_col]).dt.normalize().dropna().unique()))
    n_splits,min_train=int(cfg["n_splits"]),int(cfg["min_train_days"])
    remaining=len(dates)-min_train-embargo
    if n_splits<1 or min_train<1 or remaining<n_splits:
        raise ValueError("Not enough unique dates for requested expanding walk-forward folds")
    size=remaining//n_splits; folds=[]
    for i in range(n_splits):
        start=min_train+embargo+i*size
        end=len(dates) if i==n_splits-1 else start+size
        train_end=start-embargo
        train_dates,gap_dates=dates[:train_end],dates[train_end:start]
        valid_dates=dates[start:end]
        if len(valid_dates):
            folds.append({"fold":i+1,"train_dates":train_dates,"gap_dates":gap_dates,
                "validation_dates":valid_dates,"effective_embargo_days":embargo})
    return folds
