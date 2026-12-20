"""Dashboard resume counts. The live summary is ResumeService.summarize."""


def empty_resume_summary() -> dict[str, object]:
    return {"total_count": 0, "recent_items": []}
