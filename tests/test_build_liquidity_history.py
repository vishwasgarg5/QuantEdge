import pandas as pd
from quantedge.universe.build_liquidity_history import build_liquidity_history

def test_liquidity_eligibility_is_point_in_time_and_preserves_all_rows():
    dates=pd.bdate_range("2024-01-01",periods=260)
    frame=pd.DataFrame({"Date":dates,"Ticker":"AAA.NS","Close":[100.0]*260,"Volume":[10000]*260})
    settings={"liquidity":{"min_average_traded_value_20d_inr":100000,"min_price_inr":10,"min_history_days":250,"max_zero_volume_share":.2}}
    enriched,audit=build_liquidity_history(frame,settings)
    assert len(enriched)==260 and len(audit)==260
    assert not bool(enriched.iloc[248]["eligible"]) and bool(enriched.iloc[249]["eligible"])
    truncated,_=build_liquidity_history(frame.iloc[:250],settings)
    assert bool(truncated.iloc[-1]["eligible"])==bool(enriched.iloc[249]["eligible"])

def test_forward_filled_rows_do_not_count_as_history_or_turnover():
    dates=pd.bdate_range("2024-01-01",periods=250)
    frame=pd.DataFrame({"Date":dates,"Ticker":"AAA.NS","Close":[100.0]*250,"Volume":[10000]*250,"is_filled":[False]*249+[True]})
    settings={"liquidity":{"min_average_traded_value_20d_inr":100000,"min_price_inr":10,"min_history_days":250,"max_zero_volume_share":.2}}
    enriched,_=build_liquidity_history(frame,settings)
    assert enriched.iloc[-1]["history_days"]==249 and not bool(enriched.iloc[-1]["eligible"])


def test_default_liquidity_thresholds_exclude_and_audit_illiquid_stocks():
    dates=pd.bdate_range("2024-01-01",periods=260)
    rows=[]
    for ticker,close,volume in [("LIQUID.NS",100.0,600000),("CHEAP.NS",20.0,3000000),("LOW_TURNOVER.NS",100.0,1000),("ZERO_VOL.NS",100.0,0)]:
        for date in dates:
            rows.append({"Date":date,"Ticker":ticker,"Close":close,"Volume":volume})
    settings={"liquidity":{"min_average_traded_value_20d_inr":50_000_000,
        "min_price_inr":30,"min_history_days":250,"max_zero_volume_share":0.03}}
    enriched,audit=build_liquidity_history(pd.DataFrame(rows),settings)
    latest=audit.sort_values("Date").groupby("Ticker").tail(1).set_index("Ticker")
    assert bool(latest.loc["LIQUID.NS","eligible"])
    assert not bool(latest.loc["CHEAP.NS","eligible"])
    assert not bool(latest.loc["LOW_TURNOVER.NS","eligible"])
    assert not bool(latest.loc["ZERO_VOL.NS","eligible"])
    assert latest.loc["CHEAP.NS","exclusion_reasons"]=="price_below_minimum"
    assert "low_average_traded_value" in latest.loc["LOW_TURNOVER.NS","exclusion_reasons"]
    assert "excess_zero_volume" in latest.loc["ZERO_VOL.NS","exclusion_reasons"]
    assert set(latest.index)=={"LIQUID.NS","CHEAP.NS","LOW_TURNOVER.NS","ZERO_VOL.NS"}
