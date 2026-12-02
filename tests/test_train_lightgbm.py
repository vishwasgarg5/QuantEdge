import numpy as np
import pandas as pd
from quantedge.models.train_lightgbm import train_lightgbm

def test_lightgbm_trains_with_configured_features():
    rng=np.random.default_rng(4); n=120
    features=["return_1d","return_20d","volatility_20d"]
    frame=pd.DataFrame({"label":np.array([0,1]*(n//2))})
    for f in features: frame[f]=rng.normal(size=n)
    settings={"features":{"model_feature_columns":features},"model":{"class_weight":"balanced",
        "max_depth":3,"learning_rate":.05,"n_estimators":15,"min_child_samples":5,
        "num_leaves":7,"reg_lambda":2.0,"colsample_bytree":.9,"subsample":.9},
        "validation":{"random_seed":42}}
    model=train_lightgbm(frame,settings)
    assert model.predict_proba(frame[features]).shape==(n,2)
