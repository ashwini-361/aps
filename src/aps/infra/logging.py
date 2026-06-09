"""Structured JSON logging (NFR-3). NOT a counted tool — platform capability.

Uses structlog for JSON logs when it's installed; degrades to a configured stdlib
logger otherwise, so importing this module never fails in a minimal environment.
`get_logger(name)` returns something with `.info/.warning/.error(...)` either way.
"""
from __future__ import annotations

import logging
import sys

_CONFIGURED = False


def configure_logging(level: str = "INFO") -> None:
    """Idempotently configure JSON logging for the whole process."""
    global _CONFIGURED
    if _CONFIGURED:
        return
    lvl = getattr(logging, level.upper(), logging.INFO)

    try:
        import structlog  # optional dependency
    except Exception:
        # stdlib fallback — still structured-ish, still single place to configure.
        logging.basicConfig(
            level=lvl,
            stream=sys.stdout,
            format='{"level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}',
        )
        _CONFIGURED = True
        return

    logging.basicConfig(level=lvl, stream=sys.stdout, format="%(message)s")
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(lvl),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
    _CONFIGURED = True


def get_logger(name: str = "aps"):
    """Return a logger; configures logging on first use."""
    configure_logging()
    try:
        import structlog
        return structlog.get_logger(name)
    except Exception:
        return logging.getLogger(name)
