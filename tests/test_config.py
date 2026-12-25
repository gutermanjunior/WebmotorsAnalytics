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


def test_lifecycle_config_defaults_and_flags(tmp_path):
    config_file = tmp_path / "config/config.toml"
    _write_config(config_file)
    config = load_config(config_file)
    assert config.notify_startup and config.notify_manual_shutdown
    with config_file.open("a") as f:
        f.write(
            "\n[notifications]\nnotify_startup=false\nnotify_manual_shutdown=true\n"
        )
    config = load_config(config_file)
    assert not config.notify_startup and config.notify_manual_shutdown


@pytest.mark.parametrize("key", ["notify_startup", "notify_manual_shutdown"])
def test_lifecycle_rejects_nonboolean_flag(tmp_path, key):
    config_file = tmp_path / "config/config.toml"
    _write_config(config_file)
    with config_file.open("a") as f:
        f.write(f'\n[notifications]\n{key}="false"\n')
    with pytest.raises(ValueError, match="booleanas"):
        load_config(config_file)
