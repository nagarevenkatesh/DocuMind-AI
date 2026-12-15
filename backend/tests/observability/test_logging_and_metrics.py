"""Tests for log sanitization, Request ID filter, JSON formatter, and observability metrics."""

import json
import logging

from app.core.logging import (
    JSONLogFormatter,
    RequestIdFilter,
    request_id_ctx_var,
    sanitize_log_message,
)


def test_sanitize_log_message_masks_secrets():
    """Verify that credentials, tokens, and API keys are redacted from log messages."""

    # Test Bearer token masking
    token_log = (
        "User authenticated with header: "
        "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.xyz"
    )
    sanitized_token = sanitize_log_message(token_log)

    assert "[REDACTED_TOKEN]" in sanitized_token
    assert "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9" not in sanitized_token

    # Test password masking
    pw_log = 'Login attempt with password="super_secret_password_123"'
    sanitized_pw = sanitize_log_message(pw_log)

    assert "[REDACTED_PASSWORD]" in sanitized_pw
    assert "super_secret_password_123" not in sanitized_pw

    # Test API key masking
    dummy_key = "dummy"
    key_log = f"Configured api_key: {dummy_key}"
    sanitized_key = sanitize_log_message(key_log)

    assert "[REDACTED_API_KEY]" in sanitized_key
    assert dummy_key not in sanitized_key


def test_request_id_filter_injects_context_variable():
    """Verify that RequestIdFilter attaches the current Request ID to log records."""

    filter_instance = RequestIdFilter()

    record = logging.LogRecord(
        name="test_logger",
        level=logging.INFO,
        pathname="test.py",
        lineno=10,
        msg="Test log message",
        args=(),
        exc_info=None,
    )

    # When no request_id is present in context
    token = request_id_ctx_var.set(None)

    try:
        filter_instance.filter(record)
        assert record.request_id == "-"
    finally:
        request_id_ctx_var.reset(token)

    # When request_id is set
    token2 = request_id_ctx_var.set("trace-abc-999")

    try:
        filter_instance.filter(record)
        assert record.request_id == "trace-abc-999"
    finally:
        request_id_ctx_var.reset(token2)


def test_json_log_formatter_output():
    """Verify that JSONLogFormatter outputs valid JSON with expected metadata fields."""

    formatter = JSONLogFormatter(datefmt="%Y-%m-%d %H:%M:%S")

    record = logging.LogRecord(
        name="documind.test",
        level=logging.INFO,
        pathname="test_app.py",
        lineno=42,
        msg="System initialized successfully",
        args=(),
        exc_info=None,
    )

    record.request_id = "req_trace_456"

    formatted_str = formatter.format(record)
    parsed = json.loads(formatted_str)

    assert parsed["level"] == "INFO"
    assert parsed["logger"] == "documind.test"
    assert parsed["request_id"] == "req_trace_456"
    assert parsed["message"] == "System initialized successfully"
    assert "timestamp" in parsed


def test_log_filter_sanitizes_format_arguments():
    """Secrets passed as logging format arguments must be masked."""

    record = logging.LogRecord(
        name="test_logger",
        level=logging.INFO,
        pathname="test.py",
        lineno=1,
        msg="configuration %s",
        args=('api_key="sensitive-value-123"',),
        exc_info=None,
    )

    RequestIdFilter().filter(record)

    assert "sensitive-value-123" not in record.getMessage()
    assert "[REDACTED_API_KEY]" in record.getMessage()
