"""Run a capacity-constrained staggered-tranche backtest with configurable costs."""
from __future__ import annotations
import numpy as np
import pandas as pd

def run_staggered_backtest(candidates: pd.DataFrame, settings: dict, selection_n: int | None = None) -> dict:
    """Allocate one fixed tranche per signal day; never reuse capital before exit."""
    cfg=settings["backtest"]; horizon=int(settings["labels"]["horizon_trading_days"])
    if int(cfg["holding_days"])!=horizon:
        raise ValueError("Backtest holding_days must match the forward-label horizon")
    tranches=int(cfg["staggered_tranches"]); initial=float(cfg["initial_capital_inr"])
    if tranches<1 or initial<=0: raise ValueError("Initial capital and tranche count must be positive")
    top_n=int(selection_n or settings["selection"]["top_n"])
    frame=candidates.copy()
    required={"Date","Ticker","score","gross_return","entry_date","exit_date","size_category","entry_circuit_limited"}
    missing=required.difference(frame.columns)
    if missing: raise ValueError(f"Trade candidates missing columns: {sorted(missing)}")
    frame["Date"]=pd.to_datetime(frame["Date"]).dt.normalize()
    frame["entry_date"]=pd.to_datetime(frame["entry_date"]).dt.normalize()
    frame["exit_date"]=pd.to_datetime(frame["exit_date"]).dt.normalize()
    active=[]; trades=[]; skipped_capacity=0; max_active=0
    tranche=initial/tranches
    for signal_date, day in frame.sort_values(["Date","score","Ticker"],ascending=[True,False,True],kind="stable").groupby("Date"):
        day=day.loc[day["gross_return"].notna() & ~day["entry_circuit_limited"].fillna(False)]
        if day.empty: continue
        entry_date=pd.Timestamp(day["entry_date"].min())
        active=[item for item in active if item["exit_date"]>=entry_date]
        if len(active)>=tranches:
            skipped_capacity+=1
            continue
        picks=day.head(top_n).copy()
        if picks.empty: continue
        active.append({"signal_date":signal_date,"entry_date":entry_date,
                       "exit_date":pd.Timestamp(picks["exit_date"].max())})
        max_active=max(max_active,len(active))
        for _,row in picks.iterrows():
            category=str(row["size_category"])
            if category not in cfg["slippage_bps"]:
                raise ValueError(f"No slippage setting for size category: {category}")
            slippage=float(cfg["slippage_bps"][category])
            cost_bps=(2*float(cfg["brokerage_bps"])+float(cfg["stt_bps"])
                      +2*float(cfg["exchange_and_other_charges_bps"])+2*slippage)
            net=(1+float(row["gross_return"]))*(1-cost_bps/10000)-1
            trades.append({**row.to_dict(),"tranche_capital":tranche,
                "allocated_capital":tranche/len(picks),"round_trip_cost_bps":cost_bps,
                "net_return":net,"pnl":(tranche/len(picks))*net})
    trade_frame=pd.DataFrame(trades)
    if trade_frame.empty:
        return {"trades":trade_frame,"equity_curve":pd.DataFrame(),
            "metrics":{"total_return":0.0,"annualized_return":0.0,"max_drawdown":0.0,
                "win_rate":0.0,"share_losing_more_than_5pct":0.0,"trade_count":0,
                "capacity_skipped_signals":skipped_capacity,"max_concurrent_tranches":max_active}}
    pnl=trade_frame.groupby("exit_date")["pnl"].sum().sort_index()
    curve=pd.DataFrame({"Date":pnl.index,"daily_realized_pnl":pnl.values})
    curve["equity"]=initial+curve["daily_realized_pnl"].cumsum()
    curve["running_peak"]=curve["equity"].cummax()
    curve["drawdown"]=curve["equity"]/curve["running_peak"]-1
    sessions=max(1,int(frame["Date"].nunique()))
    total=float(curve["equity"].iloc[-1]/initial-1)
    annualized=float((curve["equity"].iloc[-1]/initial)**(252/sessions)-1) if curve["equity"].iloc[-1]>0 else -1.0
    metrics={"total_return":total,"annualized_return":annualized,
        "max_drawdown":float(curve["drawdown"].min()),
        "win_rate":float((trade_frame["net_return"]>0).mean()),
        "share_losing_more_than_5pct":float((trade_frame["net_return"]<-.05).mean()),
        "average_trade_return":float(trade_frame["net_return"].mean()),
        "trade_count":int(len(trade_frame)),"capacity_skipped_signals":skipped_capacity,
        "max_concurrent_tranches":max_active,"initial_capital_inr":initial,
        "ending_equity_inr":float(curve["equity"].iloc[-1])}
    if max_active>tranches: raise RuntimeError("Capital capacity exceeded; tranche was reused")
    return {"trades":trade_frame,"equity_curve":curve,"metrics":metrics}

def compare_strategy_to_benchmarks(strategy: dict, benchmarks: dict[str, dict]) -> dict:
    """Compare total returns to benchmark backtests run under the same execution rules."""
    strategy_return=float(strategy["metrics"]["total_return"])
    return {"strategy_total_return":strategy_return,"benchmarks":{
        name:{"total_return":float(result["metrics"]["total_return"]),
              "excess_return":strategy_return-float(result["metrics"]["total_return"]),
              "strategy_beats":strategy_return>float(result["metrics"]["total_return"])}
        for name,result in benchmarks.items()}}
