from datetime import UTC, datetime

from webmotors_analytics.models import Observation
from webmotors_analytics.storage import HistoryStore


def test_history_initialization_and_append(tmp_path):
    path = tmp_path / "historico_visitas.txt"
    store = HistoryStore(path)
    store.initialize()

    store.append(
        Observation(datetime(2026, 12, 25, 9, 0, tzinfo=UTC), 42),
        None,
    )
    store.append(
        Observation(datetime(2026, 12, 25, 9, 1, tzinfo=UTC), 44),
        2,
    )

    last = store.load_last_observation()
    assert last is not None
    assert last.views == 44


def test_load_last_valid_ignores_corrupt_trailing_line(tmp_path):
    path = tmp_path / "historico_visitas.txt"
    store = HistoryStore(path)
    store.initialize()
    store.append(
        Observation(datetime(2026, 12, 25, 9, 0, tzinfo=UTC), 45),
        None,
    )
    with path.open("a", encoding="utf-8") as file:
        file.write("linha incompleta\n")

    last = store.load_last_observation()
    assert last is not None
    assert last.views == 45


def test_existing_history_is_not_overwritten(tmp_path):
    path = tmp_path / "historico_visitas.txt"
    store = HistoryStore(path)
    store.initialize()
    store.append(
        Observation(datetime(2026, 12, 25, 9, 0, tzinfo=UTC), 42),
        None,
    )
    before = path.read_text(encoding="utf-8")
    store.initialize()
    assert path.read_text(encoding="utf-8") == before
