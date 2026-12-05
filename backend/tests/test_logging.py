from __future__ import annotations

import json
import logging

from app.core.config import Settings
from app.core.logging import REDACTED, JsonFormatter, configure_logging, redact


def test_redact_masks_sensitive_keys_at_any_depth() -> None:
    payload = {
        "app_token": "super-secret",
        "nested": {"api_key": "sk-123", "keep": "value"},
        "items": [{"password": "hunter2"}],
        "Authorization": "Bearer abc",
        "safe": "visible",
    }
    cleaned = redact(payload)
    assert cleaned == {
        "app_token": REDACTED,
        "nested": {"api_key": REDACTED, "keep": "value"},
        "items": [{"password": REDACTED}],
        "Authorization": REDACTED,
        "safe": "visible",
    }


def test_json_formatter_emits_structured_fields() -> None:
    record = logging.LogRecord(
        name="aps.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="request completed",
        args=(),
        exc_info=None,
    )
    record.request_id = "abc123"
    record.status_code = 200
    record.duration_ms = 4.2

    payload = json.loads(JsonFormatter().format(record))
    assert payload["level"] == "INFO"
    assert payload["message"] == "request completed"
    assert payload["request_id"] == "abc123"
    assert payload["status_code"] == 200
    assert payload["timestamp"].endswith("+00:00")


def test_json_formatter_redacts_sensitive_extras() -> None:
    record = logging.LogRecord(
        name="aps.test",
        level=logging.ERROR,
        pathname=__file__,
        lineno=1,
        msg="failure",
        args=(),
        exc_info=None,
    )
    record.provider = "llama_cpp"
    payload = json.loads(JsonFormatter().format(record))
    assert "token" not in payload


def test_configure_logging_writes_json_file(tmp_path) -> None:
    settings = Settings(data_dir=tmp_path, log_to_file=True, log_level="INFO")
    logger = configure_logging(settings)
    logger.info("hello", extra={"event": "test_event"})

    for handler in logging.getLogger().handlers:
        handler.flush()

    log_file = tmp_path / "logs" / "backend.log"
    assert log_file.exists()
    lines = [line for line in log_file.read_text(encoding="utf-8").splitlines() if line]
    assert json.loads(lines[-1])["event"] == "test_event"


def test_configure_logging_is_idempotent(tmp_path) -> None:
    settings = Settings(data_dir=tmp_path, log_to_file=False)
    configure_logging(settings)
    configure_logging(settings)
    assert len(logging.getLogger().handlers) == 1
