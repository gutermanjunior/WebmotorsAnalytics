"""Carregamento e validação da configuração TOML."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class AppConfig:
    """Configuração validada da aplicação."""

    project_dir: Path
    url: str
    interval_seconds: float
    element_timeout_seconds: float
    views_xpath: str
    login_url_fragments: tuple[str, ...]
    headless: bool
    profile_directory: Path
    history_file: Path
    log_file: Path
    log_level: str

    telegram_enabled: bool = True
    email_enabled: bool = True
    notify_startup: bool = True
    notify_manual_shutdown: bool = True

    @property
    def data_dir(self) -> Path:
        return self.history_file.parent


def _resolve(project_dir: Path, value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else project_dir / path


def load_config(path: Path) -> AppConfig:
    """Carrega o TOML e rejeita configurações incompletas ou inválidas."""
    with path.open("rb") as file:
        raw = tomllib.load(file)

    monitor = raw.get("monitor", {})
    browser = raw.get("browser", {})
    storage = raw.get("storage", {})
    notifications = raw.get("notifications", {})
    telegram_enabled = notifications.get("telegram_enabled", True)
    email_enabled = notifications.get("email_enabled", True)
    notify_startup = notifications.get("notify_startup", True)
    notify_manual_shutdown = notifications.get("notify_manual_shutdown", True)
    if not all(
        isinstance(value, bool)
        for value in (
            telegram_enabled,
            email_enabled,
            notify_startup,
            notify_manual_shutdown,
        )
    ):
        raise ValueError("As opções de notificações devem ser booleanas.")

    url = str(monitor.get("url", "")).strip()
    xpath = str(monitor.get("views_xpath", "")).strip()
    interval = float(monitor.get("interval_seconds", 0))
    timeout = float(monitor.get("element_timeout_seconds", 0))
    level = str(storage.get("log_level", "INFO")).upper()

    if not url.startswith(("https://", "http://")):
        raise ValueError("monitor.url deve ser uma URL HTTP ou HTTPS.")
    if interval < 30:
        raise ValueError("monitor.interval_seconds deve ser >= 30.")
    if timeout <= 0:
        raise ValueError("monitor.element_timeout_seconds deve ser positivo.")
    if not xpath:
        raise ValueError("monitor.views_xpath não pode ser vazio.")
    if level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        raise ValueError("storage.log_level inválido.")

    project_dir = path.resolve().parent.parent
    return AppConfig(
        project_dir=project_dir,
        url=url,
        interval_seconds=interval,
        element_timeout_seconds=timeout,
        views_xpath=xpath,
        login_url_fragments=tuple(
            str(item).lower() for item in monitor.get("login_url_fragments", [])
        ),
        headless=bool(browser.get("headless", False)),
        profile_directory=_resolve(
            project_dir,
            str(browser.get("profile_directory", "data/browser_profile")),
        ),
        history_file=_resolve(
            project_dir,
            str(storage.get("history_file", "data/historico_visitas.txt")),
        ),
        log_file=_resolve(
            project_dir,
            str(storage.get("log_file", "logs/monitor.log")),
        ),
        log_level=level,
        telegram_enabled=telegram_enabled,
        email_enabled=email_enabled,
        notify_startup=notify_startup,
        notify_manual_shutdown=notify_manual_shutdown,
    )
