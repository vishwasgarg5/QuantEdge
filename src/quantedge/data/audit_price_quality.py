"""Flag extreme daily price moves and reconcile them with Yahoo corporate actions."""
from __future__ import annotations
import pandas as pd

def audit_price_quality(prices: pd.DataFrame, suspicious_move_pct: float = 40.0) -> tuple[pd.DataFrame, dict]:
    required={"Date","Ticker","Close"}
    if not required.issubset(prices.columns):
        raise ValueError(f"Price data missing columns: {sorted(required.difference(prices.columns))}")
    frame=prices.copy()
    frame["Date"]=pd.to_datetime(frame["Date"]).dt.normalize()
    frame=frame.sort_values(["Ticker","Date"],kind="stable")
    frame["raw_return_pct"]=frame.groupby("Ticker")["Close"].pct_change(fill_method=None)*100
    move=frame["raw_return_pct"].abs().gt(float(suspicious_move_pct))
    split=pd.to_numeric(frame["Stock Splits"],errors="coerce").fillna(0).ne(0) if "Stock Splits" in frame else pd.Series(False,index=frame.index)
    dividend=pd.to_numeric(frame["Dividends"],errors="coerce").fillna(0).ne(0) if "Dividends" in frame else pd.Series(False,index=frame.index)
    frame["corporate_action_match"]=split|dividend
    frame["price_quality_flag"]=move & ~frame["corporate_action_match"]
    frame["price_quality_reason"]="ok"
    frame.loc[move & frame["corporate_action_match"],"price_quality_reason"]="extreme_move_with_corporate_action"
    frame.loc[frame["price_quality_flag"],"price_quality_reason"]="unexplained_extreme_move"
    flagged=frame.loc[frame["price_quality_flag"],["Date","Ticker","Close","raw_return_pct","Stock Splits","Dividends","price_quality_reason"]].copy()
    summary={"rows_audited":int(len(frame)),"extreme_moves":int(move.sum()),
             "corporate_action_matched_moves":int((move & frame["corporate_action_match"]).sum()),
             "unexplained_moves":int(frame["price_quality_flag"].sum()),
             "quarantined_tickers":sorted(flagged["Ticker"].dropna().unique().tolist())}
    return frame,summary
