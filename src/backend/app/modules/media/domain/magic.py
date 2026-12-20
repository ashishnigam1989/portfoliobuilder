"""Magic-byte allowlist for quarantined uploads (FR-MED-01, NFR-SEC-04)."""

from dataclasses import dataclass

_PNG = b"\x89PNG\r\n\x1a\n"
_JPEG = b"\xff\xd8\xff"
_PDF = b"%PDF-"
_ZIP = b"PK\x03\x04"
_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
_MAX_EDGE = 20_000
_MAX_PIXELS = 40_000_000


@dataclass(frozen=True, slots=True)
class MagicVerdict:
    ok: bool
    verified_mime: str | None
    reason: str | None
    width: int | None
    height: int | None


def inspect_bytes(declared_mime: str, payload: bytes) -> MagicVerdict:
    if _looks_active(payload):
        return MagicVerdict(False, None, "EMBEDDED_SCRIPT", None, None)
    detected = _detect(payload, declared_mime)
    if detected is None or detected != declared_mime:
        return MagicVerdict(False, detected, "MAGIC_BYTE_MISMATCH", None, None)
    width, height = _dimensions(payload, detected)
    if (
        width is not None
        and height is not None
        and (width > _MAX_EDGE or height > _MAX_EDGE or width * height > _MAX_PIXELS)
    ):
        return MagicVerdict(False, detected, "DIMENSION_BOMB", width, height)
    return MagicVerdict(True, detected, None, width, height)


def _looks_active(payload: bytes) -> bool:
    head = payload[:512].lstrip().lower()
    if head.startswith((b"<svg", b"<html", b"<!doctype html", b"<?xml", b"<script")):
        return True
    return b"<script" in head or b"javascript:" in head


def _detect(payload: bytes, declared_mime: str) -> str | None:
    if payload.startswith(_PNG):
        return "image/png"
    if payload.startswith(_JPEG):
        return "image/jpeg"
    if len(payload) >= 12 and payload[:4] == b"RIFF" and payload[8:12] == b"WEBP":
        return "image/webp"
    if payload.startswith(_PDF):
        return "application/pdf"
    if payload.startswith(_ZIP) and declared_mime == _DOCX:
        return _DOCX
    if payload.startswith(_ZIP):
        return "application/zip"
    return None


def _dimensions(payload: bytes, mime: str) -> tuple[int | None, int | None]:
    if mime == "image/png" and len(payload) >= 24 and payload[12:16] == b"IHDR":
        width = int.from_bytes(payload[16:20], "big")
        height = int.from_bytes(payload[20:24], "big")
        return width, height
    if mime == "image/jpeg":
        return _jpeg_size(payload)
    return None, None


def _jpeg_size(payload: bytes) -> tuple[int | None, int | None]:
    index = 2
    sof = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
    while index + 8 < len(payload):
        if payload[index] != 0xFF:
            return None, None
        while index < len(payload) and payload[index] == 0xFF:
            index += 1
        if index >= len(payload):
            return None, None
        marker = payload[index]
        index += 1
        if marker in {0xD8, 0xD9}:
            continue
        if index + 1 >= len(payload):
            return None, None
        length = int.from_bytes(payload[index : index + 2], "big")
        if length < 2 or index + length > len(payload):
            return None, None
        if marker in sof and length >= 7:
            height = int.from_bytes(payload[index + 3 : index + 5], "big")
            width = int.from_bytes(payload[index + 5 : index + 7], "big")
            return width, height
        index += length
    return None, None
