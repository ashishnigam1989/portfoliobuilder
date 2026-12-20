"""RichTextDocV1 write sanitizer (DOC-P4-04 Sec. 3.1).

Rejects script nodes, event-handler keys, and non-http(s)/mailto URLs.
The stored document is the constrained AST, never HTML.
"""

import json
from typing import cast

_BLOCK_CHILDREN: dict[str, frozenset[str]] = {
    "bulletList": frozenset({"listItem"}),
    "orderedList": frozenset({"listItem"}),
    "listItem": frozenset({"paragraph"}),
}
_MARKS = frozenset({"bold", "italic", "code", "link"})
_URL_MARKS = frozenset({"link"})


class RichTextRejected(Exception):
    """The document is not a safe RichTextDocV1 value."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def sanitize_rich_text(value: object, *, max_bytes: int, max_chars: int) -> dict[str, object]:
    if not isinstance(value, dict):
        raise RichTextRejected("shape")
    _reject_hostile_keys(value)
    if value.get("schema_version") != 1 or value.get("type") != "doc":
        raise RichTextRejected("shape")
    if set(value) - {"schema_version", "type", "content"}:
        raise RichTextRejected("unknown_key")
    content = value.get("content", [])
    if not isinstance(content, list) or len(content) > 40:
        raise RichTextRejected("shape")
    blocks = [_block(cast(object, node), depth=1) for node in content]
    document: dict[str, object] = {"schema_version": 1, "type": "doc", "content": blocks}
    encoded = json.dumps(document, separators=(",", ":")).encode("utf-8")
    if len(encoded) > max_bytes:
        raise RichTextRejected("too_large")
    if _visible_chars(blocks) > max_chars:
        raise RichTextRejected("too_long")
    return document


def empty_doc() -> dict[str, object]:
    return {"schema_version": 1, "type": "doc", "content": []}


def _block(node: object, *, depth: int) -> dict[str, object]:
    if depth > 3:
        raise RichTextRejected("depth")
    if not isinstance(node, dict):
        raise RichTextRejected("shape")
    _reject_hostile_keys(node)
    kind = node.get("type")
    if kind in {"script", "iframe", "img", "html", "image"} or not isinstance(kind, str):
        raise RichTextRejected("script" if kind in {"script", "iframe", "html"} else "shape")
    if kind == "paragraph":
        if set(node) - {"type", "content"}:
            raise RichTextRejected("unknown_key")
        content = _inline_list(node.get("content", []))
        return {"type": "paragraph", "content": content}
    allowed = _BLOCK_CHILDREN.get(kind)
    if allowed is None:
        raise RichTextRejected("script" if kind == "script" else "shape")
    raw = node.get("content", [])
    if not isinstance(raw, list) or len(raw) > 50:
        raise RichTextRejected("shape")
    if set(node) - {"type", "content"}:
        raise RichTextRejected("unknown_key")
    children: list[dict[str, object]] = []
    for child in raw:
        if not isinstance(child, dict) or child.get("type") not in allowed:
            raise RichTextRejected("shape")
        children.append(_block(child, depth=depth + 1))
    return {"type": kind, "content": children}


def _inline_list(raw: object) -> list[dict[str, object]]:
    if not isinstance(raw, list) or len(raw) > 50:
        raise RichTextRejected("shape")
    return [_inline(cast(object, node)) for node in raw]


def _inline(node: object) -> dict[str, object]:
    if not isinstance(node, dict):
        raise RichTextRejected("shape")
    _reject_hostile_keys(node)
    kind = node.get("type")
    if kind == "hardBreak":
        if set(node) - {"type"}:
            raise RichTextRejected("unknown_key")
        return {"type": "hardBreak"}
    if kind != "text":
        raise RichTextRejected("script" if kind in {"script", "iframe", "html"} else "shape")
    if set(node) - {"type", "text", "marks"}:
        raise RichTextRejected("unknown_key")
    text = node.get("text")
    if not isinstance(text, str) or len(text) > 2000:
        raise RichTextRejected("shape")
    marks = node.get("marks", [])
    if not isinstance(marks, list) or len(marks) > 4:
        raise RichTextRejected("shape")
    cleaned = [_mark(cast(object, mark)) for mark in marks]
    payload: dict[str, object] = {"type": "text", "text": text}
    if cleaned:
        payload["marks"] = cleaned
    return payload


def _mark(mark: object) -> dict[str, object]:
    if not isinstance(mark, dict):
        raise RichTextRejected("shape")
    _reject_hostile_keys(mark)
    kind = mark.get("type")
    if not isinstance(kind, str) or kind not in _MARKS:
        raise RichTextRejected("shape")
    href = mark.get("href")
    if kind not in _URL_MARKS:
        if set(mark) - {"type"} or href is not None:
            raise RichTextRejected("unknown_key")
        return {"type": kind}
    if not isinstance(href, str) or not _safe_href(href):
        raise RichTextRejected("url_scheme")
    if set(mark) - {"type", "href"}:
        raise RichTextRejected("unknown_key")
    return {"type": "link", "href": href}


def _safe_href(href: str) -> bool:
    lowered = href.strip().lower()
    if lowered.startswith(("javascript:", "data:", "vbscript:")):
        return False
    return lowered.startswith(("https://", "http://", "mailto:"))


def _reject_hostile_keys(node: dict[str, object]) -> None:
    for key in node:
        lowered = key.lower()
        if lowered.startswith("on") and len(lowered) > 2:
            raise RichTextRejected("event_handler")
        if lowered in {"style", "srcdoc", "innerhtml"}:
            raise RichTextRejected("event_handler")


def _visible_chars(blocks: list[dict[str, object]]) -> int:
    total = 0
    for block in blocks:
        content = block.get("content")
        if not isinstance(content, list):
            continue
        if block.get("type") == "paragraph":
            for node in content:
                if isinstance(node, dict) and isinstance(node.get("text"), str):
                    total += len(node["text"])
            continue
        total += _visible_chars([item for item in content if isinstance(item, dict)])
    return total
