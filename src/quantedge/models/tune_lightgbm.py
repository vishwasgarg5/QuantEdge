"""Deterministic LightGBM tuning on walk-forward folds only."""
from __future__ import annotations
from itertools import product
import numpy as np
import pandas as pd
from .train_lightgbm import train_lightgbm

def _precision_at_n(frame: pd.DataFrame, scores: np.ndarray, top_n: int) -> float:
    scored=frame[["Date","Ticker","label"]].copy()
    scored["score"]=scores
    picks=scored.sort_values(["Date","score","Ticker"],ascending=[True,False,True],kind="stable").groupby("Date").head(top_n)
    return float(picks.groupby("Date")["label"].mean().mean())

def generate_parameter_trials(settings: dict) -> list[dict]:
    """Sample a reproducible subset of the configured parameter grid."""
    cfg=settings["model"]; space=cfg["tuning_search_space"]
    keys=list(space); grid=[dict(zip(keys,values)) for values in product(*(space[k] for k in keys))]
    count=min(int(cfg["tuning_trials"]),len(grid))
    rng=np.random.default_rng(int(settings["validation"]["random_seed"]))
    indices=rng.choice(len(grid),size=count,replace=False)
    return [grid[int(i)] for i in indices]

def tune_lightgbm(data: pd.DataFrame, folds: list[dict], settings: dict) -> dict:
    """Score candidate settings across all supplied walk-forward folds; never inspect holdout."""
    features=list(settings["features"]["model_feature_columns"])
    top_n=int(settings["selection"]["top_n"])
    trials=generate_parameter_trials(settings)
    records=[]
    for trial_id,params in enumerate(trials,1):
        fold_scores=[]
        for fold in folds:
            train=data.loc[data["Date"].isin(fold["train_dates"]) & data["label"].notna()]
            valid=data.loc[data["Date"].isin(fold["validation_dates"]) & data["label"].notna()]
            if train["label"].nunique()<2 or valid.empty:
                fold_scores.append(float("nan")); continue
            model=train_lightgbm(train,settings,params)
            probability=model.predict_proba(valid[features])[:,1]
            fold_scores.append(_precision_at_n(valid,probability,top_n))
        finite=[x for x in fold_scores if np.isfinite(x)]
        records.append({"trial":trial_id,"params":params,"fold_precision_at_n":fold_scores,
            "mean_precision_at_n":float(np.mean(finite)) if finite else float("nan"),
            "std_precision_at_n":float(np.std(finite)) if finite else float("inf")})
    valid_records=[r for r in records if np.isfinite(r["mean_precision_at_n"])]
    if not valid_records: raise ValueError("No LightGBM tuning trial produced valid fold scores")
    fold_count=max(len(r["fold_precision_at_n"]) for r in valid_records)
    winners=[]
    for index in range(fold_count):
        candidates=[r for r in valid_records if index<len(r["fold_precision_at_n"]) and np.isfinite(r["fold_precision_at_n"][index])]
        if candidates:
            best=max(r["fold_precision_at_n"][index] for r in candidates)
            winners.extend(r["trial"] for r in candidates if r["fold_precision_at_n"][index]==best)
    for record in valid_records:
        record["fold_win_count"]=winners.count(record["trial"])
        record["promotion_eligible"]=record["fold_win_count"]>=2
    stable=[r for r in valid_records if r["promotion_eligible"]]
    pool=stable or valid_records
    selected=sorted(pool,key=lambda r:(-r["mean_precision_at_n"],r["std_precision_at_n"]))[0]
    return {"best_params":selected["params"],"promotion_eligible":bool(stable),
        "selection_reason":"stable_across_multiple_folds" if stable else "no_candidate_won_multiple_folds_review_required",
        "trials":records}
