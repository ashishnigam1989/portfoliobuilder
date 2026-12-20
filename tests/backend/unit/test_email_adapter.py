"""Log email adapter records a redacted message and does not call a provider."""

import json

import pytest
import structlog

from app.core.email import LogEmailDeliveryAdapter, OutboundEmail
from app.core.logging import redact_value


class _CaptureLogger:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def info(self, event: str, **kwargs: object) -> None:
        self.calls.append({"event": event, **kwargs})


async def test_log_adapter_redacts_recipient_and_token(monkeypatch: pytest.MonkeyPatch) -> None:
    captured = _CaptureLogger()
    monkeypatch.setattr(structlog, "get_logger", lambda _name: captured)
    message = OutboundEmail(
        recipient="person@example.com",
        subject="Verify",
        body="Use token=raw-token or write person@example.com",
    )
    await LogEmailDeliveryAdapter().send(message)
    rendered = json.dumps(redact_value(captured.calls))
    assert captured.calls[0]["event"] == "email.deliver"
    assert "person@example.com" not in rendered
    assert "raw-token" not in rendered
    assert "raw-token" not in str(captured.calls[0]["body"])
