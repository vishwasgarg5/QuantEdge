import pandas as pd
from quantedge.paper.monitor_live_drift import monitor_live_drift

def test_drift_flags_precision_below_baseline_and_calibration_gap():
    ledger=pd.DataFrame({"status":["matured"]*12,"hit":[0]*12,"probability":[.8]*12})
    settings={"trading":{"drift_lookback_picks":10},"model":{"max_calibration_gap":.05}}
    result=monitor_live_drift(ledger,.5,settings)
    assert result["matured_picks"]==10 and result["drift_detected"]
    assert "rolling_precision_below_baseline" in result["reason"]
