import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_FILE = Path(__file__).parent.parent / "shimli.log"
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

_logger = logging.getLogger("shimli")
_logger.setLevel(logging.DEBUG)

if not _logger.handlers:
    _formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    _console = logging.StreamHandler()
    _console.setLevel(logging.DEBUG if os.getenv("DEBUG") == "1" else logging.INFO)
    _console.setFormatter(_formatter)

    _file = RotatingFileHandler(LOG_FILE, maxBytes=5_000_000, backupCount=3, encoding="utf-8")
    _file.setLevel(logging.DEBUG)
    _file.setFormatter(_formatter)

    _logger.addHandler(_console)
    _logger.addHandler(_file)

logger = _logger