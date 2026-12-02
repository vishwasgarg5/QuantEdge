"""Controlled full-history refresh for an explicit ticker set."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from quantedge.config import load_settings
from quantedge.data.download_daily_prices import update_tickers


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tickers", required=True,
                        help="Comma-separated exact ticker symbols to fully refresh")
    parser.add_argument("--config", default="config/settings.yaml")
    parser.add_argument("--output", default="outputs/reports/targeted_price_refresh.json")
    args = parser.parse_args()

    tickers = list(dict.fromkeys(
        ticker.strip() for ticker in args.tickers.split(",") if ticker.strip()
    ))
    if not tickers:
        raise SystemExit("No tickers supplied; refusing an empty refresh request")

    settings = load_settings(args.config)
    data = settings["data"]
    results = update_tickers(
        tickers,
        data["price_root"],
        data["start_date"],
        batch_size=int(data["batch_size"]),
        pause_seconds=float(data["request_pause_seconds"]),
        retries=int(data["retries"]),
        backoff_seconds=float(data["retry_backoff_seconds"]),
        full_refresh=True,
        incremental_overlap_days=int(data["incremental_overlap_days"]),
    )
    report = {
        "status": "completed" if all(item.get("status") == "updated" for item in results) else "failed",
        "requested_tickers": tickers,
        "results": results,
        "updated_ticker_count": sum(item.get("status") == "updated" for item in results),
        "failed_tickers": [item for item in results if item.get("status") != "updated"],
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".tmp")
    temporary.write_text(json.dumps(report, indent=2, sort_keys=True, default=str) + "\\n",
                         encoding="utf-8")
    temporary.replace(output)
    print(json.dumps(report, indent=2, sort_keys=True, default=str))
    if report["status"] != "completed":
        raise SystemExit("One or more full-history ticker refreshes failed; cache must not be accepted")


if __name__ == "__main__":
    main()
