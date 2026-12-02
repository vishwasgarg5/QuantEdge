"""Create machine-readable data-quality diagnostics for each ingestion run."""
from __future__ import annotations

from datetime import date
from pathlib import Path
import json

import pandas as pd


def build_data_quality_report(prices: pd.DataFrame, output_path: str | Path,
                              as_of: date | None = None, stale_after_days: int = 7
                              ) -> dict[str, object]:
    as_of = as_of or date.today()
    report: dict[str, object] = {
        "as_of": as_of.isoformat(), "row_count": int(len(prices)),
        "missing_values": {}, "zero_volume_days": 0, "large_moves_over_40pct": [],
        "stale_tickers": [], "tickers": int(prices["Ticker"].nunique()) if not prices.empty else 0,
    }
    if not prices.empty:
        report["missing_values"] = {str(k): int(v) for k, v in prices.isna().sum().items()}
        volume = pd.to_numeric(prices.get("Volume"), errors="coerce")
        report["zero_volume_days"] = int(volume.le(0).fillna(False).sum())
        frame = prices.sort_values(["Ticker", "Date"]).copy()
        frame["daily_return"] = frame.groupby("Ticker")["Close"].pct_change(fill_method=None)
        large = frame[frame["daily_return"].abs().gt(0.40)]
        for row in large.itertuples():
            dividends = getattr(row, "Dividends", 0) or 0
            splits = getattr(row, "_", 0) if False else getattr(row, "_8", 0)
            # pandas may rename tuple fields; inspect named columns safely below instead.
            source = frame.loc[row.Index] if row.Index in frame.index else None
            action_present = False
            if source is not None:
                action_present = bool(source.get("Dividends", 0) or source.get("Stock Splits", 0))
            if not action_present:
                report["large_moves_over_40pct"].append({
                    "ticker": str(row.Ticker), "date": pd.Timestamp(row.Date).date().isoformat(),
                    "return_pct": round(float(row.daily_return) * 100, 2),
                })
        latest = frame.groupby("Ticker")["Date"].max()
        stale = (pd.Timestamp(as_of) - pd.to_datetime(latest)).dt.days
        report["stale_tickers"] = [{"ticker": str(ticker), "last_date": pd.Timestamp(latest[ticker]).date().isoformat(),
                                    "calendar_days_old": int(days)}
                                   for ticker, days in stale.items() if days > stale_after_days]
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    temporary.replace(destination)
    return report
