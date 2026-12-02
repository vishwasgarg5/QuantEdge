import json
import pandas as pd

from quantedge.data.build_data_quality_report import build_data_quality_report


def test_quality_report_records_zero_volume_and_stale_symbols(tmp_path):
    frame = pd.DataFrame({
        "Date": pd.to_datetime(["2024-01-01", "2024-01-02"]),
        "Ticker": ["ABC.NS", "ABC.NS"], "Close": [10.0, 16.0],
        "Volume": [100, 0], "Dividends": [0, 0], "Stock Splits": [0, 0],
    })
    output = tmp_path / "quality.json"
    report = build_data_quality_report(frame, output, as_of=pd.Timestamp("2024-01-20").date())
    saved = json.loads(output.read_text())
    assert report["zero_volume_days"] == 1
    assert len(report["large_moves_over_40pct"]) == 1
    assert saved["stale_tickers"][0]["ticker"] == "ABC.NS"
