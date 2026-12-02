"""Build leakage-safe baseline scores and a train-only logistic pipeline."""
from __future__ import annotations
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

def build_baseline_predictions(train: pd.DataFrame, test: pd.DataFrame, settings: dict) -> pd.DataFrame:
    """Fit logistic regression on train only and score four fixed baselines on test."""
    required={"Date","Ticker","label","fwd_ret","return_20d","volatility_20d"}
    for name,df in (("train",train),("test",test)):
        missing=required.difference(df.columns)
        if missing: raise ValueError(f"{name} data missing columns: {sorted(missing)}")
    cfg=settings["validation"]; features=list(cfg["baseline_features"])
    missing=set(features).difference(train.columns)|set(features).difference(test.columns)
    if missing: raise ValueError(f"Missing logistic features: {sorted(missing)}")
    tr=train.loc[train.label.notna() & train.fwd_ret.notna()].copy()
    te=test.loc[test.label.notna() & test.fwd_ret.notna()].copy()
    if tr.label.nunique()<2: raise ValueError("Logistic baseline requires both classes in training data")
    seed=int(cfg["random_seed"])
    model=Pipeline([("imputer",SimpleImputer(strategy="median",keep_empty_features=True)),
        ("scaler",StandardScaler()),("model",LogisticRegression(class_weight="balanced",random_state=seed,max_iter=1000))])
    model.fit(tr[features],tr.label.astype(int))
    probability=model.predict_proba(te[features])[:,1]
    rng=np.random.default_rng(seed)
    scores={"momentum_20d":pd.to_numeric(te.return_20d,errors="coerce"),
        "low_volatility_20d":-pd.to_numeric(te.volatility_20d,errors="coerce"),
        "random_top5":pd.Series(rng.random(len(te)),index=te.index),
        "logistic_regression":pd.Series(probability,index=te.index)}
    outputs=[]
    for name,score in scores.items():
        part=te[["Date","Ticker","label","fwd_ret"]].copy()
        part["baseline"],part["score"]=name,score
        part["probability"]=score if name=="logistic_regression" else np.nan
        if "size_category" in te: part["size_category"]=te["size_category"]
        outputs.append(part)
    return pd.concat(outputs,ignore_index=True).dropna(subset=["score"]).reset_index(drop=True)
