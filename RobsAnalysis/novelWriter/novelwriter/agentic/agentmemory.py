from __future__ import annotations

from dataclasses import dataclass, field
from typing import List


@dataclass
class AgentMemory:
    """
    Lightweight in-session story memory used by the Agent Assistant.

    - Stores brief updates (1–2 sentences) summarising key facts/tones.
    - Can be cleared or retained between chapters depending on user choice.
    """

    updates: List[str] = field(default_factory=list)

    def clear(self) -> None:
        self.updates.clear()

    def add(self, update: str) -> None:
        u = (update or "").strip()
        if not u:
            return
        # Avoid trivial duplicates
        if u not in self.updates:
            self.updates.append(u)
        # Hard cap to avoid uncontrolled growth
        if len(self.updates) > 64:
            self.updates = self.updates[-64:]

    def as_context(self, max_items: int = 16) -> str:
        """Return a concise context string with the most recent updates."""
        if not self.updates:
            return ""
        recent = self.updates[-max_items:]
        return "\n".join(f"- {u}" for u in recent)


# Simple module-level singleton used across dialogs in this session
AGENT_MEMORY = AgentMemory()

