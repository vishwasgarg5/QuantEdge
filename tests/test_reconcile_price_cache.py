import pandas as pd

from quantedge.data.reconcile_price_cache import reconcile_price_jumps


def _cached(close, splits=None, dividends=None):
    dates = pd.bdate_range("2024-01-01", periods=len(close))
    return pd.DataFrame({
        "Date": dates, "Ticker": ["ABC.NS"] * len(close), "Close": close,
        "Stock Splits": splits or [0.0] * len(close),
        "Dividends": dividends or [0.0] * len(close),
    })


def _fresh(cached, close, splits=None, dividends=None):
    return pd.DataFrame({
        "Date": cached["Date"], "Ticker": cached["Ticker"], "Close": close,
        "Stock Splits": splits or [0.0] * len(close),
        "Dividends": dividends or [0.0] * len(close),
    })


def test_refreshed_split_ratio_explains_jump():
    cached = _cached([100.0, 500.0], splits=[0.0, 5.0])
    fresh = _fresh(cached, [100.0, 500.0], splits=[0.0, 5.0])
    result = reconcile_price_jumps(cached, {"ABC.NS": fresh})
    assert result.iloc[0]["classification"] == "split-explained"
    assert "split ratio" in result.iloc[0]["evidence"]


def test_refreshed_dividend_ratio_explains_drop():
    cached = _cached([100.0, 90.0], dividends=[0.0, 10.0])
    fresh = _fresh(cached, [100.0, 90.0], dividends=[0.0, 10.0])
    result = reconcile_price_jumps(cached, {"ABC.NS": fresh}, suspicious_move_pct=5)
    assert result.iloc[0]["classification"] == "dividend-explained"


def test_refreshed_values_prove_stale_partition_mismatch():
    cached = _cached([100.0, 160.0])
    fresh = _fresh(cached, [100.0, 101.0])
    result = reconcile_price_jumps(cached, {"ABC.NS": fresh})
    assert result.iloc[0]["classification"] == "stale-partition-mismatch"
    assert "differ from cached" in result.iloc[0]["evidence"]


def test_refreshed_history_reproduces_unexplained_jump():
    cached = _cached([100.0, 160.0])
    fresh = _fresh(cached, [100.0, 160.0])
    result = reconcile_price_jumps(cached, {"ABC.NS": fresh})
    assert result.iloc[0]["classification"] == "unexplained"


def test_failed_refetch_is_always_unexplained_even_if_cache_has_dividend():
    cached = _cached([100.0, 90.0], dividends=[0.0, 10.0])
    result = reconcile_price_jumps(
        cached, {}, failed_refetches={"ABC.NS": "HTTP 429 rate limited"}, suspicious_move_pct=5
    )
    assert result.iloc[0]["classification"] == "unexplained"
    assert result.iloc[0]["refetch_status"] == "failed"
    assert "HTTP 429" in result.iloc[0]["evidence"]


def test_missing_refreshed_dates_are_unexplained_not_stale():
    cached = _cached([100.0, 160.0])
    fresh = _fresh(cached.iloc[:1], [100.0])
    result = reconcile_price_jumps(cached, {"ABC.NS": fresh})
    assert result.iloc[0]["classification"] == "unexplained"
    assert result.iloc[0]["refetch_status"] == "incomplete"


def test_before_count_treats_unverified_split_candidate_as_unexplained():
    cached = _cached([100.0, 500.0], splits=[0.0, 5.0])
    fresh = _fresh(cached, [100.0, 500.0], splits=[0.0, 5.0])
    result = reconcile_price_jumps(cached, {"ABC.NS": fresh})
    assert result.iloc[0]["before_classification"] == "unexplained"



def test_run_reconciliation_uses_one_unchanged_content_fingerprinted_cache(tmp_path):
    from quantedge.data.reconcile_price_cache import run_price_cache_reconciliation

    dates = pd.bdate_range("2024-01-01", periods=2)
    cached = pd.DataFrame({
        "Date": dates,
        "Ticker": ["ABC.NS", "ABC.NS"],
        "Close": [100.0, 500.0],
        "Stock Splits": [0.0, 5.0],
        "Dividends": [0.0, 0.0],
    })
    partition = tmp_path / "symbol=ABC_NS" / "year=2024" / "month=01" / "part.parquet"
    partition.parent.mkdir(parents=True)
    cached.to_parquet(partition, index=False)
    original_bytes = partition.read_bytes()
    calls = []

    def fetcher(ticker, start, end):
        calls.append((ticker, start, end))
        return cached.copy()

    rows, summary = run_price_cache_reconciliation(tmp_path, history_fetcher=fetcher)
    assert len(calls) == 1
    assert rows.iloc[0]["classification"] == "split-explained"
    assert summary["same_fingerprinted_cache_verified"] is True
    assert summary["cache_fingerprint_before"]["partition_content_sha256"] == (
        summary["cache_fingerprint_after"]["partition_content_sha256"]
    )
    assert partition.read_bytes() == original_bytes
    assert summary["before_unexplained_count"] == 1
    assert summary["after_unexplained_count"] == 0
