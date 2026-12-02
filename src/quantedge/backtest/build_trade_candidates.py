"""Align signal-close picks to next-open entry and horizon-close exit prices."""
from __future__ import annotations
import pandas as pd

def build_trade_candidates(signals: pd.DataFrame, prices: pd.DataFrame, settings: dict) -> pd.DataFrame:
    """Attach t+1 open and t+h+1 close, excluding filled endpoints and circuit-limited opens."""
    required_signal={"Date","Ticker","score"}
    required_price={"Date","Ticker","Open","Close"}
    if not required_signal.issubset(signals): raise ValueError(f"Signals missing columns: {sorted(required_signal.difference(signals.columns))}")
    if not required_price.issubset(prices): raise ValueError(f"Prices missing columns: {sorted(required_price.difference(prices.columns))}")
    horizon=int(settings["labels"]["horizon_trading_days"])
    frame=prices.copy(); frame["Date"]=pd.to_datetime(frame["Date"]).dt.normalize()
    frame=frame.sort_values(["Ticker","Date"],kind="stable")
    frame["is_filled"]=frame.get("is_filled",pd.Series(False,index=frame.index)).fillna(False).astype(bool)
    grouped=frame.groupby("Ticker",sort=False)
    frame["entry_open"]=grouped["Open"].shift(-1)
    frame["exit_close"]=grouped["Close"].shift(-(horizon+1))
    frame["entry_date"]=grouped["Date"].shift(-1)
    frame["exit_date"]=grouped["Date"].shift(-(horizon+1))
    frame["entry_is_filled"]=grouped["is_filled"].shift(-1,fill_value=True).astype(bool)
    frame["exit_is_filled"]=grouped["is_filled"].shift(-(horizon+1),fill_value=True).astype(bool)
    if "circuit_limited_open" in frame:
        frame["entry_circuit_limited"]=grouped["circuit_limited_open"].shift(-1,fill_value=False).fillna(False).astype(bool)
    else: frame["entry_circuit_limited"]=False
    frame["signal_is_filled"]=frame["is_filled"]
    aligned=signals.copy(); aligned["Date"]=pd.to_datetime(aligned["Date"]).dt.normalize()
    cols=["Date","Ticker","entry_open","exit_close","entry_date","exit_date","entry_is_filled",
          "exit_is_filled","entry_circuit_limited","signal_is_filled"]
    result=aligned.merge(frame[cols],on=["Date","Ticker"],how="left",validate="one_to_one")
    valid=(~result["signal_is_filled"].fillna(True)&~result["entry_is_filled"].fillna(True)
           &~result["exit_is_filled"].fillna(True)&result["entry_open"].gt(0)&result["exit_close"].gt(0))
    result["gross_return"]=(result["exit_close"]/result["entry_open"]-1).where(valid)
    result["skip_reason"]=pd.NA
    result.loc[result["entry_circuit_limited"].fillna(False),"skip_reason"]="circuit_limited_open"
    result.loc[result["signal_is_filled"].fillna(True),"skip_reason"]="filled_signal_row"
    result.loc[result["entry_is_filled"].fillna(True)|result["exit_is_filled"].fillna(True),"skip_reason"]="filled_entry_or_exit"
    result.loc[result["gross_return"].isna()&result["skip_reason"].isna(),"skip_reason"]="missing_or_invalid_price"
    return result
