"""Evaluate daily top-N rankings against labels and forward returns."""
from __future__ import annotations
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import brier_score_loss,roc_auc_score

def evaluate_rankings(predictions: pd.DataFrame, top_n: int=5) -> dict:
    """Return aggregate, yearly and size-bucket ranking metrics."""
    required={"Date","Ticker","score","label","fwd_ret"}
    missing=required.difference(predictions.columns)
    if missing: raise ValueError(f"Predictions missing columns: {sorted(missing)}")
    if top_n<1: raise ValueError("top_n must be positive")
    frame=predictions.dropna(subset=["score","label","fwd_ret"]).copy()
    if frame.empty: raise ValueError("No labeled predictions to evaluate")
    frame["Date"]=pd.to_datetime(frame.Date).dt.normalize()
    picks=frame.sort_values(["Date","score","Ticker"],ascending=[True,False,True],kind="stable").groupby("Date").head(top_n)
    daily=picks.groupby("Date").agg(precision=("label","mean"),avg_forward_return=("fwd_ret","mean"),
        loss_over_5pct_share=("fwd_ret",lambda x:float((x<-.05).mean())))
    daily_base=frame.groupby("Date").label.mean(); corrs=[]
    for _,g in frame.groupby("Date"):
        if len(g)>1 and g.score.nunique()>1 and g.fwd_ret.nunique()>1:
            v=spearmanr(g.score,g.fwd_ret).statistic
            if np.isfinite(v): corrs.append(float(v))
    result={"eligible_rows":int(len(frame)),"trading_days":int(frame.Date.nunique()),
        "base_rate":float(frame.label.mean()),"average_daily_base_rate":float(daily_base.mean()),
        "precision_at_n":float(daily.precision.mean()),"hit_rate":float(daily.precision.mean()),
        "average_forward_return":float(daily.avg_forward_return.mean()),
        "share_picks_losing_more_than_5pct":float(daily.loss_over_5pct_share.mean()),
        "spearman_score_vs_forward_return":float(np.mean(corrs)) if corrs else None,"picks":int(len(picks))}
    if "probability" in frame and frame.probability.notna().all():
        p=frame.probability.clip(0,1)
        if frame.label.nunique()==2: result["roc_auc"]=float(roc_auc_score(frame.label,p))
        result["brier_score"]=float(brier_score_loss(frame.label,p))
    frame["year"]=frame.Date.dt.year
    result["by_year"]={str(y):{"base_rate":float(g.label.mean()),"eligible_rows":int(len(g))} for y,g in frame.groupby("year")}
    if "size_category" in frame:
        result["by_size_category"]={str(c):{"base_rate":float(g.label.mean()),"eligible_rows":int(len(g))}
            for c,g in frame.groupby("size_category",dropna=True)}
    return result
