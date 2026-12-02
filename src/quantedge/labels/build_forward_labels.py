"""Build forward labels aligned to next-session-open entry and horizon-close exit."""
from __future__ import annotations
import numpy as np
import pandas as pd

def build_forward_labels(prices: pd.DataFrame, settings: dict,
                         drop_unlabeled: bool = True) -> pd.DataFrame:
    """Use fwd_ret = close(t+h+1) / open(t+1) - 1; never label filled endpoints."""
    required = {"Date", "Ticker", "Open", "Close"}
    if not required.issubset(prices.columns):
        raise ValueError(f"Price data missing columns: {sorted(required.difference(prices.columns))}")
    horizon = int(settings["labels"]["horizon_trading_days"])
    threshold = float(settings["labels"]["target_return_pct"]) / 100.0
    if horizon < 1:
        raise ValueError("Label horizon must be positive")
    frame = prices.copy()
    frame["Date"] = pd.to_datetime(frame["Date"]).dt.normalize()
    frame = frame.sort_values(["Ticker", "Date"], kind="stable")
    frame["is_filled"] = frame.get("is_filled", pd.Series(False, index=frame.index)).fillna(False).astype(bool)
    outputs = []
    for _, group in frame.groupby("Ticker", sort=False):
        group = group.copy()
        factor = (pd.to_numeric(group["Adj Close"], errors="coerce")
                  / pd.to_numeric(group["Close"], errors="coerce").where(pd.to_numeric(group["Close"], errors="coerce").ne(0))
                  if "Adj Close" in group.columns else pd.Series(1.0, index=group.index))
        entry_open = (pd.to_numeric(group["Open"], errors="coerce") * factor).shift(-1)
        close_column = "Adj Close" if "Adj Close" in group.columns else "Close"
        exit_close = pd.to_numeric(group[close_column], errors="coerce").shift(-(horizon + 1))
        entry_filled = group["is_filled"].shift(-1, fill_value=True).astype(bool)
        exit_filled = group["is_filled"].shift(-(horizon + 1), fill_value=True).astype(bool)
        valid = (~group["is_filled"] & ~entry_filled & ~exit_filled
                 & entry_open.gt(0) & exit_close.gt(0))
        group["entry_date"] = group["Date"].shift(-1)
        group["exit_date"] = group["Date"].shift(-(horizon + 1))
        group["fwd_ret"] = (exit_close / entry_open - 1).where(valid)
        group["label"] = np.where(group["fwd_ret"].notna(),
                                  (group["fwd_ret"] > threshold).astype("int8"), np.nan)
        outputs.append(group)
    result = pd.concat(outputs, ignore_index=True) if outputs else frame.iloc[0:0].copy()
    if drop_unlabeled:
        result = result.loc[result["label"].notna()].copy()
        result["label"] = result["label"].astype("int8")
    return result.reset_index(drop=True)
