import numpy as np
import pandas as pd
from quantedge.models.tune_lightgbm import generate_parameter_trials,tune_lightgbm

def test_trials_are_reproducible_and_tuning_reports_fold_stability():
    rng=np.random.default_rng(8); dates=pd.bdate_range("2020-01-01",periods=40); rows=[]
    for d in dates:
        for i in range(12):
            row={"Date":d,"Ticker":f"T{i}","label":int((i+dates.get_loc(d))%2),
                 "fwd_ret":float(rng.normal(.01,.04)),"return_20d":float(rng.normal()),
                 "volatility_20d":float(rng.uniform(.01,.2))}
            row["x1"]=float(rng.normal()); row["x2"]=float(rng.normal()); rows.append(row)
    data=pd.DataFrame(rows)
    settings={"features":{"model_feature_columns":["x1","x2"]},"selection":{"top_n":3},
        "validation":{"random_seed":42},"model":{"class_weight":"balanced","max_depth":3,
        "learning_rate":.05,"n_estimators":12,"min_child_samples":4,"num_leaves":7,
        "reg_lambda":2.0,"colsample_bytree":.9,"subsample":.9,"tuning_trials":2,
        "tuning_search_space":{"max_depth":[2,3],"learning_rate":[.05],
        "n_estimators":[10],"min_child_samples":[4]}}}
    folds=[{"train_dates":dates[:20],"validation_dates":dates[22:30]},
           {"train_dates":dates[:28],"validation_dates":dates[30:38]}]
    assert generate_parameter_trials(settings)==generate_parameter_trials(settings)
    result=tune_lightgbm(data,folds,settings)
    assert len(result["trials"])==2
    assert "promotion_eligible" in result and "best_params" in result
