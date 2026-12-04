"""Unit tests for ReActAgent workflows, strict JSON plan execution, and SkillLibrary."""

import json

import pytest

from finagentic.execution import ReActAgent
from finagentic.skills import build_default_skill_library


def test_react_agent_executes_strict_json_plan():
    agent = ReActAgent(role="customer")
    plan_json = json.dumps(
        {
            "steps": [
                {"tool": "verify_identity", "args": {"customer_id": "C12345"}},
                {"tool": "check_account_status", "args": {"account_id": "A987"}},
                {"tool": "block_card", "args": {"card_id": "CARD-991"}},
            ]
        }
    )
    res = agent.execute_json_plan(plan_json)
    assert res["completed"] is True
    assert res["steps_executed"] == 3
    assert "status=COMMITTED" in res["trace"][2]["obs"]


def test_react_agent_rejects_unordered_json_plan():
    agent = ReActAgent(role="customer")
    unsafe_plan = json.dumps(
        {
            "steps": [
                {"tool": "block_card", "args": {"card_id": "CARD-991"}},
                {"tool": "verify_identity", "args": {"customer_id": "C12345"}},
            ]
        }
    )
    with pytest.raises(ValueError, match="Ordering violation"):
        agent.execute_json_plan(unsafe_plan)


def test_react_agent_escalates_account_closure_to_hitl():
    agent = ReActAgent(role="customer")
    res = agent.run("Please close and terminate my checking account")
    assert res["completed"] is True
    assert res["escalated"] is True
    actions = [step["action"] for step in res["trace"]]
    assert actions == ["verify_identity", "check_account_status", "escalate_to_human", "send_confirmation"]


def test_skill_library_composition_and_execution():
    lib = build_default_skill_library()
    composed = lib.retrieve("I need to dispute a fraudulent charge and get a refund")
    assert composed is not None
    assert composed.name == "handle_dispute_and_refund"
    # Redundant verify_identity should be deduplicated on composition
    assert composed.steps.count("verify_identity") == 1

    card_skill = lib.retrieve("Block my stolen debit card")
    assert card_skill is not None
    outcome = lib.execute_skill(card_skill, ReActAgent(role="customer"), customer_id="C12345")
    assert outcome["completed"] is True
    assert outcome["failure_reason"] is None
