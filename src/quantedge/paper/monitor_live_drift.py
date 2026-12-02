"""Compare rolling matured paper picks with baseline precision and calibration."""
from __future__ import annotations
import pandas as pd
from quantedge.models.calibrate_probabilities import calibration_report

def monitor_live_drift(ledger: pd.DataFrame, baseline_precision_at_5: float, settings: dict) -> dict:
    """Flag live degradation when rolling precision falls below baseline or ECE breaches config."""
    lookback=int(settings["trading"]["drift_lookback_picks"])
    matured=ledger.loc[ledger["status"].eq("matured")].dropna(subset=["hit","probability"])
    recent=matured.tail(lookback)
    if recent.empty:
        return {"matured_picks":0,"live_precision_at_5":None,
            "baseline_precision_at_5":float(baseline_precision_at_5),"calibration_gap":None,
            "drift_detected":False,"reason":"insufficient_matured_paper_trades"}
    live=float(recent["hit"].astype(float).mean())
    report=calibration_report(recent["hit"].astype(int),recent["probability"].astype(float),n_bins=5)
    gap=float(report["expected_calibration_error"])
    below=live<float(baseline_precision_at_5)
    miscalibrated=gap>float(settings["model"]["max_calibration_gap"])
    reasons=[]
    if below: reasons.append("rolling_precision_below_baseline")
    if miscalibrated: reasons.append("calibration_gap_above_limit")
    return {"matured_picks":int(len(recent)),"live_precision_at_5":live,
        "baseline_precision_at_5":float(baseline_precision_at_5),"calibration_gap":gap,
        "max_calibration_gap":float(settings["model"]["max_calibration_gap"]),
        "drift_detected":bool(below or miscalibrated),
        "reason":";".join(reasons) if reasons else "within_limits"}
