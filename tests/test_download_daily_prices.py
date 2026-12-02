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
    assert pd.notna(saved.iloc[0]["downloaded_at_utc"])
    assert not bool(saved.iloc[0]["full_refresh"])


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


def test_timezone_aware_daily_index_keeps_exchange_local_date_and_fetch_provenance(tmp_path):
    history = pd.DataFrame({
        "Open": [10.0], "High": [11.0], "Low": [9.0], "Close": [10.0],
        "Adj Close": [9.5], "Volume": [100], "Dividends": [0.0], "Stock Splits": [0.0],
    }, index=pd.DatetimeIndex(["2024-01-02 00:00"], tz="Asia/Kolkata", name="Date"))

    result = download_ticker_history(
        "ABC.NS", tmp_path, "2024-01-01", end="2024-01-03", retries=1,
        pause_seconds=0, full_refresh=True, history_fetcher=lambda **kwargs: history,
    )
    saved = pd.read_parquet(next(tmp_path.rglob("part.parquet")))
    assert result["status"] == "updated"
    assert saved.iloc[0]["Date"] == pd.Timestamp("2024-01-02")
    assert saved.iloc[0]["downloaded_at_utc"] == result["downloaded_at_utc"]
    assert bool(saved.iloc[0]["full_refresh"])
