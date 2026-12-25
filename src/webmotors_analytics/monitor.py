"""Orquestração do ciclo de coleta e atualização da página."""

from __future__ import annotations

import logging
import time
from datetime import datetime

from selenium.common.exceptions import WebDriverException
from selenium.webdriver.remote.webdriver import WebDriver

from webmotors_analytics.authentication import (
    is_login_page,
    wait_for_manual_authentication,
)
from webmotors_analytics.config import AppConfig
from webmotors_analytics.lifecycle import MonitorSession
from webmotors_analytics.models import Observation
from webmotors_analytics.notifier import Notifier
from webmotors_analytics.scheduler import wait_for_next_slot
from webmotors_analytics.scraper import ScraperError, get_views
from webmotors_analytics.storage import HistoryStore

LOGGER = logging.getLogger(__name__)


def process_observation(
    observation: Observation,
    previous: Observation | None,
    history: HistoryStore,
    notifier: Notifier,
    *,
    session: MonitorSession | None = None,
) -> Observation:
    """Persiste primeiro; não gera evento/alerta se o contador não mudou."""
    delta = None if previous is None else observation.views - previous.views
    if delta != 0:
        history.append(observation, delta)

    # A sessão acompanha também leituras iguais e mantém o último valor
    # antes de uma eventual interrupção durante a entrega da notificação.
    if session is not None:
        session.record(observation)

    if delta == 0:
        return observation
    if previous is None:
        LOGGER.info("Primeira observação válida: %d visualizações.", observation.views)
    else:
        LOGGER.info(
            "Visualizações: %d -> %d (%+d).",
            previous.views,
            observation.views,
            delta,
        )
        notifier.notify_change(previous, observation)
    return observation


def run_monitor(
    driver: WebDriver,
    config: AppConfig,
    history: HistoryStore,
    previous: Observation | None,
    *,
    session: MonitorSession | None = None,
) -> None:
    """Executa coleta periódica, preservando continuidade entre execuções."""
    last_observation = previous
    if session is None:
        session = MonitorSession(Notifier(config), config.interval_seconds)
    notifier = session.notifier

    # O primeiro ciclo começa imediatamente; os seguintes usam prazos
    # monotônicos calculados a partir do início do monitoramento.
    next_deadline = time.monotonic() + config.interval_seconds

    LOGGER.info(
        "Monitoramento iniciado; intervalo nominal: %.1f s.",
        config.interval_seconds,
    )

    while True:
        try:
            if is_login_page(driver, config):
                LOGGER.warning("Sessão aparentemente expirada.")
                if not wait_for_manual_authentication(driver, config):
                    LOGGER.error("Autenticação não validada; coleta suspensa.")
                    next_deadline = wait_for_next_slot(
                        next_deadline, config.interval_seconds
                    )
                    continue

            views = get_views(driver, config)
            observation = Observation(
                timestamp=datetime.now().astimezone(),
                views=views,
            )
            last_observation = process_observation(
                observation, last_observation, history, notifier, session=session
            )

        except ScraperError:
            LOGGER.exception("Falha de extração; observação descartada.")
        except WebDriverException:
            LOGGER.exception("Falha de comunicação com o navegador.")
            raise

        # Atualiza logo após a coleta. O tempo de refresh é consumido
        # dentro do intervalo nominal, em vez de ser somado a ele.
        try:
            driver.refresh()
        except WebDriverException:
            LOGGER.exception("Falha ao atualizar a página.")
            raise

        next_deadline = wait_for_next_slot(
            next_deadline,
            config.interval_seconds,
        )
