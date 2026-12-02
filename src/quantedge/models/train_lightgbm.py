"""Train a regularized CPU LightGBM binary classifier."""
from __future__ import annotations
import pandas as pd
from lightgbm import LGBMClassifier

def train_lightgbm(train: pd.DataFrame, settings: dict, params: dict | None = None):
    """Fit LightGBM using configured features and training rows only."""
    features=list(settings["features"]["model_feature_columns"])
    required=set(features)|{"label"}
    missing=required.difference(train.columns)
    if missing: raise ValueError(f"Training data missing columns: {sorted(missing)}")
    rows=train.loc[train["label"].notna()].copy()
    if rows["label"].nunique()<2: raise ValueError("LightGBM training requires both target classes")
    cfg=settings["model"]; chosen=dict(params or {})
    model=LGBMClassifier(objective="binary",class_weight=cfg["class_weight"],
        max_depth=int(chosen.get("max_depth",cfg["max_depth"])),
        learning_rate=float(chosen.get("learning_rate",cfg["learning_rate"])),
        n_estimators=int(chosen.get("n_estimators",cfg["n_estimators"])),
        min_child_samples=int(chosen.get("min_child_samples",cfg["min_child_samples"])),
        num_leaves=int(cfg["num_leaves"]),reg_lambda=float(cfg["reg_lambda"]),
        colsample_bytree=float(cfg["colsample_bytree"]),subsample=float(cfg["subsample"]),
        subsample_freq=1,n_jobs=1,random_state=int(settings["validation"]["random_seed"]),
        verbosity=-1)
    model.fit(rows[features],rows["label"].astype(int))
    return model
