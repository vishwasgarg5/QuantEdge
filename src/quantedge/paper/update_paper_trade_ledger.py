"""Maintain an idempotent paper-trade ledger and mature outcomes after the horizon."""
from __future__ import annotations
import pandas as pd

LEDGER_COLUMNS=["signal_date","Ticker","probability","rank","size_category","entry_date","entry_open",
    "exit_date","exit_close","fwd_ret","net_return","hit","loss_over_5pct","status"]

def update_paper_trade_ledger(existing: pd.DataFrame, picks: pd.DataFrame,
                              prices: pd.DataFrame, settings: dict) -> pd.DataFrame:
    """Append new picks once and update pending trades only when real endpoints exist."""
    horizon=int(settings["labels"]["horizon_trading_days"])
    threshold=float(settings["labels"]["target_return_pct"])/100
    old=existing.copy() if existing is not None else pd.DataFrame(columns=LEDGER_COLUMNS)
    new=picks.copy()
    if not new.empty:
        new["signal_date"]=pd.to_datetime(new["Date"]).dt.normalize()
        for col in ("probability","rank","size_category"):
            if col not in new: new[col]=pd.NA
        new=new[["signal_date","Ticker","probability","rank","size_category"]]
    if old.empty: ledger=new.copy()
    elif new.empty: ledger=old.copy()
    else: ledger=pd.concat([old,new],ignore_index=True,sort=False).drop_duplicates(["signal_date","Ticker"],keep="first")
    if ledger.empty: return pd.DataFrame(columns=LEDGER_COLUMNS)
    frame=prices.copy(); frame["Date"]=pd.to_datetime(frame["Date"]).dt.normalize()
    frame["is_filled"]=frame.get("is_filled",pd.Series(False,index=frame.index)).fillna(False).astype(bool)
    by_ticker={ticker:g.sort_values("Date").reset_index(drop=True) for ticker,g in frame.groupby("Ticker")}
    cfg=settings["backtest"]
    for idx,row in ledger.iterrows():
        group=by_ticker.get(row["Ticker"])
        if group is None: ledger.loc[idx,"status"]="pending_entry"; continue
        dates=pd.DatetimeIndex(group["Date"])
        loc=dates.get_indexer([pd.Timestamp(row["signal_date"]).normalize()])[0]
        if loc<0: ledger.loc[idx,"status"]="pending_entry"; continue
        entry_i,exit_i=loc+1,loc+horizon+1
        if entry_i>=len(group): ledger.loc[idx,"status"]="pending_entry"; continue
        entry=group.iloc[entry_i]
        ledger.loc[idx,"entry_date"]=entry["Date"]; ledger.loc[idx,"entry_open"]=entry["Open"]
        if bool(entry["is_filled"]) or pd.isna(entry["Open"]) or float(entry["Open"])<=0:
            ledger.loc[idx,"status"]="invalid_data"; continue
        if exit_i>=len(group): ledger.loc[idx,"status"]="open"; continue
        exit_row=group.iloc[exit_i]
        ledger.loc[idx,"exit_date"]=exit_row["Date"]; ledger.loc[idx,"exit_close"]=exit_row["Close"]
        if bool(exit_row["is_filled"]) or pd.isna(exit_row["Close"]) or float(exit_row["Close"])<=0:
            ledger.loc[idx,"status"]="invalid_data"; continue
        gross=float(exit_row["Close"])/float(entry["Open"])-1
        ledger.loc[idx,"fwd_ret"]=gross; ledger.loc[idx,"hit"]=bool(gross>threshold)
        ledger.loc[idx,"loss_over_5pct"]=bool(gross<-.05)
        category=str(row.get("size_category","large"))
        slippage=float(cfg["slippage_bps"].get(category,cfg["slippage_bps"]["small"]))
        cost=(2*float(cfg["brokerage_bps"])+float(cfg["stt_bps"])
              +2*float(cfg["exchange_and_other_charges_bps"])+2*slippage)/10000
        ledger.loc[idx,"net_return"]=(1+gross)*(1-cost)-1
        ledger.loc[idx,"status"]="matured"
    for col in LEDGER_COLUMNS:
        if col not in ledger: ledger[col]=pd.NA
    return ledger[LEDGER_COLUMNS].sort_values(["signal_date","Ticker"]).reset_index(drop=True)
