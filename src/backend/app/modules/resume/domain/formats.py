"""Enabled resume export formats. DOCX stays off while OQ-RES-01 is Open."""

_KNOWN = frozenset({"PDF", "DOCX"})


class ExportFormatRejected(Exception):
    """The requested format is unknown or omitted from the enabled list."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def assert_export_format(export_format: str, enabled: frozenset[str]) -> str:
    """Reject unknown formats and formats omitted from the enabled list."""

    normalized = export_format.strip().upper()
    if normalized not in _KNOWN:
        raise ExportFormatRejected("VALIDATION_ERROR")
    if normalized not in enabled:
        raise ExportFormatRejected("EXPORT_FORMAT_NOT_ENABLED")
    return normalized
