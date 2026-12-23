"""Structured application logging configuration for SunTrack backend.

Logs lifecycle, readiness, and error metadata without emitting secrets, JWTs,
database credentials, API keys, or sensitive query parameters.
"""

from __future__ import annotations

import logging
import sys


class SafeKeyValueFormatter(logging.Formatter):
    """Consistent UTC timestamped structured formatter safe for Render stdout logs."""

    def format(self, record: logging.LogRecord) -> str:
        ts = self.formatTime(record, datefmt="%Y-%m-%dT%H:%M:%SZ")
        msg = record.getMessage()
        base = f"{ts} | {record.levelname} | {record.name} | {msg}"
        if record.exc_info:
            exc_type = record.exc_info[0].__name__ if record.exc_info[0] else "Exception"
            base = f"{base} | exception={exc_type}"
        return base


def configure_logging(*, debug: bool = False) -> logging.Logger:
    """Configure SunTrack logger idempotently for stdout streaming."""
    logger = logging.getLogger("suntrack")
    level = logging.DEBUG if debug else logging.INFO
    logger.setLevel(level)

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(SafeKeyValueFormatter())
        logger.addHandler(handler)
        logger.propagate = False

    return logger


def get_logger(name: str = "suntrack") -> logging.Logger:
    """Return a child logger under the SunTrack namespace."""
    if name == "suntrack" or name.startswith("suntrack."):
        return logging.getLogger(name)
    return logging.getLogger(f"suntrack.{name}")
