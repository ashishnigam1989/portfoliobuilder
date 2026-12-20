"""M2 pure rules: rich text, completeness, and magic bytes."""

import pytest

from app.modules.cms.domain.rich_text import RichTextRejected, sanitize_rich_text
from app.modules.media.domain.magic import inspect_bytes
from app.modules.profile.domain.completeness import SECTION_HINTS, completeness

PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
    b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


def test_rich_text_rejects_script_handlers_and_javascript_urls() -> None:
    with pytest.raises(RichTextRejected) as script:
        sanitize_rich_text(
            {"schema_version": 1, "type": "doc", "content": [{"type": "script", "content": []}]},
            max_bytes=4000,
            max_chars=1000,
        )
    assert script.value.code == "script"
    with pytest.raises(RichTextRejected) as handler:
        sanitize_rich_text(
            {
                "schema_version": 1,
                "type": "doc",
                "content": [{"type": "paragraph", "content": [], "onclick": "alert(1)"}],
            },
            max_bytes=4000,
            max_chars=1000,
        )
    assert handler.value.code == "event_handler"
    with pytest.raises(RichTextRejected) as url:
        sanitize_rich_text(
            {
                "schema_version": 1,
                "type": "doc",
                "content": [
                    {
                        "type": "paragraph",
                        "content": [
                            {
                                "type": "text",
                                "text": "x",
                                "marks": [{"type": "link", "href": "javascript:alert(1)"}],
                            }
                        ],
                    }
                ],
            },
            max_bytes=4000,
            max_chars=1000,
        )
    assert url.value.code == "url_scheme"


def test_rich_text_stores_the_v1_ast() -> None:
    stored = sanitize_rich_text(
        {
            "schema_version": 1,
            "type": "doc",
            "content": [
                {
                    "type": "paragraph",
                    "content": [
                        {
                            "type": "text",
                            "text": "Hello",
                            "marks": [
                                {"type": "bold"},
                                {"type": "link", "href": "https://example.com"},
                            ],
                        }
                    ],
                }
            ],
        },
        max_bytes=4000,
        max_chars=1000,
    )
    assert stored == {
        "schema_version": 1,
        "type": "doc",
        "content": [
            {
                "type": "paragraph",
                "content": [
                    {
                        "type": "text",
                        "text": "Hello",
                        "marks": [
                            {"type": "bold"},
                            {"type": "link", "href": "https://example.com"},
                        ],
                    }
                ],
            }
        ],
    }


def test_completeness_uses_presence_and_names_no_employer() -> None:
    empty_score, _empty = completeness({key: False for key in SECTION_HINTS}, "STUDENT")
    assert empty_score == 0
    present = {key: False for key in SECTION_HINTS}
    present["educations"] = True
    present["projects"] = True
    present["skills"] = True
    score, breakdown = completeness(present, "STUDENT")
    assert score == round(100 * 3 / len(SECTION_HINTS))
    sections = breakdown["sections"]
    assert isinstance(sections, list)
    hints = [item["hint"] for item in sections if isinstance(item, dict)]
    assert set(hint for hint in hints if hint is not None) <= set(SECTION_HINTS.values())
    rendered = " ".join(str(hint) for hint in hints)
    assert "Acme" not in rendered
    assert "Google" not in rendered
    experience = next(
        item for item in sections if isinstance(item, dict) and item["key"] == "experiences"
    )
    assert experience["present"] is False


def test_magic_bytes_quarantine_mismatch_and_accept_png() -> None:
    mismatch = inspect_bytes("image/png", b"\xff\xd8\xff\x00jpeg")
    assert mismatch.ok is False
    assert mismatch.reason == "MAGIC_BYTE_MISMATCH"
    script = inspect_bytes("image/png", b"<html><script>alert(1)</script></html>")
    assert script.ok is False
    assert script.reason == "EMBEDDED_SCRIPT"
    ready = inspect_bytes("image/png", PNG)
    assert ready.ok is True
    assert ready.verified_mime == "image/png"
    assert ready.width == 1
    assert ready.height == 1
