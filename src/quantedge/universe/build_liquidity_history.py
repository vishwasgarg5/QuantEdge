"""Build historical point-in-time liquidity eligibility without future data."""
from __future__ import annotations
import numpy as np
import pandas as pd

def build_liquidity_history(prices: pd.DataFrame, settings: dict) -> tuple[pd.DataFrame,pd.DataFrame]:
    """Add as-of-date 20-session liquidity and history flags for every ticker."""
    required={"Date","Ticker","Close","Volume"}
    missing=required.difference(prices.columns)
    if missing: raise ValueError(f"Liquidity input missing columns: {sorted(missing)}")
    cfg=settings["liquidity"]; frame=prices.copy()
    frame["Date"]=pd.to_datetime(frame["Date"]).dt.normalize()
    frame=frame.sort_values(["Ticker","Date"],kind="stable")
    pieces=[]
    for _,group in frame.groupby("Ticker",sort=False):
        group=group.copy()
        close=pd.to_numeric(group["Close"],errors="coerce")
        volume=pd.to_numeric(group["Volume"],errors="coerce")
        traded=(close*volume).where(close.gt(0)&volume.gt(0))
        group["average_traded_value_20d_inr"]=traded.rolling(20,min_periods=20).mean()
        group["zero_volume_share_20d"]=(volume.isna()|volume.le(0)).astype(float).rolling(20,min_periods=20).mean()
        group["history_days"]=np.arange(1,len(group)+1)
        checks=[
            (group["history_days"].lt(int(cfg["min_history_days"])),"insufficient_history"),
            (group["average_traded_value_20d_inr"].isna()|group["average_traded_value_20d_inr"].lt(float(cfg["min_average_traded_value_20d_inr"])),"low_average_traded_value"),
            (close.isna()|close.lt(float(cfg["min_price_inr"])),"price_below_minimum"),
            (group["zero_volume_share_20d"].isna()|group["zero_volume_share_20d"].gt(float(cfg["max_zero_volume_share"])),"excess_zero_volume")]
        eligible=pd.Series(True,index=group.index)
        reasons=pd.Series("",index=group.index,dtype="object")
        for condition,name in checks:
            mask=condition.fillna(True)
            eligible &= ~mask
            reasons.loc[mask]=np.where(reasons.loc[mask].eq(""),name,reasons.loc[mask]+";"+name)
        group["eligible"]=eligible
        group["exclusion_reasons"]=reasons
        pieces.append(group)
    result=pd.concat(pieces,ignore_index=True) if pieces else frame.copy()
    cols=["Date","Ticker","history_days","average_traded_value_20d_inr","zero_volume_share_20d","eligible","exclusion_reasons"]
    return result,pd.DataFrame(result[cols]).reset_index(drop=True)
