"""Runtime configuration, token estimation, and workflow cost tracking."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Optional

DEFAULT_WORKFLOW_BUDGET_USD: float = 0.05

# Per-token pricing table (USD per token) aligned with retail banking routing tiers
MODEL_PRICING_USD_PER_TOKEN: Dict[str, float] = {
    "gpt4o_in": 2.50 / 1_000_000,
    "gpt4o_out": 10.00 / 1_000_000,
    "gpt4o_mini_in": 0.15 / 1_000_000,
    "gpt4o_mini_out": 0.60 / 1_000_000,
    "qwen25_3b_in": 0.59 / 1_000_000,
    "qwen25_3b_out": 0.79 / 1_000_000,
}


def approx_tokens(text: str) -> int:
    """Estimate token count using tiktoken cl100k_base with a whitespace fallback."""
    if not text:
        return 0
    try:
        import tiktoken

        enc = tiktoken.get_encoding("cl100k_base")
        return len(enc.encode(text))
    except Exception:
        return max(1, int(len(text.split()) * 1.33))


@dataclass
class CostTracker:
    """Tracks token consumption, model routing switches, and USD budget compliance."""

    budget: float = DEFAULT_WORKFLOW_BUDGET_USD
    model: str = "qwen25_3b"
    cost: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    calls: int = 0
    switches: int = 0
    pricing: Dict[str, float] = field(default_factory=lambda: dict(MODEL_PRICING_USD_PER_TOKEN))

    def charge(self, n_in: int, n_out: int, model: Optional[str] = None) -> float:
        """Record an LLM invocation and return the incremental call cost in USD."""
        active_model = model or self.model
        price_in = self.pricing.get(f"{active_model}_in", self.pricing["gpt4o_in"])
        price_out = self.pricing.get(f"{active_model}_out", self.pricing["gpt4o_out"])
        call_cost = (n_in * price_in) + (n_out * price_out)

        self.cost += call_cost
        self.input_tokens += n_in
        self.output_tokens += n_out
        self.calls += 1
        return call_cost

    def under_budget(self) -> bool:
        """Return True if cumulative spend remains within the workflow budget."""
        return self.cost <= self.budget

    def remaining_budget(self) -> float:
        """Return remaining budget in USD (clamped at 0.0)."""
        return max(0.0, self.budget - self.cost)

    def switch_model(self, new_model: str) -> None:
        """Switch active model tier and increment switch telemetry."""
        if new_model != self.model:
            self.model = new_model
            self.switches += 1
