import json

import pandas as pd
import pytest

from quantedge.pipeline.run_monthly_retraining import (
    select_evaluation_development,
    write_json_once,
)


def test_evaluation_development_excludes_embargo_and_any_label_reaching_holdout():
    data = pd.DataFrame({
        "Date": pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-03", "2020-01-04"]),
        "exit_date": pd.to_datetime(["2020-01-04", "2020-01-05", "2020-01-06", "2020-01-07"]),
        "label": [0, 1, 0, 1],
    })
    manifest = {"holdout_start": "2020-01-06", "embargo_start": "2020-01-03"}
    dev = select_evaluation_development(data, manifest)
    assert dev.Date.tolist() == [pd.Timestamp("2020-01-01"), pd.Timestamp("2020-01-02")]
    assert (dev.Date < pd.Timestamp(manifest["holdout_start"])).all()
    assert (dev.exit_date < pd.Timestamp(manifest["holdout_start"])).all()


def test_evaluation_development_fails_closed_without_label_window():
    data = pd.DataFrame({"Date": pd.to_datetime(["2020-01-01"]), "label": [1]})
    with pytest.raises(ValueError, match="label-window"):
        select_evaluation_development(data, {"holdout_start": "2020-02-01", "embargo_start": "2020-01-20"})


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


def test_manifest_development_cutoff_excludes_holdout_and_later_rows():
    data = pd.DataFrame({
        "Date": pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-03", "2020-01-04"]),
        "exit_date": pd.to_datetime(["2020-01-02", "2020-01-03", "2020-01-04", "2020-01-05"]),
        "label": [0, 1, 0, 1],
    })
    manifest = {"holdout_start": "2020-01-03", "holdout_end": "2020-01-03", "embargo_start": "2020-01-02"}
    bounded = data.loc[data.Date <= pd.Timestamp(manifest["holdout_end"])]
    dev = select_evaluation_development(bounded, manifest)
    assert dev.Date.tolist() == [pd.Timestamp("2020-01-01")]
    assert bounded.Date.max() == pd.Timestamp("2020-01-03")
