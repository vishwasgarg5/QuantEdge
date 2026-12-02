"""Flag extreme daily Close moves; Yahoo Close is already split-adjusted."""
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

    # Yahoo's Close is split-adjusted. Applying a split factor here would
    # double-adjust the vendor series and could falsely clear a bad movement.
    # Keep split events as context only; they do not explain a Close discontinuity.
    valid_dividend = dividend.ge(0) & previous_close.gt(dividend) & previous_close.gt(0)
    expected_action_ratio = pd.Series(1.0, index=frame.index)
    expected_action_ratio.loc[valid_dividend] = (
        (previous_close.loc[valid_dividend] - dividend.loc[valid_dividend])
        / previous_close.loc[valid_dividend]
    )

    adjusted_ratio = observed_ratio.div(expected_action_ratio)
    frame["raw_return_pct"] = (observed_ratio - 1.0) * 100.0
    frame["action_adjusted_return_pct"] = (adjusted_ratio - 1.0) * 100.0
    frame["expected_action_price_ratio"] = expected_action_ratio
    move = frame["raw_return_pct"].abs().gt(float(suspicious_move_pct))
    unexplained = frame["action_adjusted_return_pct"].abs().gt(float(suspicious_move_pct))

    # Only a quantitatively matching cash dividend can reconcile an extreme
    # Close move. A split record is not evidence that Close needs split adjustment.
    frame["corporate_action_match"] = dividend_event & move & ~unexplained
    frame["price_quality_flag"] = move & ~frame["corporate_action_match"]
    frame["price_quality_reason"] = "ok"
    frame.loc[move & frame["corporate_action_match"], "price_quality_reason"] = (
        "dividend_size_explains_move"
    )
    frame.loc[move & split_event & unexplained, "price_quality_reason"] = (
        "split_event_does_not_explain_split_adjusted_close"
    )
    frame.loc[move & dividend_event & unexplained, "price_quality_reason"] = (
        "dividend_does_not_explain_move"
    )
    frame.loc[
        frame["price_quality_flag"] & ~split_event & ~dividend_event,
        "price_quality_reason",
    ] = "unexplained_extreme_move"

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
