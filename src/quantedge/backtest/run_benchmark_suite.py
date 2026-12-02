"""Run equal-weight Nifty 500, Nifty 50 index and random-top-5 comparators."""
from __future__ import annotations
import numpy as np
import pandas as pd
from .build_trade_candidates import build_trade_candidates
from .run_staggered_backtest import run_staggered_backtest

def run_benchmark_suite(prices: pd.DataFrame, settings: dict) -> dict:
    """Construct benchmark signals from the supplied point-in-time price/universe panel."""
    frame=prices.copy(); frame["Date"]=pd.to_datetime(frame["Date"]).dt.normalize()
    if "eligible" in frame: frame=frame.loc[frame["eligible"].fillna(False)]
    stocks=frame.loc[~frame["Ticker"].astype(str).str.startswith("^")].copy()
    if "size_category" not in stocks: raise ValueError("Benchmark stocks require point-in-time size_category")
    stock_signals=stocks[["Date","Ticker","size_category"]].copy()
    stock_signals["score"]=0.0
    equal_candidates=build_trade_candidates(stock_signals,frame,settings)
    equal=run_staggered_backtest(equal_candidates,settings,selection_n=500)
    rng=np.random.default_rng(int(settings["validation"]["random_seed"]))
    random_signals=stock_signals.copy(); random_signals["score"]=rng.random(len(random_signals))
    random_candidates=build_trade_candidates(random_signals,frame,settings)
    random_result=run_staggered_backtest(random_candidates,settings,selection_n=int(settings["selection"]["top_n"]))
    index=frame.loc[frame["Ticker"].astype(str).eq("^NSEI")].copy()
    if index.empty: raise ValueError("Nifty 50 benchmark requires ^NSEI price history")
    index_signals=index[["Date","Ticker"]].copy()
    index_signals["score"]=1.0; index_signals["size_category"]="large"
    index_candidates=build_trade_candidates(index_signals,frame,settings)
    nifty50=run_staggered_backtest(index_candidates,settings,selection_n=1)
    return {"equal_weight_nifty500":equal,"nifty50":nifty50,"random_top5":random_result}
