import pandas as pd
from quantedge.paper.update_paper_trade_ledger import update_paper_trade_ledger

def test_paper_ledger_matures_at_horizon_and_is_idempotent():
    dates=pd.bdate_range("2025-01-01",periods=6)
    prices=pd.DataFrame({"Date":dates,"Ticker":"AAA.NS","Open":[100]*6,
        "Close":[99,100,101,106,104,110],"is_filled":[False]*6})
    picks=pd.DataFrame({"Date":[dates[0]],"Ticker":["AAA.NS"],"probability":[.8],"rank":[1],"size_category":["large"]})
    settings={"labels":{"horizon_trading_days":2,"target_return_pct":5},
        "backtest":{"brokerage_bps":3,"stt_bps":10,"exchange_and_other_charges_bps":5,
            "slippage_bps":{"large":5,"mid":10,"small":25}}}
    first=update_paper_trade_ledger(pd.DataFrame(),picks,prices,settings)
    second=update_paper_trade_ledger(first,picks,prices,settings)
    assert len(second)==1 and second.iloc[0]["status"]=="matured"
    assert bool(second.iloc[0]["hit"])
    assert abs(second.iloc[0]["fwd_ret"]-.06)<1e-12
