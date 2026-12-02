"""Reserve the latest configured calendar years as an untouched final holdout."""
from __future__ import annotations
import pandas as pd

def split_final_holdout(frame: pd.DataFrame, settings: dict, date_col="Date") -> dict:
    """Split by date and embargo development labels that could reach the holdout."""
    dates=pd.DatetimeIndex(sorted(pd.to_datetime(frame[date_col]).dt.normalize().dropna().unique()))
    if len(dates)<2: raise ValueError("At least two unique dates are required for holdout")
    years=int(settings["validation"]["holdout_years"])
    horizon=int(settings["labels"]["horizon_trading_days"])
    cutoff=dates[-1]-pd.DateOffset(years=years)
    holdout_start=int(dates.searchsorted(cutoff,side="left"))
    embargo=max(int(settings["validation"]["walk_forward_gap_days"]),horizon+1)
    development_end=holdout_start-embargo
    if development_end<1 or holdout_start>=len(dates): raise ValueError("Insufficient history for configured final holdout")
    return {"development_dates":dates[:development_end],"embargo_dates":dates[development_end:holdout_start],
        "holdout_dates":dates[holdout_start:],"holdout_start":dates[holdout_start],
        "holdout_years":years,"holdout_is_untouched":True}
