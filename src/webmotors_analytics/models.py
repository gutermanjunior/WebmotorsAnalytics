"""Modelos de dados utilizados pela aplicação."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class Observation:
    """Uma observação válida do contador de visualizações."""

    timestamp: datetime
    views: int
