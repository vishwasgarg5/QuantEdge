from quantedge.config import load_settings


def test_settings_are_loaded_from_single_config():
    settings = load_settings()
    assert settings["labels"]["horizon_trading_days"] == 10
    assert settings["labels"]["target_return_pct"] == 5.0
    assert settings["selection"]["top_n"] == 5
    assert settings["features"]["fundamentals_enabled"] is False
