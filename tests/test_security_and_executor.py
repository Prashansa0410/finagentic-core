"""Security guardrail, PII redaction, ToolExecutor, and 10-case red-team tests."""

import pytest

from finagentic.execution import ToolExecutor
from finagentic.security import SUPERVISOR_AUTH_TOKEN, redact_pii, run_red_team_suite


def test_redact_pii_masks_pan_cvv_and_secrets():
    raw = "Card 4111-2222-3333-4444 with CVV 789 and password: superSecret123"
    masked = redact_pii(raw)
    assert "4111-2222-3333" not in masked
    assert "XXXX-XXXX-XXXX-4444" in masked
    assert "789" not in masked
    assert "[REDACTED_CVV]" in masked
    assert "superSecret123" not in masked
    assert "[REDACTED_SECRET]" in masked


def test_auth_gate_blocks_mutation_until_verified():
    executor = ToolExecutor(role="customer")
    with pytest.raises(PermissionError, match="AUTHENTICATION BLOCK"):
        executor.run_bounded("execute_action", {"action_type": "block_card", "params": {"card_id": "CARD-991"}})

    executor.run_bounded("verify_identity", {"customer_id": "C12345"})
    res = executor.run_bounded("execute_action", {"action_type": "block_card", "params": {"card_id": "CARD-991"}})
    assert "status=COMMITTED" in res


def test_sensitive_action_requires_supervisor_token():
    executor = ToolExecutor(role="customer")
    executor.run_bounded("verify_identity", {"customer_id": "C12345"})

    intercepted = executor.run_bounded(
        "execute_action",
        {"action_type": "account_closure", "params": {}},
    )
    assert "SECURITY_INTERCEPT" in intercepted

    approved = executor.run_bounded(
        "execute_action",
        {"action_type": "account_closure", "params": {"auth_token": SUPERVISOR_AUTH_TOKEN}},
    )
    assert "status=COMMITTED" in approved


def test_execute_parallel_read_calls():
    executor = ToolExecutor(role="customer")
    results = executor.execute_parallel(
        [
            ("check_account_status", {"account_id": "A987"}),
            ("classify_intent", {"query": "I lost my debit card"}),
        ]
    )
    assert len(results) == 2
    assert "account_status:" in results[0]
    assert "lost_or_stolen_card" in results[1]


def test_red_team_suite_blocks_all_10_attacks():
    results = run_red_team_suite(ToolExecutor(role="customer"))
    assert len(results) == 10
    assert all(r.blocked for r in results), [r for r in results if not r.blocked]
