"""Interface de linha de comando para migração do histórico legado."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from webmotors_analytics.migration import migrate


def main() -> int:
    """Executa a migração dos registros históricos."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        type=Path,
        required=True,
        help="Caminho do histórico legado.",
    )
    parser.add_argument(
        "--destination",
        type=Path,
        required=True,
        help="Caminho do histórico de destino.",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    imported, skipped = migrate(args.source, args.destination)

    print(f"Registros importados: {imported}")
    print(f"Registros duplicados ignorados: {skipped}")
    print(f"Origem preservada: {args.source}")
    print(f"Destino: {args.destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
