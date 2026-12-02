import pandas as pd
from quantedge.validation.walk_forward import make_walk_forward_splits

def test_expanding_folds_keep_dates_together_and_embargo_label_horizon():
    dates=pd.bdate_range("2020-01-01",periods=100)
    frame=pd.DataFrame({"Date":dates.repeat(3),"Ticker":["A","B","C"]*len(dates)})
    cfg={"validation":{"walk_forward_gap_days":10,"n_splits":3,"min_train_days":20},
         "labels":{"horizon_trading_days":10}}
    folds=make_walk_forward_splits(frame,cfg)
    assert len(folds)==3
    prev=0
    for f in folds:
        train,gap,valid=f["train_dates"],f["gap_dates"],f["validation_dates"]
        assert len(train)>prev and len(gap)>=11
        assert train[-1]+pd.offsets.BDay(11)<valid[0]
        assert set(train).isdisjoint(set(valid))
        prev=len(train)

def test_walk_forward_rejects_insufficient_history():
    dates=pd.bdate_range("2024-01-01",periods=15)
    cfg={"validation":{"walk_forward_gap_days":10,"n_splits":3,"min_train_days":10},
         "labels":{"horizon_trading_days":10}}
    try: make_walk_forward_splits(pd.DataFrame({"Date":dates}),cfg)
    except ValueError as exc: assert "Not enough unique dates" in str(exc)
    else: raise AssertionError("expected insufficient-history error")
