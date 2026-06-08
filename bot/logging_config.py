"""
Logging configuration for the trading bot.

Sets up two handlers:
  - Console : INFO-level, concise, colored via Rich
  - File    : DEBUG-level, full detail, rotating (5 MB × 3 backups)
"""

import logging
import os
from logging.handlers import RotatingFileHandler

from rich.logging import RichHandler

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs")
LOG_FILE = os.path.join(LOG_DIR, "trading_bot.log")
FILE_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
MAX_BYTES = 5 * 1024 * 1024  # 5 MB
BACKUP_COUNT = 3


def setup_logging(*, verbose: bool = False) -> None:
    """Configure root logger with console and file handlers.

    Args:
        verbose: If True, console output drops to DEBUG level.
    """
    os.makedirs(LOG_DIR, exist_ok=True)

    root = logging.getLogger()
    root.setLevel(logging.DEBUG)

    # Prevent duplicate handlers on repeated calls
    if root.handlers:
        return

    # --- Console (Rich) ---------------------------------------------------
    console = RichHandler(
        level=logging.DEBUG if verbose else logging.INFO,
        rich_tracebacks=True,
        show_path=False,
        markup=True,
    )
    console.setFormatter(logging.Formatter("%(message)s", datefmt="[%X]"))
    root.addHandler(console)

    # --- Rotating file -----------------------------------------------------
    file_handler = RotatingFileHandler(
        LOG_FILE,
        maxBytes=MAX_BYTES,
        backupCount=BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(FILE_FORMAT))
    root.addHandler(file_handler)

    # Suppress noisy third-party loggers
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
