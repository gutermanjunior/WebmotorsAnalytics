"""Autenticação manual e detecção heurística de redirecionamento."""

from __future__ import annotations

import logging

from selenium.webdriver.remote.webdriver import WebDriver

from webmotors_analytics.config import AppConfig

LOGGER = logging.getLogger(__name__)


def is_login_page(driver: WebDriver, config: AppConfig) -> bool:
    """Verifica se a URL atual contém um fragmento configurado de login."""
    current_url = driver.current_url.lower()
    return any(fragment in current_url for fragment in config.login_url_fragments)


def wait_for_manual_authentication(
    driver: WebDriver,
    config: AppConfig,
) -> bool:
    """Solicita login manual e verifica se a URL deixou de indicar login."""
    if not is_login_page(driver, config):
        LOGGER.info("A página não aparenta ser uma tela de autenticação.")
        return True

    input(
        "Conclua o login no Chrome. Quando a página de anúncios estiver "
        "carregada, pressione Enter aqui..."
    )

    if is_login_page(driver, config):
        LOGGER.error("A URL ainda indica uma página de autenticação.")
        return False

    LOGGER.info("Autenticação manual aparentemente concluída.")
    return True
