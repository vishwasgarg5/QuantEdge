"""Incremental daily data, scoring, paper-trading and reporting orchestration."""
from __future__ import annotations
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import json
import joblib
import pandas as pd
from quantedge.config import load_settings
from quantedge.data.download_daily_prices import update_tickers
from quantedge.data.load_price_partitions import load_price_partitions
from quantedge.data.clean_price_data import clean_price_data
from quantedge.data.build_data_quality_report import build_data_quality_report
from quantedge.data.diagnose_price_jumps import diagnose_price_jumps
from quantedge.data.row_window_quarantine import (
    build_quarantine_table, write_quarantine_table, quarantine_exclusion_mask,
)
from quantedge.data.snapshot_fingerprint import snapshot_fingerprint
from quantedge.universe.fetch_nifty500_universe import fetch_nifty500_universe
from quantedge.universe.classify_market_size import classify_market_size
from quantedge.universe.build_liquidity_history import build_liquidity_history
from quantedge.features.build_features import build_features
from quantedge.scoring.score_daily_universe import score_daily_universe,write_daily_outputs
from quantedge.paper.update_paper_trade_ledger import update_paper_trade_ledger
from quantedge.paper.monitor_live_drift import monitor_live_drift


def _save_json(path: Path, value: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, indent=2, default=str), encoding="utf-8")
    temp.replace(path)


def run_daily_pipeline(settings_path="config/settings.yaml") -> dict:
    settings = load_settings(settings_path)
    today = datetime.now(ZoneInfo(settings["project"]["timezone"])).date()
    universe, _ = fetch_nifty500_universe(
        settings["universe"]["snapshot_root"], settings["universe"]["fallback_path"],
        as_of=today, source_url=settings["universe"]["source_url"])
    symbols = list(universe["Ticker"].dropna().astype(str).unique())
    market_symbols = list(settings["data"]["tickers"])
    data_cfg = settings["data"]
    root = data_cfg["price_root"]
    cached = load_price_partitions(root)
    cached_symbols = set(cached["Ticker"].astype(str)) if not cached.empty else set()
    missing = [symbol for symbol in symbols if symbol not in cached_symbols]
    refresh_path = Path("data/cache/full_refresh_state.json")
    overlap = int(data_cfg["incremental_overlap_days"])
    common = {
        "batch_size": int(data_cfg["batch_size"]),
        "pause_seconds": float(data_cfg["request_pause_seconds"]),
        "retries": int(data_cfg["retries"]),
        "backoff_seconds": float(data_cfg["retry_backoff_seconds"]),
        "incremental_overlap_days": overlap,
    }
    if missing:
        selected = missing[:int(data_cfg["max_initial_backfill_tickers_per_run"])] + market_symbols
        updates = update_tickers(selected, root, data_cfg["start_date"], **common)
    else:
        state = json.loads(refresh_path.read_text()) if refresh_path.exists() else {
            "last_full_refresh": today.isoformat(), "in_progress": False, "cursor": 0}
        last = pd.Timestamp(state["last_full_refresh"]).date()
        if not state["in_progress"] and (today - last).days >= int(data_cfg["full_refresh_days"]):
            state["in_progress"] = True
            state["cursor"] = 0
        if state["in_progress"]:
            start = int(state["cursor"])
            batch = symbols[start:start + int(data_cfg["max_initial_backfill_tickers_per_run"])]
            refreshed = update_tickers(batch, root, data_cfg["start_date"], full_refresh=True, **common) if batch else []
            if all(item.get("status") != "error" for item in refreshed):
                state["cursor"] = start + len(batch)
            if int(state["cursor"]) >= len(symbols):
                state = {"last_full_refresh": today.isoformat(), "in_progress": False, "cursor": 0}
            incremental = update_tickers([x for x in symbols if x not in set(batch)] + market_symbols,
                                         root, data_cfg["start_date"], **common)
            updates = refreshed + incremental
        else:
            updates = update_tickers(symbols + market_symbols, root, data_cfg["start_date"], **common)
        _save_json(refresh_path, state)

    prices = load_price_partitions(root)
    if prices.empty:
        raise RuntimeError("No cached price history available after Yahoo Finance update")
    reports = Path(data_cfg["report_root"])
    reports.mkdir(parents=True, exist_ok=True)
    quality_path = reports / f"quality_{today:%Y%m%d}.json"
    build_data_quality_report(prices, quality_path, as_of=today,
                              stale_after_days=int(settings["universe"]["stale_after_days"]))

    from quantedge.data.audit_price_quality import audit_price_quality
    threshold = float(settings["cleaning"]["suspicious_move_pct"])
    audited_prices, price_quality = audit_price_quality(prices, threshold)
    flagged_moves = audited_prices.loc[audited_prices["price_quality_flag"]].copy()
    flagged_moves.to_csv(reports / f"price_quality_flags_{today:%Y%m%d}.csv", index=False)

    diagnostics = diagnose_price_jumps(prices, suspicious_move_pct=threshold)
    # Split-sized jumps remain refresh candidates, not confirmed unexplained events.
    unexplained_moves = diagnostics.loc[
        diagnostics["classification"].eq("truly-unexplained")
    ].copy()
    quarantine_cfg = settings.get("quarantine", {})
    quarantine = build_quarantine_table(
        prices, unexplained_moves,
        window_sessions=int(quarantine_cfg.get("window_sessions", 20)),
        escalation_max_windows=int(quarantine_cfg.get("escalation_max_windows", 3)),
        escalation_max_share=float(quarantine_cfg.get("escalation_max_share", 0.25)),
    )
    quarantine_path = reports / "price_quarantine.csv"
    write_quarantine_table(quarantine, quarantine_path)
    partition_paths = sorted(Path(root).rglob("part.parquet"))
    fingerprint = snapshot_fingerprint(prices, partition_paths)
    _save_json(reports / "price_cache_snapshot.json", fingerprint)
    diagnostics_path = reports / f"price_quality_diagnostics_{today:%Y%m%d}.csv"
    diagnostics.to_csv(diagnostics_path, index=False)
    classification_counts = diagnostics["classification"].value_counts().to_dict() if not diagnostics.empty else {}
    legacy_timestamp_rows = int(
        diagnostics["row_fetch_timestamp_status"].eq("legacy_row_fetch_timestamp_unavailable").sum()
    ) if not diagnostics.empty else 0
    diagnostic_lines = [
        "| Date | Ticker | Return | Nearest action | Row fetch provenance | Classification |",
        "|---|---|---:|---|---|---|",
    ]
    for item in diagnostics.itertuples(index=False):
        action = "none"
        if pd.notna(item.nearest_action_date):
            action = f"{item.nearest_action_type} {pd.Timestamp(item.nearest_action_date).date()} ({item.nearest_action_value})"
        diagnostic_lines.append(
            f"| {pd.Timestamp(item.Date).date()} | {item.Ticker} | {item.raw_return_pct:.2f}% | "
            f"{action} | {item.row_fetch_timestamp_status} | {item.classification} |"
        )
    report_text = "\n".join([
        "# QuantEdge price-quality diagnostic",
        "",
        f"- Audit date: {today.isoformat()}",
        f"- Price rows audited: {price_quality['rows_audited']}",
        f"- Extreme moves in diagnostic: {len(diagnostics)}",
        f"- Corporate-action matches under the current legacy rule: {price_quality['corporate_action_matched_moves']}",
        f"- Current-rule flagged moves: {price_quality['unexplained_moves']}",
        f"- Row-window quarantine intervals: {len(quarantine)}",
        f"- Quarantined tickers (escalated or windowed): {quarantine['ticker'].nunique() if not quarantine.empty else 0}",
        f"- Cache snapshot fingerprint: {json.dumps(fingerprint, sort_keys=True)}",
        f"- Diagnostic classifications: {json.dumps(classification_counts, sort_keys=True)}",
        f"- Rows without legacy partition timestamps: {legacy_timestamp_rows}",
        "",
        "Yahoo Finance Close is expected to be split-adjusted. This diagnostic does not apply a second split multiplier.",
        "Legacy partitions without fetch timestamps are explicitly marked; their download time cannot be reconstructed from the stored rows.",
        "",
        "## Per-move evidence",
        "",
        *diagnostic_lines,
        "",
    ])
    (reports / "price_quality_report.md").write_text(report_text, encoding="utf-8")
    (reports / f"price_quality_{today:%Y%m%d}.md").write_text(report_text, encoding="utf-8")

    nifty = prices.loc[prices.Ticker.eq("^NSEI")]
    if nifty.empty:
        raise RuntimeError("Nifty index history is missing; cannot establish NSE trading calendar")
    calendar = pd.DatetimeIndex(pd.to_datetime(nifty.Date).dropna().sort_values().unique())
    latest_nifty = pd.Timestamp(calendar[-1]).date()
    cleaned, clean_report = clean_price_data(
        prices, calendar,
        max_fill_days=int(settings["cleaning"]["max_forward_fill_trading_days"]),
        remove_invalid=bool(settings["cleaning"]["remove_invalid_ohlc"]))
    cleaning_path = reports / f"cleaning_{today:%Y%m%d}.json"
    _save_json(cleaning_path, clean_report)
    remaining = [ticker for ticker in symbols if ticker not in set(prices.Ticker.astype(str))]
    if not remaining and missing and not refresh_path.exists():
        _save_json(refresh_path, {"last_full_refresh": today.isoformat(), "in_progress": False, "cursor": 0})
    if remaining:
        return {"status": "initial_backfill_in_progress", "remaining_unseen_tickers": len(remaining),
                "updated_tickers": len(updates),
                "update_errors": sum(x.get("status") == "error" for x in updates)}
    if latest_nifty < today:
        return {"status": "no_new_nifty_bar", "as_of": today.isoformat(),
                "latest_nifty_session": latest_nifty.isoformat()}

    stocks = cleaned.loc[~cleaned.Ticker.astype(str).str.startswith("^")].copy()
    classified = classify_market_size(
        stocks, window=60, large_rank_max=int(settings["universe"]["large_cap_rank_max"]),
        mid_rank_max=int(settings["universe"]["mid_cap_rank_max"]))
    keys = ["Date", "Ticker"]
    stocks = stocks.merge(classified[keys + ["size_rank", "size_category"]],
                          on=keys, how="left", validate="one_to_one")
    stocks, liquidity_audit = build_liquidity_history(stocks, settings)
    latest_audit = liquidity_audit.loc[liquidity_audit.Date.eq(liquidity_audit.Date.max())]
    latest_audit.to_csv(reports / f"liquidity_{today:%Y%m%d}.csv", index=False)
    market = cleaned.loc[cleaned.Ticker.isin(market_symbols)].copy()
    features = build_features(stocks, market, settings)
    sessions_by_ticker = {
        str(ticker): pd.DatetimeIndex(pd.to_datetime(group["Date"]).dropna().dt.normalize().sort_values().unique())
        for ticker, group in cleaned.groupby("Ticker", sort=False)
    }
    latest_mask = features["Date"].eq(features["Date"].max())
    latest_candidates = features.loc[latest_mask, ["Date", "Ticker"]]
    feature_lookback = max(
        [int(x) for x in settings["features"].get("moving_average_windows", [])]
        + [int(settings["features"].get("high_52w_window", 1))]
        + [int(settings["features"].get("volatility_window", 1))]
    )
    excluded_latest = quarantine_exclusion_mask(
        latest_candidates, sessions_by_ticker, quarantine,
        feature_lookback_sessions=feature_lookback,
        label_horizon_sessions=int(settings["labels"]["horizon_trading_days"]),
        mode="scoring",
    )
    features.loc[latest_candidates.index[excluded_latest], "eligible"] = False
    exclusion_audit = latest_candidates.loc[excluded_latest].copy()
    exclusion_audit["reason"] = "feature_lookback_intersects_price_quarantine"
    exclusion_audit.to_csv(reports / f"scoring_exclusions_{today:%Y%m%d}.csv", index=False)
    model_path = Path("models/champion.joblib")
    calibrator_path = Path("models/champion_calibrator.joblib")
    picks = pd.DataFrame()
    if model_path.exists():
        model = joblib.load(model_path)
        calibrator = joblib.load(calibrator_path) if calibrator_path.exists() else None
        ranking, picks = score_daily_universe(features, model, settings, calibrator)
        write_daily_outputs(ranking, picks, settings["storage"]["daily_output_root"])
    ledger_path = Path(settings["storage"]["paper_ledger_path"])
    existing = pd.read_csv(ledger_path) if ledger_path.exists() else pd.DataFrame()
    ledger = update_paper_trade_ledger(existing, picks, cleaned, settings)
    if not ledger.empty:
        ledger_path.parent.mkdir(parents=True, exist_ok=True)
        temp = ledger_path.with_suffix(".tmp")
        ledger.to_csv(temp, index=False)
        temp.replace(ledger_path)
    metadata_path = Path("models/champion_metadata.json")
    drift = None
    if metadata_path.exists() and not ledger.empty:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        drift = monitor_live_drift(ledger, float(metadata.get("baseline_precision_at_5", 0)), settings)
        _save_json(reports / f"drift_{today:%Y%m%d}.json", drift)
    latest = features.loc[features.Date.eq(features.Date.max())]
    return {
        "status": "scored" if not picks.empty else "data_updated_no_champion",
        "as_of": today.isoformat(), "universe_count": len(universe),
        "updated_tickers": len(updates),
        "update_errors": sum(x.get("status") == "error" for x in updates),
        "cleaning": clean_report, "liquidity_rows": len(liquidity_audit),
        "eligible_latest": int(latest.eligible.sum()),
        "picks": picks.get("Ticker", pd.Series(dtype=str)).tolist(), "drift": drift,
        "price_quality_diagnostics": str(diagnostics_path),
        "price_quality_classifications": classification_counts,
        "quarantine_intervals": len(quarantine),
        "scoring_exclusions": int(excluded_latest.sum()),
        "cache_snapshot_fingerprint": fingerprint,
    }
