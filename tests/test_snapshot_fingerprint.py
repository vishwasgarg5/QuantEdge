import pandas as pd
import pytest

from quantedge.data.snapshot_fingerprint import snapshot_fingerprint, assert_same_snapshot


def test_fingerprint_records_required_snapshot_identity():
    frame = pd.DataFrame({"Date": ["2024-01-02", "2024-01-03"],
                          "Ticker": ["A", "B"]})
    result = snapshot_fingerprint(frame, ["data/prices/b.parquet", "data/prices/a.parquet"])
    assert result["ticker_count"] == 2
    assert result["row_count"] == 2
    assert result["max_date"] == "2024-01-03"
    assert len(result["partition_list_sha256"]) == 64


def test_partition_order_does_not_change_fingerprint():
    frame = pd.DataFrame({"Date": ["2024-01-02"], "Ticker": ["A"]})
    a = snapshot_fingerprint(frame, ["b.parquet", "a.parquet"])
    b = snapshot_fingerprint(frame, ["a.parquet", "b.parquet"])
    assert a == b


def test_before_after_comparison_rejects_changed_snapshot():
    frame = pd.DataFrame({"Date": ["2024-01-02"], "Ticker": ["A"]})
    before = snapshot_fingerprint(frame, ["a.parquet"])
    after = snapshot_fingerprint(frame, ["b.parquet"])
    with pytest.raises(ValueError, match="snapshots differ"):
        assert_same_snapshot(before, after)
