import pandas as pd
from quantedge.backtest.run_staggered_backtest import run_staggered_backtest

def test_costs_and_capacity_prevent_reusing_tranche_capital():
    dates=pd.bdate_range("2025-01-01",periods=10)
    rows=[]
    for i,d in enumerate(dates[:6]):
        rows.append({"Date":d,"Ticker":"AAA.NS","score":1.0,"gross_return":.10,
            "entry_date":dates[i+1],"exit_date":dates[min(i+3,len(dates)-1)],
            "size_category":"large","entry_circuit_limited":False})
    settings={"labels":{"horizon_trading_days":2},"selection":{"top_n":1},
        "backtest":{"holding_days":2,"staggered_tranches":2,"initial_capital_inr":10000,
            "brokerage_bps":3,"stt_bps":10,"exchange_and_other_charges_bps":5,
            "slippage_bps":{"large":5,"mid":10,"small":25}}}
    result=run_staggered_backtest(pd.DataFrame(rows),settings)
    assert result["metrics"]["max_concurrent_tranches"]<=2
    assert result["metrics"]["capacity_skipped_signals"]>0
    assert result["trades"]["allocated_capital"].max()<=5000
    assert result["metrics"]["trade_count"]>0
    assert result["trades"]["net_return"].iloc[0] < .10

def test_holding_horizon_must_match_label_horizon():
    settings={"labels":{"horizon_trading_days":10},"selection":{"top_n":5},
        "backtest":{"holding_days":9,"staggered_tranches":10,"initial_capital_inr":10000}}
    try: run_staggered_backtest(pd.DataFrame(),settings)
    except ValueError as exc: assert "must match" in str(exc)
    else: raise AssertionError("expected horizon mismatch")
