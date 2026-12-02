"""Score the latest eligible NSE universe with calibrated per-stock probabilities."""
from __future__ import annotations
from pathlib import Path
import pandas as pd
from quantedge.models.calibrate_probabilities import apply_probability_calibrator

def score_daily_universe(features: pd.DataFrame, model, settings: dict, calibrator: dict | None = None):
    """Return top-30 ranking and top-5 picks for the latest available feature date."""
    missing={"Date","Ticker"}.difference(features.columns)
    if missing: raise ValueError(f"Feature data missing columns: {sorted(missing)}")
    frame=features.copy(); frame["Date"]=pd.to_datetime(frame["Date"]).dt.normalize()
    latest=frame.loc[frame["Date"].eq(frame["Date"].max())].copy()
    if "eligible" in latest: latest=latest.loc[latest["eligible"].fillna(False)]
    if "is_filled" in latest: latest=latest.loc[~latest["is_filled"].fillna(True)]
    columns=list(settings["features"]["model_feature_columns"])
    missing=set(columns).difference(latest.columns)
    if missing: raise ValueError(f"Scoring data missing model features: {sorted(missing)}")
    if latest.empty: raise ValueError("No eligible stocks available for latest scoring date")
    raw=model.predict_proba(latest[columns])[:,1]
    latest["raw_probability"]=raw
    latest["probability"]=apply_probability_calibrator(calibrator,raw) if calibrator else raw
    latest=latest.sort_values(["probability","Ticker"],ascending=[False,True],kind="stable")
    latest["rank"]=range(1,len(latest)+1)
    keep=["Date","Ticker","rank","probability","raw_probability"]
    for col in ("size_category","avg_traded_value_60d","eligible"):
        if col in latest: keep.append(col)
    ranking=latest[keep].head(int(settings["selection"]["ranking_output_n"])).reset_index(drop=True)
    return ranking,ranking.head(int(settings["selection"]["top_n"])).copy()

def write_daily_outputs(ranking: pd.DataFrame, picks: pd.DataFrame, output_root: str | Path) -> dict:
    """Write compact dated CSV outputs atomically."""
    root=Path(output_root); root.mkdir(parents=True,exist_ok=True)
    if ranking.empty: raise ValueError("Cannot write an empty daily ranking")
    day=pd.Timestamp(ranking["Date"].iloc[0]).strftime("%Y%m%d"); outputs={}
    for name,frame in ((f"top30_{day}.csv",ranking),(f"top5_{day}.csv",picks)):
        path=root/name; temp=path.with_suffix(".tmp")
        frame.to_csv(temp,index=False); temp.replace(path); outputs[name]=str(path)
    return outputs
