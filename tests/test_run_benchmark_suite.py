import pandas as pd
from quantedge.backtest.run_staggered_backtest import compare_strategy_to_benchmarks

def test_benchmark_comparison_reports_excess_return():
    strategy={"metrics":{"total_return":.12}}
    benchmarks={"nifty50":{"metrics":{"total_return":.08}},
                "random_top5":{"metrics":{"total_return":.03}}}
    result=compare_strategy_to_benchmarks(strategy,benchmarks)
    assert round(result["benchmarks"]["nifty50"]["excess_return"],8)==.04
    assert result["benchmarks"]["random_top5"]["strategy_beats"]
