import pandas as pd
from quantedge.universe.classify_market_size import classify_market_size

def test_size_categories_use_only_trailing_traded_value():
    dates = pd.bdate_range("2024-01-01", periods=61)
    rows = []
    for ticker, close, volume in [("BIG", 100, 1000), ("MID", 50, 100), ("SML", 10, 10)]:
        for day in dates: rows.append({"Date": day, "Ticker": ticker, "Close": close, "Volume": volume})
    result = classify_market_size(pd.DataFrame(rows), window=60, large_rank_max=1, mid_rank_max=2)
    final = result[result["Date"].eq(dates[-1])].set_index("Ticker")
    assert final.loc["BIG", "size_category"] == "large"
    assert final.loc["MID", "size_category"] == "mid"
    assert final.loc["SML", "size_category"] == "small"
    assert result.loc[result["Date"].eq(dates[0]), "size_category"].isna().all()
