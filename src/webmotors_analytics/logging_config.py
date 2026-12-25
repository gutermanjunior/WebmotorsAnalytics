"""Configuração do logging com rotação de arquivos."""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


def configure_logging(path: Path, level: str) -> None:
    """Configura saída no terminal e arquivo rotativo."""
    path.parent.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter(
        "%(asctime)s %(levelname)-8s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    root = logging.getLogger()
    root.setLevel(getattr(logging, level))
    root.handlers.clear()

    console = logging.StreamHandler()
    # Confirmações dos canais ficam no log técnico; falhas são visíveis.
    console.addFilter(
        lambda record: (
            not (
                record.name == "webmotors_analytics.notifier"
                and record.levelno < logging.WARNING
            )
        )
    )
    console.setFormatter(
        logging.Formatter("%(asctime)s %(message)s", datefmt="%H:%M:%S")
    )

    file_handler = RotatingFileHandler(
        path,
        maxBytes=1_000_000,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)

    root.addHandler(console)
    root.addHandler(file_handler)
