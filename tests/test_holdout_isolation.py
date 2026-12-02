import json

import pandas as pd
import pytest

from quantedge.pipeline.run_monthly_retraining import (
    assert_research_gates_verified,
    select_evaluation_development,
    write_json_once,
)


def settings():
    return {
        "validation": {"walk_forward_gap_days": 10},
        "labels": {"horizon_trading_days": 10},
    }


def test_evaluation_development_excludes_embargo_and_any_label_reaching_holdout():
    sessions = pd.bdate_range("2020-01-01", periods=40)
    holdout_start = sessions[25]
    data = pd.DataFrame({
        "Date": [sessions[12], sessions[13], sessions[14], sessions[15]],
        "exit_date": [sessions[24], sessions[25], sessions[26], sessions[27]],
        "label": [0, 1, 0, 1],
    })
    manifest = {"holdout_start": holdout_start, "embargo_start": sessions[14]}
    dev = select_evaluation_development(data, manifest, settings(), sessions)
    assert dev.Date.tolist() == [sessions[12]]
    assert (dev.Date < sessions[14]).all()
    assert (dev.exit_date < holdout_start).all()


def test_manifest_embargo_must_cover_label_maturity_and_configured_gap():
    sessions = pd.bdate_range("2020-01-01", periods=40)
    holdout_start = sessions[25]
    data = pd.DataFrame({
        "Date": [sessions[10], sessions[11]],
        "exit_date": [sessions[20], sessions[21]],
    })
    # Eleven complete sessions are required (max(10, horizon + 1)).
    manifest = {"holdout_start": holdout_start, "embargo_start": sessions[15]}
    with pytest.raises(RuntimeError, match="shorter than the configured"):
        select_evaluation_development(data, manifest, settings(), sessions)


def test_development_row_at_exact_embargo_boundary_is_excluded():
    sessions = pd.bdate_range("2020-01-01", periods=40)
    holdout_start = sessions[25]
    embargo_start = sessions[14]
    data = pd.DataFrame({
        "Date": [sessions[13], embargo_start],
        "exit_date": [sessions[20], sessions[20]],
    })
    manifest = {
        "holdout_start": holdout_start,
        "embargo_start": embargo_start,
        "development_end": sessions[13],
    }
    dev = select_evaluation_development(data, manifest, settings(), sessions)
    assert dev.Date.tolist() == [sessions[13]]


def test_development_label_ending_on_holdout_start_is_excluded():
    sessions = pd.bdate_range("2020-01-01", periods=40)
    holdout_start = sessions[25]
    data = pd.DataFrame({
        "Date": [sessions[10], sessions[11]],
        "exit_date": [holdout_start - pd.offsets.BDay(1), holdout_start],
    })
    manifest = {"holdout_start": holdout_start, "embargo_start": sessions[14]}
    dev = select_evaluation_development(data, manifest, settings(), sessions)
    assert dev.Date.tolist() == [sessions[10]]


def test_selector_fails_closed_when_holdout_start_is_missing_from_calendar():
    sessions = pd.bdate_range("2020-01-01", periods=40)
    data = pd.DataFrame({
        "Date": [sessions[10]],
        "exit_date": [sessions[20]],
    })
    manifest = {"holdout_start": pd.Timestamp("2020-03-02"), "embargo_start": sessions[14]}
    with pytest.raises((RuntimeError, ValueError)):
        select_evaluation_development(data, manifest, settings(), sessions)


def test_evaluation_development_fails_closed_without_label_window():
    data = pd.DataFrame({"Date": pd.to_datetime(["2020-01-01"]), "label": [1]})
    with pytest.raises(ValueError, match="label-window"):
        select_evaluation_development(
            data,
            {"holdout_start": "2020-02-01", "embargo_start": "2020-01-20"},
            settings(),
            pd.bdate_range("2020-01-01", periods=40),
        )


def test_holdout_result_writer_is_write_once(tmp_path):
    target = tmp_path / "holdout_result.json"
    write_json_once(target, {"evaluated_once": True, "precision_at_5": 0.2})
    original = target.read_text()
    with pytest.raises(FileExistsError):
        write_json_once(target, {"evaluated_once": True, "precision_at_5": 0.9})
    assert target.read_text() == original
    assert json.loads(original)["precision_at_5"] == 0.2


def test_write_once_refuses_existing_file_without_temp_artifacts(tmp_path):
    target = tmp_path / "holdout_result.json"
    target.write_text('{"locked": true}')
    with pytest.raises(FileExistsError):
        write_json_once(target, {"locked": False})
    assert target.read_text() == '{"locked": true}'
    assert [p.name for p in tmp_path.iterdir()] == ["holdout_result.json"]


def test_training_gate_requires_all_four_research_items():
    with pytest.raises(RuntimeError, match="research gates 1-4"):
        assert_research_gates_verified({"research_gates": {
            "holdout_isolation_verified": True,
            "price_reconciliation_verified": True,
            "price_acceptance_rule_verified": False,
            "row_window_quarantine_verified": True,
        }})


def test_training_gate_passes_only_when_all_four_are_true():
    assert_research_gates_verified({"research_gates": {
        "holdout_isolation_verified": True,
        "price_reconciliation_verified": True,
        "price_acceptance_rule_verified": True,
        "row_window_quarantine_verified": True,
    }})


def test_research_gate_flags_are_separate_from_validation_settings():
    from pathlib import Path
    import yaml

    config = yaml.safe_load(Path("config/settings.yaml").read_text(encoding="utf-8"))
    assert config["validation"]["n_splits"] == 5
    assert config["validation"]["min_train_days"] == 756
    assert config["validation"]["holdout_years"] == 3
    assert set(config["research_gates"]) == {
        "holdout_isolation_verified",
        "price_reconciliation_verified",
        "price_acceptance_rule_verified",
        "row_window_quarantine_verified",
    }
    assert config["research_gates"] == {
        "holdout_isolation_verified": True,
        "price_reconciliation_verified": False,
        "price_acceptance_rule_verified": False,
        "row_window_quarantine_verified": False,
    }
