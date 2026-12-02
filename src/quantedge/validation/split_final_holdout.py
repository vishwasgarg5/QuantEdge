"""Reserve the latest configured calendar years as an untouched final holdout."""
from __future__ import annotations

import pandas as pd


def split_final_holdout(frame: pd.DataFrame, settings: dict, date_col: str = "Date") -> dict:
    """Split by date and embargo development labels that could reach the holdout."""
    if date_col not in frame:
        raise ValueError(f"Missing date column: {date_col}")
    dates = pd.DatetimeIndex(
        sorted(pd.to_datetime(frame[date_col]).dt.normalize().dropna().unique())
    )
    if len(dates) < 2:
        raise ValueError("At least two unique dates are required for holdout")

    years = int(settings["validation"]["holdout_years"])
    horizon = int(settings["labels"]["horizon_trading_days"])
    configured_gap = int(settings["validation"]["walk_forward_gap_days"])
    if years < 1 or horizon < 1 or configured_gap < 0:
        raise ValueError("Holdout years, label horizon, and walk-forward gap are invalid")

    cutoff = dates[-1] - pd.DateOffset(years=years)
    holdout_start_pos = int(dates.searchsorted(cutoff, side="left"))
    embargo_sessions = max(configured_gap, horizon + 1)
    embargo_start_pos = holdout_start_pos - embargo_sessions
    if embargo_start_pos < 1 or holdout_start_pos >= len(dates):
        raise ValueError("Insufficient history for configured final holdout and label-maturity embargo")

    development_dates = dates[:embargo_start_pos]
    embargo_dates = dates[embargo_start_pos:holdout_start_pos]
    holdout_dates = dates[holdout_start_pos:]
    if len(embargo_dates) != embargo_sessions:
        raise AssertionError("Computed holdout embargo does not match its configured session count")

    return {
        "development_dates": development_dates,
        "development_end": development_dates[-1],
        "embargo_dates": embargo_dates,
        "embargo_start": embargo_dates[0],
        "embargo_sessions": embargo_sessions,
        "label_maturity_embargo_sessions": horizon + 1,
        "holdout_dates": holdout_dates,
        "holdout_start": holdout_dates[0],
        "holdout_years": years,
        "holdout_is_untouched": True,
    }
