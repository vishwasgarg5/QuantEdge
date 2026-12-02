"""Build technical and market features using only information available by each NSE close."""
from __future__ import annotations
import numpy as np
import pandas as pd

def _rsi(close: pd.Series, window: int) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(window, min_periods=window).mean()
    loss = (-delta.clip(upper=0)).rolling(window, min_periods=window).mean()
    rs = gain.div(loss.where(loss.ne(0)))
    result = 100 - (100 / (1 + rs))
    return result.where(loss.ne(0), 100.0)

def _market_context(market: pd.DataFrame, dates: pd.Series) -> pd.DataFrame:
    required = {"Date", "Ticker", "Close"}
    if not required.issubset(market.columns):
        raise ValueError(f"Market data missing columns: {sorted(required.difference(market.columns))}")
    m = market.copy()
    m["Date"] = pd.to_datetime(m["Date"]).dt.normalize()
    wide = m.pivot_table(index="Date", columns="Ticker", values=("Adj Close" if "Adj Close" in m.columns else "Close"), aggfunc="last").sort_index()
    context = pd.DataFrame(index=pd.DatetimeIndex(sorted(pd.to_datetime(dates).dt.normalize().unique())))
    if "^NSEI" in wide:
        context["nifty_return_1d"] = wide["^NSEI"].pct_change(fill_method=None).reindex(context.index)
    else:
        context["nifty_return_1d"] = np.nan
    if "^INDIAVIX" in wide:
        context["india_vix"] = wide["^INDIAVIX"].reindex(context.index)
    else:
        context["india_vix"] = np.nan
    if "^GSPC" in wide:
        sp = wide["^GSPC"].pct_change(fill_method=None).dropna().rename("sp500_return_lagged_1d").reset_index()
        sp.columns = ["Date", "sp500_return_lagged_1d"]
        target = pd.DataFrame({"Date": context.index}).sort_values("Date")
        # Strictly earlier US close: same-calendar-day US close occurs after NSE close.
        joined = pd.merge_asof(target, sp.sort_values("Date"), on="Date",
                               direction="backward", allow_exact_matches=False)
        context["sp500_return_lagged_1d"] = joined.set_index("Date")["sp500_return_lagged_1d"].reindex(context.index)
    else:
        context["sp500_return_lagged_1d"] = np.nan
    return context

def build_features(prices: pd.DataFrame, market_data: pd.DataFrame,
                   settings: dict) -> pd.DataFrame:
    """Create per-stock/date features; filled price rows are never feature signals."""
    required = {"Date", "Ticker", "Close", "High", "Low", "Volume"}
    if not required.issubset(prices.columns):
        raise ValueError(f"Price data missing columns: {sorted(required.difference(prices.columns))}")
    cfg = settings["features"]
    frame = prices.copy()
    frame["Date"] = pd.to_datetime(frame["Date"]).dt.normalize()
    frame = frame.sort_values(["Ticker", "Date"], kind="stable")
    filled = frame.get("is_filled", pd.Series(False, index=frame.index)).fillna(False).astype(bool)
    price_column = "Adj Close" if "Adj Close" in frame.columns else "Close"
    close = pd.to_numeric(frame[price_column], errors="coerce").where(~filled)
    volume = pd.to_numeric(frame["Volume"], errors="coerce").where(~filled)
    groups = frame.groupby("Ticker", sort=False).indices
    feature_names = []
    for window in cfg["return_windows"]:
        name = f"return_{window}d"
        frame[name] = close.groupby(frame["Ticker"]).pct_change(int(window), fill_method=None)
        feature_names.append(name)
    for window in cfg["moving_average_windows"]:
        average = close.groupby(frame["Ticker"]).transform(
            lambda values: values.rolling(int(window), min_periods=int(window)).mean())
        name = f"distance_ma_{window}d"
        frame[name] = close.div(average) - 1
        feature_names.append(name)
    rsi_window = int(cfg["rsi_window"])
    frame["rsi_14"] = close.groupby(frame["Ticker"], sort=False).transform(
        lambda values: _rsi(values, rsi_window))
    feature_names.append("rsi_14")
    def macd(values):
        fast = values.ewm(span=12, adjust=False, min_periods=12).mean()
        slow = values.ewm(span=26, adjust=False, min_periods=26).mean()
        line = fast - slow
        return line - line.ewm(span=9, adjust=False, min_periods=9).mean()
    frame["macd_histogram"] = close.groupby(frame["Ticker"], sort=False).transform(macd)
    feature_names.append("macd_histogram")
    vol_window = int(cfg["volatility_window"])
    daily = close.groupby(frame["Ticker"]).pct_change(fill_method=None)
    frame["volatility_20d"] = daily.groupby(frame["Ticker"]).transform(
        lambda values: values.rolling(vol_window, min_periods=vol_window).std())
    feature_names.append("volatility_20d")
    volume_window = int(cfg["volume_average_window"])
    avg_volume = volume.groupby(frame["Ticker"]).transform(
        lambda values: values.rolling(volume_window, min_periods=volume_window).mean())
    frame["volume_vs_20d_avg"] = volume.div(avg_volume.where(avg_volume.ne(0)))
    feature_names.append("volume_vs_20d_avg")
    high_window = int(cfg["high_52w_window"])
    rolling_high = close.groupby(frame["Ticker"]).transform(
        lambda values: values.rolling(high_window, min_periods=high_window).max())
    frame["distance_52w_high"] = close.div(rolling_high) - 1
    feature_names.append("distance_52w_high")
    context = _market_context(market_data, frame["Date"])
    frame = frame.merge(context, left_on="Date", right_index=True, how="left", validate="many_to_one")
    frame["relative_return_to_nifty_1d"] = frame["return_1d"] - frame["nifty_return_1d"]
    feature_names.append("relative_return_to_nifty_1d")
    for name in feature_names:
        frame.loc[filled, name] = np.nan
        rank_name = f"cs_rank__{name}"
        frame[rank_name] = frame.groupby("Date")[name].rank(method="average", pct=True)
        eligible = frame.get("eligible", pd.Series(True, index=frame.index)).fillna(False).astype(bool)
        frame.loc[~eligible, rank_name] = np.nan
    return frame
