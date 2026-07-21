"""In-memory work-order store seeded from work_orders.json."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from .rules import RuleError, assert_owns, assert_valid_status_transition


class WorkOrderStore:
    def __init__(self, data: dict[str, Any]) -> None:
        self.current_user: dict[str, Any] = copy.deepcopy(data["currentUser"])
        self._orders: dict[str, dict[str, Any]] = {}
        for wo in data["workOrders"]:
            item = copy.deepcopy(wo)
            item.setdefault("notes", [])
            item.setdefault("escalated", False)
            item.setdefault("escalationReason", None)
            self._orders[item["id"]] = item

    @classmethod
    def from_file(cls, path: Path | str) -> WorkOrderStore:
        with open(path, encoding="utf-8") as f:
            return cls(json.load(f))

    def get(self, work_order_id: str, *, enforce_ownership: bool = True) -> dict[str, Any]:
        wo = self._orders.get(work_order_id)
        if wo is None:
            raise RuleError(f"Work order '{work_order_id}' not found.")
        if enforce_ownership:
            assert_owns(wo, self.current_user["id"])
        return copy.deepcopy(wo)

    def update_status(self, work_order_id: str, status: str) -> dict[str, Any]:
        wo = self._require_owned(work_order_id)
        assert_valid_status_transition(wo["status"], status)
        wo["status"] = status
        return copy.deepcopy(wo)

    def add_note(self, work_order_id: str, text: str) -> dict[str, Any]:
        wo = self._require_owned(work_order_id)
        wo["notes"].append(text)
        return copy.deepcopy(wo)

    def escalate(self, work_order_id: str, reason: str) -> dict[str, Any]:
        wo = self._require_owned(work_order_id)
        wo["escalated"] = True
        wo["escalationReason"] = reason
        wo["notes"].append(f"[ESCALATION] {reason}")
        return copy.deepcopy(wo)

    def list_owned(self) -> list[dict[str, Any]]:
        uid = self.current_user["id"]
        return [
            copy.deepcopy(wo)
            for wo in self._orders.values()
            if wo.get("assignedTech") == uid
        ]

    def _require_owned(self, work_order_id: str) -> dict[str, Any]:
        wo = self._orders.get(work_order_id)
        if wo is None:
            raise RuleError(f"Work order '{work_order_id}' not found.")
        assert_owns(wo, self.current_user["id"])
        return wo
