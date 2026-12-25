from datetime import UTC, datetime, timedelta, timezone
from unittest.mock import Mock

from webmotors_analytics.models import Observation
from webmotors_analytics.monitor import process_observation
from webmotors_analytics.storage import HistoryStore


def observation(day, hour, views, minute=0):
    return Observation(
        datetime(2026, 12, day, hour, minute, tzinfo=timezone(timedelta(hours=-3))),
        views,
    )


def test_only_changes_are_persisted_and_notified(tmp_path, caplog):
    store = HistoryStore(tmp_path / "history.txt")
    store.initialize()
    notifier = Mock()
    initial = observation(25, 10, 43)
    unchanged = observation(25, 11, 43)
    changed = observation(25, 13, 44)
    decreased = observation(26, 8, 42)
    previous = None
    with caplog.at_level("INFO"):
        previous = process_observation(initial, previous, store, notifier)
        before = store.path.read_bytes()
        previous = process_observation(unchanged, previous, store, notifier)
        assert store.path.read_bytes() == before
        notifier.notify_change.assert_not_called()
        previous = process_observation(changed, previous, store, notifier)
        previous = process_observation(decreased, previous, store, notifier)
    assert previous == decreased
    assert notifier.notify_change.call_count == 2
    notifier.notify_change.assert_any_call(unchanged, changed)
    assert "43 -> 44 (+1)" in caplog.text
    assert "44 -> 42 (-2)" in caplog.text
    assert "43 -> 43" not in caplog.text
    content = store.path.read_text()
    assert content.count("2026-12-25 -03:00") == 1
    assert "11:00:00" not in content
    assert "2026-12-26 -03:00" in content
    assert HistoryStore(store.path).load_last_observation() == decreased


def test_restart_preserves_old_history_and_avoids_duplicates(tmp_path, caplog):
    path = tmp_path / "history.txt"
    old = (
        "# WebmotorsAnalytics history v1\n"
        "Timestamp | Views | Delta\n"
        "------------------------------------------------------------\n"
        "2026-12-25T10:40:25-03:00 | 43 | -\n"
        "2026-12-25T13:23:25-03:00 | 44 | +1\n"
        "2026-12-25T13:39:25-03:00 | 44 | +0\n"
    )
    path.write_text(old, encoding="utf-8")
    store = HistoryStore(path)
    store.initialize()
    previous = store.load_last_observation()
    assert previous.views == 44
    assert not caplog.records
    notifier = Mock()
    current = observation(25, 14, 44)
    process_observation(current, previous, store, notifier)
    notifier.notify_change.assert_not_called()
    assert path.read_text() == old
    changed = observation(25, 15, 45)
    process_observation(changed, current, store, notifier)
    assert path.read_text().startswith(old)
    assert HistoryStore(path).load_last_observation() == changed
    restarted = HistoryStore(path)
    later = observation(25, 16, 46)
    process_observation(later, restarted.load_last_observation(), restarted, notifier)
    assert path.read_text().count("2026-12-25 -03:00") == 1


def test_legacy_and_partial_line_without_newline(tmp_path):
    path = tmp_path / "history.txt"
    path.write_text(
        "Data | Visualizações | Variação\n"
        "------------------------------------------------\n"
        "25/12/2026 09:00:00 | 42 | -",
        encoding="utf-8",
    )
    store = HistoryStore(path)
    assert store.load_last_observation().views == 42
    current = Observation(datetime(2026, 12, 25, 15, tzinfo=UTC), 43)
    store.append(current, 1)
    assert HistoryStore(path).load_last_observation() == current


def test_failed_persistence_does_not_notify(tmp_path):
    import pytest

    store = Mock()
    store.append.side_effect = OSError("disk full")
    notifier = Mock()
    with pytest.raises(OSError):
        process_observation(
            observation(25, 11, 44), observation(25, 10, 43), store, notifier
        )
    notifier.notify_change.assert_not_called()


def test_multiple_monitor_cycles(tmp_path):
    from pathlib import Path
    from unittest.mock import patch

    from webmotors_analytics.config import load_config
    from webmotors_analytics.monitor import run_monitor
    from webmotors_analytics.scraper import ScraperError

    config = load_config(Path(__file__).parents[1] / "config/config.toml")
    store = HistoryStore(tmp_path / "history.txt")
    store.initialize()
    driver = Mock()
    from pytest import raises

    with (
        patch("webmotors_analytics.monitor.Notifier") as factory,
        patch("webmotors_analytics.monitor.is_login_page", return_value=False),
        patch(
            "webmotors_analytics.monitor.get_views",
            side_effect=[43, 43, ScraperError("missing"), 44, KeyboardInterrupt],
        ),
        patch("webmotors_analytics.monitor.wait_for_next_slot", return_value=120),
        raises(KeyboardInterrupt),
    ):
        run_monitor(driver, config, store, None)
    assert factory.return_value.notify_change.call_count == 1
    assert store.load_last_observation().views == 44
    assert driver.refresh.call_count == 4
    assert (
        len(
            [
                line
                for line in store.path.read_text().splitlines()
                if "|" in line and not line.startswith("#")
            ]
        )
        == 2
    )
