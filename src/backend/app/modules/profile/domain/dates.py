"""Year-month range rule for career dates. Comparison is chronological for YYYY-MM."""


class DateRangeRejected(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def validate_year_month_range(
    start: str | None,
    end: str | None,
    *,
    is_current: bool,
    start_required: bool,
) -> None:
    if start_required and not start:
        raise DateRangeRejected("start_required")
    if is_current and end is not None:
        raise DateRangeRejected("current_has_end")
    if start is not None and end is not None and start > end:
        raise DateRangeRejected("start_after_end")
