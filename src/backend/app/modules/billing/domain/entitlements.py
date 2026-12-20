"""Evaluate one entitlement row. Commercial amounts stay in database rows."""


def entitlement_allows(
    limit_type: str,
    *,
    boolean_value: bool | None,
    integer_value: int | None,
    used: int,
) -> bool:
    if limit_type == "UNLIMITED":
        return True
    if limit_type == "BOOLEAN":
        return bool(boolean_value)
    if limit_type == "INTEGER_CAP" and integer_value is not None:
        return used < integer_value
    return False
