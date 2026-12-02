import importlib

import pandas as pd
import pytest


def test_daily_entrypoint_runs_with_temp_paths_and_stubbed_external_io(tmp_path, monkeypatch):
    daily = importlib.import_module("quantedge.pipeline.run_daily_pipeline")
    monkeypatch.chdir(tmp_path)

    prices = pd.DataFrame({
        "Date": pd.to_datetime(["2000-01-03", "2000-01-03"]),
        "Ticker": ["ABC.NS", "^NSEI"],
        "Open": [100.0, 100.0],
        "High": [101.0, 101.0],
        "Low": [99.0, 99.0],
        "Close": [100.0, 100.0],
        "Volume": [1000, 1000],
    })
    settings = {
        "project": {"timezone": "Asia/Kolkata"},
        "universe": {
            "source_url": "fixture://universe",
            "fallback_path": "unused.csv",
            "stale_after_days": 7,
        },
        "data": {
            "tickers": ["^NSEI", "^INDIAVIX", "^GSPC"],
            "price_root": "data/prices",
            "report_root": "reports/data_quality",
            "incremental_overlap_days": 5,
            "batch_size": 10,
            "request_pause_seconds": 0,
            "retries": 1,
            "retry_backoff_seconds": 0,
            "start_date": "2000-01-01",
            "full_refresh_days": 30,
            "max_initial_backfill_tickers_per_run": 10,
        },
        "cleaning": {
            "suspicious_move_pct": 40.0,
            "max_forward_fill_trading_days": 3,
            "remove_invalid_ohlc": True,
        },
    }

    monkeypatch.setattr(daily, "load_settings", lambda _: settings)
    monkeypatch.setattr(
        daily,
        "fetch_nifty500_universe",
        lambda *args, **kwargs: (pd.DataFrame({"Ticker": ["ABC.NS"]}), {}),
    )
    monkeypatch.setattr(daily, "load_price_partitions", lambda root: prices.copy())
    monkeypatch.setattr(
        daily, "update_tickers",
        lambda *args, **kwargs: [{"ticker": "fixture", "status": "stubbed"}],
    )
    monkeypatch.setattr(daily, "build_data_quality_report", lambda *args, **kwargs: None)

    def audit(frame, threshold):
        result = frame.copy()
        result["price_quality_flag"] = False
        return result, {
            "rows_audited": len(result),
            "extreme_moves": 0,
            "corporate_action_matched_moves": 0,
            "unexplained_moves": 0,
            "quarantined_tickers": [],
        }

    quality_module = importlib.import_module("quantedge.data.audit_price_quality")
    monkeypatch.setattr(quality_module, "audit_price_quality", audit)
    monkeypatch.setattr(
        daily,
        "clean_price_data",
        lambda frame, calendar, **kwargs: (frame.copy(), {"invalid_rows": 0}),
    )

    result = daily.run_daily_pipeline("fixture-settings.yaml")

    assert result["status"] == "no_new_nifty_bar"
    report = tmp_path / "reports/data_quality" / f"price_quality_{pd.Timestamp.now(tz='Asia/Kolkata'):%Y%m%d}.md"
    rendered = report.read_text(encoding="utf-8")
    assert rendered.startswith("# Price quality audit\n\n")
    assert r"\n" not in rendered
    assert (tmp_path / "data/cache/full_refresh_state.json").exists()


def test_monthly_entrypoint_fails_closed_before_data_or_training_io(monkeypatch):
    monthly = importlib.import_module("quantedge.pipeline.run_monthly_retraining")
    settings = {
        "research_gates": {
            "holdout_isolation_verified": True,
            "price_reconciliation_verified": True,
            "price_acceptance_rule_verified": False,
            "row_window_quarantine_verified": False,
        }
    }
    monkeypatch.setattr(monthly, "load_settings", lambda _: settings)
    monkeypatch.setattr(
        monthly,
        "load_price_partitions",
        lambda *args, **kwargs: pytest.fail("monthly entrypoint must stop before loading data"),
    )
    monkeypatch.setattr(
        monthly,
        "train_lightgbm",
        lambda *args, **kwargs: pytest.fail("monthly entrypoint must not train"),
    )

    with pytest.raises(RuntimeError, match="research gates 1-4"):
        monthly.run_monthly_retraining("fixture-settings.yaml")
