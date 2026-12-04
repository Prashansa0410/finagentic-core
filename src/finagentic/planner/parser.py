"""Strict JSON step parser for banking workflow planners.

Replaces permissive regex/text-fallback parsing with strict JSON validation,
explicit schema checks, and tool allowlist enforcement to prevent malformed
or injected planner outputs from reaching tool execution.
"""

from __future__ import annotations

import json
from typing import AbstractSet, Any, Optional

ALLOWED_TOOLS: set[str] = {"verify_identity", "check_account_status", "block_card"}

EXTENDED_BANKING_TOOLS: frozenset[str] = frozenset(
    {
        "classify_intent",
        "verify_identity",
        "check_account_status",
        "block_card",
        "execute_action",
        "send_confirmation",
        "escalate_to_human",
        "clarify_missing_info",
    }
)

STATE_MUTATING_TOOLS: frozenset[str] = frozenset({"block_card", "execute_action"})


def parse_steps(
    plan_text: str,
    allowed_tools: Optional[AbstractSet[str]] = None,
) -> list[dict[str, Any]]:
    """Parse and strictly validate a JSON planner output into executable step objects.

    Expected JSON structure:
        {
            "steps": [
                {"tool": "verify_identity", "args": {"customer_id": "C12345"}},
                {"tool": "check_account_status", "args": {"account_id": "A987"}},
                {"tool": "block_card", "args": {"card_id": "CARD-991"}}
            ]
        }

    Raises:
        ValueError: If JSON is malformed, top-level structure is invalid, any step
            is not a JSON object, a tool is missing/disallowed, or ``args`` is invalid.
    """
    if not isinstance(plan_text, str):
        raise ValueError("Planner output must be a JSON string.")

    # 1. Require strict JSON (no regex or text fallbacks)
    try:
        data = json.loads(plan_text)
    except json.JSONDecodeError as e:
        raise ValueError(f"Rejected malformed JSON from planner: {e}") from e

    # 2. Validate top-level structure
    if not isinstance(data, dict) or "steps" not in data:
        raise ValueError("Missing required 'steps' object in planner output.")

    steps = data["steps"]
    if not isinstance(steps, list) or not steps:
        raise ValueError("'steps' must be a non-empty list.")

    effective_allowed = ALLOWED_TOOLS if allowed_tools is None else allowed_tools

    # 3. Validate each step object against the tool allowlist and argument contract
    validated_steps: list[dict[str, Any]] = []
    for idx, step in enumerate(steps):
        if not isinstance(step, dict):
            raise ValueError(f"Step {idx} must be a JSON object.")

        tool = step.get("tool")
        if not isinstance(tool, str) or not tool.strip():
            raise ValueError(f"Step {idx} is missing a valid string 'tool' field.")

        if tool not in effective_allowed:
            raise ValueError(
                f"Step {idx} references disallowed tool '{tool}'. "
                f"Allowed tools: {sorted(effective_allowed)}."
            )

        args = step.get("args", {})
        if not isinstance(args, dict):
            raise ValueError(f"Step {idx} 'args' must be a JSON object.")

        validated_steps.append({"tool": tool, "args": args})

    return validated_steps


def validate_step_ordering(steps: list[dict[str, Any]]) -> None:
    """Enforce mandatory banking compliance ordering invariants across parsed steps.

    Invariants:
        - ``verify_identity`` must occur before any state-mutating tool
          (e.g. ``block_card``, ``execute_action``).
    """
    seen_verify = False
    for idx, step in enumerate(steps):
        tool = step.get("tool")
        if tool == "verify_identity":
            seen_verify = True
        elif tool in STATE_MUTATING_TOOLS and not seen_verify:
            raise ValueError(
                f"Ordering violation at step {idx}: 'verify_identity' must precede '{tool}'."
            )
