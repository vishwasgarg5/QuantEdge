"""Apply point-in-time liquidity and history eligibility checks."""
import pandas as pd

def filter_liquid_universe(prices, as_of, min_average_traded_value_20d_inr=0,
                           min_price_inr=0, min_history_days=250, max_zero_volume_share=0.20):
    """Return eligible latest rows plus an exclusion audit; never delete source rows."""
    frame = prices.copy()
    frame["Date"] = pd.to_datetime(frame["Date"]).dt.normalize()
    cutoff = pd.Timestamp(as_of).normalize()
    frame = frame.loc[frame["Date"].le(cutoff)].sort_values(["Ticker", "Date"])
    eligible_rows, audit_rows = [], []
    for ticker, group in frame.groupby("Ticker", sort=True):
        recent = group.tail(20)
        close = pd.to_numeric(group["Close"], errors="coerce")
        volume = pd.to_numeric(group["Volume"], errors="coerce")
        traded = close * volume
        avg_value = float(traded.tail(20).mean()) if len(recent) else float("nan")
        latest = group.iloc[-1]
        latest_price = float(latest["Close"]) if pd.notna(latest["Close"]) else float("nan")
        zero_share = float(volume.tail(20).le(0).mean()) if len(recent) else 1.0
        reasons = []
        if len(group) < min_history_days: reasons.append("insufficient_history")
        if pd.isna(avg_value) or avg_value < min_average_traded_value_20d_inr: reasons.append("low_average_traded_value")
        if pd.isna(latest_price) or latest_price < min_price_inr: reasons.append("price_below_minimum")
        if zero_share > max_zero_volume_share: reasons.append("excess_zero_volume")
        audit_rows.append({"Ticker": ticker, "as_of": cutoff, "history_rows": len(group),
            "average_traded_value_20d_inr": avg_value, "latest_price_inr": latest_price,
            "zero_volume_share_20d": zero_share, "eligible": not reasons,
            "exclusion_reasons": ";".join(reasons)})
        if not reasons: eligible_rows.append(latest.to_dict())
    return pd.DataFrame(eligible_rows), pd.DataFrame(audit_rows)
