"""Authenticated caller resolved by the session middleware."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class Principal:
    user_id: UUID
    session_id: UUID
    session_epoch: int
    step_up_verified_at: datetime | None
    csrf_token: str
    email_verified: bool
    status: str
