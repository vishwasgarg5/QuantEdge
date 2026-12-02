import pandas as pd
from quantedge.features.build_features import build_features

SETTINGS = {"features": {"return_windows":[1,5,10,20,60],"moving_average_windows":[20,50,200],
    "rsi_window":14,"volatility_window":20,"volume_average_window":20,"high_52w_window":252}}

def make_data(periods=280):
    dates = pd.bdate_range("2023-01-02", periods=periods)
    rows = []
    for ticker, scale in [("AAA.NS",1.0),("BBB.NS",1.2)]:
        for i, day in enumerate(dates):
            close = 100*scale*(1.001**i)
            rows.append({"Date":day,"Ticker":ticker,"Open":close,"High":close+1,
                "Low":close-1,"Close":close,"Volume":10000,"is_filled":False})
    market=[]
    for day in dates:
        market.extend([{"Date":day,"Ticker":"^NSEI","Close":20000+len(market)},
                       {"Date":day,"Ticker":"^INDIAVIX","Close":15},
                       {"Date":day,"Ticker":"^GSPC","Close":4000+len(market)}])
    return pd.DataFrame(rows),pd.DataFrame(market)

def test_features_are_invariant_to_appending_future_rows():
    prices,market=make_data()
    full=build_features(prices,market,SETTINGS)
    cutoff=prices["Date"].sort_values().unique()[260]
    truncated=build_features(prices[prices.Date<=cutoff],market[market.Date<=cutoff],SETTINGS)
    cols=["return_1d","distance_ma_20d","rsi_14","macd_histogram","volatility_20d",
          "volume_vs_20d_avg","distance_52w_high","cs_rank__return_1d"]
    left=full[full.Date<=cutoff].sort_values(["Ticker","Date"])[cols].reset_index(drop=True)
    right=truncated.sort_values(["Ticker","Date"])[cols].reset_index(drop=True)
    pd.testing.assert_frame_equal(left,right)

def test_filled_rows_are_not_feature_signals():
    prices,market=make_data()
    prices.loc[prices.index[260],"is_filled"]=True
    result=build_features(prices,market,SETTINGS)
    row=result.loc[prices.index[260]]
    assert pd.isna(row["return_1d"])
