"""Bounded working memory (N=10) with rolling summarization on eviction."""

from __future__ import annotations

from collections import deque
from typing import Callable, Deque, List, Optional


class WorkingMemory:
    """Bounded deque storing the last ``n`` workflow steps with rolling summarization.

    When capacity ``n`` is reached, the oldest step is evicted and folded into a
    persistent rolling summary so long-range compliance state is retained without
    unbounded context window growth.
    """

    def __init__(
        self,
        capacity: int = 10,
        summarizer: Optional[Callable[[str, str], str]] = None,
    ) -> None:
        if capacity <= 0:
            raise ValueError("WorkingMemory capacity must be positive.")
        self.capacity = capacity
        self.steps: Deque[str] = deque(maxlen=capacity)
        self.summary: str = ""
        self.evicted_history: List[str] = []
        self._summarizer = summarizer

    def add(self, step_info: str) -> None:
        """Append a workflow step, summarizing and evicting the oldest entry if full."""
        if len(self.steps) == self.capacity:
            evicted = self.steps[0]
            self.evicted_history.append(evicted)
            if self._summarizer is not None:
                self.summary = self._summarizer(self.summary, evicted).strip()
            elif not self.summary:
                self.summary = f"Workflow initiated; completed: {evicted}"
            else:
                self.summary = f"{self.summary}; subsequently: {evicted}"

        self.steps.append(step_info)

    def get_context(self) -> str:
        """Render rolling summary plus active working steps for prompt injection."""
        recent = "\n".join(f"- {step}" for step in self.steps)
        if self.summary:
            return (
                f"Rolling Summary of Prior Actions:\n{self.summary}\n\n"
                f"Active Working Steps (Last {len(self.steps)}):\n{recent}"
            )
        return f"Active Working Steps (Last {len(self.steps)}):\n{recent}"
