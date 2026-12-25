"""Agendamento periódico baseado em relógio monotônico."""

from __future__ import annotations

import math
import time
from collections.abc import Callable


def wait_for_next_slot(
    deadline: float,
    interval: float,
    *,
    monotonic: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> float:
    """Espera até o prazo e retorna o próximo prazo futuro.

    Prazos perdidos durante uma coleta ou atualização são descartados.
    O agendador não executa consultas em rajada para compensar atrasos.
    """
    if interval <= 0:
        raise ValueError("interval deve ser positivo.")

    remaining = deadline - monotonic()
    if remaining > 0:
        sleep(remaining)

    now = monotonic()
    next_deadline = deadline + interval

    if next_deadline <= now:
        missed_slots = math.floor((now - next_deadline) / interval) + 1
        next_deadline += missed_slots * interval

    return next_deadline
