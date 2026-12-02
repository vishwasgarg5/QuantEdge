import pandas as pd
from quantedge.backtest.build_trade_candidates import build_trade_candidates

def test_candidates_use_next_open_and_horizon_exit_and_skip_circuit_limit():
    dates=pd.bdate_range("2025-01-01",periods=6)
    prices=pd.DataFrame({"Date":dates,"Ticker":"AAA.NS","Open":[100,101,102,103,104,105],
        "Close":[100,101,102,103,104,110],"circuit_limited_open":[False,True,False,False,False,False]})
    signals=pd.DataFrame({"Date":[dates[0]],"Ticker":["AAA.NS"],"score":[.9],"size_category":["large"]})
    settings={"labels":{"horizon_trading_days":2}}
    result=build_trade_candidates(signals,prices,settings).iloc[0]
    assert result["entry_open"]==101 and result["exit_close"]==103
    assert result["entry_circuit_limited"]
    assert result["skip_reason"]=="circuit_limited_open"
