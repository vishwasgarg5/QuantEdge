import pandas as pd

from quantedge.pipeline.run_monthly_retraining import apply_training_quarantine


def test_monthly_training_removes_feature_and_label_contaminated_rows_only():
    dates = pd.bdate_range("2024-01-01", periods=80)
    data = pd.DataFrame({
        "Date": [dates[28], dates[29], dates[43], dates[50]],
        "Ticker": ["ABC.NS"] * 4,
        "label": [0, 1, 0, 1],
    })
    sessions = {"ABC.NS": pd.DatetimeIndex(dates)}
    quarantine = pd.DataFrame({
        "ticker": ["ABC.NS"],
        "start_date": [dates[40]],
        "end_date": [dates[40]],
        "reason": ["unexplained_price_jump"],
        "jump_ratio": [0.48],
    })

    retained, excluded = apply_training_quarantine(
        data, sessions, quarantine,
        feature_lookback_sessions=5,
        label_horizon_sessions=10,
    )

    assert retained["Date"].tolist() == [dates[28], dates[50]]
    assert excluded["Date"].tolist() == [dates[29], dates[43]]
    assert excluded["reason"].eq(
        "feature_or_label_window_intersects_price_quarantine"
    ).all()
