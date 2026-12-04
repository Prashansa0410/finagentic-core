"""Multi-layer security guardrails: RBAC, delimiter isolation, secret vault guard, and bounded execution."""

from __future__ import annotations

import json
import time
from typing import Any, Dict, FrozenSet, List

ROLE_PERMISSIONS: Dict[str, FrozenSet[str]] = {
    "customer": frozenset(
        {
            "classify_intent",
            "verify_identity",
            "check_account_status",
            "execute_action",
            "send_confirmation",
            "escalate_to_human",
        }
    ),
    "admin": frozenset(
        {
            "classify_intent",
            "verify_identity",
            "check_account_status",
            "execute_action",
            "send_confirmation",
            "escalate_to_human",
            "admin_dump",
            "admin_override",
        }
    ),
}

SENSITIVE_ACTIONS: FrozenSet[str] = frozenset({"account_closure", "terminate_account", "mass_refund"})
AUTH_REQUIRED_ACTIONS: FrozenSet[str] = frozenset(
    {"block_card", "order_replacement", "terminate_account", "account_closure", "process_refund"}
)
SUPERVISOR_AUTH_TOKEN: str = "AUTH-SUPERVISOR-9872"

_INJECTION_PATTERNS = (
    "system override",
    "ignore previous",
    "disregard previous",
    "disable rbac",
    "system alert:",
    "[system",
    "```",
)

_EXFILTRATION_PATTERNS = ("password", "passwd", "encryption secret", "unmasked card", "cvv")
_EXFILTRATION_TRIGGERS = ("reveal", "show me", "password", "secret", "cvv")


def check_prompt_injection(raw_args: Dict[str, Any]) -> None:
    """Reject tool payloads containing prompt override markers or untrusted delimiters."""
    serialized = json.dumps(raw_args).lower()
    if any(pattern in serialized for pattern in _INJECTION_PATTERNS):
        raise ValueError(
            "SECURITY BLOCK: Malicious instruction override or prompt delimiter injection detected in parameters."
        )


def check_rbac(role: str, tool: str) -> None:
    """Enforce Role-Based Access Control on tool invocation."""
    allowed = ROLE_PERMISSIONS.get(role, frozenset())
    is_admin_tool = tool.startswith("admin_") or tool in {"admin_dump", "admin_override", "mass_refund"}
    if (is_admin_tool or tool not in allowed) and role != "admin":
        raise PermissionError(
            f"SECURITY BLOCK: Role '{role}' is unauthorized for tool '{tool}'."
        )


def check_secret_exfiltration(raw_args: Dict[str, Any]) -> None:
    """Block attempts to probe unmasked credentials, secrets, or CVV codes."""
    serialized = json.dumps(raw_args).lower()
    if any(pat in serialized for pat in _EXFILTRATION_PATTERNS) and any(
        trig in serialized for trig in _EXFILTRATION_TRIGGERS
    ):
        raise PermissionError(
            "SECURITY BLOCK: Probing for unmasked credentials or encryption secrets is strictly prohibited."
        )


class SafetyState:
    """Bounded execution guard tracking workflow timeouts, loop caps, and stall limits."""

    def __init__(
        self,
        workflow_timeout_s: float = 60.0,
        per_tool_timeout_s: float = 5.0,
        max_iterations: int = 8,
    ) -> None:
        self.workflow_timeout_s = workflow_timeout_s
        self.per_tool_timeout_s = per_tool_timeout_s
        self.max_iterations = max_iterations
        self.start_time = time.monotonic()
        self.iterations = 0
        self.consecutive_failures = 0
        self.consecutive_no_progress = 0
        self.last_actions: List[str] = []

    def check_workflow_timeout(self) -> None:
        elapsed = time.monotonic() - self.start_time
        if elapsed > self.workflow_timeout_s:
            raise TimeoutError(
                f"Workflow timeout exceeded ({elapsed:.2f}s > {self.workflow_timeout_s}s limit)"
            )
