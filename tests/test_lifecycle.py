from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

import main as app
from webmotors_analytics.config import load_config
from webmotors_analytics.lifecycle import MonitorSession
from webmotors_analytics.models import Observation
from webmotors_analytics.monitor import process_observation
from webmotors_analytics.scraper import ScraperError
from webmotors_analytics.storage import HistoryStore


def obs(views, hour=10):
    return Observation(datetime(2026, 12, 25, hour, tzinfo=UTC), views)


def test_session_uses_first_new_observation_and_monotonic_duration(tmp_path):
    store = HistoryStore(tmp_path / "history.txt")
    store.initialize()
    before = obs(43, 8)
    store.append(before, None)
    notifier = Mock()
    # Creation at 10 s, first valid at 50 s, Ctrl+C at 3721 s.
    with patch("webmotors_analytics.lifecycle.time") as clock:
        clock.monotonic.side_effect = [10, 50, 3721]
        session = MonitorSession(notifier, 60)
        first = obs(45)
        previous = process_observation(first, before, store, notifier, session=session)
        previous = process_observation(
            obs(45, 11), previous, store, notifier, session=session
        )
        last = obs(44, 9)  # wall clock moved backwards
        process_observation(last, previous, store, notifier, session=session)
        session.manual_shutdown()
        session.manual_shutdown()

    notifier.notify_startup.assert_called_once_with(first, 60)
    notifier.notify_change.assert_any_call(before, first)
    notifier.notify_manual_shutdown.assert_called_once_with(first, last, 3671)
    assert store.load_last_observation() == last
    assert notifier.notify_change.call_count == 2


def test_equal_to_historical_value_starts_session_without_rewriting(tmp_path):
    store = HistoryStore(tmp_path / "history.txt")
    store.initialize()
    saved = obs(43, 8)
    store.append(saved, None)
    before = store.path.read_bytes()
    notifier = Mock()
    session = MonitorSession(notifier, 60)
    first = obs(43, 10)
    process_observation(first, saved, store, notifier, session=session)
    notifier.notify_startup.assert_called_once_with(first, 60)
    notifier.notify_change.assert_not_called()
    assert store.path.read_bytes() == before


def test_persistence_error_does_not_start_session():
    history = Mock()
    history.append.side_effect = OSError("disk full")
    notifier = Mock()
    session = MonitorSession(notifier, 60)
    with pytest.raises(OSError):
        process_observation(obs(43), None, history, notifier, session=session)
    notifier.notify_startup.assert_not_called()
    assert session.first is None


def test_interruption_during_change_notification_keeps_last_valid():
    notifier = Mock()
    session = MonitorSession(notifier, 60)
    history = Mock()
    first = obs(43)
    process_observation(first, None, history, notifier, session=session)
    notifier.notify_change.side_effect = KeyboardInterrupt
    last = obs(44)
    with pytest.raises(KeyboardInterrupt):
        process_observation(last, first, history, notifier, session=session)
    session.manual_shutdown()
    assert notifier.notify_manual_shutdown.call_args.args[:2] == (first, last)


@pytest.fixture
def app_config(tmp_path):
    original = load_config(Path(__file__).parents[1] / "config/config.toml")
    return replace(
        original,
        project_dir=tmp_path,
        history_file=tmp_path / "data/history.txt",
        log_file=tmp_path / "logs/monitor.log",
    )


def test_main_ctrl_c_before_valid_read(app_config):
    # Even a recovered counter cannot be presented as a live reading.
    store = HistoryStore(app_config.history_file)
    store.initialize()
    store.append(obs(42), None)
    with (
        patch("main.load_config", return_value=app_config),
        patch("main.configure_logging"),
        patch("main.Notifier") as factory,
        patch("main.create_driver") as driver,
        patch("main.wait_for_manual_authentication", side_effect=KeyboardInterrupt),
    ):
        assert app.main() == 0
    factory.return_value.notify_startup.assert_not_called()
    args = factory.return_value.notify_manual_shutdown.call_args.args
    assert args[:2] == (None, None)
    assert args[2] >= 0
    driver.return_value.quit.assert_called_once()


def test_main_ctrl_c_after_valid_reads(app_config):
    with (
        patch("main.load_config", return_value=app_config),
        patch("main.configure_logging"),
        patch("main.Notifier") as factory,
        patch("main.create_driver") as driver,
        patch("main.wait_for_manual_authentication", return_value=True),
        patch("webmotors_analytics.monitor.is_login_page", return_value=False),
        patch(
            "webmotors_analytics.monitor.get_views",
            side_effect=[ScraperError("missing"), 43, 43, 44, KeyboardInterrupt],
        ),
        patch("webmotors_analytics.monitor.wait_for_next_slot", return_value=120),
    ):
        assert app.main() == 0
    notifier = factory.return_value
    notifier.notify_startup.assert_called_once()
    notifier.notify_change.assert_called_once()
    notifier.notify_manual_shutdown.assert_called_once()
    first, last, elapsed = notifier.notify_manual_shutdown.call_args.args
    assert (first.views, last.views) == (43, 44)
    assert elapsed >= 0
    driver.return_value.quit.assert_called_once()
    assert HistoryStore(app_config.history_file).load_last_observation().views == 44


@pytest.mark.parametrize("authenticated, expected", [(False, 2), (True, 1)])
def test_failed_auth_or_fatal_error_is_not_manual(app_config, authenticated, expected):
    with (
        patch("main.load_config", return_value=app_config),
        patch("main.configure_logging"),
        patch("main.Notifier") as factory,
        patch("main.create_driver") as driver,
        patch("main.wait_for_manual_authentication", return_value=authenticated),
        patch("main.run_monitor", side_effect=RuntimeError("fatal")),
    ):
        assert app.main() == expected
    factory.return_value.notify_startup.assert_not_called()
    factory.return_value.notify_manual_shutdown.assert_not_called()
    driver.return_value.quit.assert_called_once()
