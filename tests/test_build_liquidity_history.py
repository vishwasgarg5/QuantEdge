import pandas as pd
from quantedge.universe.build_liquidity_history import build_liquidity_history

def test_liquidity_eligibility_is_point_in_time_and_preserves_all_rows():
    dates=pd.bdate_range("2024-01-01",periods=260)
    frame=pd.DataFrame({"Date":dates,"Ticker":"AAA.NS","Close":[100.0]*260,"Volume":[10000]*260})
    settings={"liquidity":{"min_average_traded_value_20d_inr":100000,"min_price_inr":10,
        "min_history_days":250,"max_zero_volume_share":.2}}
    enriched,audit=build_liquidity_history(frame,settings)
    assert len(enriched)==260 and len(audit)==260
    assert not bool(enriched.iloc[248]["eligible"])
    assert bool(enriched.iloc[249]["eligible"])
    truncated,_=build_liquidity_history(frame.iloc[:250],settings)
    assert bool(truncated.iloc[-1]["eligible"])==bool(enriched.iloc[249]["eligible"])

def test_forward_filled_rows_do_not_count_as_history_or_turnover():
    dates=pd.bdate_range("2024-01-01",periods=250)
    frame=pd.DataFrame({"Date":dates,"Ticker":"AAA.NS","Close":[100.0]*250,
        "Volume":[10000]*250,"is_filled":[False]*249+[True]})
    settings={"liquidity":{"min_average_traded_value_20d_inr":100000,"min_price_inr":10,
        "min_history_days":250,"max_zero_volume_share":.2}}
    enriched,_=build_liquidity_history(frame,settings)
    assert enriched.iloc[-1]["history_days"]==249
    assert not bool(enriched.iloc[-1]["eligible"])
