"""Resume snapshot, layout switch, and PDF rules."""

import pytest

from app.modules.resume.domain.formats import ExportFormatRejected, assert_export_format
from app.modules.resume.domain.layout import plan_layout_switch
from app.modules.resume.domain.pdf import render_resume_pdf
from app.modules.resume.domain.snapshot import assemble_snapshot, snapshot_checksum


def _facts() -> dict[str, object]:
    return {
        "full_name": "Aarav Shah",
        "headline": "Engineer",
        "summary_text": "Builds ledgers.",
        "email": "aarav@example.com",
        "phone": None,
        "location_label": "Pune",
        "links": [],
        "experiences": [
            {
                "id": "exp-1",
                "role_title": "Engineer",
                "organization_name": "Northwind",
                "detail": "Pune",
                "dates": "2020-01 - 2024-06",
                "entity_type": "EXPERIENCE",
                "highlights": [{"id": "h1", "text": "Shipped the ledger"}],
            }
        ],
        "projects": [],
        "skills": [],
        "educations": [],
        "certifications": [],
        "publications": [],
        "achievements": [],
        "custom_sections": [],
    }


def _snapshot() -> dict[str, object]:
    return assemble_snapshot(
        resume_id="resume-1",
        version_number=1,
        version_label="v1 - Acme application",
        target_role_title="Senior product analyst",
        template={
            "template_id": "template-1",
            "template_version_id": "version-1",
            "renderer_key": "resume/ats-classic-single-column@v1",
            "semver": "1.0.0",
        },
        formatting_tokens={"page_size": "A4", "margin_preset": "NORMAL", "font_scale": "MEDIUM"},
        sections=[
            {
                "id": "section-1",
                "section_slot_key": "EXPERIENCE",
                "is_visible": True,
                "sort_order": 0,
                "display_heading_override": None,
            }
        ],
        selections=[
            {
                "section_config_id": "section-1",
                "source_entity_type": "EXPERIENCE",
                "source_entity_id": "exp-1",
                "is_visible": True,
                "sort_order": 0,
                "selected_highlight_ids_jsonb": {"schema_version": 1, "highlight_ids": ["h1"]},
            }
        ],
        overrides=[],
        facts=_facts(),
    )


def test_layout_switch_keeps_selected_items() -> None:
    plan = plan_layout_switch(
        current_slots=["SUMMARY", "EXPERIENCE"],
        target_slots=["SUMMARY", "EXPERIENCE", "PROJECTS"],
        template_name="ATS Modern Compact",
        item_selection_count=2,
        copy_override_count=1,
    )
    assert plan["preserved_item_selections_count"] == 2
    assert plan["preserved_copy_overrides_count"] == 1
    assert plan["slots_to_add"] == ["PROJECTS"]
    assert plan["unmapped_slot_warnings"] == []


def test_snapshot_checksum_is_stable_and_pdf_is_text() -> None:
    first = _snapshot()
    second = _snapshot()
    assert snapshot_checksum(first) == snapshot_checksum(second)
    sections = first["sections"]
    assert isinstance(sections, list)
    experience = sections[0]
    assert isinstance(experience, dict)
    items = experience["items"]
    assert isinstance(items, list)
    assert items[0]["highlights"] == ["Shipped the ledger"]
    pdf = render_resume_pdf(first)
    assert pdf.startswith(b"%PDF-1.4")
    assert b"/Image" not in pdf
    assert b"Northwind" in pdf
    assert b"Shipped the ledger" in pdf


def test_docx_is_rejected_while_only_pdf_is_enabled() -> None:
    assert assert_export_format("PDF", frozenset({"PDF"})) == "PDF"
    with pytest.raises(ExportFormatRejected) as caught:
        assert_export_format("DOCX", frozenset({"PDF"}))
    assert caught.value.code == "EXPORT_FORMAT_NOT_ENABLED"


def test_explicit_empty_highlight_list_drops_bullets() -> None:
    payload = _snapshot()
    selections = [
        {
            "section_config_id": "section-1",
            "source_entity_type": "EXPERIENCE",
            "source_entity_id": "exp-1",
            "is_visible": True,
            "sort_order": 0,
            "selected_highlight_ids_jsonb": {"schema_version": 1, "highlight_ids": []},
        }
    ]
    frozen = assemble_snapshot(
        resume_id="resume-1",
        version_number=1,
        version_label="v1",
        target_role_title=None,
        template={
            "template_id": "template-1",
            "template_version_id": "version-1",
            "renderer_key": "resume/ats@v1",
            "semver": "1.0.0",
        },
        formatting_tokens={"page_size": "LETTER"},
        sections=[
            {
                "id": "section-1",
                "section_slot_key": "EXPERIENCE",
                "is_visible": True,
                "sort_order": 0,
            }
        ],
        selections=selections,
        overrides=[],
        facts=_facts(),
    )
    sections = frozen["sections"]
    assert isinstance(sections, list)
    item = sections[0]
    assert isinstance(item, dict)
    assert item["items"][0]["highlights"] == []
    assert payload["schema_version"] == 1
