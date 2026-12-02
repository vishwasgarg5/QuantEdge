import pandas as pd

from quantedge.data.audit_price_quality import audit_price_quality


def test_extreme_move_reconciles_split_and_flags_unexplained_jump():
    dates = pd.bdate_range("2024-01-01", periods=4)
    prices = pd.DataFrame({
        "Date": dates,
        "Ticker": ["SPLIT.NS"] * 4,
        "Close": [100, 50, 51, 100],
        "Stock Splits": [0, 2, 0, 0],
        "Dividends": [0, 0, 0, 0],
    })
    audited, summary = audit_price_quality(prices)
    assert not audited.loc[1, "price_quality_flag"]
    assert audited.loc[1, "corporate_action_match"]
    assert audited.loc[3, "price_quality_flag"]
    assert summary["quarantined_tickers"] == ["SPLIT.NS"]


def test_corporate_action_must_explain_the_size_of_the_move():
    dates = pd.bdate_range("2024-03-01", periods=3)
    prices = pd.DataFrame({
        "Date": dates,
        "Ticker": ["BAD_SPLIT.NS"] * 3,
        "Close": [100, 20, 21],
        "Stock Splits": [0, 2, 0],
        "Dividends": [0, 0, 0],
    })
    audited, summary = audit_price_quality(prices)
    assert audited.loc[1, "price_quality_flag"]
    assert not audited.loc[1, "corporate_action_match"]
    assert audited.loc[1, "price_quality_reason"] == "corporate_action_does_not_explain_move"
    assert summary["quarantined_tickers"] == ["BAD_SPLIT.NS"]


def test_dividend_reconciliation_uses_dividend_amount_not_presence():
    dates = pd.bdate_range("2024-04-01", periods=3)
    prices = pd.DataFrame({
        "Date": dates,
        "Ticker": ["DIVIDEND.NS"] * 3,
        "Close": [100, 90, 91],
        "Stock Splits": [0, 0, 0],
        "Dividends": [0, 10, 0],
    })
    audited, summary = audit_price_quality(prices, suspicious_move_pct=5.0)
    assert not audited.loc[1, "price_quality_flag"]
    assert audited.loc[1, "corporate_action_match"]
    assert summary["quarantined_tickers"] == []


def test_small_dividend_does_not_explain_large_price_gap():
    dates = pd.bdate_range("2024-05-01", periods=3)
    prices = pd.DataFrame({
        "Date": dates,
        "Ticker": ["BAD_DIVIDEND.NS"] * 3,
        "Close": [100, 50, 51],
        "Stock Splits": [0, 0, 0],
        "Dividends": [0, 1, 0],
    })
    audited, summary = audit_price_quality(prices)
    assert audited.loc[1, "price_quality_flag"]
    assert audited.loc[1, "price_quality_reason"] == "corporate_action_does_not_explain_move"
    assert summary["quarantined_tickers"] == ["BAD_DIVIDEND.NS"]


def test_audit_without_corporate_action_columns_still_returns_flagged_rows():
    dates = pd.bdate_range("2024-02-01", periods=3)
    prices = pd.DataFrame({
        "Date": dates, "Ticker": ["BAD.NS"] * 3, "Close": [100, 170, 171]
    })
    audited, summary = audit_price_quality(prices)
    assert audited.loc[1, "price_quality_flag"]
    assert summary["quarantined_tickers"] == ["BAD.NS"]
    assert "Stock Splits" in audited.columns
    assert "Dividends" in audited.columns
