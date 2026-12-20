"""Opaque session tokens, SHA-256 digests, CSRF HMAC, and UUIDv7."""

import hashlib
import hmac
import os
import time
from uuid import UUID


def uuid7() -> UUID:
    """Time-ordered UUID. The database fallback is ``pb_uuid_v7()``."""

    timestamp_ms = int(time.time() * 1000) & ((1 << 48) - 1)
    rand_a = int.from_bytes(os.urandom(2), "big") & 0x0FFF
    rand_b = int.from_bytes(os.urandom(8), "big") & ((1 << 62) - 1)
    value = (timestamp_ms << 80) | (0x7 << 76) | (rand_a << 64) | (0b10 << 62) | rand_b
    return UUID(int=value)


def new_secret() -> str:
    """64 hex characters (256 bits). Suitable for cookies and token digests."""

    return os.urandom(32).hex()


def sha256_hex(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def csrf_token_for(session_id: UUID, csrf_secret_hmac: str) -> str:
    digest = hmac.new(
        bytes.fromhex(csrf_secret_hmac),
        str(session_id).encode("utf-8"),
        hashlib.sha256,
    )
    return digest.hexdigest()


def secrets_match(supplied: str, expected: str) -> bool:
    return hmac.compare_digest(supplied, expected)
