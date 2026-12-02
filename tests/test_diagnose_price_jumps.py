import pandas as pd

from quantedge.data.diagnose_price_jumps import diagnose_price_jumps


def _prices(close, splits=None, dividends=None, downloaded=None):
    dates = pd.bdate_range("2024-01-01", periods=len(close))
    return pd.DataFrame({
        "Date": dates, "Ticker": ["ABC.NS"] * len(close), "Close": close,
        "Stock Splits": splits or [0.0] * len(close),
        "Dividends": dividends or [0.0] * len(close),
        "downloaded_at_utc": downloaded or ["2026-12-01T00:00:00+00:00"] * len(close),
    })


def test_split_sized_jump_is_only_a_candidate_before_refetch():
    row = diagnose_price_jumps(_prices([100.0, 500.0], splits=[0.0, 5.0])).iloc[0]
    assert row["legacy_classification"] == "split-sized-jump-needs-refresh"
    assert row["nearest_split_ratio"] == 5.0


def test_dividend_size_can_be_identified_in_legacy_baseline():
    row = diagnose_price_jumps(_prices([100.0, 90.0], dividends=[0.0, 10.0]), suspicious_move_pct=5).iloc[0]
    assert row["legacy_classification"] == "dividend-explained"


def test_unexplained_jump_has_no_corporate_action_evidence():
    row = diagnose_price_jumps(_prices([100.0, 160.0])).iloc[0]
    assert row["legacy_classification"] == "truly-unexplained"
    assert pd.isna(row["nearest_split_date"])
    assert pd.isna(row["nearest_dividend_date"])
