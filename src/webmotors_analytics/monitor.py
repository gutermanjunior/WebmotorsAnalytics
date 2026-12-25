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
from webmotors_analytics.models import Observation
from webmotors_analytics.scheduler import wait_for_next_slot
from webmotors_analytics.scraper import ScraperError, get_views
from webmotors_analytics.storage import HistoryStore

LOGGER = logging.getLogger(__name__)


def run_monitor(
    driver: WebDriver,
    config: AppConfig,
    history: HistoryStore,
    previous: Observation | None,
) -> None:
    """Executa coleta periódica, preservando continuidade entre execuções."""
    last_observation = previous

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
            delta = None if last_observation is None else views - last_observation.views

            # Persiste antes de atualizar o estado em memória.
            history.append(observation, delta)

            if last_observation is None:
                LOGGER.info("Primeira observação válida: %d visualizações.", views)
            else:
                LOGGER.info(
                    "Visualizações: %d -> %d (%+d).",
                    last_observation.views,
                    views,
                    delta,
                )

            last_observation = observation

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
