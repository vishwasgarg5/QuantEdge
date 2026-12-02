import pandas as pd

from quantedge.data.diagnose_price_jumps import diagnose_price_jumps


def _prices(close, splits=None, dividends=None, downloaded=None):
    dates = pd.bdate_range("2024-01-01", periods=len(close))
    return pd.DataFrame({
        "Date": dates,
        "Ticker": ["ABC.NS"] * len(close),
        "Close": close,
        "Stock Splits": splits or [0.0] * len(close),
        "Dividends": dividends or [0.0] * len(close),
        "downloaded_at_utc": downloaded or ["2026-12-01T00:00:00+00:00"] * len(close),
    })


def test_split_sized_jump_with_same_row_fetch_timestamp_still_needs_refresh():
    prices = _prices([100.0, 500.0], splits=[0.0, 5.0])
    result = diagnose_price_jumps(prices)
    assert len(result) == 1
    row = result.iloc[0]
    assert row["classification"] == "split-sized-jump-needs-refresh"
    assert row["nearest_split_ratio"] == 5.0
    assert row["row_fetch_timestamp_status"] == "same_row_fetch_timestamp"


def test_split_sized_jump_with_different_row_fetch_timestamps_is_not_proven_partition_corruption():
    prices = _prices(
        [100.0, 500.0], splits=[0.0, 5.0],
        downloaded=["2026-11-01T00:00:00+00:00", "2026-12-01T00:00:00+00:00"],
    )
    row = diagnose_price_jumps(prices).iloc[0]
    assert row["classification"] == "split-sized-jump-needs-refresh"
    assert row["row_fetch_timestamp_status"] == "different_row_fetch_timestamps"
    assert row["partition_path"].endswith("/part.parquet")


def test_split_sized_jump_without_legacy_row_provenance_still_needs_refresh():
    prices = _prices([100.0, 500.0], splits=[0.0, 5.0])
    prices["downloaded_at_utc"] = pd.NA
    row = diagnose_price_jumps(prices).iloc[0]
    assert row["classification"] == "split-sized-jump-needs-refresh"
    assert row["row_fetch_timestamp_status"] == "legacy_row_fetch_timestamp_unavailable"


def test_dividend_sized_drop_is_classified_separately():
    prices = _prices([100.0, 90.0], dividends=[0.0, 10.0])
    result = diagnose_price_jumps(prices, suspicious_move_pct=5.0)
    assert result.iloc[0]["classification"] == "dividend-explained"
    assert result.iloc[0]["nearest_dividend_amount"] == 10.0


def test_unexplained_jump_has_no_nearby_action():
    prices = _prices([100.0, 160.0])
    result = diagnose_price_jumps(prices)
    assert result.iloc[0]["classification"] == "truly-unexplained"
    assert pd.isna(result.iloc[0]["nearest_action_date"])


def test_diagnostic_reports_partition_path_and_row_fetch_timestamps():
    prices = _prices(
        [100.0, 160.0],
        downloaded=["2026-11-01T00:00:00+00:00", "2026-12-01T00:00:00+00:00"],
    )
    row = diagnose_price_jumps(prices).iloc[0]
    assert row["partition_path"] == "symbol=ABC_NS/year=2024/month=01/part.parquet"
    assert row["previous_row_downloaded_at_utc"] == "2026-11-01T00:00:00+00:00"
    assert row["current_row_downloaded_at_utc"] == "2026-12-01T00:00:00+00:00"
    assert row["row_fetch_timestamp_status"] == "different_row_fetch_timestamps"
