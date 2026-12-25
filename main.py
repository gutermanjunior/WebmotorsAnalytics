"""Ponto de entrada do WebmotorsAnalytics."""

from __future__ import annotations

import logging
from pathlib import Path

from webmotors_analytics.authentication import wait_for_manual_authentication
from webmotors_analytics.browser import create_driver
from webmotors_analytics.config import load_config
from webmotors_analytics.lifecycle import MonitorSession
from webmotors_analytics.logging_config import configure_logging
from webmotors_analytics.monitor import run_monitor
from webmotors_analytics.notifier import Notifier
from webmotors_analytics.storage import HistoryStore


def main() -> int:
    """Carrega a configuração, inicializa recursos e executa o monitor."""
    project_dir = Path(__file__).resolve().parent
    config = load_config(project_dir / "config" / "config.toml")

    config.data_dir.mkdir(parents=True, exist_ok=True)
    config.log_file.parent.mkdir(parents=True, exist_ok=True)
    config.history_file.parent.mkdir(parents=True, exist_ok=True)

    configure_logging(config.log_file, config.log_level)
    logger = logging.getLogger(__name__)

    history = HistoryStore(config.history_file)
    history.initialize()
    previous = history.load_last_observation()

    if previous is None:
        logger.info("Nenhuma observação anterior válida encontrada.")
    else:
        logger.info(
            "Estado recuperado do histórico: %d visualizações em %s.",
            previous.views,
            previous.timestamp.isoformat(),
        )

    driver = None
    session = None
    try:
        session = MonitorSession(Notifier(config), config.interval_seconds)
        driver = create_driver(config)
        driver.get(config.url)

        if not wait_for_manual_authentication(driver, config):
            logger.error("Autenticação não foi concluída.")
            return 2

        run_monitor(driver, config, history, previous, session=session)
        return 0

    except KeyboardInterrupt:
        logger.info("Encerramento solicitado pelo usuário.")
        if session is not None:
            session.manual_shutdown()
        return 0
    except Exception:
        logger.exception("Falha não tratada na aplicação.")
        return 1
    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                logger.exception("Falha ao encerrar o navegador.")


if __name__ == "__main__":
    raise SystemExit(main())
