import numpy as np
import pandas as pd
from quantedge.validation.build_baseline_predictions import build_baseline_predictions

def test_all_baselines_score_test_rows_deterministically():
    rng=np.random.default_rng(7)
    features=["return_1d","return_5d","return_10d","return_20d","return_60d","distance_ma_20d",
        "distance_ma_50d","rsi_14","macd_histogram","volatility_20d","volume_vs_20d_avg",
        "distance_52w_high","relative_return_to_nifty_1d"]
    def make(n):
        d={"Date":pd.bdate_range("2023-01-01",periods=n),"Ticker":[f"T{i}.NS" for i in range(n)],
           "label":np.array([0,1]*(n//2)),"fwd_ret":rng.normal(.01,.05,n),
           "return_20d":rng.normal(0,.1,n),"volatility_20d":rng.uniform(.01,.2,n)}
        for f in features: d[f]=rng.normal(size=n)
        return pd.DataFrame(d)
    train,test=make(80),make(20)
    cfg={"validation":{"baseline_features":features,"random_seed":42}}
    first=build_baseline_predictions(train,test,cfg); second=build_baseline_predictions(train,test,cfg)
    assert set(first.baseline)=={"momentum_20d","low_volatility_20d","random_top5","logistic_regression"}
    np.testing.assert_allclose(first[first.baseline=="random_top5"].score,second[second.baseline=="random_top5"].score)
    assert first[first.baseline=="logistic_regression"].probability.between(0,1).all()
