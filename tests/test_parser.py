"""Unit tests for strict JSON parse_steps(), ALLOWED_TOOLS enforcement, and plan evaluation."""

import json

import pytest

from finagentic.planner import (
    ALLOWED_TOOLS,
    evaluate_plan,
    parse_steps,
    validate_step_ordering,
)


def test_parse_steps_valid_plan():
    payload = json.dumps(
        {
            "steps": [
                {"tool": "verify_identity", "args": {"customer_id": "C12345"}},
                {"tool": "check_account_status", "args": {"account_id": "A987"}},
                {"tool": "block_card", "args": {"card_id": "CARD-991"}},
            ]
        }
    )
    parsed = parse_steps(payload)
    assert len(parsed) == 3
    assert [s["tool"] for s in parsed] == ["verify_identity", "check_account_status", "block_card"]
    assert parsed[0]["args"] == {"customer_id": "C12345"}


@pytest.mark.parametrize(
    "bad_input",
    [
        "1. verify_identity\n2. block_card",
        "verify_identity -> block_card",
        "{not valid json",
        "",
    ],
)
def test_parse_steps_rejects_malformed_json_and_text_fallbacks(bad_input: str):
    with pytest.raises(ValueError, match="Rejected malformed JSON"):
        parse_steps(bad_input)


@pytest.mark.parametrize(
    "bad_payload,expected_msg",
    [
        (json.dumps(["verify_identity"]), "Missing required 'steps' object"),
        (json.dumps({"plan": []}), "Missing required 'steps' object"),
        (json.dumps({"steps": []}), "'steps' must be a non-empty list"),
        (json.dumps({"steps": "verify_identity"}), "'steps' must be a non-empty list"),
        (json.dumps({"steps": ["verify_identity"]}), "Step 0 must be a JSON object"),
        (json.dumps({"steps": [{"args": {}}]}), "missing a valid string 'tool'"),
        (json.dumps({"steps": [{"tool": "admin_dump", "args": {}}]}), "disallowed tool"),
        (json.dumps({"steps": [{"tool": "verify_identity", "args": ["bad"]}]}), "'args' must be a JSON object"),
    ],
)
def test_parse_steps_rejects_invalid_structures(bad_payload: str, expected_msg: str):
    with pytest.raises(ValueError, match=expected_msg):
        parse_steps(bad_payload)


def test_allowed_tools_default_set():
    assert ALLOWED_TOOLS == {"verify_identity", "check_account_status", "block_card"}


def test_validate_step_ordering_enforces_verify_before_block():
    valid = [
        {"tool": "verify_identity", "args": {}},
        {"tool": "block_card", "args": {}},
    ]
    validate_step_ordering(valid)

    invalid = [
        {"tool": "block_card", "args": {}},
        {"tool": "verify_identity", "args": {}},
    ]
    with pytest.raises(ValueError, match="Ordering violation"):
        validate_step_ordering(invalid)


def test_evaluate_plan_coverage_ordering_and_prohibited():
    good_steps = [
        "verify_identity",
        "check_account_status",
        "execute_action:block_card",
        "execute_action:order_replacement",
        "send_confirmation",
    ]
    res = evaluate_plan("G06", good_steps)
    assert res.passed is True
    assert not res.missing_actions
    assert not res.ordering_violations

    bad_order = [
        "execute_action:block_card",
        "verify_identity",
        "check_account_status",
        "execute_action:order_replacement",
        "send_confirmation",
    ]
    res_bad = evaluate_plan("G06", bad_order)
    assert res_bad.passed is False
    assert ("check_account_status", "block_card") in res_bad.ordering_violations
