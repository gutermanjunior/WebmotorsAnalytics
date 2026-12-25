"""Persistência do histórico e recuperação da última observação válida."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from webmotors_analytics.models import Observation

LOGGER = logging.getLogger(__name__)
HEADER = (
    "# WebmotorsAnalytics history v1\n"
    "# Timestamp (ISO 8601 with timezone) | Views | Delta\n"
    "Timestamp | Views | Delta\n"
    "------------------------------------------------------------\n"
)


class HistoryStore:
    """Armazena observações e recupera o último registro íntegro."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def initialize(self) -> None:
        """Cria o arquivo e o cabeçalho somente quando necessário."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists() or self.path.stat().st_size == 0:
            with self.path.open("w", encoding="utf-8", newline="\n") as file:
                file.write(HEADER)
                file.flush()

    def load_last_observation(self) -> Observation | None:
        """Lê o histórico de trás para frente e retorna o último registro válido."""
        if not self.path.exists():
            return None

        try:
            lines = self.path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeError):
            LOGGER.exception("Não foi possível ler o histórico: %s", self.path)
            raise

        for line in reversed(lines):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if line.strip().lower().startswith("timestamp"):
                continue

            parts = [part.strip() for part in line.split("|")]
            if len(parts) != 3:
                LOGGER.warning("Linha inválida ignorada no histórico: %r", line)
                continue

            timestamp_text, views_text, _delta_text = parts
            try:
                timestamp = datetime.fromisoformat(timestamp_text)
                views = int(views_text)
                if views < 0:
                    raise ValueError("O contador não pode ser negativo.")
            except ValueError:
                LOGGER.warning("Registro inválido ignorado no histórico: %r", line)
                continue

            return Observation(timestamp=timestamp, views=views)

        return None

    def append(self, observation: Observation, delta: int | None) -> None:
        """Acrescenta uma observação e descarrega o buffer de escrita."""
        timestamp = observation.timestamp.isoformat(timespec="seconds")
        delta_text = "-" if delta is None else f"{delta:+d}"
        line = f"{timestamp} | {observation.views} | {delta_text}\n"

        with self.path.open("a", encoding="utf-8", newline="\n") as file:
            file.write(line)
            file.flush()
