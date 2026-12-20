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
    """Local adapter. The redaction processor strips the recipient before stdout."""

    async def send(self, message: OutboundEmail) -> None:
        logger = structlog.get_logger("email")
        logger.info(
            "email.deliver",
            email=message.recipient,
            subject=scrub_text(message.subject),
            body=scrub_text(message.body),
        )
