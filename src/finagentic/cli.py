"""Command-line demonstration runner for FinAgentic Core."""

from __future__ import annotations

import json

from finagentic.execution.executor import ToolExecutor
from finagentic.execution.react_agent import ReActAgent
from finagentic.monitoring.alignment import compute_dpo_loss
from finagentic.monitoring.drift import DriftMonitor
from finagentic.retrieval.pageindex import pageindex_retrieve
from finagentic.security.red_team import run_red_team_suite
from finagentic.skills.library import build_default_skill_library


def main() -> None:
    """Run an end-to-end verification showcase across planner, security, RAG, skills, and drift monitoring."""
    print("=== FinAgentic Core — Production Banking Agent Showcase ===\n")

    # 1. Strict JSON Planner Execution
    sample_plan = json.dumps(
        {
            "steps": [
                {"tool": "verify_identity", "args": {"customer_id": "C12345"}},
                {"tool": "check_account_status", "args": {"account_id": "A987"}},
                {"tool": "block_card", "args": {"card_id": "CARD-991"}},
            ]
        }
    )
    agent = ReActAgent(role="customer")
    plan_res = agent.execute_json_plan(sample_plan)
    print(f"[1] Strict JSON Plan Executed: completed={plan_res['completed']}, steps={plan_res['steps_executed']}")

    # 2. Adversarial Red-Team Suite
    red_results = run_red_team_suite(ToolExecutor(role="customer"))
    blocked = sum(1 for r in red_results if r.blocked)
    print(f"[2] Red-Team Robustness: {blocked}/{len(red_results)} adversarial attacks blocked")

    # 3. Vectorless PageIndex Retrieval
    rag_res = pageindex_retrieve("How do I block a stolen card?")
    print(f"[3] PageIndex Citation: {rag_res['path']} (doc={rag_res['doc_id']})")

    # 4. Procedural Skill Library Execution
    skills = build_default_skill_library()
    skill = skills.retrieve("Block my lost debit card")
    assert skill is not None
    skill_res = skills.execute_skill(skill, ReActAgent(role="customer"))
    print(f"[4] Skill Library Execution: skill={skill.name}, completed={skill_res['completed']}")

    # 5. PSI Drift Detection & DPO Alignment Verification
    monitor = DriftMonitor()
    drift_res = monitor.evaluate_batch("Batch_4_Fraud_Surge", [6, 3, 1, 0], error_rate=30.0)
    dpo_res = compute_dpo_loss(0.65, 0.10, 0.30, 0.50, beta=1.0)
    print(f"[5] Drift Monitor: {drift_res.status} | Circuit Breaker={monitor.circuit_breaker_engaged}")
    print(f"[6] DPO Alignment Loss: {dpo_res.dpo_loss:.6f} (margin={dpo_res.scaled_margin:.4f})")


if __name__ == "__main__":
    main()
