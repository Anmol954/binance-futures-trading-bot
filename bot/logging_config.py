"""
Centralised logging configuration for the trading bot.

All modules obtain their logger via ``get_logger(__name__)`` so that
configuration is applied consistently from a single place.

Log output destinations
-----------------------
* **Console** – ``INFO``-level and above, coloured, human-friendly.
* **File** – ``DEBUG``-level and above, written to ``logs/trading_bot.log``
  with rotation (5 MB max, 3 backups).
"""

from __future__ import annotations

import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = _PROJECT_ROOT / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOG_FILE = LOG_DIR / "trading_bot.log"


# ---------------------------------------------------------------------------
# Formatter
# ---------------------------------------------------------------------------

class _ColourFormatter(logging.Formatter):
    """Minimal coloured formatter for console output."""

    _COLOURS = {
        logging.DEBUG: "\033[36m",     # cyan
        logging.INFO: "\033[32m",      # green
        logging.WARNING: "\033[33m",   # yellow
        logging.ERROR: "\033[31m",     # red
        logging.CRITICAL: "\033[1;31m",  # bold red
    }
    _RESET = "\033[0m"

    def format(self, record: logging.LogRecord) -> str:  # noqa: D401
        colour = self._COLOURS.get(record.levelno, self._RESET)
        record.levelname = f"{colour}{record.levelname:<8}{self._RESET}"
        return super().format(record)


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

def setup_logging(
    console_level: int = logging.INFO,
    file_level: int = logging.DEBUG,
    log_file: str | None = None,
) -> None:
    """Configure the root ``trading_bot`` logger.

    This function is idempotent — calling it multiple times will not add
    duplicate handlers.
    """
    root_logger = logging.getLogger("trading_bot")

    # Avoid adding handlers on repeated imports
    if root_logger.handlers:
        return

    root_logger.setLevel(logging.DEBUG)

    # -- Console handler ---------------------------------------------------
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(console_level)
    console_fmt = _ColourFormatter(
        fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    console_handler.setFormatter(console_fmt)
    root_logger.addHandler(console_handler)

    # -- File handler (rotating) -------------------------------------------
    file_path = log_file or str(LOG_FILE)
    file_handler = RotatingFileHandler(
        file_path,
        maxBytes=5 * 1024 * 1024,  # 5 MB
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(file_level)
    file_fmt = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler.setFormatter(file_fmt)
    root_logger.addHandler(file_handler)

    # Suppress noisy third-party loggers (python-binance, urllib3, etc.)
    for noisy in ("urllib3", "requests", "binance", "httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    root_logger.debug("Logging initialised – file=%s", file_path)


# ---------------------------------------------------------------------------
# Public helper
# ---------------------------------------------------------------------------

def get_logger(name: str) -> logging.Logger:
    """Return a child logger under the ``trading_bot`` namespace.

    ``setup_logging()`` is called automatically on first use so callers
    do not need to worry about initialisation order.
    """
    if not logging.getLogger("trading_bot").handlers:
        setup_logging()
    return logging.getLogger(f"trading_bot.{name}")