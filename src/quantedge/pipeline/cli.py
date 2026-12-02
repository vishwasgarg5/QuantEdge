"""Command-line entry points for scheduled QuantEdge workflows."""
import argparse
import json
from quantedge.config import load_settings
from quantedge.pipeline.run_daily_pipeline import run_daily_pipeline
from quantedge.pipeline.build_dashboard import build_dashboard
from quantedge.pipeline.run_monthly_retraining import run_monthly_retraining

def main():
    parser=argparse.ArgumentParser(prog="quantedge")
    parser.add_argument("command",choices=["daily","dashboard","retrain"])
    parser.add_argument("--config",default="config/settings.yaml")
    args=parser.parse_args()
    if args.command=="daily": result=run_daily_pipeline(args.config)
    elif args.command=="retrain": result=run_monthly_retraining(args.config)
    else: result={"dashboard":build_dashboard(load_settings(args.config))}
    print(json.dumps(result,indent=2,default=str))

if __name__=="__main__": main()
