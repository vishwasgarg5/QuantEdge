import pandas as pd
from quantedge.validation.evaluate_rankings import evaluate_rankings

def test_metrics_select_top_n_per_day_and_report_base_rate():
    df=pd.DataFrame([
        {"Date":"2025-01-01","Ticker":"A","score":.9,"label":1,"fwd_ret":.08,"probability":.8},
        {"Date":"2025-01-01","Ticker":"B","score":.8,"label":0,"fwd_ret":-.06,"probability":.2},
        {"Date":"2025-01-01","Ticker":"C","score":.1,"label":0,"fwd_ret":-.01,"probability":.1},
        {"Date":"2025-01-02","Ticker":"A","score":.9,"label":0,"fwd_ret":-.07,"probability":.3},
        {"Date":"2025-01-02","Ticker":"B","score":.8,"label":1,"fwd_ret":.07,"probability":.7}])
    m=evaluate_rankings(df,top_n=1)
    assert m["precision_at_n"]==.5 and m["base_rate"]==.4
    assert m["picks"]==2 and m["share_picks_losing_more_than_5pct"]==.5
    assert "brier_score" in m and "roc_auc" in m
