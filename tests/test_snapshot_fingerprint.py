import pandas as pd
import pytest

from quantedge.data.snapshot_fingerprint import snapshot_fingerprint, assert_same_snapshot


def test_fingerprint_records_content_and_snapshot_identity(tmp_path):
    frame = pd.DataFrame({"Date": ["2024-01-02", "2024-01-03"], "Ticker": ["A", "B"]})
    first = tmp_path / "a.parquet"
    second = tmp_path / "b.parquet"
    first.write_bytes(b"partition-a")
    second.write_bytes(b"partition-b")
    result = snapshot_fingerprint(frame, [second, first])
    assert result["ticker_count"] == 2
    assert result["row_count"] == 2
    assert result["max_date"] == "2024-01-03"
    assert result["partition_count"] == 2
    assert len(result["partition_list_sha256"]) == 64
    assert len(result["partition_content_sha256"]) == 64
    assert result["partitions"][0]["path"].endswith("a.parquet")


def test_partition_order_does_not_change_fingerprint(tmp_path):
    frame = pd.DataFrame({"Date": ["2024-01-02"], "Ticker": ["A"]})
    a, b = tmp_path / "a.parquet", tmp_path / "b.parquet"
    a.write_bytes(b"a")
    b.write_bytes(b"b")
    assert snapshot_fingerprint(frame, [b, a]) == snapshot_fingerprint(frame, [a, b])


def test_before_after_comparison_rejects_changed_path_or_content(tmp_path):
    frame = pd.DataFrame({"Date": ["2024-01-02"], "Ticker": ["A"]})
    path = tmp_path / "a.parquet"
    path.write_bytes(b"before")
    before = snapshot_fingerprint(frame, [path])
    path.write_bytes(b"after")
    after = snapshot_fingerprint(frame, [path])
    with pytest.raises(ValueError, match="snapshots differ"):
        assert_same_snapshot(before, after)


def test_fingerprint_refuses_missing_partition(tmp_path):
    frame = pd.DataFrame({"Date": ["2024-01-02"], "Ticker": ["A"]})
    with pytest.raises(FileNotFoundError):
        snapshot_fingerprint(frame, [tmp_path / "missing.parquet"])
