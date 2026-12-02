"""Classify size from trailing 60-session traded-value ranks."""
import pandas as pd

def classify_market_size(prices, window=60, large_rank_max=100, mid_rank_max=250):
    """Assign each date's size bucket using only trailing traded value."""
    required = {"Date", "Ticker", "Close", "Volume"}
    missing = required.difference(prices.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")
    frame = prices.copy()
    frame["Date"] = pd.to_datetime(frame["Date"]).dt.normalize()
    frame = frame.sort_values(["Ticker", "Date"], kind="stable")
    traded = pd.to_numeric(frame["Close"], errors="coerce") * pd.to_numeric(frame["Volume"], errors="coerce")
    frame["traded_value"] = traded.where(traded.gt(0))
    frame["avg_traded_value_60d"] = frame.groupby("Ticker", sort=False)["traded_value"].transform(
        lambda values: values.rolling(window, min_periods=window).mean())
    frame["size_rank"] = frame.groupby("Date")["avg_traded_value_60d"].rank(method="first", ascending=False)
    frame["size_category"] = pd.NA
    valid = frame["size_rank"].notna()
    frame.loc[valid & frame["size_rank"].le(large_rank_max), "size_category"] = "large"
    frame.loc[valid & frame["size_rank"].gt(large_rank_max) & frame["size_rank"].le(mid_rank_max), "size_category"] = "mid"
    frame.loc[valid & frame["size_rank"].gt(mid_rank_max), "size_category"] = "small"
    return frame
