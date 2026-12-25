import pytest

from webmotors_analytics.migration import migrate
from webmotors_analytics.storage import HistoryStore


def _legacy_line(timestamp: str, views: int, delta: str = "-") -> str:
    return f"{timestamp} | {views} | {delta}\n"


def test_migration_preserves_source_and_sorts_records(tmp_path):
    source = tmp_path / "historico_visitas.txt"
    destination = tmp_path / "data" / "historico_visitas.txt"
    original = (
        "Data | Visualizações | Variação\n"
        + _legacy_line("25/12/2026 09:02:00", 44, "+2")
        + _legacy_line("25/12/2026 09:01:00", 42)
    )
    source.write_text(original, encoding="utf-8")

    imported, skipped = migrate(source, destination)

    assert (imported, skipped) == (2, 0)
    assert source.read_text(encoding="utf-8") == original

    rows = [
        line
        for line in destination.read_text(encoding="utf-8").splitlines()
        if (
            "|" in line
            and not line.startswith("#")
            and not line.lower().startswith(("data", "timestamp"))
        )
    ]
    assert len(rows) == 2
    assert "09:01:00" in rows[0]
    assert "09:02:00" in rows[1]


def test_migration_is_idempotent(tmp_path):
    source = tmp_path / "legacy.txt"
    destination = tmp_path / "data" / "history.txt"
    source.write_text(
        _legacy_line("25/12/2026 09:01:00", 42),
        encoding="utf-8",
    )

    assert migrate(source, destination) == (1, 0)
    first_content = destination.read_text(encoding="utf-8")

    assert migrate(source, destination) == (0, 1)
    assert destination.read_text(encoding="utf-8") == first_content


def test_migration_creates_backup_without_overwriting_it(tmp_path):
    source = tmp_path / "legacy.txt"
    destination = tmp_path / "history.txt"
    source.write_text(
        _legacy_line("25/12/2026 09:01:00", 42),
        encoding="utf-8",
    )
    destination.write_text(
        "Timestamp | Views | Delta\n2026-12-25T08:00:00+00:00 | 40 | -\n",
        encoding="utf-8",
    )

    original_destination = destination.read_bytes()
    migrate(source, destination)

    backup = destination.with_suffix(".txt.bak")
    assert backup.read_bytes() == original_destination

    # Uma nova observação exigiria outra reescrita; o backup existente
    # não pode ser sobrescrito silenciosamente.
    with source.open("a", encoding="utf-8") as file:
        file.write(_legacy_line("25/12/2026 09:02:00", 43, "+1"))

    with pytest.raises(FileExistsError):
        migrate(source, destination)


def test_migration_rejects_same_source_and_destination(tmp_path):
    source = tmp_path / "history.txt"
    source.write_text("legacy\n", encoding="utf-8")

    with pytest.raises(ValueError):
        migrate(source, source)


def test_migration_missing_source_is_a_noop(tmp_path):
    destination = tmp_path / "data" / "history.txt"

    assert migrate(tmp_path / "missing.txt", destination) == (0, 0)
    assert not destination.exists()


def test_migration_ignores_invalid_legacy_rows(tmp_path):
    source = tmp_path / "legacy.txt"
    destination = tmp_path / "data" / "history.txt"
    source.write_text(
        "Data | Visualizações | Variação\n"
        "linha inválida\n" + _legacy_line("25/12/2026 09:01:00", 42),
        encoding="utf-8",
    )

    assert migrate(source, destination) == (1, 0)
    assert HistoryStore(destination).load_last_observation() is not None


def test_migration_reads_compact_destination(tmp_path):
    from datetime import UTC, datetime

    from webmotors_analytics.models import Observation

    source = tmp_path / "legacy.txt"
    destination = tmp_path / "history.txt"
    store = HistoryStore(destination)
    store.initialize()
    store.append(Observation(datetime(2026, 12, 25, 10, tzinfo=UTC), 44), None)
    source.write_text(_legacy_line("25/12/2026 09:01:00", 42), encoding="utf-8")
    assert migrate(source, destination) == (1, 0)
    from webmotors_analytics.storage import read_observations

    assert {item.views for item in read_observations(destination)} == {42, 44}
    assert migrate(source, destination) == (0, 1)
