"""Load knowledge.md and build a Gemini inline file Part."""

from __future__ import annotations

from pathlib import Path

from google.genai import types


class KnowledgeBase:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.bytes = self.path.read_bytes()

    def as_part(self) -> types.Part:
        return types.Part.from_bytes(
            data=self.bytes,
            mime_type="text/markdown",
        )
