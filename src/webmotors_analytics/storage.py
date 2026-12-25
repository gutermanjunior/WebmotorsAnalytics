"""Histórico de eventos legível, compatível com formatos anteriores."""

from __future__ import annotations

import logging
import os
import re
from datetime import datetime
from pathlib import Path

from webmotors_analytics.models import Observation

LOGGER = logging.getLogger(__name__)
# Mantido para o utilitário de migração, que preserva todas as amostras.
HEADER = (
    "# WebmotorsAnalytics history v1\n"
    "# Timestamp (ISO 8601 with timezone) | Views | Delta\n"
    "Timestamp | Views | Delta\n"
    "------------------------------------------------------------\n"
)
COMPACT_HEADER = (
    "# WebmotorsAnalytics history v2\n# Date and UTC offset; Time | Views | Delta\n"
)
DAY_PATTERN = re.compile(r"^(\d{4}-\d{2}-\d{2}) ([+-]\d{2}:\d{2})$")
TIME_PATTERN = re.compile(r"^\d{2}:\d{2}:\d{2}$")


def _scan(path: Path) -> tuple[list[Observation], str | None]:
    """Lê registros ISO, brasileiros legados e compactos (inclusive mistos)."""
    observations: list[Observation] = []
    group: str | None = None
    if not path.exists():
        return observations, group

    with path.open(encoding="utf-8-sig") as file:
        for number, raw in enumerate(file, 1):
            line = raw.strip()
            if (
                not line
                or line.startswith("#")
                or line.lower().startswith(("timestamp", "data"))
                or set(line) == {"-"}
            ):
                continue
            day = DAY_PATTERN.fullmatch(line)
            if day:
                try:
                    datetime.fromisoformat(f"{day[1]}T00:00:00{day[2]}")
                except ValueError:
                    group = None
                else:
                    group = line
                    continue

            parts = [part.strip() for part in line.split("|")]
            try:
                timestamp_text, views_text, _ = parts
                if TIME_PATTERN.fullmatch(timestamp_text):
                    if group is None:
                        raise ValueError("Horário sem cabeçalho válido")
                    date, offset = group.split()
                    timestamp = datetime.fromisoformat(
                        f"{date}T{timestamp_text}{offset}"
                    )
                else:
                    # Uma linha completa encerra um possível grupo compacto.
                    group = None
                    try:
                        timestamp = datetime.fromisoformat(timestamp_text)
                    except ValueError:
                        timestamp = datetime.strptime(
                            timestamp_text, "%d/%m/%Y %H:%M:%S"
                        )
                if timestamp.tzinfo is None:
                    timestamp = timestamp.astimezone()
                views = int(views_text)
                if views < 0:
                    raise ValueError("Contador negativo")
            except ValueError:
                LOGGER.warning(
                    "Registro inválido ignorado no histórico (linha %d).", number
                )
                continue
            observations.append(Observation(timestamp, views))
    return observations, group


def read_observations(path: Path) -> list[Observation]:
    """Retorna as observações válidas na ordem em que estão no arquivo."""
    return _scan(path)[0]


class HistoryStore:
    """Acrescenta eventos e recupera a última observação persistida."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._group: str | None = None
        self._loaded = False

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists() or self.path.stat().st_size == 0:
            self.path.write_text(COMPACT_HEADER, encoding="utf-8")
        self._loaded = False

    def load_last_observation(self) -> Observation | None:
        observations, self._group = _scan(self.path)
        self._loaded = True
        return observations[-1] if observations else None

    def append(self, observation: Observation, delta: int | None) -> None:
        """Persiste só a referência inicial ou uma mudança de contador."""
        if delta == 0:
            return
        if not self._loaded:
            self.load_last_observation()
        timestamp = observation.timestamp
        if timestamp.tzinfo is None:
            timestamp = timestamp.astimezone()
        date = timestamp.date().isoformat()
        offset = timestamp.isoformat(timespec="seconds")[-6:]
        group = f"{date} {offset}"
        delta_text = "-" if delta is None else f"{delta:+d}"
        prefix = ""
        # Protege a última linha legada (ou truncada) sem quebra de linha.
        if self.path.exists() and self.path.stat().st_size:
            with self.path.open("rb") as existing:
                existing.seek(-1, 2)
                if existing.read(1) != b"\n":
                    prefix = "\n"
        if group != self._group:
            prefix += f"\n{group}\n"
        line = f"{timestamp:%H:%M:%S} | {observation.views} | {delta_text}\n"
        with self.path.open("a", encoding="utf-8", newline="\n") as file:
            file.write(prefix + line)
            file.flush()
            os.fsync(file.fileno())
        self._group = group
