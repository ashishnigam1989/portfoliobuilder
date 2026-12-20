"""Completeness from section presence only (FR-PROF-03).

Hints name the empty section. They never propose an employer, title, or metric.
"""

from collections.abc import Mapping

SECTION_HINTS: dict[str, str] = {
    "headline": "Add a headline when you have one.",
    "summary": "Add a summary in your own words.",
    "experiences": "Add experience when you have a role to record.",
    "educations": "Add education when you have a program to record.",
    "skills": "Add skills you already use.",
    "projects": "Add a project you already did.",
    "certifications": "Add a certification you already earned.",
    "publications": "Add a publication you already authored.",
    "achievements": "Add an achievement you already received.",
    "services": "Add a service you already offer.",
    "testimonials": "Add a testimonial a real client gave you.",
    "custom_sections": "Add a custom section when you have other facts to record.",
    "social_links": "Add a social link you already use.",
}

_STUDENT_FIRST = (
    "educations",
    "projects",
    "skills",
    "headline",
    "summary",
    "certifications",
    "achievements",
    "publications",
    "experiences",
    "services",
    "testimonials",
    "custom_sections",
    "social_links",
)


def summary_present(document: object) -> bool:
    if not isinstance(document, dict):
        return False
    return _has_text(document.get("content"))


def _has_text(nodes: object) -> bool:
    if not isinstance(nodes, list):
        return False
    for node in nodes:
        if not isinstance(node, dict):
            continue
        text = node.get("text")
        if isinstance(text, str) and text.strip():
            return True
        if _has_text(node.get("content")):
            return True
    return False


def completeness(
    present: Mapping[str, bool], career_stage: str | None
) -> tuple[int, dict[str, object]]:
    keys = list(SECTION_HINTS)
    filled = sum(1 for key in keys if present.get(key))
    score = round(100 * filled / len(keys))
    order = _STUDENT_FIRST if career_stage in {"STUDENT", "FRESHER"} else keys
    sections: list[dict[str, object]] = []
    for key in order:
        is_present = bool(present.get(key))
        sections.append(
            {
                "key": key,
                "present": is_present,
                "hint": None if is_present else SECTION_HINTS[key],
            }
        )
    return score, {"schema_version": 1, "sections": sections}
