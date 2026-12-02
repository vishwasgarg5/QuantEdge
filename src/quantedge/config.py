"""Load the single source of truth for QuantEdge settings."""
from pathlib import Path
from typing import Any

import yaml


def load_settings(path: str | Path = "config/settings.yaml") -> dict[str, Any]:
    """Load project settings from YAML and reject an empty or malformed config."""
    config_path = Path(path)
    with config_path.open("r", encoding="utf-8") as stream:
        settings = yaml.safe_load(stream)
    if not isinstance(settings, dict) or not settings:
        raise ValueError(f"Settings file is empty or invalid: {config_path}")
    return settings
