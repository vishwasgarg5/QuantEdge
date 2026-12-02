"""Classify size from trailing 60-session traded-value ranks, excluding filled rows."""
import pandas as pd

def classify_market_size(prices, window=60, large_rank_max=100, mid_rank_max=250):
    """Assign each date's size bucket from only actual trailing traded value."""
    required={"Date","Ticker","Close","Volume"}
    missing=required.difference(prices.columns)
    if missing: raise ValueError(f"Missing required columns: {sorted(missing)}")
    frame=prices.copy(); frame["Date"]=pd.to_datetime(frame["Date"]).dt.normalize()
    frame=frame.sort_values(["Ticker","Date"],kind="stable")
    close=pd.to_numeric(frame["Close"],errors="coerce")
    volume=pd.to_numeric(frame["Volume"],errors="coerce")
    filled=frame.get("is_filled",pd.Series(False,index=frame.index)).fillna(True).astype(bool)
    valid=(~filled)&close.notna()&volume.notna()&close.gt(0)&volume.ge(0)
    frame["traded_value"]=(close*volume).where(valid)
    frame["avg_traded_value_60d"]=frame.groupby("Ticker",sort=False)["traded_value"].transform(
        lambda values: values.rolling(window,min_periods=window).mean())
    frame["size_rank"]=frame.groupby("Date")["avg_traded_value_60d"].rank(method="first",ascending=False)
    frame["size_category"]=pd.NA
    ok=frame["size_rank"].notna()
    frame.loc[ok&frame["size_rank"].le(large_rank_max),"size_category"]="large"
    frame.loc[ok&frame["size_rank"].gt(large_rank_max)&frame["size_rank"].le(mid_rank_max),"size_category"]="mid"
    frame.loc[ok&frame["size_rank"].gt(mid_rank_max),"size_category"]="small"
    return frame
