"""Monthly walk-forward tuning, calibration and locked-holdout evaluation."""
from __future__ import annotations
from datetime import date
from pathlib import Path
import json
import os
import tempfile
import joblib
import numpy as np
import pandas as pd
from quantedge.config import load_settings
from quantedge.data.load_price_partitions import load_price_partitions
from quantedge.data.clean_price_data import clean_price_data
from quantedge.data.diagnose_price_jumps import diagnose_price_jumps
from quantedge.data.row_window_quarantine import (
    build_quarantine_table, write_quarantine_table, quarantine_exclusion_mask,
)
from quantedge.universe.classify_market_size import classify_market_size
from quantedge.universe.build_liquidity_history import build_liquidity_history
from quantedge.features.build_features import build_features
from quantedge.labels.build_forward_labels import build_forward_labels
from quantedge.validation.split_final_holdout import split_final_holdout
from quantedge.validation.walk_forward import make_walk_forward_splits
from quantedge.validation.build_baseline_predictions import build_baseline_predictions
from quantedge.validation.evaluate_rankings import evaluate_rankings
from quantedge.models.tune_lightgbm import tune_lightgbm
from quantedge.models.train_lightgbm import train_lightgbm
from quantedge.models.calibrate_probabilities import fit_probability_calibrator,apply_probability_calibrator,calibration_report

def challenger_fold_wins(challenger_metrics,champion_metrics):
    return (challenger_metrics["precision_at_n"]>champion_metrics["precision_at_n"]
            and challenger_metrics.get("brier_score",1.0)<=champion_metrics.get("brier_score",1.0))



def select_evaluation_development(data: pd.DataFrame, manifest: dict) -> pd.DataFrame:
    """Select only pre-embargo rows whose complete label window matures pre-holdout."""
    required = {"Date", "exit_date"}
    missing = required.difference(data.columns)
    if missing:
        raise ValueError(f"Evaluation data missing label-window columns: {sorted(missing)}")
    hold_start = pd.Timestamp(manifest["holdout_start"]).normalize()
    embargo_start = pd.Timestamp(manifest["embargo_start"]).normalize()
    frame = data.copy()
    frame["Date"] = pd.to_datetime(frame["Date"]).dt.normalize()
    frame["exit_date"] = pd.to_datetime(frame["exit_date"]).dt.normalize()
    # Both conditions are deliberate: date cutoff and label-maturity cutoff.
    dev = frame.loc[(frame.Date < embargo_start) & (frame.exit_date < hold_start)].copy()
    if dev.empty:
        raise RuntimeError("No development rows remain before the holdout maturity embargo")
    if (dev.Date >= hold_start).any() or (dev.exit_date >= hold_start).any():
        raise AssertionError("Evaluation development rows or labels reach the holdout")
    return dev


def write_json_once(path: str | Path, payload: dict) -> None:
    """Atomically publish a JSON file once; an existing target is never replaced."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(payload, indent=2, default=str).encode("utf-8")
    temp_path = None
    try:
        fd, temp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
        temp_path = Path(temp_name)
        with os.fdopen(fd, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temp_path, target)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def write_json_atomic(path: str | Path, payload: dict) -> None:
    """Atomically replace mutable metadata for recurring production retrains."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=target.parent,
                                         prefix=f".{target.name}.", suffix=".tmp",
                                         delete=False) as stream:
            temp_path = Path(stream.name)
            json.dump(payload, stream, indent=2, default=str)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_path, target)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)

def apply_training_quarantine(
    data: pd.DataFrame,
    sessions_by_ticker: dict[str, pd.DatetimeIndex],
    quarantine: pd.DataFrame,
    feature_lookback_sessions: int,
    label_horizon_sessions: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Remove training rows contaminated by bad feature or forward-label windows."""
    excluded_mask = quarantine_exclusion_mask(
        data, sessions_by_ticker, quarantine,
        feature_lookback_sessions=feature_lookback_sessions,
        label_horizon_sessions=label_horizon_sessions,
        mode="training",
    )
    excluded = data.loc[excluded_mask, ["Date", "Ticker"]].copy()
    if not excluded.empty:
        excluded["reason"] = "feature_or_label_window_intersects_price_quarantine"
    return data.loc[~excluded_mask].copy(), excluded.reset_index(drop=True)


def run_monthly_retraining(settings_path="config/settings.yaml", mode="evaluation"):
    if mode not in {"evaluation", "post-holdout"}:
        raise ValueError("mode must be 'evaluation' or 'post-holdout'")
    holdout_dir=Path("reports/holdout")
    manifest_path=holdout_dir/"manifest.json"
    holdout_report=holdout_dir/"holdout_result.json"
    legacy_holdout_report=holdout_dir/"final_holdout.json"
    if mode == "evaluation" and (holdout_report.exists() or legacy_holdout_report.exists()):
        raise RuntimeError("Holdout evaluation is already locked; use mode='post-holdout' for production retraining")
    if mode == "post-holdout" and (not manifest_path.exists() or not holdout_report.exists()):
        raise RuntimeError("Post-holdout production retraining requires a completed, locked holdout evaluation")
    locked_manifest=json.loads(manifest_path.read_text()) if manifest_path.exists() else None
    settings=load_settings(settings_path); prices=load_price_partitions(settings["data"]["price_root"])
    if prices.empty: raise RuntimeError("No price history available for monthly training")
    threshold = float(settings["cleaning"]["suspicious_move_pct"])
    diagnostics = diagnose_price_jumps(prices, suspicious_move_pct=threshold)
    unexplained = diagnostics.loc[diagnostics["classification"].eq("truly-unexplained")].copy()
    quarantine_cfg = settings.get("quarantine", {})
    quarantine = build_quarantine_table(
        prices, unexplained,
        window_sessions=int(quarantine_cfg.get("window_sessions", 20)),
        escalation_max_windows=int(quarantine_cfg.get("escalation_max_windows", 3)),
        escalation_max_share=float(quarantine_cfg.get("escalation_max_share", 0.25)),
    )
    quarantine_report = Path("reports/data_quality")
    quarantine_report.mkdir(parents=True, exist_ok=True)
    write_quarantine_table(quarantine, quarantine_report / "price_quarantine.csv")
    if prices.empty: raise RuntimeError("No price history available for monthly training")
    if mode == "evaluation" and locked_manifest is not None:
        all_dates=pd.DatetimeIndex(pd.to_datetime(prices.Date).dropna().dt.normalize().unique()).sort_values()
        hold_end=pd.Timestamp(locked_manifest["holdout_end"]).normalize()
        horizon=int(settings["labels"]["horizon_trading_days"])
        end_pos=all_dates.searchsorted(hold_end, side="right") + horizon
        if len(all_dates) == 0 or all_dates.searchsorted(hold_end, side="right") == 0:
            raise RuntimeError("No observations exist on or before the locked holdout end")
        cutoff_date=all_dates[min(end_pos, len(all_dates)-1)]
        prices=prices.loc[pd.to_datetime(prices.Date).dt.normalize() <= cutoff_date].copy()
    nifty=prices.loc[prices.Ticker.eq("^NSEI")]
    calendar=pd.DatetimeIndex(pd.to_datetime(nifty.Date).dropna().sort_values().unique())
    cleaned,_=clean_price_data(prices,calendar,
        max_fill_days=int(settings["cleaning"]["max_forward_fill_trading_days"]),
        remove_invalid=bool(settings["cleaning"]["remove_invalid_ohlc"]))
    stocks=cleaned.loc[~cleaned.Ticker.astype(str).str.startswith("^")].copy()
    classified=classify_market_size(stocks,window=60,
        large_rank_max=int(settings["universe"]["large_cap_rank_max"]),
        mid_rank_max=int(settings["universe"]["mid_cap_rank_max"]))
    keys=["Date","Ticker"]
    stocks=stocks.merge(classified[keys+["size_rank","size_category"]],on=keys,how="left",validate="one_to_one")
    stocks,_=build_liquidity_history(stocks,settings)
    market=cleaned.loc[cleaned.Ticker.isin(settings["data"]["tickers"])]
    features=build_features(stocks,market,settings)
    labels=build_forward_labels(stocks,settings)
    data=features.merge(labels[["Date","Ticker","fwd_ret","label","exit_date"]],on=["Date","Ticker"],how="inner",validate="one_to_one")
    data["Date"]=pd.to_datetime(data.Date).dt.normalize()
    sessions_by_ticker = {
        str(ticker): pd.DatetimeIndex(
            pd.to_datetime(group["Date"]).dropna().dt.normalize().sort_values().unique()
        )
        for ticker, group in cleaned.groupby("Ticker", sort=False)
    }
    feature_lookback = max(
        [int(x) for x in settings["features"].get("moving_average_windows", [])]
        + [int(settings["features"].get("high_52w_window", 1))]
        + [int(settings["features"].get("volatility_window", 1))]
    )
    data, quarantine_exclusions = apply_training_quarantine(
        data, sessions_by_ticker, quarantine,
        feature_lookback_sessions=feature_lookback,
        label_horizon_sessions=int(settings["labels"]["horizon_trading_days"]),
    )
    quality_dir = Path("reports/data_quality")
    quality_dir.mkdir(parents=True, exist_ok=True)
    quarantine_exclusions.to_csv(
        quality_dir / f"training_quarantine_exclusions_{date.today():%Y%m%d}.csv", index=False
    )
    if data.empty:
        raise RuntimeError("Price-quality quarantine removed every fully labelled training row")
    reports=Path("reports/model"); reports.mkdir(parents=True,exist_ok=True)
    holdout_dir.mkdir(parents=True,exist_ok=True)
    if mode == "post-holdout":
        if not manifest_path.exists() or not holdout_report.exists():
            raise RuntimeError("Post-holdout production retraining requires a completed, locked holdout evaluation")
        manifest=json.loads(manifest_path.read_text())
        hold_end=pd.Timestamp(manifest["holdout_end"])
        production_data=data.loc[data.exit_date <= data.Date.max()].copy()
        if production_data.empty:
            raise RuntimeError("No fully matured observations available for post-holdout production retraining")
        production_folds=make_walk_forward_splits(production_data,settings)
        production_tuning=tune_lightgbm(production_data,production_folds,settings)
        feature_cols=list(settings["features"]["model_feature_columns"])
        production_oos=[]
        for fold in production_folds:
            tr=production_data.loc[production_data.Date.isin(fold["train_dates"])]
            va=production_data.loc[production_data.Date.isin(fold["validation_dates"])]
            if tr.label.nunique()<2 or va.empty: continue
            fold_model=train_lightgbm(tr,settings,production_tuning["best_params"])
            part=va[["Date","Ticker","label"]].copy()
            part["raw_probability"]=fold_model.predict_proba(va[feature_cols])[:,1]
            production_oos.append(part)
        if not production_oos:
            raise RuntimeError("No post-holdout out-of-fold predictions available for calibration")
        production_oos=pd.concat(production_oos,ignore_index=True)
        production_calibrator=fit_probability_calibrator(production_oos.label.astype(int),
            production_oos.raw_probability,method=settings["model"]["calibration"])
        production_model=train_lightgbm(production_data,settings,production_tuning["best_params"])
        production_dir=Path("models/production"); production_dir.mkdir(parents=True,exist_ok=True)
        joblib.dump(production_model,production_dir/"post_holdout.joblib")
        joblib.dump(production_calibrator,production_dir/"post_holdout_calibrator.joblib")
        production_metadata={"status":"post-holdout","trained_through":production_data.Date.max().date().isoformat(),
            "holdout_end":hold_end.date().isoformat(),"credibility":"live paper trading only",
            "holdout_used_for_tuning_or_training":False}
        write_json_atomic(production_dir/"post_holdout_metadata.json",production_metadata)
        return {"status":"post-holdout","model_path":str(production_dir/"post_holdout.joblib"),
            "credibility":"live paper trading only"}
    if manifest_path.exists():
        manifest=locked_manifest or json.loads(manifest_path.read_text())
        hold_start=pd.Timestamp(manifest["holdout_start"]).normalize()
        hold_end=pd.Timestamp(manifest["holdout_end"]).normalize()
        embargo_start=pd.Timestamp(manifest["embargo_start"]).normalize()
        data=data.loc[data.Date <= hold_end].copy()
        dev=select_evaluation_development(data, manifest)
        holdout=data.loc[data.Date.between(hold_start,hold_end)].copy()
        if (dev.Date >= hold_start).any() or (dev.exit_date >= hold_start).any():
            raise AssertionError("Manifest evaluation development crossed the holdout boundary")
        if (holdout.Date > hold_end).any():
            raise AssertionError("Manifest evaluation included dates after holdout end")
    else:
        split=split_final_holdout(data,settings)
        hold_start=pd.Timestamp(split["holdout_start"]); hold_end=pd.Timestamp(split["holdout_dates"][-1])
        embargo_start=pd.Timestamp(split["embargo_dates"][0])
        manifest={"holdout_start":hold_start.date().isoformat(),"holdout_end":hold_end.date().isoformat(),
            "embargo_start":embargo_start.date().isoformat(),"holdout_years":int(split["holdout_years"]),
            "locked":True,"evaluated_once":False}
        write_json_once(manifest_path, manifest)
        dev=select_evaluation_development(data, manifest)
        holdout=data.loc[data.Date.isin(split["holdout_dates"])].copy()
    if dev.empty: raise RuntimeError("No development rows remain after reserving the final holdout")
    folds=make_walk_forward_splits(dev,settings)
    tuning=tune_lightgbm(dev,folds,settings)
    features_list=list(settings["features"]["model_feature_columns"])
    oos=[]; baseline_oos=[]
    for fold in folds:
        tr=dev.loc[dev.Date.isin(fold["train_dates"])]
        va=dev.loc[dev.Date.isin(fold["validation_dates"])]
        if tr.label.nunique()<2 or va.empty: continue
        model=train_lightgbm(tr,settings,tuning["best_params"])
        raw=model.predict_proba(va[features_list])[:,1]
        part=va[["Date","Ticker","label","fwd_ret"]].copy()
        part["raw_probability"]=raw; oos.append(part)
        baseline_oos.append(build_baseline_predictions(tr,va,settings))
    if not oos: raise RuntimeError("No out-of-fold predictions available for calibration")
    oos_frame=pd.concat(oos,ignore_index=True)
    calibrator=fit_probability_calibrator(oos_frame.label.astype(int),oos_frame.raw_probability,
        method=settings["model"]["calibration"])
    challenger=train_lightgbm(dev,settings,tuning["best_params"])
    calibrated_oos=apply_probability_calibrator(calibrator,oos_frame.raw_probability)
    oos_metrics=evaluate_rankings(pd.DataFrame({"Date":oos_frame.Date,"Ticker":oos_frame.Ticker,
        "score":calibrated_oos,"probability":calibrated_oos,"label":oos_frame.label,"fwd_ret":oos_frame.fwd_ret}),
        int(settings["selection"]["top_n"]))
    baseline_precision=None
    if baseline_oos:
        base=pd.concat(baseline_oos,ignore_index=True)
        log=base.loc[base.baseline.eq("logistic_regression")]
        if not log.empty:
            baseline_precision=evaluate_rankings(log.rename(columns={"score":"score"}),int(settings["selection"]["top_n"]))["precision_at_n"]
    champion_path=Path("models/champion.joblib"); champion_cal_path=Path("models/champion_calibrator.joblib")
    metadata_path=Path("models/champion_metadata.json"); champion_exists=champion_path.exists()
    promoted=False; comparison={"status":"initial_candidate" if not champion_exists else "insufficient_forward_comparison","fold_wins":0}
    if not champion_exists:
        promoted=bool(tuning["promotion_eligible"])
    else:
        metadata=json.loads(metadata_path.read_text()) if metadata_path.exists() else {}
        trained_through=pd.Timestamp(metadata.get("trained_through","1900-01-01"))
        champion=joblib.load(champion_path)
        champion_wins=0; compared=0
        for fold in folds:
            va=dev.loc[dev.Date.isin(fold["validation_dates"]) & (dev.Date>trained_through)]
            tr=dev.loc[dev.Date.isin(fold["train_dates"])]
            if va.Date.nunique()<10 or tr.label.nunique()<2: continue
            challenger_fold=train_lightgbm(tr,settings,tuning["best_params"])
            cp=challenger_fold.predict_proba(va[features_list])[:,1]
            hp=champion.predict_proba(va[features_list])[:,1]
            cm=evaluate_rankings(pd.DataFrame({"Date":va.Date,"Ticker":va.Ticker,"score":cp,
                "probability":cp,"label":va.label,"fwd_ret":va.fwd_ret}),int(settings["selection"]["top_n"]))
            hm=evaluate_rankings(pd.DataFrame({"Date":va.Date,"Ticker":va.Ticker,"score":hp,
                "probability":hp,"label":va.label,"fwd_ret":va.fwd_ret}),int(settings["selection"]["top_n"]))
            compared+=1; champion_wins+=int(challenger_fold_wins(cm,hm))
        promoted=bool(tuning["promotion_eligible"] and champion_wins>=2)
        comparison={"status":"compared" if compared else "no_new_forward_folds",
            "folds_compared":compared,"fold_wins":champion_wins}
    model_dir=Path("models"); model_dir.mkdir(exist_ok=True)
    if promoted:
        if champion_exists: joblib.dump(joblib.load(champion_path),model_dir/"previous_champion.joblib")
        joblib.dump(challenger,champion_path); joblib.dump(calibrator,champion_cal_path)
        trained_through=pd.Timestamp(dev.Date.max()).date().isoformat()
        metadata={"trained_through":trained_through,"baseline_precision_at_5":baseline_precision,
            "walk_forward_precision_at_5":oos_metrics["precision_at_n"],"promoted_at":date.today().isoformat(),
            "promotion_reason":comparison,"holdout_manifest":str(manifest_path)}
        metadata_path.write_text(json.dumps(metadata,indent=2))
    else:
        joblib.dump(challenger,model_dir/"challenger.joblib")
        joblib.dump(calibrator,model_dir/"challenger_calibrator.joblib")
    if not holdout_report.exists() and champion_path.exists() and not holdout.empty:
        active=joblib.load(champion_path); active_cal=joblib.load(champion_cal_path) if champion_cal_path.exists() else calibrator
        raw=active.predict_proba(holdout[features_list])[:,1]
        probs=apply_probability_calibrator(active_cal,raw)
        model_metrics=evaluate_rankings(pd.DataFrame({"Date":holdout.Date,"Ticker":holdout.Ticker,
            "score":probs,"probability":probs,"label":holdout.label,"fwd_ret":holdout.fwd_ret,
            "size_category":holdout.get("size_category")}),int(settings["selection"]["top_n"]))
        baseline_predictions=build_baseline_predictions(dev,holdout,settings)
        baseline_metrics={}
        for name,group in baseline_predictions.groupby("baseline"):
            baseline_metrics[name]=evaluate_rankings(group,int(settings["selection"]["top_n"]))
        report={"holdout_start":hold_start.date().isoformat(),"holdout_end":hold_end.date().isoformat(),
            "evaluated_once":True,"model":model_metrics,"baselines":baseline_metrics,
            "model_excess_precision_vs_baselines":{name:model_metrics["precision_at_n"]-m["precision_at_n"]
                for name,m in baseline_metrics.items()},
            "calibration":calibration_report(holdout.label.astype(int),probs)}
        write_json_once(holdout_report, report)

    summary={"status":"promoted" if promoted else "challenger_shadow_only",
        "promotion_eligible":bool(tuning["promotion_eligible"]),"comparison":comparison,
        "walk_forward":oos_metrics,"holdout_evaluated":holdout_report.exists(),
        "tuning_trials":len(tuning["trials"])}
    (reports/f"monthly_{date.today():%Y%m%d}.json").write_text(json.dumps(summary,indent=2,default=str))
    return summary
