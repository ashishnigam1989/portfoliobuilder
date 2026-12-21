"""Signed (timestamp, id) keyset cursors. OFFSET pagination is not used."""

import base64
import hashlib
import hmac
import json
from datetime import datetime

from app.core.problems import Problem


def filter_digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def encode_cursor(*, secret: str, sort_val: str, item_id: str, filter_sha256: str) -> str:
    payload = json.dumps(
        {"v": 1, "sort_val": sort_val, "id": item_id, "filter_sha256": filter_sha256},
        separators=(",", ":"),
        sort_keys=True,
    )
    digest = hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256)
    signature = digest.hexdigest()
    body = base64.urlsafe_b64encode(payload.encode("utf-8")).decode("ascii").rstrip("=")
    return f"{body}.{signature[:32]}"


def decode_cursor(*, secret: str, cursor: str, filter_sha256: str) -> tuple[datetime, str]:
    parts = cursor.split(".", 1)
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise _invalid_cursor()
    padded = parts[0] + "=" * (-len(parts[0]) % 4)
    try:
        raw = base64.urlsafe_b64decode(padded.encode("ascii"))
    except ValueError as exc:
        raise _invalid_cursor() from exc
    expected = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()[:32]
    if not hmac.compare_digest(expected, parts[1]):
        raise _invalid_cursor()
    try:
        payload = json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise _invalid_cursor() from exc
    if not isinstance(payload, dict) or payload.get("v") != 1:
        raise _invalid_cursor()
    if payload.get("filter_sha256") != filter_sha256:
        raise _invalid_cursor()
    sort_val = payload.get("sort_val")
    item_id = payload.get("id")
    if not isinstance(sort_val, str) or not isinstance(item_id, str) or not item_id:
        raise _invalid_cursor()
    try:
        parsed = datetime.fromisoformat(sort_val.replace("Z", "+00:00"))
    except ValueError as exc:
        raise _invalid_cursor() from exc
    return parsed, item_id


def _invalid_cursor() -> Problem:
    return Problem(
        400,
        "INVALID_PAGINATION_CURSOR",
        "Invalid cursor",
        "Request the first page again.",
    )
