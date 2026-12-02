"""Auditable row-window quarantine and contamination checks."""
from __future__ import annotations

from pathlib import Path
import pandas as pd


QUARANTINE_COLUMNS = ["ticker", "start_date", "end_date", "reason", "jump_ratio"]


def build_quarantine_table(
    prices: pd.DataFrame,
    flagged_moves: pd.DataFrame,
    window_sessions: int = 20,
    escalation_max_windows: int = 3,
    escalation_max_share: float = 0.25,
) -> pd.DataFrame:
    """Build inclusive session windows; escalate repeatedly damaged tickers."""
    if window_sessions < 0 or escalation_max_windows < 1:
        raise ValueError("Invalid quarantine window or escalation threshold")
    required = {"Date", "Ticker"}
    if not required.issubset(prices.columns) or not required.issubset(flagged_moves.columns):
        raise ValueError("prices and flagged_moves require Date and Ticker")
    frame = prices[["Date", "Ticker"]].copy()
    frame["Date"] = pd.to_datetime(frame["Date"]).dt.normalize()
    frame = frame.dropna().drop_duplicates().sort_values(["Ticker", "Date"])
    bad = flagged_moves.copy()
    bad["Date"] = pd.to_datetime(bad["Date"]).dt.normalize()
    records = []
    for ticker, events in bad.groupby("Ticker", sort=True):
        sessions = pd.DatetimeIndex(frame.loc[frame.Ticker.eq(ticker), "Date"].unique()).sort_values()
        if sessions.empty:
            continue
        event_windows = []
        for event in events.sort_values("Date").itertuples(index=False):
            pos = sessions.searchsorted(pd.Timestamp(event.Date))
            if pos >= len(sessions) or sessions[pos] != pd.Timestamp(event.Date):
                continue
            left, right = max(0, pos - window_sessions), min(len(sessions) - 1, pos + window_sessions)
            event_windows.append((left, right, event))
        if not event_windows:
            continue
        merged = []
        for left, right, event in event_windows:
            if merged and left <= merged[-1][1] + 1:
                old = merged[-1]
                old[1] = max(old[1], right)
                old[3].append(event)
            else:
                merged.append([left, right, None, [event]])
        quarantined_positions = set()
        for left, right, _, events_in_window in merged:
            quarantined_positions.update(range(left, right + 1))
            ratios = [getattr(e, "observed_ratio", None) for e in events_in_window]
            ratio = next((float(x) for x in ratios if x is not None and pd.notna(x)), None)
            records.append({
                "ticker": str(ticker), "start_date": sessions[left],
                "end_date": sessions[right], "reason": "unexplained_price_jump",
                "jump_ratio": ratio,
            })
        share = len(quarantined_positions) / len(sessions)
        if len(event_windows) > escalation_max_windows or share > escalation_max_share:
            records = [r for r in records if r["ticker"] != str(ticker)]
            records.append({
                "ticker": str(ticker), "start_date": sessions[0], "end_date": sessions[-1],
                "reason": ("escalation_too_many_unexplained_windows" if len(event_windows) > escalation_max_windows
                           else "escalation_quarantined_history_share"),
                "jump_ratio": None,
            })
    result = pd.DataFrame(records, columns=QUARANTINE_COLUMNS)
    if not result.empty:
        result = result.sort_values(["ticker", "start_date"]).reset_index(drop=True)
    return result


def write_quarantine_table(table: pd.DataFrame, path: str | Path) -> None:
    missing = set(QUARANTINE_COLUMNS).difference(table.columns)
    if missing:
        raise ValueError(f"Quarantine table missing columns: {sorted(missing)}")
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(target.suffix + ".tmp")
    table[QUARANTINE_COLUMNS].to_csv(temp, index=False)
    temp.replace(target)


def read_quarantine_table(path: str | Path) -> pd.DataFrame:
    table = pd.read_csv(path, parse_dates=["start_date", "end_date"])
    if list(table.columns) != QUARANTINE_COLUMNS:
        raise ValueError("Unexpected quarantine table schema")
    if (table["start_date"] > table["end_date"]).any():
        raise ValueError("Invalid quarantine interval")
    return table


def quarantine_exclusion_mask(
    candidates: pd.DataFrame,
    sessions_by_ticker: dict[str, pd.DatetimeIndex],
    quarantine: pd.DataFrame,
    feature_lookback_sessions: int,
    label_horizon_sessions: int,
    mode: str = "training",
) -> pd.Series:
    """Exclude candidates whose feature or forward-label windows intersect bad dates."""
    if mode not in {"training", "scoring"}:
        raise ValueError("mode must be training or scoring")
    if feature_lookback_sessions < 1 or label_horizon_sessions < 0:
        raise ValueError("Invalid feature lookback or label horizon")
    dates = pd.to_datetime(candidates["Date"]).dt.normalize()
    excluded = pd.Series(False, index=candidates.index)
    for idx, row in candidates.iterrows():
        ticker = str(row["Ticker"])
        sessions = sessions_by_ticker.get(ticker)
        if sessions is None or len(sessions) == 0:
            continue
        pos = sessions.searchsorted(pd.Timestamp(dates.loc[idx]))
        if pos >= len(sessions) or sessions[pos] != pd.Timestamp(dates.loc[idx]):
            continue
        feature_start = max(0, pos - feature_lookback_sessions + 1)
        # A training candidate must have the complete forward label interval.
        # Entry is t+1 and exit is t+h+1; do not silently truncate at the data edge.
        label_end = pos + 1 + label_horizon_sessions
        if mode == "training" and label_end >= len(sessions):
            excluded.loc[idx] = True
            continue
        label_end = min(len(sessions) - 1, label_end)
        if mode == "scoring":
            label_end = pos
        for window in quarantine.loc[quarantine.ticker.eq(ticker)].itertuples(index=False):
            start, end = pd.Timestamp(window.start_date), pd.Timestamp(window.end_date)
            if sessions[feature_start] <= end and sessions[pos] >= start:
                excluded.loc[idx] = True
                break
            if (mode == "training" and pos + 1 < len(sessions)
                    and sessions[pos + 1] <= end and sessions[label_end] >= start):
                excluded.loc[idx] = True
                break
    return excluded
