"""Fit calibration only on out-of-fold predictions and report reliability."""
from __future__ import annotations
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss

def fit_probability_calibrator(y_true, raw_probabilities, method="isotonic"):
    y=np.asarray(y_true,dtype=int); p=np.clip(np.asarray(raw_probabilities,dtype=float),1e-6,1-1e-6)
    if len(y)!=len(p) or len(y)==0 or len(np.unique(y))<2: raise ValueError("Calibration requires aligned OOS labels containing both classes")
    if method=="isotonic":
        estimator=IsotonicRegression(y_min=0,y_max=1,out_of_bounds="clip").fit(p,y)
    elif method=="platt":
        x=np.log(p/(1-p)).reshape(-1,1)
        estimator=LogisticRegression(random_state=42).fit(x,y)
    else: raise ValueError("method must be isotonic or platt")
    return {"method":method,"estimator":estimator}

def apply_probability_calibrator(calibrator: dict, raw_probabilities) -> np.ndarray:
    p=np.clip(np.asarray(raw_probabilities,dtype=float),1e-6,1-1e-6)
    if calibrator["method"]=="isotonic": result=calibrator["estimator"].predict(p)
    else: result=calibrator["estimator"].predict_proba(np.log(p/(1-p)).reshape(-1,1))[:,1]
    return np.clip(result,0,1)

def calibration_report(y_true, probabilities, n_bins=10) -> dict:
    y=np.asarray(y_true,dtype=int); p=np.clip(np.asarray(probabilities,dtype=float),0,1)
    if len(y)!=len(p) or len(y)==0: raise ValueError("Calibration inputs must be non-empty and aligned")
    edges=np.linspace(0,1,n_bins+1); bins=[]
    ece=0.0
    for i in range(n_bins):
        mask=(p>=edges[i]) & ((p<edges[i+1]) if i<n_bins-1 else (p<=edges[i+1]))
        if mask.any():
            mean_p=float(p[mask].mean()); observed=float(y[mask].mean()); count=int(mask.sum())
            ece+=(count/len(y))*abs(mean_p-observed)
            bins.append({"lower":float(edges[i]),"upper":float(edges[i+1]),"count":count,
                "mean_probability":mean_p,"observed_rate":observed})
    return {"brier_score":float(brier_score_loss(y,p)),"expected_calibration_error":float(ece),"bins":bins}
