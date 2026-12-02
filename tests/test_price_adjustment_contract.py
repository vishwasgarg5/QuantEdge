import pandas as pd
from quantedge.labels.build_forward_labels import build_forward_labels

def test_adjusted_open_and_close_remove_synthetic_split_jump():
    dates=pd.bdate_range("2024-01-01",periods=4)
    prices=pd.DataFrame({"Date":dates,"Ticker":"SPLIT.NS",
      "Open":[100,50,51,52],"Close":[100,50,51,52],
      "Adj Close":[50,50,51,52],"is_filled":[False]*4})
    settings={"labels":{"horizon_trading_days":1,"target_return_pct":5}}
    result=build_forward_labels(prices,settings,drop_unlabeled=False)
    assert abs(result.loc[0,"fwd_ret"]-0.02)<1e-12
