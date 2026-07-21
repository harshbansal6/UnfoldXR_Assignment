"""Hard business rules the LLM cannot override."""

from __future__ import annotations

from typing import Any

STATUS_ORDER = ["Open", "In Progress", "On Hold", "Completed"]
ALLOWED_TOOLS = frozenset(
    {"get_work_order", "update_status", "add_note", "escalate"}
)


class RuleError(Exception):
    """Raised when a tool call violates ownership, status flow, or validation."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


def assert_known_tool(name: str) -> None:
    if name not in ALLOWED_TOOLS:
        raise RuleError(f"Unknown tool '{name}'. Allowed tools: {sorted(ALLOWED_TOOLS)}")


def assert_owns(work_order: dict[str, Any], current_user_id: str) -> None:
    assigned = work_order.get("assignedTech")
    if assigned != current_user_id:
        raise RuleError(
            f"Access denied: work order {work_order.get('id')} is assigned to "
            f"{assigned}, not {current_user_id}. You may only act on your own work orders."
        )


def assert_valid_status_transition(current: str, new_status: str) -> None:
    if new_status not in STATUS_ORDER:
        raise RuleError(
            f"Invalid status '{new_status}'. Allowed values: {STATUS_ORDER}"
        )
    if current not in STATUS_ORDER:
        raise RuleError(f"Work order has unexpected current status '{current}'.")
    current_idx = STATUS_ORDER.index(current)
    new_idx = STATUS_ORDER.index(new_status)
    if new_idx != current_idx + 1:
        next_allowed = (
            STATUS_ORDER[current_idx + 1]
            if current_idx + 1 < len(STATUS_ORDER)
            else None
        )
        if next_allowed is None:
            raise RuleError(
                f"Illegal status change: '{current}' is terminal; no further updates allowed."
            )
        raise RuleError(
            f"Illegal status jump: cannot move from '{current}' to '{new_status}'. "
            f"Only the next step is allowed: '{current}' → '{next_allowed}' "
            f"(path: {' → '.join(STATUS_ORDER)})."
        )


def require_string(args: dict[str, Any], key: str) -> str:
    if key not in args:
        raise RuleError(f"Missing required argument '{key}'.")
    value = args[key]
    if not isinstance(value, str) or not value.strip():
        raise RuleError(f"Argument '{key}' must be a non-empty string.")
    return value.strip()
