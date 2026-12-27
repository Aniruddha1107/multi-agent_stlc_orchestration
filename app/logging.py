"""Centralized application logging with correlation/run IDs."""

import logging
import sys
from pathlib import Path

from app.config import settings


def setup_logging(name: str = "agentify") -> logging.Logger:
    """Configure and return a logger with structured output."""
    log_dir = Path(settings.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))
    logger.propagate = False

    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(run_id)s | %(message)s"
    )

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    console_handler.addFilter(RunIdFilter())
    logger.addHandler(console_handler)

    # File handler
    file_handler = logging.FileHandler(log_dir / "agentify.log", encoding="utf-8")
    file_handler.setFormatter(formatter)
    file_handler.addFilter(RunIdFilter())
    logger.addHandler(file_handler)

    return logger


class RunIdFilter(logging.Filter):
    """Inject a correlation/run ID into log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "run_id"):
            record.run_id = getattr(record, "run_id", "-")
        return True


logger = setup_logging()
