import pandas as pd

from quantedge.data.download_daily_prices import download_ticker_history


def test_download_persists_raw_and_adjustment_factor(tmp_path):
    history = pd.DataFrame({
        "Open": [100.0], "High": [105.0], "Low": [99.0], "Close": [102.0],
        "Adj Close": [101.0], "Volume": [1000], "Dividends": [0.0], "Stock Splits": [0.0],
    }, index=pd.DatetimeIndex(["2024-01-02"], name="Date"))

    result = download_ticker_history(
        "ABC.NS", tmp_path, "2005-01-01", end="2024-01-03", retries=1,
        pause_seconds=0, history_fetcher=lambda **kwargs: history,
    )
    assert result["status"] == "updated", result.get("error", result)
    path = next(tmp_path.rglob("part.parquet"))
    saved = pd.read_parquet(path)
    assert saved.iloc[0]["Close"] == 102.0
    assert round(saved.iloc[0]["Adjustment Factor"], 6) == round(101 / 102, 6)


def test_incremental_download_is_idempotent(tmp_path):
    history = pd.DataFrame({
        "Open": [10.0], "High": [11.0], "Low": [9.0], "Close": [10.0],
        "Adj Close": [10.0], "Volume": [100], "Dividends": [0.0], "Stock Splits": [0.0],
    }, index=pd.DatetimeIndex(["2024-01-02"], name="Date"))
    fetch = lambda **kwargs: history
    download_ticker_history("ABC.NS", tmp_path, "2005-01-01", end="2024-01-03",
                            retries=1, pause_seconds=0, history_fetcher=fetch)
    download_ticker_history("ABC.NS", tmp_path, "2005-01-01", end="2024-01-03",
                            retries=1, pause_seconds=0, history_fetcher=fetch)
    loaded = pd.concat([pd.read_parquet(p) for p in tmp_path.rglob("part.parquet")])
    assert len(loaded.drop_duplicates(["Ticker", "Date"])) == 1


def test_timezone_aware_daily_index_preserves_exchange_local_session_date(tmp_path):
    history = pd.DataFrame({
        "Open": [10.0], "High": [11.0], "Low": [9.0], "Close": [10.0],
        "Adj Close": [10.0], "Volume": [100], "Dividends": [0.0], "Stock Splits": [0.0],
    }, index=pd.DatetimeIndex(["2024-01-02 00:00:00"], tz="Asia/Kolkata", name="Date"))

    result = download_ticker_history(
        "ABC.NS", tmp_path, "2005-01-01", end="2024-01-03", retries=1,
        pause_seconds=0, history_fetcher=lambda **kwargs: history,
    )
    assert result["status"] == "updated", result.get("error", result)
    saved = pd.read_parquet(next(tmp_path.rglob("part.parquet")))
    assert saved.iloc[0]["Date"] == pd.Timestamp("2024-01-02")


def test_full_refresh_replaces_stale_months_instead_of_merging(tmp_path):
    stale = pd.DataFrame({
        "Date": [pd.Timestamp("2020-01-02")], "Ticker": ["ABC.NS"],
        "Close": [999.0], "Open": [999.0], "High": [999.0], "Low": [999.0],
        "Adj Close": [999.0], "Volume": [100], "Dividends": [0.0],
        "Stock Splits": [0.0], "Adjustment Factor": [1.0],
    })
    stale_path = tmp_path / "symbol=ABC_NS" / "year=2020" / "month=01" / "part.parquet"
    stale_path.parent.mkdir(parents=True)
    stale.to_parquet(stale_path, index=False)
    fresh = pd.DataFrame({
        "Open": [10.0], "High": [11.0], "Low": [9.0], "Close": [10.0],
        "Adj Close": [10.0], "Volume": [100], "Dividends": [0.0], "Stock Splits": [0.0],
    }, index=pd.DatetimeIndex(["2024-01-02"], name="Date"))
    result = download_ticker_history(
        "ABC.NS", tmp_path, "2005-01-01", end="2024-01-03", retries=1,
        pause_seconds=0, full_refresh=True,
        history_fetcher=lambda **kwargs: fresh,
    )
    assert result["status"] == "updated", result
    partitions = list((tmp_path / "symbol=ABC_NS").rglob("part.parquet"))
    assert len(partitions) == 1
    saved = pd.read_parquet(partitions[0])
    assert saved.iloc[0]["Date"] == pd.Timestamp("2024-01-02")
    assert saved.iloc[0]["Close"] == 10.0
