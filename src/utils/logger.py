from __future__ import annotations

import logging
import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class LogConfig:
    level: int = logging.INFO
    name: str = "cdel"


def setup_logging(cfg: LogConfig | None = None) -> logging.Logger:
    cfg = cfg or LogConfig()
    logger = logging.getLogger(cfg.name)
    logger.setLevel(cfg.level)

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        formatter = logging.Formatter(
            fmt="%(asctime)s %(levelname)s %(name)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.propagate = False

    return logger

