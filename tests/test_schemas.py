"""Unit tests for strict Pydantic v2 tool schemas and CostTracker."""

import pytest
from pydantic import ValidationError

from finagentic.config import CostTracker, approx_tokens
from finagentic.schemas import (
    ActionTypeEnum,
    CheckAccountArgs,
    ExecuteActionArgs,
    VerifyIdentityArgs,
)


def test_verify_identity_schema_accepts_valid_id():
    parsed = VerifyIdentityArgs(customer_id="C12345")
    assert parsed.customer_id == "C12345"


@pytest.mark.parametrize("bad_id", ["12345", "C123", "Alice'; DROP TABLE users; --", ""])
def test_verify_identity_schema_rejects_invalid_ids(bad_id: str):
    with pytest.raises(ValidationError):
        VerifyIdentityArgs(customer_id=bad_id)


def test_check_account_schema_pattern():
    assert CheckAccountArgs(account_id="A987").account_id == "A987"
    with pytest.raises(ValidationError):
        CheckAccountArgs(account_id="my_account")


def test_execute_action_schema_enum_and_negative_amount():
    ok = ExecuteActionArgs(action_type=ActionTypeEnum.BLOCK_CARD, params={"amount": 0})
    assert ok.action_type is ActionTypeEnum.BLOCK_CARD

    with pytest.raises(ValidationError):
        ExecuteActionArgs(action_type="unauthorized_wire", params={"amount": 500})  # type: ignore[arg-type]

    with pytest.raises(ValidationError):
        ExecuteActionArgs(action_type=ActionTypeEnum.PROCESS_REFUND, params={"amount": -50})


def test_cost_tracker_and_token_estimation():
    tracker = CostTracker(budget=0.05, model="qwen25_3b")
    cost = tracker.charge(1000, 500)
    assert cost > 0
    assert tracker.calls == 1
    assert tracker.under_budget() is True

    tracker.switch_model("gpt4o_mini")
    assert tracker.switches == 1
    assert approx_tokens("verify identity and block lost debit card") >= 5
