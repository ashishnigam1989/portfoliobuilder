"""EmailDeliveryPort. M0 logs the message and does not call a provider (OQ-TECH-05)."""

from typing import Protocol

import structlog
from pydantic import BaseModel, ConfigDict

from app.core.logging import scrub_text


class OutboundEmail(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recipient: str
    subject: str
    body: str


class EmailDeliveryPort(Protocol):
    async def send(self, message: OutboundEmail) -> None:
        """Deliver one transactional message. Implementations must not raise on log-only."""


class LogEmailDeliveryAdapter:
    """Local adapter. The redaction processor strips the recipient before stdout.

    ``messages`` keeps the raw payload in process memory so tests can read a
    single-use token. The log line is still redacted. OQ-TECH-05 stays Open.
    """

    def __init__(self) -> None:
        self.messages: list[OutboundEmail] = []

    async def send(self, message: OutboundEmail) -> None:
        self.messages.append(message)
        logger = structlog.get_logger("email")
        logger.info(
            "email.deliver",
            email=message.recipient,
            subject=scrub_text(message.subject),
            body=scrub_text(message.body),
        )
