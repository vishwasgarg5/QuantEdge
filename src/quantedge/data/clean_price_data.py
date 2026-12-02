"""Trading-calendar alignment and conservative OHLC cleaning."""
from __future__ import annotations

import pandas as pd

PRICE_FIELDS = ["Open", "High", "Low", "Close", "Adj Close", "Adjustment Factor"]


def clean_price_data(prices: pd.DataFrame, calendar: pd.DatetimeIndex,
                     max_fill_days: int = 3, remove_invalid: bool = True
                     ) -> tuple[pd.DataFrame, dict[str, int]]:
    """Reindex each symbol; fill only complete short gaps, never volume or future rows."""
    if prices.empty:
        return prices.copy(), {"input_rows": 0, "filled_price_rows": 0, "invalid_ohlc_rows": 0}
    source = prices.copy()
    source["Date"] = pd.to_datetime(source["Date"]).dt.normalize()
    output: list[pd.DataFrame] = []
    filled_count = 0
    invalid_count = 0
    for ticker, group in source.groupby("Ticker", sort=False):
        group = group.sort_values("Date").drop_duplicates("Date", keep="last").set_index("Date")
        aligned = group.reindex(pd.DatetimeIndex(calendar).normalize())
        aligned.index.name = "Date"
        aligned["Ticker"] = ticker
        missing = aligned["Close"].isna()
        run_ids = missing.ne(missing.shift(fill_value=False)).cumsum()
        for _, indices in aligned[missing].groupby(run_ids[missing]).groups.items():
            indices = list(indices)
            if len(indices) <= max_fill_days:
                previous = aligned.index.get_loc(indices[0]) - 1
                if previous >= 0 and pd.notna(aligned.iloc[previous]["Close"]):
                    for field in PRICE_FIELDS:
                        if field in aligned.columns:
                            aligned.loc[indices, field] = aligned[field].ffill().loc[indices]
                    aligned.loc[indices, "is_filled"] = True
                    filled_count += len(indices)
        aligned["is_filled"] = aligned.get("is_filled", False)
        aligned["is_filled"] = aligned["is_filled"].fillna(False).astype(bool)
        high = aligned.get("High")
        low = aligned.get("Low")
        close = aligned.get("Close")
        open_ = aligned.get("Open")
        invalid = pd.Series(False, index=aligned.index)
        for series in (high, low, close, open_):
            if series is not None:
                invalid |= series.notna() & series.le(0)
        if high is not None and low is not None:
            invalid |= high.notna() & low.notna() & high.lt(low)
        if high is not None and low is not None and close is not None:
            invalid |= close.notna() & (close.gt(high) | close.lt(low))
        invalid_count += int(invalid.sum())
        aligned["invalid_ohlc"] = invalid
        if remove_invalid:
            for field in PRICE_FIELDS:
                if field in aligned.columns:
                    aligned.loc[invalid, field] = float("nan")
        output.append(aligned.reset_index())
    cleaned = pd.concat(output, ignore_index=True).sort_values(["Ticker", "Date"])
    return cleaned, {"input_rows": len(prices), "output_rows": len(cleaned),
                     "filled_price_rows": filled_count, "invalid_ohlc_rows": invalid_count}
