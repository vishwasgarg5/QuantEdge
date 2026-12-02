"""Flag extreme daily price moves and reconcile their size with Yahoo corporate actions."""
from __future__ import annotations

import pandas as pd


def audit_price_quality(
    prices: pd.DataFrame, suspicious_move_pct: float = 40.0
) -> tuple[pd.DataFrame, dict]:
    required = {"Date", "Ticker", "Close"}
    if not required.issubset(prices.columns):
        raise ValueError(
            f"Price data missing columns: {sorted(required.difference(prices.columns))}"
        )

    frame = prices.copy()
    for column in ("Stock Splits", "Dividends"):
        if column not in frame.columns:
            frame[column] = 0.0

    frame["Date"] = pd.to_datetime(frame["Date"]).dt.normalize()
    frame = frame.sort_values(["Ticker", "Date"], kind="stable")
    close = pd.to_numeric(frame["Close"], errors="coerce")
    previous_close = close.groupby(frame["Ticker"]).shift(1)
    observed_ratio = close.div(previous_close.where(previous_close.gt(0)))

    split = pd.to_numeric(frame["Stock Splits"], errors="coerce").fillna(0.0)
    dividend = pd.to_numeric(frame["Dividends"], errors="coerce").fillna(0.0)
    split_event = split.ne(0)
    dividend_event = dividend.ne(0)
    action_event = split_event | dividend_event

    # Yahoo reports split ratios as new shares per old share. A 2-for-1
    # split therefore predicts a raw-price ratio near 1/2.
    split_factor = (1.0 / split.where(split.gt(0))).fillna(1.0)
    # An ex-dividend price should fall by approximately the cash dividend.
    # Invalid/implausible dividend values are not allowed to explain a move.
    valid_dividend = dividend.ge(0) & previous_close.gt(dividend) & previous_close.gt(0)
    dividend_factor = pd.Series(1.0, index=frame.index)
    dividend_factor.loc[valid_dividend] = (
        (previous_close.loc[valid_dividend] - dividend.loc[valid_dividend])
        / previous_close.loc[valid_dividend]
    )
    expected_action_ratio = split_factor * dividend_factor
    valid_expected_ratio = expected_action_ratio.gt(0) & expected_action_ratio.notna()
    expected_action_ratio = expected_action_ratio.where(valid_expected_ratio, 1.0)

    adjusted_ratio = observed_ratio.div(expected_action_ratio)
    frame["raw_return_pct"] = (observed_ratio - 1.0) * 100.0
    frame["action_adjusted_return_pct"] = (adjusted_ratio - 1.0) * 100.0
    frame["expected_action_price_ratio"] = expected_action_ratio
    move = frame["raw_return_pct"].abs().gt(float(suspicious_move_pct))
    unexplained = frame["action_adjusted_return_pct"].abs().gt(float(suspicious_move_pct))

    frame["corporate_action_match"] = action_event & move & ~unexplained
    frame["price_quality_flag"] = move & ~frame["corporate_action_match"]
    frame["price_quality_reason"] = "ok"
    frame.loc[move & frame["corporate_action_match"], "price_quality_reason"] = (
        "corporate_action_size_explains_move"
    )
    frame.loc[move & action_event & unexplained, "price_quality_reason"] = (
        "corporate_action_does_not_explain_move"
    )
    frame.loc[frame["price_quality_flag"] & ~action_event, "price_quality_reason"] = (
        "unexplained_extreme_move"
    )

    flagged = frame.loc[
        frame["price_quality_flag"],
        [
            "Date", "Ticker", "Close", "raw_return_pct",
            "action_adjusted_return_pct", "expected_action_price_ratio",
            "Stock Splits", "Dividends", "price_quality_reason",
        ],
    ].copy()
    summary = {
        "rows_audited": int(len(frame)),
        "extreme_moves": int(move.sum()),
        "corporate_action_matched_moves": int(frame["corporate_action_match"].sum()),
        "unexplained_moves": int(frame["price_quality_flag"].sum()),
        "quarantined_tickers": sorted(flagged["Ticker"].dropna().unique().tolist()),
    }
    return frame, summary
