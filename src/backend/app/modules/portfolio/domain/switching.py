"""Lossless template switch planning (INV-04).

Profile rows are never part of this plan. Unmapped slots stay stored.
"""

from typing import TypedDict


class SlotWarning(TypedDict):
    section_slot_key: str
    message: str


class SwitchPlan(TypedDict):
    remapped_section_count: int
    preserved_item_selections_count: int
    preserved_copy_overrides_count: int
    unmapped_slot_warnings: list[SlotWarning]
    slots_to_add: list[str]


def plan_template_switch(
    *,
    current_slots: list[str],
    target_slots: list[str],
    template_name: str,
    item_selection_count: int,
    copy_override_count: int,
) -> SwitchPlan:
    target = set(target_slots)
    warnings: list[SlotWarning] = []
    remapped = 0
    for slot in current_slots:
        if slot in target:
            remapped += 1
            continue
        warnings.append(
            {
                "section_slot_key": slot,
                "message": (
                    f"Target template '{template_name}' does not render {slot} by default; "
                    f"your {slot} configuration and profile entries remain saved if you "
                    "switch templates again."
                ),
            }
        )
    present = set(current_slots)
    return {
        "remapped_section_count": remapped,
        "preserved_item_selections_count": item_selection_count,
        "preserved_copy_overrides_count": copy_override_count,
        "unmapped_slot_warnings": warnings,
        "slots_to_add": [slot for slot in target_slots if slot not in present],
    }


def may_create_portfolio(entitlement_allowed: bool) -> bool:
    """The numeric cap lives in entitlement rows, not in portfolio code."""

    return entitlement_allowed
