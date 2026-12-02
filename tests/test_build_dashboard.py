from pathlib import Path
from quantedge.pipeline.build_dashboard import build_dashboard

def test_dashboard_builds_without_prior_picks(tmp_path):
    settings={"storage":{"daily_output_root":str(tmp_path/"daily"),"paper_ledger_path":str(tmp_path/"paper.csv")},
        "data":{"report_root":str(tmp_path/"reports")}}
    path=build_dashboard(settings,tmp_path/"docs"/"index.html")
    assert Path(path).exists() and "QuantEdge" in Path(path).read_text()
