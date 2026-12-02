import pandas as pd
from quantedge.validation.split_final_holdout import split_final_holdout

def test_final_holdout_is_latest_three_years_with_label_embargo():
    dates=pd.bdate_range("2014-01-01","2025-12-31")
    settings={"validation":{"holdout_years":3,"walk_forward_gap_days":10},
              "labels":{"horizon_trading_days":10}}
    split=split_final_holdout(pd.DataFrame({"Date":dates}),settings)
    assert split["holdout_dates"][0]>=pd.Timestamp("2022-12-31")
    assert len(split["embargo_dates"])>=11
    assert split["development_dates"][-1]+pd.offsets.BDay(11)<split["holdout_dates"][0]
    assert split["holdout_is_untouched"]
