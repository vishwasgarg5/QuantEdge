import pandas as pd
from quantedge.data.audit_price_quality import audit_price_quality

def test_extreme_move_reconciles_split_and_flags_unexplained_jump():
    dates=pd.bdate_range("2024-01-01",periods=4)
    prices=pd.DataFrame({"Date":dates,"Ticker":["SPLIT.NS"]*4,
      "Close":[100,50,51,100],"Stock Splits":[0,2,0,0],"Dividends":[0,0,0,0]})
    audited,summary=audit_price_quality(prices)
    assert not audited.loc[1,"price_quality_flag"]
    assert audited.loc[3,"price_quality_flag"]
    assert summary["quarantined_tickers"]==["SPLIT.NS"]
