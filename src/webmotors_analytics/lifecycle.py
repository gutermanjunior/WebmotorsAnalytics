"""Estado em memória para notificações de ciclo de vida."""

import time

from webmotors_analytics.models import Observation
from webmotors_analytics.notifier import Notifier


class MonitorSession:
    """A referência da sessão é a primeira leitura nova, não o histórico."""

    def __init__(self, notifier: Notifier, interval_seconds: float) -> None:
        self.notifier = notifier
        self.interval_seconds = interval_seconds
        self._created = time.monotonic()
        self._started: float | None = None
        self.first: Observation | None = None
        self.last: Observation | None = None
        self._closed = False

    def record(self, observation: Observation) -> None:
        """Atualiza o estado antes de enviar qualquer alerta de alteração."""
        self.last = observation
        if self.first is None:
            self.first = observation
            self._started = time.monotonic()
            self.notifier.notify_startup(observation, self.interval_seconds)

    def manual_shutdown(self) -> None:
        """Notifica uma única vez, inclusive se o login ainda não terminou."""
        if self._closed:
            return
        self._closed = True
        start = self._started if self._started is not None else self._created
        elapsed = max(0, int(time.monotonic() - start))
        self.notifier.notify_manual_shutdown(self.first, self.last, elapsed)
