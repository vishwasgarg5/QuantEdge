from pathlib import Path

import yaml


def test_monthly_model_training_is_blocked_until_research_gates_are_verified():
    workflow_path = Path(".github/workflows/bootstrap.yml")
    workflow = yaml.safe_load(workflow_path.read_text(encoding="utf-8"))

    assert workflow["jobs"]["monthly-retrain"]["if"] is False
