"""Empty AI activity for the studio dashboard. Suggestion workflows are M6."""


def empty_ai_activity() -> dict[str, object]:
    return {
        "pending_review_count": 0,
        "monthly_requests_used": 0,
        "monthly_requests_limit": None,
    }
