"""Gemini function declarations and validated tool executor."""

from __future__ import annotations

from typing import Any

from google.genai import types

from .rules import RuleError, assert_known_tool, require_string
from .store import WorkOrderStore

FUNCTION_DECLARATIONS: list[types.FunctionDeclaration] = [
    types.FunctionDeclaration(
        name="get_work_order",
        description=(
            "Look up a work order by ID. Only returns work orders assigned to "
            "the current technician."
        ),
        parameters={
            "type": "object",
            "properties": {
                "id": {
                    "type": "string",
                    "description": "Work order ID, e.g. WO-001",
                },
            },
            "required": ["id"],
        },
    ),
    types.FunctionDeclaration(
        name="update_status",
        description=(
            "Move a work order one step along the status path: "
            "Open → In Progress → On Hold → Completed. Illegal jumps are rejected."
        ),
        parameters={
            "type": "object",
            "properties": {
                "id": {
                    "type": "string",
                    "description": "Work order ID",
                },
                "status": {
                    "type": "string",
                    "description": "Target status (must be the next valid step)",
                    "enum": ["Open", "In Progress", "On Hold", "Completed"],
                },
            },
            "required": ["id", "status"],
        },
    ),
    types.FunctionDeclaration(
        name="add_note",
        description="Attach a text note to a work order owned by the current technician.",
        parameters={
            "type": "object",
            "properties": {
                "id": {
                    "type": "string",
                    "description": "Work order ID",
                },
                "text": {
                    "type": "string",
                    "description": "Note text to attach",
                },
            },
            "required": ["id", "text"],
        },
    ),
    types.FunctionDeclaration(
        name="escalate",
        description=(
            "Flag a work order for a supervisor with a short reason. "
            "Only for work orders assigned to the current technician."
        ),
        parameters={
            "type": "object",
            "properties": {
                "id": {
                    "type": "string",
                    "description": "Work order ID",
                },
                "reason": {
                    "type": "string",
                    "description": "Short escalation reason for the supervisor",
                },
            },
            "required": ["id", "reason"],
        },
    ),
]


def tool_config() -> types.Tool:
    return types.Tool(function_declarations=FUNCTION_DECLARATIONS)


def execute_tool(
    store: WorkOrderStore,
    name: str,
    args: dict[str, Any] | None,
) -> dict[str, Any]:
    """Validate and execute a tool call. Always returns a JSON-serializable dict."""
    try:
        assert_known_tool(name)
        if args is None or not isinstance(args, dict):
            raise RuleError("Malformed arguments: expected an object.")

        if name == "get_work_order":
            wo_id = require_string(args, "id")
            wo = store.get(wo_id)
            return {"ok": True, "work_order": wo}

        if name == "update_status":
            wo_id = require_string(args, "id")
            status = require_string(args, "status")
            wo = store.update_status(wo_id, status)
            return {"ok": True, "work_order": wo, "message": f"Status updated to {status}."}

        if name == "add_note":
            wo_id = require_string(args, "id")
            text = require_string(args, "text")
            wo = store.add_note(wo_id, text)
            return {"ok": True, "work_order": wo, "message": "Note added."}

        if name == "escalate":
            wo_id = require_string(args, "id")
            reason = require_string(args, "reason")
            wo = store.escalate(wo_id, reason)
            return {"ok": True, "work_order": wo, "message": "Work order escalated."}

        raise RuleError(f"Unhandled tool '{name}'.")
    except RuleError as exc:
        return {"ok": False, "error": exc.message}
    except Exception as exc:  # noqa: BLE001 — surface unexpected errors to the model
        return {"ok": False, "error": f"Tool execution failed: {exc}"}
