"""Migração segura de históricos legados para o formato atual."""

from __future__ import annotations

import logging
import os
import tempfile
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from webmotors_analytics.models import Observation
from webmotors_analytics.storage import HEADER

LOGGER = logging.getLogger(__name__)

LegacyParser = Callable[[str], Observation | None]


def parse_legacy_line(line: str) -> Observation | None:
    """Interpreta uma linha antiga no formato brasileiro de data e hora.

    O histórico legado não registra fuso horário. Datas sem fuso são
    interpretadas no fuso local do computador que executa a migração.
    """
    parts = [part.strip() for part in line.split("|")]
    if len(parts) != 3:
        return None

    try:
        timestamp = datetime.strptime(parts[0], "%d/%m/%Y %H:%M:%S")
        views = int(parts[1])
    except ValueError:
        return None

    if views < 0:
        return None

    return Observation(timestamp=timestamp.astimezone(), views=views)


def parse_current_line(line: str) -> Observation | None:
    """Interpreta uma linha do histórico atual, em formato ISO 8601."""
    parts = [part.strip() for part in line.split("|")]
    if len(parts) != 3:
        return None

    try:
        timestamp = datetime.fromisoformat(parts[0])
        views = int(parts[1])
    except ValueError:
        return None

    if views < 0:
        return None

    return Observation(timestamp=timestamp, views=views)


def _read_observations(
    path: Path,
    parser: LegacyParser,
) -> list[Observation]:
    """Lê registros válidos, ignorando cabeçalhos e linhas malformadas."""
    if not path.exists():
        return []

    observations: list[Observation] = []
    with path.open("r", encoding="utf-8-sig") as file:
        for line_number, line in enumerate(file, start=1):
            stripped_line = line.strip()

            # Cabeçalhos e comentários não representam observações.
            if (
                not stripped_line
                or stripped_line.startswith("#")
                or stripped_line.lower().startswith(("data", "timestamp"))
            ):
                continue

            observation = parser(line)
            if observation is None:
                if "|" in line:
                    LOGGER.warning(
                        "Linha %d inválida ignorada em %s.",
                        line_number,
                        path,
                    )
                continue
            observations.append(observation)

    return observations


def _observation_key(observation: Observation) -> tuple[datetime, int]:
    """Gera chave de deduplicação baseada no instante absoluto e no contador."""
    timestamp = observation.timestamp
    if timestamp.tzinfo is None:
        timestamp = timestamp.astimezone()
    return (timestamp.astimezone().replace(microsecond=0), observation.views)


def _write_history_atomically(
    destination: Path,
    observations: list[Observation],
) -> None:
    """Grava o histórico em temporário e substitui o destino atomicamente."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".tmp",
            delete=False,
        ) as file:
            temporary_path = Path(file.name)
            file.write(HEADER)

            previous_views: int | None = None
            for observation in observations:
                timestamp = observation.timestamp
                if timestamp.tzinfo is None:
                    timestamp = timestamp.astimezone()

                delta = (
                    "-"
                    if previous_views is None
                    else f"{observation.views - previous_views:+d}"
                )
                file.write(
                    f"{timestamp.isoformat(timespec='seconds')} | "
                    f"{observation.views} | {delta}\n"
                )
                previous_views = observation.views

            file.flush()
            os.fsync(file.fileno())

        os.replace(temporary_path, destination)
        temporary_path = None

    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def migrate(source: Path, destination: Path) -> tuple[int, int]:
    """Mescla históricos, preserva a origem e evita duplicações.

    Returns:
        Tupla ``(imported, skipped)``. ``imported`` conta registros legados
        novos; ``skipped`` conta registros legados já presentes no destino.
    """
    source = Path(source)
    destination = Path(destination)

    if not source.exists():
        LOGGER.info("Histórico de origem não encontrado: %s", source)
        return 0, 0

    if source.resolve() == destination.resolve():
        raise ValueError("Origem e destino devem ser arquivos diferentes.")

    legacy = _read_observations(source, parse_legacy_line)
    current = _read_observations(destination, parse_current_line)

    merged_by_key = {_observation_key(item): item for item in current}

    imported = 0
    skipped = 0

    for observation in legacy:
        key = _observation_key(observation)
        if key in merged_by_key:
            skipped += 1
            continue

        merged_by_key[key] = observation
        imported += 1

    merged = sorted(
        merged_by_key.values(),
        key=lambda item: item.timestamp.timestamp(),
    )

    # Se a origem não acrescentou nada, não reescreve o destino.
    # Isso mantém a operação idempotente sem criar backups desnecessários.
    if imported == 0:
        LOGGER.info("Nenhum registro novo; destino mantido sem alterações.")
        return imported, skipped

    # Um backup nunca é sobrescrito silenciosamente.
    if destination.exists() and destination.stat().st_size > 0:
        backup = destination.with_suffix(destination.suffix + ".bak")
        if backup.exists():
            raise FileExistsError(f"Backup já existe; não será sobrescrito: {backup}")
        backup.write_bytes(destination.read_bytes())

    # Não cria um histórico vazio quando não há registros em nenhuma origem.
    if merged or destination.exists():
        _write_history_atomically(destination, merged)

    LOGGER.info(
        "Migração concluída: %d importados; %d duplicados ignorados.",
        imported,
        skipped,
    )
    return imported, skipped
