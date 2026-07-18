"""Structured logging setup.

Emits JSON logs in production (machine-parseable, ready for ingestion by
Loki/ELK/CloudWatch) and human-readable console output locally. Every
call site uses ``get_logger(__name__)`` and passes contextual fields via
the ``extra`` kwarg, which the JSON formatter flattens into top-level keys.
"""

from __future__ import annotations

import logging
import sys
from logging import Logger

from pythonjsonlogger.json import JsonFormatter

_CONFIGURED = False


def _build_json_formatter() -> JsonFormatter:
    return JsonFormatter(
        fmt="%(asctime)s %(levelname)s %(name)s %(message)s",
        rename_fields={"asctime": "timestamp", "levelname": "level", "name": "logger"},
    )


def _build_console_formatter() -> logging.Formatter:
    return logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def configure_logging(level: str = "INFO", fmt: str = "json") -> None:
    """Idempotently configure the root logger. Safe to call multiple times."""
    global _CONFIGURED
    root = logging.getLogger()
    root.setLevel(level.upper())

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(_build_json_formatter() if fmt == "json" else _build_console_formatter())

    root.handlers.clear()
    root.addHandler(handler)
    _CONFIGURED = True


def get_logger(name: str) -> Logger:
    if not _CONFIGURED:
        configure_logging()
    return logging.getLogger(name)
