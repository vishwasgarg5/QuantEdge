import pandas as pd
from quantedge.universe.filter_liquid_universe import filter_liquid_universe

def test_liquidity_filter_audits_without_deleting_symbols():
    dates = pd.bdate_range("2024-01-01", periods=260)
    rows = []
    for ticker, close, volume in [("GOOD.NS", 100, 10000), ("ILLIQ.NS", 5, 0)]:
        for day in dates: rows.append({"Date": day, "Ticker": ticker, "Close": close, "Volume": volume})
    eligible, audit = filter_liquid_universe(pd.DataFrame(rows), dates[-1],
        min_average_traded_value_20d_inr=100000, min_price_inr=10,
        min_history_days=250, max_zero_volume_share=0.2)
    assert eligible["Ticker"].tolist() == ["GOOD.NS"]
    assert set(audit["Ticker"]) == {"GOOD.NS", "ILLIQ.NS"}
    assert not audit.set_index("Ticker").loc["ILLIQ.NS", "eligible"]
