"""Gemini agent loop with tool calling and session memory."""

from __future__ import annotations

import os
from typing import Any

from google import genai
from google.genai import types

from .knowledge import KnowledgeBase
from .store import WorkOrderStore
from .tools import execute_tool, tool_config

MAX_TOOL_ROUNDS = 5


def build_system_instruction(current_user: dict[str, Any]) -> str:
    return f"""You are a field-service assistant for technicians.

Current technician:
- id: {current_user["id"]}
- name: {current_user["name"]}
- role: {current_user.get("role", "technician")}

## Knowledge answers
A markdown file named knowledge.md is attached to every request as inline file data.
When answering policy / procedure / FAQ questions:
- Use ONLY information in that attached knowledge.md file.
- If the answer is not in the file, say clearly that it is not covered in the knowledge base.
- Do not invent procedures, passwords, part numbers, or policies.

## Work orders
Use tools to look up and update work orders. Rules (enforced in code — you cannot bypass them):
1. Ownership: only work orders where assignedTech == {current_user["id"]}.
2. Status flow: Open → In Progress → On Hold → Completed (one step at a time only).
3. Unknown or malformed tool calls are rejected.

If a tool returns ok=false, explain the error to the user. Never claim an action succeeded when the tool failed.

Resolve pronouns like "it" / "that work order" from conversation context when calling tools.
Keep replies concise and practical for a technician in the field.
"""


class ChatAgent:
    def __init__(
        self,
        store: WorkOrderStore,
        knowledge: KnowledgeBase,
        *,
        model: str | None = None,
        api_key: str | None = None,
    ) -> None:
        self.store = store
        self.knowledge = knowledge
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
        key = api_key or os.getenv("GEMINI_API_KEY")
        if not key:
            raise RuntimeError(
                "GEMINI_API_KEY is not set. Copy .env.example to .env and add your key."
            )
        self.client = genai.Client(api_key=key)
        self._sessions: dict[str, list[types.Content]] = {}
        self._config = types.GenerateContentConfig(
            system_instruction=build_system_instruction(store.current_user),
            tools=[tool_config()],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(
                disable=True
            ),
        )

    def _api_contents(self, history: list[types.Content]) -> list[types.Content]:
        """Attach knowledge.md to the latest text user turn for each API call.

        Stored session history stays text/tool-only so the file is not duplicated
        across turns. Tool-response turns are left unchanged.
        """
        contents = list(history)
        for i in range(len(contents) - 1, -1, -1):
            content = contents[i]
            if content.role != "user" or not content.parts:
                continue
            has_text = any(getattr(p, "text", None) for p in content.parts)
            has_fn_response = any(
                getattr(p, "function_response", None) for p in content.parts
            )
            if not has_text or has_fn_response:
                continue
            has_file = any(getattr(p, "inline_data", None) for p in content.parts)
            if not has_file:
                contents[i] = types.Content(
                    role="user",
                    parts=[self.knowledge.as_part(), *list(content.parts)],
                )
            break
        return contents

    def handle_turn(self, session_id: str, message: str) -> str:
        history = self._sessions.setdefault(session_id, [])
        history.append(
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=message)],
            )
        )

        for _ in range(MAX_TOOL_ROUNDS):
            response = self.client.models.generate_content(
                model=self.model,
                contents=self._api_contents(history),
                config=self._config,
            )
            candidate = response.candidates[0] if response.candidates else None
            if candidate is None or candidate.content is None:
                return "I couldn't generate a response. Please try again."

            model_content = candidate.content
            history.append(model_content)

            function_calls = [
                part.function_call
                for part in (model_content.parts or [])
                if part.function_call
            ]
            if not function_calls:
                text = (response.text or "").strip()
                if text:
                    return text
                return "I don't have a response for that."

            response_parts: list[types.Part] = []
            for fc in function_calls:
                name = fc.name or ""
                args = dict(fc.args) if fc.args else {}
                result = execute_tool(self.store, name, args)
                response_parts.append(
                    types.Part.from_function_response(
                        name=name,
                        response=result,
                    )
                )

            history.append(types.Content(role="user", parts=response_parts))

        return (
            "I hit the tool-call limit for this turn. "
            "Please rephrase or break the request into smaller steps."
        )
