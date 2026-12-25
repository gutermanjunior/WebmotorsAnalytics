"""Inicialização e configuração do Chrome."""

from selenium import webdriver

from webmotors_analytics.config import AppConfig


def create_driver(config: AppConfig) -> webdriver.Chrome:
    """Cria Chrome com perfil dedicado e persistente."""
    config.profile_directory.mkdir(parents=True, exist_ok=True)

    options = webdriver.ChromeOptions()
    options.headless = config.headless
    options.add_argument(f"--user-data-dir={config.profile_directory.resolve()}")
    options.add_argument("--disable-notifications")
    options.add_argument("--no-first-run")
    options.add_argument("--no-default-browser-check")

    return webdriver.Chrome(options=options)
