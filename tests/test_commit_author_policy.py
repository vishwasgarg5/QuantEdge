import importlib.util
from pathlib import Path

_POLICY_PATH = Path(__file__).resolve().parents[1] / "scripts" / "check_commit_author_policy.py"
_SPEC = importlib.util.spec_from_file_location("quantedge_commit_author_policy", _POLICY_PATH)
_POLICY = importlib.util.module_from_spec(_SPEC)
assert _SPEC is not None and _SPEC.loader is not None
_SPEC.loader.exec_module(_POLICY)

author_is_allowed = _POLICY.author_is_allowed
is_generated_output = _POLICY.is_generated_output


def test_source_and_test_changes_allow_connected_agent_author():
    assert author_is_allowed("Vishwas Garg", ["src/quantedge/module.py", "tests/test_module.py"])
    assert author_is_allowed("github-actions[bot]", ["src/quantedge/module.py"])


def test_generated_data_and_outputs_are_bot_only():
    assert author_is_allowed("github-actions[bot]", ["reports/data_quality/report.json"])
    assert not author_is_allowed("Vishwas Garg", ["reports/data_quality/report.json"])
    assert not author_is_allowed("Vishwas Garg", ["data/prices/symbol=ABC/part.parquet"])


def test_unknown_author_is_rejected_for_source_and_generated_paths():
    assert not author_is_allowed("external-contributor", ["src/quantedge/module.py"])
    assert not author_is_allowed("external-contributor", ["models/champion_metadata.json"])


def test_generated_path_detection_normalizes_leading_dot_slash():
    assert is_generated_output("./reports/daily.json")
    assert not is_generated_output("src/reports_parser.py")
