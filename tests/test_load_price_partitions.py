import pandas as pd
import pytest

from quantedge.data.load_price_partitions import load_price_partitions


def test_loader_skips_corrupt_partition_and_keeps_valid(tmp_path):
    good = tmp_path / "year=2024" / "month=01" / "part.parquet"
    bad = tmp_path / "year=2024" / "month=02" / "part.parquet"
    good.parent.mkdir(parents=True)
    bad.parent.mkdir(parents=True)
    pd.DataFrame({"Date": [pd.Timestamp("2024-01-02")], "Ticker": ["ABC.NS"],
                  "Close": [10.0]}).to_parquet(good)
    bad.write_bytes(b"not parquet")
    with pytest.warns(RuntimeWarning, match="Skipping unreadable"):
        result = load_price_partitions(tmp_path)
    assert len(result) == 1
    assert result.iloc[0]["Ticker"] == "ABC.NS"


def test_empty_partition_tree_returns_empty_frame(tmp_path):
    assert load_price_partitions(tmp_path).empty
