import pytest

from webmotors_analytics.config import load_config


def _write_config(path, interval=60):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"""
[monitor]
url = "https://example.com"
interval_seconds = {interval}
element_timeout_seconds = 10
views_xpath = "//strong"

[browser]
headless = false
profile_directory = "data/profile"

[storage]
history_file = "data/history.txt"
log_file = "logs/app.log"
log_level = "INFO"
""",
        encoding="utf-8",
    )


def test_load_config(tmp_path):
    config_file = tmp_path / "config" / "config.toml"
    _write_config(config_file)

    config = load_config(config_file)

    assert config.interval_seconds == 60
    assert config.history_file == tmp_path / "data" / "history.txt"


def test_reject_interval_below_minimum(tmp_path):
    config_file = tmp_path / "config" / "config.toml"
    _write_config(config_file, interval=10)

    with pytest.raises(ValueError):
        load_config(config_file)
