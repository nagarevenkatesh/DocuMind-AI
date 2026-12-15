"""Centralized, structured logging configuration with Request ID propagation for DocuMind AI."""

import json
import logging
import re
import sys
from collections.abc import Mapping
from contextvars import ContextVar
from typing import Optional

# Async/thread-safe Request ID Context Variable
request_id_ctx_var: ContextVar[Optional[str]] = ContextVar("request_id", default=None)

# Patterns for sensitive data sanitization
SENSITIVE_PATTERNS = [
    (re.compile(r"(bearer\s+)[a-zA-Z0-9_\-\.]{15,}", re.IGNORECASE), r"\1[REDACTED_TOKEN]"),
    (re.compile(r'(password["\']?\s*[:=]\s*["\']?)([^"\'\s,]+)', re.IGNORECASE), r'\1[REDACTED_PASSWORD]'),
    (re.compile(r'(api[_-]?key["\']?\s*[:=]\s*["\']?)([^"\'\s,]+)', re.IGNORECASE), r'\1[REDACTED_API_KEY]'),
    (re.compile(r'(secret["\']?\s*[:=]\s*["\']?)([^"\'\s,]+)', re.IGNORECASE), r'\1[REDACTED_SECRET]'),
]


def sanitize_log_message(msg: str) -> str:
    """Mask credentials, tokens, and secrets from log strings."""
    if not isinstance(msg, str):
        return msg
    sanitized = msg
    for pattern, replacement in SENSITIVE_PATTERNS:
        sanitized = pattern.sub(replacement, sanitized)
    return sanitized


def _sanitize_log_argument(value):
    if isinstance(value, str):
        return sanitize_log_message(value)
    if isinstance(value, tuple):
        return tuple(_sanitize_log_argument(item) for item in value)
    if isinstance(value, list):
        return [_sanitize_log_argument(item) for item in value]
    if isinstance(value, Mapping):
        return {key: _sanitize_log_argument(item) for key, item in value.items()}
    return value


class RequestIdFilter(logging.Filter):
    """Logging filter that injects the current Request ID into log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        req_id = request_id_ctx_var.get()
        record.request_id = req_id if req_id else "-"
        if isinstance(record.msg, str):
            record.msg = sanitize_log_message(record.msg)
        record.args = _sanitize_log_argument(record.args)
        return True


class JSONLogFormatter(logging.Formatter):
    """Structured JSON log formatter for production and cloud environments."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "request_id": getattr(record, "request_id", "-"),
            "logger": record.name,
            "file": f"{record.filename}:{record.lineno}",
            "message": sanitize_log_message(record.getMessage()),
        }
        for field in ("http_method", "http_route", "http_status", "duration_ms", "error_category"):
            if hasattr(record, field):
                log_entry[field] = getattr(record, field)
        if record.exc_info and not hasattr(record, "error_category"):
            log_entry["exception_type"] = record.exc_info[0].__name__ if record.exc_info[0] else "Exception"
        return json.dumps(log_entry, ensure_ascii=False)


def setup_logging(log_level: str = "INFO", environment: str = "development") -> logging.Logger:
    """Configure structured console logging for the application.

    Args:
        log_level: Logging level string ('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL').
        environment: Current runtime environment name.

    Returns:
        Root logger instance.
    """
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    date_format = "%Y-%m-%d %H:%M:%S"

    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)

    # Remove existing handlers to avoid duplicates
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # Console stream handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(numeric_level)
    console_handler.addFilter(RequestIdFilter())

    if environment == "production":
        formatter: logging.Formatter = JSONLogFormatter(datefmt=date_format)
    else:
        log_format = "%(asctime)s | %(levelname)-8s | [%(request_id)s] | %(name)s:%(lineno)d | %(message)s"
        formatter = logging.Formatter(fmt=log_format, datefmt=date_format)

    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    # Suppress overly verbose third-party loggers
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING if log_level != "DEBUG" else logging.INFO)
    logging.getLogger("uvicorn.error").setLevel(numeric_level)

    logger = logging.getLogger("documind.core")
    logger.info(f"Logging initialized at {log_level} level for environment '{environment}'")

    return root_logger


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """Retrieve a named logger instance.

    Args:
        name: Name of the logger (usually __name__).

    Returns:
        logging.Logger instance.
    """
    logger_name = f"documind.{name}" if name and not name.startswith("documind") else (name or "documind")
    return logging.getLogger(logger_name)
