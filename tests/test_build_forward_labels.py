import pandas as pd
from quantedge.labels.build_forward_labels import build_forward_labels

def test_label_uses_next_open_and_close_at_t_plus_h_plus_one():
    dates=pd.bdate_range("2025-01-01",periods=5)
    prices=pd.DataFrame({"Date":dates,"Ticker":"AAA.NS","Open":[100,100,100,100,100],
        "Close":[99,100,101,102,106]})
    settings={"labels":{"horizon_trading_days":2,"target_return_pct":5.0}}
    result=build_forward_labels(prices,settings,drop_unlabeled=False)
    first=result.iloc[0]
    assert first["entry_date"]==dates[1]
    assert first["exit_date"]==dates[3]
    assert abs(first["fwd_ret"]-0.02)<1e-12
    assert first["label"]==0

def test_filled_signal_entry_or_exit_cannot_receive_label():
    dates=pd.bdate_range("2025-01-01",periods=6)
    prices=pd.DataFrame({"Date":dates,"Ticker":"AAA.NS","Open":[100]*6,
        "Close":[100,101,102,103,104,110],"is_filled":[False,True,False,False,False,False]})
    settings={"labels":{"horizon_trading_days":2,"target_return_pct":5.0}}
    result=build_forward_labels(prices,settings,drop_unlabeled=False)
    assert pd.isna(result.loc[0,"label"])
    assert result.loc[2,"label"]==1
