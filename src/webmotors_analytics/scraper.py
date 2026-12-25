"""Extração e validação do contador de visualizações."""

from __future__ import annotations

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support.ui import WebDriverWait

from webmotors_analytics.config import AppConfig


class ScraperError(RuntimeError):
    """Erro de extração ou validação do contador."""


class AmbiguousTargetError(ScraperError):
    """O seletor encontrou mais de um contador."""


def get_views(driver: WebDriver, config: AppConfig) -> int:
    """Extrai o contador somente quando o seletor identifica um elemento."""
    try:
        WebDriverWait(driver, config.element_timeout_seconds).until(
            lambda current: (
                len(current.find_elements(By.XPATH, config.views_xpath)) >= 1
            )
        )
    except TimeoutException as exc:
        raise ScraperError("Contador de visualizações não encontrado.") from exc

    elements = driver.find_elements(By.XPATH, config.views_xpath)
    if len(elements) != 1:
        raise AmbiguousTargetError(
            f"Esperado exatamente um contador; encontrados {len(elements)}. "
            "Restrinja views_xpath ao anúncio correto."
        )

    raw_value = elements[0].text.strip()
    normalized = raw_value.replace(".", "").replace(",", "")
    if not normalized.isdigit():
        raise ScraperError(f"Valor de visualizações inválido: {raw_value!r}")

    return int(normalized)
