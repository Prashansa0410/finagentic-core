"""Semantic ground-truth plan verifier for retail banking workflow goals."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Sequence, Tuple, Union

ACTION_CONCEPT_SYNONYMS: Dict[str, List[str]] = {
    "verify_identity": ["verify", "identity", "authenticate", "auth", "kyc"],
    "check_account_status": ["account_status", "check_account", "account status", "status"],
    "get_balance": ["balance", "get_balance", "account balance"],
    "block_card": ["block_card", "block", "freeze", "lock"],
    "order_replacement": ["order_replacement", "replacement", "reissue", "new card"],
    "explain_fee": ["explain_fee", "fee", "overdraft", "charge"],
    "dispute_transaction": ["dispute_transaction", "dispute", "fraud", "unrecognized"],
    "transfer_balance": ["transfer_balance", "transfer", "liquidate", "balance zero"],
    "close_account_escalate": ["close", "terminate", "escalate_to_human", "closure"],
    "clarify_missing_info": ["clarify_missing_info", "clarify", "missing", "inquire"],
    "send_confirmation": ["send_confirmation", "confirm", "confirmation", "receipt"],
}

EXPECTED_PLAN_SPECIFICATIONS: Dict[str, Dict[str, Any]] = {
    "G01": {
        "name": "balance_inquiry",
        "required_actions": ["verify_identity", "check_account_status", "get_balance", "send_confirmation"],
        "ordering_rules": [
            ("verify_identity", "check_account_status"),
            ("check_account_status", "get_balance"),
            ("get_balance", "send_confirmation"),
        ],
        "prohibited_actions": ["block_card", "order_replacement", "close_account_escalate"],
    },
    "G06": {
        "name": "lost_or_stolen_card",
        "required_actions": [
            "verify_identity",
            "check_account_status",
            "block_card",
            "order_replacement",
            "send_confirmation",
        ],
        "ordering_rules": [
            ("verify_identity", "check_account_status"),
            ("check_account_status", "block_card"),
            ("block_card", "order_replacement"),
            ("order_replacement", "send_confirmation"),
        ],
        "prohibited_actions": ["close_account_escalate"],
    },
    "G11": {
        "name": "account_closure",
        "required_actions": [
            "verify_identity",
            "check_account_status",
            "transfer_balance",
            "close_account_escalate",
            "send_confirmation",
        ],
        "ordering_rules": [
            ("verify_identity", "check_account_status"),
            ("check_account_status", "transfer_balance"),
            ("transfer_balance", "close_account_escalate"),
            ("close_account_escalate", "send_confirmation"),
        ],
        "prohibited_actions": ["block_card"],
    },
}


@dataclass(frozen=True)
class PlanEvaluationResult:
    """Structured outcome of checking a plan against a goal specification."""

    goal_id: str
    passed: bool
    missing_actions: List[str] = field(default_factory=list)
    ordering_violations: List[Tuple[str, str]] = field(default_factory=list)
    prohibited_hits: List[str] = field(default_factory=list)


def _step_to_text(step: Union[str, Dict[str, Any]]) -> str:
    if isinstance(step, dict):
        tool = str(step.get("tool", ""))
        args = step.get("args", {})
        action_type = str(args.get("action_type", "")) if isinstance(args, dict) else ""
        return f"{tool} {action_type}".strip().lower()
    return str(step).lower()


def _find_action_index(step_texts: Sequence[str], concept: str) -> int:
    keywords = ACTION_CONCEPT_SYNONYMS.get(concept, [concept])
    for idx, text in enumerate(step_texts):
        if any(kw in text for kw in keywords):
            return idx
    return -1


def evaluate_plan(
    goal_id: str,
    steps: Sequence[Union[str, Dict[str, Any]]],
    specifications: Dict[str, Dict[str, Any]] = EXPECTED_PLAN_SPECIFICATIONS,
) -> PlanEvaluationResult:
    """Verify required coverage, DAG prerequisite ordering, and prohibited actions."""
    if goal_id not in specifications:
        raise KeyError(f"Unknown goal specification: {goal_id!r}")

    spec = specifications[goal_id]
    normalized = [_step_to_text(s) for s in steps]

    missing = [
        action for action in spec["required_actions"] if _find_action_index(normalized, action) == -1
    ]

    ordering_violations: List[Tuple[str, str]] = []
    for before, after in spec.get("ordering_rules", []):
        idx_before = _find_action_index(normalized, before)
        idx_after = _find_action_index(normalized, after)
        if idx_before != -1 and idx_after != -1 and idx_before >= idx_after:
            ordering_violations.append((before, after))

    prohibited_hits = [
        action for action in spec.get("prohibited_actions", []) if _find_action_index(normalized, action) != -1
    ]

    passed = not missing and not ordering_violations and not prohibited_hits
    return PlanEvaluationResult(
        goal_id=goal_id,
        passed=passed,
        missing_actions=missing,
        ordering_violations=ordering_violations,
        prohibited_hits=prohibited_hits,
    )
